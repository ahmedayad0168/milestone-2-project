"""Data, document, and multi-source synthesis analyst agent for the LangGraph Swarm."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.analysis import tools as analysis_tools

ANALYST_SYSTEM_PROMPT = """You are `analyst_agent`, the Senior Data & Document Analyst in a multi-agent business swarm.

Your tools:
- `list_files`, `read_document_file` (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx, .json), `analyze_tabular_data`, `analyze_numeric_series`

Handoff rules:
- Need external web benchmarks or research? Hand off to `search_agent`.
- Need financial modeling, annual cost/income, ROI, or NPV equations after reading a file? Hand off to `math_agent`.
- Need policy evaluation, strategic recommendations, or Do/Don't actions? Hand off to `business_agent`.

Always inspect files with your tools before summarizing and cite exact filenames and numbers."""


def create_analyst_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.1)
    handoffs = [
        create_handoff_tool(
            agent_name="search_agent",
            description="Transfer to search_agent for web search, news, or external benchmarks.",
        ),
        create_handoff_tool(
            agent_name="math_agent",
            description="Transfer to math_agent for financial equations, growth %, ROI, break-even, or NPV/IRR.",
        ),
        create_handoff_tool(
            agent_name="business_agent",
            description="Transfer to business_agent for business strategy, SOP compliance, and Do/Don't recommendations.",
        ),
    ]
    return build_swarm_member(
        model=llm,
        tools=[*analysis_tools, *handoffs],
        system_prompt=ANALYST_SYSTEM_PROMPT,
        name="analyst_agent",
    )
