"""Shared model config, context-safe message trimming, agent builder, and response cleaning."""

import re
from typing import Any, List

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain_openai import ChatOpenAI

from src.config import get_settings

_THINK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL)


def get_chat_model(temperature: float = 0.2) -> ChatOpenAI:
    """OpenRouter speaks the OpenAI protocol, so ChatOpenAI works with another base URL."""
    cfg = get_settings()
    if not cfg.openrouter_api_key:
        raise ValueError("OPENROUTER_API_KEY is missing. Add it to .env")
    fallbacks = [m.strip() for m in cfg.openrouter_fallback_models.split(",") if m.strip()]
    return ChatOpenAI(
        model=cfg.openrouter_model,
        api_key=cfg.openrouter_api_key,
        base_url=cfg.openrouter_base_url,
        temperature=temperature,
        max_tokens=cfg.llm_max_tokens,
        timeout=cfg.llm_timeout,
        max_retries=2,
        extra_body={"models": fallbacks} if fallbacks else None,
    )


def trim_window(messages: list, limit: int) -> list:
    """Keep about `limit` recent messages, always starting on a human message.

    If the current turn alone is longer than the limit it is kept whole,
    so a tool result is never separated from its tool call.
    """
    if len(messages) <= limit:
        return messages
    humans = [i for i, m in enumerate(messages) if m.type == "human"]
    if not humans:
        return messages
    start = next((i for i in humans if i >= len(messages) - limit), humans[-1])
    return messages[start:]


@wrap_model_call
def trim_history(request, handler):
    window = trim_window(request.messages, get_settings().max_history_messages)
    # one tool call at a time, so two handoffs can never happen in the same step
    model_settings = {**request.model_settings, "parallel_tool_calls": False}
    return handler(request.override(messages=window, model_settings=model_settings))


def build_swarm_member(model: Any, tools: List[Any], system_prompt: str, name: str):
    """Build a specialist agent node for langgraph-swarm."""
    return create_agent(
        model=model, tools=tools, system_prompt=system_prompt, name=name, middleware=[trim_history]
    )


def extract_clean_text(agent_result: Any) -> str:
    """Extract the final assistant message text and strip any residual <think> tags."""
    if isinstance(agent_result, str):
        return _THINK_RE.sub("", agent_result).strip()

    messages = agent_result.get("messages", []) if isinstance(agent_result, dict) else []
    if not messages:
        return str(agent_result)

    # Only look at the current turn, so an older answer is never repeated
    for msg in reversed(messages):
        msg_type = getattr(msg, "type", None) or (msg.get("role") if isinstance(msg, dict) else None)
        if msg_type in ("human", "user"):
            break
        if msg_type not in ("ai", "assistant"):
            continue
        content = msg.get("content") if isinstance(msg, dict) else msg.content
        if isinstance(content, list):
            content = "\n".join(
                i if isinstance(i, str) else i.get("text", "")
                for i in content if isinstance(i, str) or i.get("type") == "text"
            )
        cleaned = _THINK_RE.sub("", str(content or "")).strip()
        if cleaned:
            return cleaned

    return "No response generated."
