"""Deterministic fake chat model so the swarm graph runs with no network and no API key.

The swarm hands control between four peer agents. Each agent is built with
``langchain.agents.create_agent``, so every node sees its own bound tool list.
This fake identifies which agent is currently speaking from the sentinel tools
that only that agent has (``search_company_knowledge`` belongs to
``business_agent``, ``calculate_expression`` to ``math_agent``, and so on) and
then follows a small script.
"""

from typing import Any, Dict, List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

# one tool that only exists on each specialist, used to recognise the speaker
AGENT_SENTINELS = {
    "business_agent": "search_company_knowledge",
    "search_agent": "web_search",
    "math_agent": "calculate_expression",
    "analyst_agent": "read_document_file",
}

FINAL_ANSWER = (
    "Annual gross revenue is 222,000.00, pre-tax profit is 111,600.00 and net "
    "income after 15% tax is 94,860.00. Handled by math_agent."
)


class FakeSwarmLLM(BaseChatModel):
    """Scripted stand-in for ChatOllama: hand off once, call one tool, then answer.

    Args:
        math_tool_calls: how many times math_agent calls ``calculate_annual_income``
            before it answers (1 by default, 0 means it answers straight away).
        handoff: whether business_agent hands off to math_agent at all.
    """

    bound_tool_names: List[str] = Field(default_factory=list)
    math_tool_calls: int = 1
    handoff: bool = True
    seen_agents: List[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "fake-swarm-llm"

    def bind_tools(self, tools, **kwargs):
        names = [
            getattr(tool, "name", None) or getattr(tool, "__name__", str(tool))
            for tool in tools
        ]
        return self.model_copy(
            update={"bound_tool_names": names, "seen_agents": list(self.seen_agents)}
        )

    # -- helpers ---------------------------------------------------------
    def _current_agent(self) -> Optional[str]:
        for agent, sentinel in AGENT_SENTINELS.items():
            if sentinel in self.bound_tool_names:
                return agent
        return None

    @staticmethod
    def _tool_messages(messages) -> List[ToolMessage]:
        return [m for m in messages if isinstance(m, ToolMessage)]

    def _tool_already_used(self, messages, tool_name: str) -> bool:
        return any(
            getattr(m, "name", None) == tool_name for m in self._tool_messages(messages)
        )

    @staticmethod
    def _call(name: str, args: Dict[str, Any], index: int) -> AIMessage:
        return AIMessage(
            content="",
            tool_calls=[{"name": name, "args": args, "id": f"call_{name}_{index}"}],
        )

    # -- the script ------------------------------------------------------
    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        agent = self._current_agent()
        if agent and agent not in self.seen_agents:
            self.seen_agents.append(agent)

        if agent == "business_agent" and self.handoff:
            if not self._tool_already_used(messages, "transfer_to_math_agent"):
                return self._result(
                    self._call(
                        "transfer_to_math_agent",
                        {"task_description": "Compute the annual income for the user."},
                        0,
                    )
                )

        if agent == "math_agent" and self.math_tool_calls:
            used = sum(
                1
                for m in self._tool_messages(messages)
                if getattr(m, "name", None) == "calculate_annual_income"
            )
            if used < self.math_tool_calls:
                return self._result(
                    self._call(
                        "calculate_annual_income",
                        {
                            "monthly_revenue": 18_500,
                            "monthly_expenses": 9_200,
                            "tax_rate_percent": 15,
                            "annual_growth_rate_percent": 12,
                        },
                        used,
                    )
                )

        return self._result(AIMessage(content=FINAL_ANSWER, name=agent or "business_agent"))

    @staticmethod
    def _result(message: AIMessage) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=message)])
