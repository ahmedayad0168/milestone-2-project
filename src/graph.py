"""LangGraph Swarm orchestrator connecting Search, Math, Analyst, and Business agents."""

from typing import Any, Iterator, List, Tuple

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph_swarm import create_swarm

from src.agents.analyst_agent import create_analyst_agent
from src.agents.business_agent import create_business_agent
from src.agents.math_agent import create_math_agent
from src.agents.search_agent import create_search_agent
from src.agents.utils import extract_clean_text, get_chat_model
from src.config import get_settings

STEP_LIMIT_MESSAGE = "I could not finish within the step limit. Please ask a narrower question."


def create_swarm_app(model: Any = None, checkpointer: Any = None):
    """Compile the swarm. `model` is injectable so tests can use a fake."""
    llm = model or get_chat_model(temperature=0.2)
    workflow = create_swarm(
        agents=[
            create_business_agent(model=llm),
            create_search_agent(model=llm),
            create_math_agent(model=llm),
            create_analyst_agent(model=llm),
        ],
        default_active_agent="business_agent",
    )
    return workflow.compile(checkpointer=checkpointer)


def create_chat_app(model: Any = None):
    """Swarm with memory, used by the terminal CLI."""
    return create_swarm_app(model, checkpointer=InMemorySaver())


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": get_settings().recursion_limit}


def run_swarm(query: str, thread_id: str = "default", swarm_app: Any = None) -> Tuple[str, List[str], str]:
    """One CLI turn. Returns (answer, agents_used_this_turn, active_agent)."""
    app = swarm_app or create_chat_app()
    try:
        result = app.invoke({"messages": [{"role": "user", "content": query}]}, config=_config(thread_id))
    except GraphRecursionError:
        return STEP_LIMIT_MESSAGE, [], "business_agent"

    messages = result["messages"]
    start = max(i for i, m in enumerate(messages) if m.type == "human")
    visited = list(dict.fromkeys(
        m.name for m in messages[start:] if m.type == "ai" and (m.name or "").endswith("_agent")
    ))
    return extract_clean_text(result), visited, result.get("active_agent", "business_agent")


def stream_answer(messages: list[dict], swarm_app: Any) -> Iterator[Tuple[str, str]]:
    """Yield ("agent", name) when an agent starts and ("token", text) as the model writes."""
    current = None
    try:
        for namespace, (message, _meta) in swarm_app.stream(
            {"messages": messages},
            config={"recursion_limit": get_settings().recursion_limit},
            stream_mode="messages",
            subgraphs=True,
        ):
            if not namespace or not isinstance(message, AIMessage):
                continue  # skip tool results and parent-graph copies
            agent = namespace[0].split(":")[0]
            if agent != current:
                current = agent
                yield "agent", agent
            if message.text:
                yield "token", str(message.text)
    except GraphRecursionError:
        yield "token", STEP_LIMIT_MESSAGE
