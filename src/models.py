"""Typed results for one swarm turn.

`run_swarm()` still returns the plain `(answer, agents_visited, active_agent)`
tuple it always did, because `app.py` and `server.py` use it that way. This
module adds a typed, serialisable version of the same result (plus the step
trace) so the API and the tests have a stable contract to check.
"""

from typing import Literal

from pydantic import BaseModel, Field

StepType = Literal["human", "ai", "tool", "tool_call", "system"]


class AgentStep(BaseModel):
    """One message from the swarm transcript."""

    speaker: str = Field(..., description="Agent or tool name that produced the step")
    step_type: StepType = Field(..., description="Kind of message")
    content: str = Field(..., description="Message text, or the tool call signature")


class SwarmAnswer(BaseModel):
    """Everything one user turn produced."""

    answer: str = Field(..., description="Clean final answer shown to the user")
    agents_visited: list[str] = Field(default_factory=list, description="Agents in the order they ran")
    active_agent: str = Field(default="business_agent", description="Agent holding control at the end")
    thread_id: str = Field(..., description="Conversation thread the turn belongs to")
    steps: list[AgentStep] = Field(default_factory=list, description="Full transcript of the turn")
