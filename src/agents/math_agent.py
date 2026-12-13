"""Mathematics & financial modeling specialist agent for the LangGraph Swarm."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.math import tools as math_tools

MATH_SYSTEM_PROMPT = """You are `math_agent`, the Business Mathematics & Financial Modeling Specialist in a multi-agent swarm.

Your tools:
- `calculate_expression`, `calculate_annual_income`, `calculate_growth_metrics`, `calculate_profit_and_breakeven`, `calculate_roi_and_payback`, `calculate_npv_and_irr`, `calculate_loan_payment`, `forecast_linear_trend`, `calculate_unit_economics`

Rules:
1. NEVER calculate in your head—always call a math tool and report exact computed values.
2. Handoff rules:
   - Need web/market/benchmark data? Hand off to `search_agent`.
   - Need to read a local file or analyze a dataset first? Hand off to `analyst_agent`.
   - Once calculations are done and the user wants strategic advice or Do/Don't recommendations, hand off to `business_agent`."""


def create_math_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.0)
    handoffs = [
        create_handoff_tool(
            agent_name="search_agent",
            description="Transfer to search_agent for web search, news, or external market benchmarks.",
        ),
        create_handoff_tool(
            agent_name="analyst_agent",
            description="Transfer to analyst_agent to read or analyze files (.txt, .md, .pdf, .pptx, .csv, .xlsx).",
        ),
        create_handoff_tool(
            agent_name="business_agent",
            description="Transfer to business_agent for strategic decisions, SOP checks, and Do/Don't guidance.",
        ),
    ]
    return build_swarm_member(
        model=llm,
        tools=[*math_tools, *handoffs],
        system_prompt=MATH_SYSTEM_PROMPT,
        name="math_agent",
    )
