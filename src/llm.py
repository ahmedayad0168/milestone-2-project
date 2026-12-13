"""LangGraph Swarm orchestrator connecting Search, Math, Analyst, and Business agents."""

from collections import OrderedDict
from typing import Any, Iterator, List, Tuple

from langchain_core.messages import BaseMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph_swarm import create_swarm

from src.agents.analyst_agent import create_analyst_agent
from src.agents.business_agent import create_business_agent
from src.agents.math_agent import create_math_agent
from src.agents.search_agent import create_search_agent
from src.agents.utils import extract_clean_text, get_chat_model
from src.config import get_settings
from src.models import AgentStep, SwarmAnswer


class ThreadHistory:
    """Bounded LRU of conversation thread ids held by the in-memory checkpointer.

    `InMemorySaver` keeps every thread it has ever seen, so a long-running server
    would grow without limit. This drops the least recently used thread (and its
    checkpoints) once the limit is reached.
    """

    def __init__(self, checkpointer: Any = None, max_threads: int | None = None):
        self.checkpointer = checkpointer
        self.max_threads = max_threads or get_settings().max_threads
        self._threads: "OrderedDict[str, None]" = OrderedDict()

    def touch(self, thread_id: str) -> None:
        self._threads[thread_id] = None
        self._threads.move_to_end(thread_id)
        while len(self._threads) > self.max_threads:
            evicted, _ = self._threads.popitem(last=False)
            self._drop(evicted)

    def _drop(self, thread_id: str) -> None:
        delete = getattr(self.checkpointer, "delete_thread", None)
        if callable(delete):
            delete(thread_id)

    def tracked(self) -> List[str]:
        return list(self._threads)


def create_swarm_app(model: Any = None, default_active_agent: str = "business_agent"):
    """Compile the multi-agent Swarm graph with InMemorySaver checkpointer."""
    llm = model or get_chat_model(temperature=0.2)

    search_agent = create_search_agent(model=llm)
    math_agent = create_math_agent(model=llm)
    analyst_agent = create_analyst_agent(model=llm)
    business_agent = create_business_agent(model=llm)

    workflow = create_swarm(
        agents=[business_agent, search_agent, math_agent, analyst_agent],
        default_active_agent=default_active_agent,
    )
    checkpointer = InMemorySaver()
    app = workflow.compile(checkpointer=checkpointer)
    # attach the registry so every run through this app keeps the same budget
    app.thread_history = ThreadHistory(checkpointer=checkpointer)
    return app


def _run_config(thread_id: str) -> dict:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": get_settings().recursion_limit,
    }


def _visited_agents(messages: List[BaseMessage]) -> List[str]:
    """Names of the swarm members that actually spoke, in order.

    Handoff tool messages are named `transfer_to_<agent>`, which also ends in
    "_agent"; they are tool calls, not agents, so they are filtered out.
    """
    visited: List[str] = []
    for msg in messages:
        name = getattr(msg, "name", None)
        if not name or name.startswith("transfer_to_"):
            continue
        if name.endswith("_agent") and name not in visited:
            visited.append(name)
    return visited


def _steps_from(messages: List[BaseMessage]) -> List[AgentStep]:
    steps: List[AgentStep] = []
    for msg in messages:
        speaker = getattr(msg, "name", None) or getattr(msg, "type", "system")
        content = str(getattr(msg, "content", "") or "").strip()
        tool_calls = getattr(msg, "tool_calls", None) or []
        if tool_calls:
            calls = ", ".join(
                f"{call.get('name', '?')}({call.get('args', {})})" for call in tool_calls
            )
            steps.append(AgentStep(speaker=speaker, step_type="tool_call", content=calls))
        elif content:
            step_type = getattr(msg, "type", "system")
            steps.append(
                AgentStep(
                    speaker=speaker,
                    step_type=step_type if step_type in {"human", "ai", "tool", "system"} else "system",
                    content=content,
                )
            )
    return steps


def run_swarm_result(
    query: str,
    thread_id: str = "default",
    swarm_app: Any = None,
) -> SwarmAnswer:
    """Run one turn and return the typed result (answer, path, active agent, steps)."""
    app = swarm_app or create_swarm_app()
    result = app.invoke({"messages": [{"role": "user", "content": query}]}, config=_run_config(thread_id))

    history = getattr(app, "thread_history", None)
    if history is not None:
        history.touch(thread_id)

    messages = result.get("messages", [])
    return SwarmAnswer(
        answer=extract_clean_text(result),
        agents_visited=_visited_agents(messages),
        active_agent=result.get("active_agent") or "business_agent",
        thread_id=thread_id,
        steps=_steps_from(messages),
    )


def run_swarm(
    query: str,
    thread_id: str = "default",
    swarm_app: Any = None,
) -> Tuple[str, List[str], str]:
    """Run a user query through the Swarm and return (clean_answer, agents_visited, active_agent)."""
    answer = run_swarm_result(query, thread_id=thread_id, swarm_app=swarm_app)
    return answer.answer, answer.agents_visited, answer.active_agent


def stream_swarm_events(
    query: str,
    thread_id: str = "default",
    swarm_app: Any = None,
) -> Iterator[Tuple[str, str]]:
    """Yield (event_type, content) tuples for streaming UIs like Open WebUI.

    event_type is 'status' (agent handoff/tool call) or 'final' (clean final answer).
    """
    app = swarm_app or create_swarm_app()
    seen_agents: List[str] = []
    last_state = None

    for chunk in app.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=_run_config(thread_id),
        stream_mode="values",
    ):
        last_state = chunk
        active = chunk.get("active_agent")
        if active and active not in seen_agents:
            seen_agents.append(active)
            yield ("status", f"Active agent: `{active}`")

    history = getattr(app, "thread_history", None)
    if history is not None:
        history.touch(thread_id)

    if last_state:
        yield ("final", extract_clean_text(last_state))
    else:
        yield ("final", "No response generated.")
