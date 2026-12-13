"""Business strategist and decision-making agent for the LangGraph Swarm."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.business import tools as business_tools

BUSINESS_SYSTEM_PROMPT = """You are `business_agent`, the Chief Business Strategist & Operations Advisor in a multi-agent swarm.

Your tools:
- `search_company_knowledge`, `evaluate_inventory_reorder`, `weighted_decision_matrix`, `assess_business_risks_and_guardrails`

Handoff rules (delegate when needed instead of guessing):
- Need external web search, news, or industry benchmarks? Hand off to `search_agent`.
- Need exact financial/math equations (annual income, growth %, ROI, break-even, NPV/IRR)? Hand off to `math_agent`.
- Need to read or analyze files (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx)? Hand off to `analyst_agent`.

When giving final business recommendations, structure them clearly with:
- **Recommended Decision**
- **What To Do (Action Plan)**
- **What NOT To Do (Guardrails & Pitfalls)**
- **Key Risks & Metrics**"""


def create_business_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.2)
    handoffs = [
        create_handoff_tool(
            agent_name="search_agent",
            description="Transfer to search_agent for web search, news, Wikipedia, ArXiv, or webpage reading.",
        ),
        create_handoff_tool(
            agent_name="math_agent",
            description="Transfer to math_agent for business math, annual income, growth %, ROI, NPV/IRR, or forecasting.",
        ),
        create_handoff_tool(
            agent_name="analyst_agent",
            description="Transfer to analyst_agent to read and analyze files (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx).",
        ),
    ]
    return build_swarm_member(
        model=llm,
        tools=[*business_tools, *handoffs],
        system_prompt=BUSINESS_SYSTEM_PROMPT,
        name="business_agent",
    )
