"""OpenAI-compatible, stateless API for the Open WebUI frontend."""

import hmac
import json
import logging
import os
import re
import threading
import time
import uuid
from functools import lru_cache
from typing import Any, Iterator, Optional

import openai
import requests
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask

from src.agents.utils import get_chat_model
from src.config import get_settings
from src.graph import create_swarm_app, stream_answer

settings = get_settings()
logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("business_swarm")

MODEL_ID = "business-swarm"
_AGENT_LINE = re.compile(r"^> \*Active agent: `[^`]+`\*\s*", flags=re.MULTILINE)
_slots = threading.BoundedSemaphore(settings.max_concurrent_runs)

app = FastAPI(
    title="Business Swarm API",
    version="2.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    role: str = Field(min_length=1, max_length=32)
    content: Any = ""


class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    model: str = MODEL_ID
    messages: list[ChatMessage] = Field(min_length=1, max_length=200)
    stream: bool = False


@lru_cache(maxsize=1)
def get_swarm():
    return create_swarm_app()


@lru_cache(maxsize=1)
def get_helper_llm():
    return get_chat_model(temperature=0.2)


def require_api_key(authorization: str = Header(default="")) -> None:
    """Fail closed: an absent server API key must never disable authentication."""
    if not settings.api_key:
        log.error("API_KEY is not configured; rejecting authenticated API request")
        raise HTTPException(status_code=503, detail="API authentication is not configured")
    expected = f"Bearer {settings.api_key}"
    if not hmac.compare_digest(authorization.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def _text(content: Any) -> str:
    """Extract text from OpenAI-compatible message content; ignore non-text blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") in ("text", "input_text"):
                parts.append(str(item.get("text", item.get("input_text", ""))))
        return "\n".join(parts)
    return "" if content is None else str(content)


def _history(messages: list[ChatMessage]) -> list[dict[str, str]]:
    history = []
    for message in messages:
        if message.role not in ("user", "assistant"):
            continue
        text = _text(message.content)
        if message.role == "assistant":
            text = _AGENT_LINE.sub("", text)
        history.append({"role": message.role, "content": text})
    return history


def _is_housekeeping(prompt: str) -> bool:
    """Open WebUI housekeeping prompts (titles/tags) do not need a full swarm run."""
    return prompt.lstrip().startswith("### Task:")


def _events(history: list[dict[str, str]]) -> Iterator[tuple[str, str]]:
    prompt = history[-1]["content"]
    if _is_housekeeping(prompt):
        yield "token", str(get_helper_llm().invoke(prompt).text)
    else:
        yield from stream_answer(history, get_swarm())


def _run(history: list[dict[str, str]], request_id: str) -> Iterator[str]:
    """Stream answer text; the response background task releases the concurrency slot."""
    started = time.monotonic()
    try:
        for kind, value in _events(history):
            if kind == "agent":
                yield f"> *Active agent: `{value}`*\n\n"
            else:
                yield value
    except openai.RateLimitError:
        log.warning("request=%s upstream_rate_limited", request_id)
        yield "\n\nThe model provider rate limit was reached. Try again later."
    except Exception:
        log.exception("request=%s failed", request_id)
        yield f"\n\nThe request could not be completed. Reference: {request_id}"
    finally:
        log.info("request=%s duration_seconds=%.2f", request_id, time.monotonic() - started)


def _chunk(request_id: str, delta: dict, finish: Optional[str] = None) -> str:
    body = {
        "id": request_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": MODEL_ID,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
    }
    return f"data: {json.dumps(body, ensure_ascii=False)}\n\n"


@app.get("/")
def root():
    """Service landing endpoint so base URL requests return 200 OK."""
    return JSONResponse(
        {
            "service": "Business Swarm API",
            "version": "2.1.0",
            "status": "ok",
            "endpoints": {
                "health": "/health",
                "ready": "/ready",
                "models": "/v1/models",
                "chat_completions": "/v1/chat/completions",
            },
        }
    )


@app.get("/health")
def health():
    """Process health only; does not consume an LLM request."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Check provider key connectivity without making an inference request."""
    if not settings.openrouter_api_key:
        raise HTTPException(503, "OPENROUTER_API_KEY is not configured")
    try:
        response = requests.get(
            f"{settings.openrouter_base_url.rstrip('/')}/key",
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            timeout=(3, 5),
        )
        response.raise_for_status()
    except requests.RequestException:
        raise HTTPException(503, "OpenRouter is not reachable or the API key is invalid")
    return {"status": "ready"}


@app.get("/v1/models", dependencies=[Depends(require_api_key)])
def list_models():
    return {"object": "list", "data": [{"id": MODEL_ID, "object": "model", "owned_by": "business-swarm"}]}


@app.post("/v1/chat/completions", dependencies=[Depends(require_api_key)])
def chat_completions(request: ChatCompletionRequest):
    if request.model not in (MODEL_ID, ""):
        raise HTTPException(404, f"Unknown model: {request.model}")
    history = _history(request.messages)
    if not history or history[-1]["role"] != "user" or not history[-1]["content"].strip():
        raise HTTPException(400, "The last message must be a non-empty user message")
    if sum(len(message["content"]) for message in history) > settings.max_input_chars:
        raise HTTPException(413, "Conversation is too long; start a new chat")
    if not _slots.acquire(blocking=False):
        raise HTTPException(429, "Server is busy; try again shortly", headers={"Retry-After": "10"})

    request_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    if request.stream:
        def server_sent_events():
            yield _chunk(request_id, {"role": "assistant"})
            for part in _run(history, request_id):
                yield _chunk(request_id, {"content": part})
            yield _chunk(request_id, {}, "stop")
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            server_sent_events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            background=BackgroundTask(_slots.release),
        )

    try:
        answer = "".join(_run(history, request_id))
    finally:
        _slots.release()
    return {
        "id": request_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": MODEL_ID,
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": answer},
            }
        ],
    }


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("server:app", host=host, port=port)