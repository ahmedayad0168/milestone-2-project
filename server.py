"""OpenAI-compatible API for Open WebUI.

Stateless: the client sends the whole conversation each time, so there is no
shared memory between users, nothing is lost on restart, and edits just work.
"""

import hmac
import json
import logging
import re
import threading
import time
import uuid
from functools import lru_cache
from typing import Any, Iterator, List, Optional

import openai
import requests
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.agents.utils import get_chat_model
from src.config import get_settings
from src.graph import create_swarm_app, stream_answer

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("swarm")

MODEL_ID = "business-swarm"
MAX_INPUT_CHARS = 100_000
_AGENT_LINE = re.compile(r"^> \*Active agent: `\w+`\*\n\n", flags=re.MULTILINE)
_slots = threading.BoundedSemaphore(settings.max_concurrent_runs)

app = FastAPI(title="Business Swarm API", version="2.0.0")
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )


class ChatMessage(BaseModel):
    role: str
    content: Any = ""


class ChatCompletionRequest(BaseModel):
    model: str = MODEL_ID
    messages: List[ChatMessage] = Field(min_length=1, max_length=200)
    stream: Optional[bool] = False


@lru_cache
def get_swarm():
    return create_swarm_app()


@lru_cache
def get_helper_llm():
    return get_chat_model(temperature=0.2)


def require_api_key(authorization: str = Header(default="")) -> None:
    expected = f"Bearer {settings.api_key}"
    if settings.api_key and not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "Invalid or missing API key")


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(
            i.get("text", "") if isinstance(i, dict) else str(i)
            for i in content if not isinstance(i, dict) or i.get("type") == "text"
        )
    return str(content or "")


def _history(messages: List[ChatMessage]) -> list[dict]:
    history = []
    for m in messages:
        if m.role not in ("user", "assistant"):
            continue
        text = _text(m.content)
        if m.role == "assistant":
            text = _AGENT_LINE.sub("", text)
        history.append({"role": m.role, "content": text})
    return history


def _is_housekeeping(prompt: str) -> bool:
    """Open WebUI title, tag and follow-up prompts do not need the whole swarm."""
    return prompt.lstrip().startswith("### Task:")


def _events(history: list[dict]) -> Iterator[tuple[str, str]]:
    prompt = history[-1]["content"]
    if _is_housekeeping(prompt):
        yield "token", str(get_helper_llm().invoke(prompt).text)
    else:
        yield from stream_answer(history, get_swarm())


def _run(history: list[dict], request_id: str) -> Iterator[str]:
    """Yield answer text, then free the concurrency slot and log the duration."""
    started = time.monotonic()
    try:
        for kind, value in _events(history):
            yield f"> *Active agent: `{value}`*\n\n" if kind == "agent" else value
    except openai.RateLimitError:
        log.warning("request=%s rate limited", request_id)
        yield "\n\nThe free model limit was reached. Wait a minute, or try again tomorrow if the daily quota is used up."
    except Exception:
        log.exception("request=%s failed", request_id)
        # details stay in the server log, never in the reply
        yield f"\n\nSomething went wrong. Reference: {request_id}"
    finally:
        _slots.release()
        log.info("request=%s seconds=%.1f", request_id, time.monotonic() - started)


def _chunk(request_id: str, delta: dict, finish: Optional[str] = None) -> str:
    body = {
        "id": request_id, "object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL_ID,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
    }
    return f"data: {json.dumps(body)}\n\n"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Check that OpenRouter is reachable and accepts the key. Uses no model quota."""
    try:
        response = requests.get(
            f"{settings.openrouter_base_url}/key",
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
            timeout=5,
        )
        response.raise_for_status()
    except requests.RequestException:
        raise HTTPException(503, "OpenRouter is not reachable or the key is invalid")
    return {"status": "ready"}


@app.get("/v1/models", dependencies=[Depends(require_api_key)])
def list_models():
    return {"object": "list", "data": [{"id": MODEL_ID, "object": "model", "owned_by": "business-swarm"}]}


# A plain `def` runs in a thread pool, so a slow model does not block /health
@app.post("/v1/chat/completions", dependencies=[Depends(require_api_key)])
def chat_completions(req: ChatCompletionRequest):
    history = _history(req.messages)
    if not history or history[-1]["role"] != "user" or not history[-1]["content"].strip():
        raise HTTPException(400, "The last message must be a non-empty user message")
    if sum(len(m["content"]) for m in history) > MAX_INPUT_CHARS:
        raise HTTPException(413, "Conversation is too long, start a new chat")
    if not _slots.acquire(blocking=False):
        raise HTTPException(429, "Server is busy, try again shortly", headers={"Retry-After": "10"})

    request_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"

    if req.stream:
        def sse():
            for text in _run(history, request_id):
                yield _chunk(request_id, {"content": text})
            yield _chunk(request_id, {}, "stop")
            yield "data: [DONE]\n\n"

        return StreamingResponse(sse(), media_type="text/event-stream")

    return {
        "id": request_id, "object": "chat.completion", "created": int(time.time()), "model": MODEL_ID,
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "".join(_run(history, request_id))}}],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8000)
