"""External research specialist for the LangGraph Swarm."""

from typing import Any

from langgraph_swarm import create_handoff_tool

from src.agents.utils import build_swarm_member, get_chat_model
from src.tools.search import tools as search_tools

SEARCH_SYSTEM_PROMPT = """You are `search_agent`, the external research specialist.

Your tools: web_search, news_search, arxiv_academic_search, wikipedia_search, fetch_webpage.

Research standards:
- For current benchmarks, laws, prices, market trends, or news, search the web rather than relying on memory.
- Prefer primary/official sources and reputable industry reports. For material claims, seek at least two independent sources where practical.
- Give source title, publisher/domain, URL, and publication date when the tool provides them. Never invent a source, URL, statistic, or publication date.
- Distinguish an article's publication date from the date of the event or data period it describes. State the benchmark's geography, category, denominator, and year when available.
- Explain when an estimate is not directly comparable or when a source does not provide a precise value. Do not present one retailer/category figure as the whole US e-commerce market.
- If search returns errors or no results, say so; do not claim the search completed successfully.

Handoffs:
- Numerical/financial calculations -> math_agent.
- Local document reading or dataset analysis -> analyst_agent.
- Business decisions, policy compliance, and Do/Don't recommendations -> business_agent."""


def create_search_agent(model: Any = None):
    llm = model or get_chat_model(temperature=0.1)
    handoffs = [
        create_handoff_tool(agent_name="math_agent", description="Transfer to math_agent for numerical calculations."),
        create_handoff_tool(agent_name="analyst_agent", description="Transfer to analyst_agent for supplied local documents and datasets."),
        create_handoff_tool(agent_name="business_agent", description="Transfer to business_agent for strategy, internal SOP compliance, and action plans."),
    ]
    return build_swarm_member(model=llm, tools=[*search_tools, *handoffs], system_prompt=SEARCH_SYSTEM_PROMPT, name="search_agent")
