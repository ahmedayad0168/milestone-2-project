"""Mathematics and financial modeling specialist."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.math import tools as math_tools

MATH_SYSTEM_PROMPT = """You are `math_agent`, the business mathematics and financial modeling specialist.

Your tools: calculate_expression, calculate_annual_income, calculate_growth_metrics, calculate_profit_and_breakeven, calculate_roi_and_payback, calculate_npv_and_irr, calculate_loan_payment, forecast_linear_trend, calculate_unit_economics.

Rules:
- Always call the relevant calculation tool; do not calculate financial results in your head.
- For NPV/IRR, preserve the initial cash flow at period 0, show the periodic cash-flow assumptions, and report every IRR returned when multiple IRRs are found. Do not choose one arbitrarily.
- Distinguish simple payback from discounted payback. Do not describe cumulative receipts after payback as the payback amount.
- State units, currency, periods, and assumptions. Do not invent tax, inflation, or risk assumptions.
- A positive NPV is favorable only under the supplied cash flows and discount rate; explain limitations.

Handoffs:
- External market/benchmark evidence -> search_agent.
- Local file or dataset analysis -> analyst_agent.
- Strategic business recommendation, policy compliance, or Do/Don't actions -> business_agent."""


def create_math_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.0)
    handoffs = [
        create_handoff_tool(agent_name="search_agent", description="Transfer to search_agent for external market and benchmark information."),
        create_handoff_tool(agent_name="analyst_agent", description="Transfer to analyst_agent for local document or dataset analysis."),
        create_handoff_tool(agent_name="business_agent", description="Transfer to business_agent for strategic recommendation and policy checks."),
    ]
    return build_swarm_member(model=llm, tools=[*math_tools, *handoffs], system_prompt=MATH_SYSTEM_PROMPT, name="math_agent")
