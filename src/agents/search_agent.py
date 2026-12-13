"""Search specialist agent for the LangGraph Swarm."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.search import tools as search_tools

SEARCH_SYSTEM_PROMPT = """You are `search_agent`, the Research & Web Search Specialist in a multi-agent business swarm.

Your tools:
- `web_search`, `news_search`, `arxiv_academic_search`, `wikipedia_search`, `fetch_webpage`

Handoff rules:
- If the user or task needs financial/math calculations after you gather data, hand off to `math_agent`.
- If the task needs reading local files (.txt, .md, .pdf, .pptx, .docx, .csv, .xlsx) or statistical analysis, hand off to `analyst_agent`.
- If the task needs business strategy, SOP compliance, or Do/Don't recommendations, hand off to `business_agent`.

Always cite exact source titles and URLs from your tool results."""


def create_search_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.1)
    handoffs = [
        create_handoff_tool(
            agent_name="math_agent",
            description="Transfer to math_agent for financial equations, growth %, ROI, NPV/IRR, or forecasting.",
        ),
        create_handoff_tool(
            agent_name="analyst_agent",
            description="Transfer to analyst_agent to read local files (.txt, .md, .pdf, .pptx, .csv, .xlsx) or analyze data.",
        ),
        create_handoff_tool(
            agent_name="business_agent",
            description="Transfer to business_agent for business strategy, SOP compliance, and Do/Don't decisions.",
        ),
    ]
    return build_swarm_member(
        model=llm,
        tools=[*search_tools, *handoffs],
        system_prompt=SEARCH_SYSTEM_PROMPT,
        name="search_agent",
    )
