"""Provider factory tests: OpenRouter (default) and Ollama, offline and key-free.

Nothing here opens a socket: the OpenRouter request shape is checked against a
mocked httpx transport, which is the only way to see the body and headers the
real client would send without a live key.
"""

import json

import httpx
import openai
import pytest
from httpx import MockTransport, Request, Response
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from src.agents import utils


@tool
def calculate_expression(expression: str) -> str:
    """Evaluate a maths expression."""
    return "0"


def test_openrouter_is_the_default_provider():
    cfg = utils.get_settings()
    assert cfg.provider == "openrouter"
    assert cfg.provider_label == "OpenRouter"
    assert cfg.active_model == cfg.openrouter_model
    assert cfg.openrouter_base_url == "https://openrouter.ai/api/v1"
    # the default must be a free OpenRouter variant: ids ending in ":free"
    assert cfg.openrouter_model.endswith(":free")


def test_the_provider_value_is_normalised(settings):
    assert settings(PROVIDER="  OLLAMA ").provider == "ollama"
    assert settings(PROVIDER="OpenRouter").provider_label == "OpenRouter"


def test_ollama_settings_survive_the_provider_switch(settings):
    cfg = settings(PROVIDER="ollama", OLLAMA_MODEL="llama3.2:3b")
    assert cfg.active_model == "llama3.2:3b"
    assert cfg.provider_label == "Ollama"


def test_factory_returns_a_chatopenai_client_for_openrouter(settings):
    settings(
        PROVIDER="openrouter",
        OPENROUTER_API_KEY="sk-or-test-key",
        OPENROUTER_MODEL="vendor/model:free",
        OPENROUTER_MAX_TOKENS="512",
        OPENROUTER_TIMEOUT_SECONDS="45",
        OPENROUTER_MAX_RETRIES="1",
    )
    model = utils.get_chat_model(temperature=0.1)

    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "vendor/model:free"
    assert str(model.root_client.base_url).startswith("https://openrouter.ai/api/v1")
    assert model.openai_api_key.get_secret_value() == "sk-or-test-key"
    assert model.temperature == 0.1
    assert model.max_tokens == 512
    assert model.request_timeout == 45
    assert model.max_retries == 1


def test_factory_returns_a_chatollama_client_for_ollama(settings):
    settings(
        PROVIDER="ollama",
        OLLAMA_MODEL="llama3.2:3b",
        OLLAMA_BASE_URL="http://127.0.0.1:1",
        OLLAMA_NUM_CTX="2048",
        OLLAMA_NUM_PREDICT="256",
    )
    model = utils.get_chat_model(temperature=0.3)

    assert isinstance(model, ChatOllama)
    assert model.model == "llama3.2:3b"
    assert model.num_ctx == 2048
    assert model.num_predict == 256
    assert model.temperature == 0.3


def test_ollama_mode_needs_no_openrouter_key(settings):
    settings(PROVIDER="ollama", OPENROUTER_API_KEY="")
    assert isinstance(utils.get_chat_model(), ChatOllama)


def test_missing_openrouter_key_raises_a_clear_error(settings):
    settings(PROVIDER="openrouter", OPENROUTER_API_KEY="")
    with pytest.raises(utils.ProviderConfigError) as excinfo:
        utils.get_chat_model()

    message = str(excinfo.value)
    assert "OPENROUTER_API_KEY" in message
    assert "https://openrouter.ai/keys" in message
    assert "PROVIDER=ollama" in message  # names the way out


def test_an_unknown_provider_is_rejected_when_settings_load():
    """`PROVIDER` is a Literal, so a typo fails at load time and names both values."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as excinfo:
        utils.Settings(provider="openai")

    message = str(excinfo.value)
    assert "openrouter" in message
    assert "ollama" in message


def test_the_factory_also_refuses_an_unknown_provider(monkeypatch):
    """Defence in depth: a provider set on an already-built settings object."""
    cfg = utils.Settings()
    cfg.provider = "openai"  # pydantic does not re-validate plain assignment
    monkeypatch.setattr(utils, "get_settings", lambda: cfg)

    with pytest.raises(utils.ProviderConfigError) as excinfo:
        utils.get_chat_model()

    message = str(excinfo.value)
    assert "openai" in message
    assert "PROVIDER=openrouter" in message
    assert "PROVIDER=ollama" in message


def test_openrouter_headers_carry_the_recommended_attribution(settings):
    cfg = settings(OPENROUTER_APP_URL="https://example.com/swarm", OPENROUTER_APP_TITLE="Business Swarm")
    headers = utils.openrouter_headers(cfg)
    assert headers == {"HTTP-Referer": "https://example.com/swarm", "X-Title": "Business Swarm"}


def test_openrouter_headers_skip_an_empty_app_url(settings):
    cfg = settings(OPENROUTER_APP_URL="", OPENROUTER_APP_TITLE="Business Swarm")
    headers = utils.openrouter_headers(cfg)
    assert "HTTP-Referer" not in headers
    assert headers["X-Title"] == "Business Swarm"


def test_the_openrouter_client_puts_the_swarm_tools_on_the_wire(settings, monkeypatch):
    """The request the swarm would send: right URL, auth, headers, model and tools."""
    settings(
        PROVIDER="openrouter",
        OPENROUTER_API_KEY="sk-or-test-key",
        OPENROUTER_MODEL="vendor/model:free",
        OPENROUTER_APP_URL="https://example.com/swarm",
        OPENROUTER_APP_TITLE="Business Swarm",
        OPENROUTER_MAX_TOKENS="256",
    )

    captured = {}

    def handler(request: Request) -> Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content)
        return Response(
            200,
            json={
                "id": "gen-test",
                "object": "chat.completion",
                "created": 1,
                "model": "vendor/model:free",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "hello"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    # Give the OpenAI client the factory builds a mocked transport, so every
    # other byte of the request is the real one the swarm would send.
    real_openai = openai.OpenAI

    def mocked_openai(*args, **kwargs):
        kwargs["http_client"] = httpx.Client(transport=MockTransport(handler))
        return real_openai(*args, **kwargs)

    monkeypatch.setattr(openai, "OpenAI", mocked_openai)
    model = utils.get_chat_model(temperature=0.2)
    reply = model.bind_tools([calculate_expression]).invoke("hi")

    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["authorization"] == "Bearer sk-or-test-key"
    assert captured["headers"]["http-referer"] == "https://example.com/swarm"
    assert captured["headers"]["x-title"] == "Business Swarm"

    body = captured["body"]
    assert body["model"] == "vendor/model:free"
    assert body["max_completion_tokens"] == 256  # OpenRouter's documented field
    assert body["tools"][0]["function"]["name"] == "calculate_expression"
    assert reply.content == "hello"
