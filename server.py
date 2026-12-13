"""Single-container Business Swarm web app and OpenAI-compatible API."""

import hmac
import json
import logging
import re
import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Optional

import openai
import requests
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from starlette.background import BackgroundTask
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from src.agents.utils import get_chat_model
from src.config import get_settings
from src.graph import create_swarm_app, stream_answer

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("business_swarm")

MODEL_ID = "business-swarm"
SESSION_COOKIE = "business_swarm_session"
STATIC_INDEX = Path(__file__).resolve().parent / "static" / "index.html"
_AGENT_LINE = re.compile(r"^> \*Active agent: `[^`]+`\*\s*", flags=re.MULTILINE)
_slots = threading.BoundedSemaphore(settings.max_concurrent_runs)

app = FastAPI(
    title="Business Swarm",
    version="3.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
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


class UIChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    messages: list[ChatMessage] = Field(min_length=1, max_length=200)


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@lru_cache(maxsize=1)
def get_swarm():
    return create_swarm_app()


@lru_cache(maxsize=1)
def get_helper_llm():
    return get_chat_model(temperature=0.2)


def require_api_key(authorization: str = Header(default="")) -> None:
    """Fail closed for external OpenAI-compatible API access."""
    if not settings.api_key:
        log.error("API_KEY is not configured; rejecting authenticated API request")
        raise HTTPException(status_code=503, detail="API authentication is not configured")
    expected = f"Bearer {settings.api_key}"
    if not hmac.compare_digest(authorization.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def _session_signature(expires_at: str) -> str:
    if not settings.session_secret:
        raise HTTPException(status_code=503, detail="SESSION_SECRET is not configured")
    import hashlib

    return hmac.new(
        settings.session_secret.encode("utf-8"), expires_at.encode("ascii"), hashlib.sha256
    ).hexdigest()


def _create_session_token() -> str:
    expires_at = str(int(time.time()) + settings.session_max_age_seconds)
    return f"{expires_at}.{_session_signature(expires_at)}"


def _valid_session(request: Request) -> bool:
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token or not settings.session_secret:
        return False
    try:
        expires_at, supplied_signature = token.split(".", 1)
        expiry = int(expires_at)
        if expiry <= int(time.time()) or expiry > int(time.time()) + settings.session_max_age_seconds + 60:
            return False
        expected_signature = _session_signature(expires_at)
        return hmac.compare_digest(supplied_signature, expected_signature)
    except (ValueError, TypeError, HTTPException):
        return False


def require_ui_session(request: Request) -> None:
    if not _valid_session(request):
        raise HTTPException(status_code=401, detail="Please sign in to use Business Swarm")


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
        content = _text(message.content)
        if message.role == "assistant":
            content = _AGENT_LINE.sub("", content)
        history.append({"role": message.role, "content": content})
    return history


def _is_housekeeping(prompt: str) -> bool:
    """OpenAI-compatible UI housekeeping prompts do not need a full swarm run."""
    return prompt.lstrip().startswith("### Task:")


def _events(history: list[dict[str, str]]) -> Iterator[tuple[str, str]]:
    prompt = history[-1]["content"]
    if _is_housekeeping(prompt):
        yield "token", str(get_helper_llm().invoke(prompt).text)
    else:
        yield from stream_answer(history, get_swarm())


def _run(history: list[dict[str, str]], request_id: str) -> Iterator[str]:
    """Stream answer text for the OpenAI-compatible endpoint."""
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


@app.get("/", response_class=FileResponse, include_in_schema=False)
def home():
    """Serve the built-in single-container chat interface."""
    if not STATIC_INDEX.is_file():
        raise HTTPException(500, "Web interface files are missing from this deployment")
    return FileResponse(STATIC_INDEX, media_type="text/html")


@app.get("/health")
def health():
    """Process health only; does not consume an LLM request."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Check essential configuration and provider connectivity without inference."""
    if len(settings.app_access_password) < 12:
        raise HTTPException(503, "APP_ACCESS_PASSWORD must be configured with at least 12 characters")
    if len(settings.session_secret) < 32:
        raise HTTPException(503, "SESSION_SECRET must be configured with at least 32 characters")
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


@app.get("/api/session")
def session_status(request: Request):
    return {"authenticated": _valid_session(request)}


@app.post("/api/login")
def login(payload: LoginRequest, response: Response):
    if len(settings.app_access_password) < 12:
        raise HTTPException(503, "APP_ACCESS_PASSWORD must be at least 12 characters")
    if len(settings.session_secret) < 32:
        raise HTTPException(503, "SESSION_SECRET must be at least 32 characters")
    if not hmac.compare_digest(payload.password.encode("utf-8"), settings.app_access_password.encode("utf-8")):
        raise HTTPException(401, "Incorrect workspace password")
    response.set_cookie(
        key=SESSION_COOKIE,
        value=_create_session_token(),
        max_age=settings.session_max_age_seconds,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return {"authenticated": True}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return {"authenticated": False}


@app.post("/api/chat", dependencies=[Depends(require_ui_session)])
def ui_chat(request: UIChatRequest):
    """Stream a chat response to the built-in browser UI using its signed session cookie."""
    history = _history(request.messages)
    if not history or history[-1]["role"] != "user" or not history[-1]["content"].strip():
        raise HTTPException(400, "The last message must be a non-empty user message")
    if len(request.messages) > settings.max_history_messages * 2 + 1:
        raise HTTPException(413, "Conversation is too long; start a new chat")
    if sum(len(message["content"]) for message in history) > settings.max_input_chars:
        raise HTTPException(413, "Conversation is too long; start a new chat")
    if not _slots.acquire(blocking=False):
        raise HTTPException(429, "Server is busy; try again shortly", headers={"Retry-After": "10"})

    request_id = f"ui-{uuid.uuid4().hex[:12]}"

    def server_sent_events():
        started = time.monotonic()
        try:
            for kind, value in _events(history):
                event = {"type": kind, "content": value}
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        except openai.RateLimitError:
            log.warning("request=%s upstream_rate_limited", request_id)
            yield f"data: {json.dumps({'type':'error','content':'The model provider rate limit was reached. Try again later.'})}\n\n"
        except Exception:
            log.exception("request=%s failed", request_id)
            yield f"data: {json.dumps({'type':'error','content':f'The request could not be completed. Reference: {request_id}'})}\n\n"
        finally:
            log.info("request=%s duration_seconds=%.2f", request_id, time.monotonic() - started)

    return StreamingResponse(
        server_sent_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
        background=BackgroundTask(_slots.release),
    )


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
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": answer}}],
    }


if __name__ == "__main__":
    import os
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
