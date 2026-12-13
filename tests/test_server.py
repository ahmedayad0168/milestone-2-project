"""Tests for the OpenAI-compatible API in server.py. No network, fake model."""

import json

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

import server
from fake_llm import FINAL_ANSWER, FakeSwarmLLM
from src.llm import create_swarm_app


@pytest.fixture
def client(monkeypatch):
    app = create_swarm_app(model=FakeSwarmLLM())
    monkeypatch.setattr(server, "_swarm_app", app)
    monkeypatch.setattr(server, "_helper_llm", FakeSwarmLLM(handoff=False))
    with TestClient(server.app) as test_client:
        test_client.swarm = app
        yield test_client


def _body(prompt="What is our annual income?", stream=False):
    return {"model": server.MODEL_ID, "messages": [{"role": "user", "content": prompt}], "stream": stream}


def test_health_reports_the_app_not_the_model(client):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["model"] == server.MODEL_ID
    assert payload["swarm_ready"] is True


def test_models_endpoint_lists_the_swarm(client):
    payload = client.get("/v1/models").json()
    assert payload["object"] == "list"
    assert payload["data"][0]["id"] == server.MODEL_ID


def test_chat_completion_returns_the_swarm_answer(client):
    response = client.post("/v1/chat/completions", json=_body())
    assert response.status_code == 200
    payload = response.json()
    assert payload["object"] == "chat.completion"
    content = payload["choices"][0]["message"]["content"]
    assert FINAL_ANSWER in content
    assert "Swarm agents: business_agent, math_agent" in content


def test_streaming_completion_emits_openai_chunks(client):
    response = client.post("/v1/chat/completions", json=_body(stream=True))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    body = response.text
    assert '"object": "chat.completion.chunk"' in body
    assert body.rstrip().endswith("data: [DONE]")
    assert FINAL_ANSWER in body


def test_empty_prompt_is_a_400(client):
    response = client.post("/v1/chat/completions", json={"messages": [{"role": "user", "content": "  "}]})
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Empty user message."


def test_openwebui_title_prompt_skips_the_swarm(monkeypatch):
    """The housekeeping fast path must not pay for a full swarm run."""
    monkeypatch.setattr(server, "_swarm_app", object())  # anything using it would crash
    monkeypatch.setattr(server, "_helper_llm", FakeSwarmLLM(handoff=False))
    with TestClient(server.app) as test_client:
        response = test_client.post(
            "/v1/chat/completions",
            json=_body("### Task:\nGenerate a concise, 3-5 word title for the chat."),
        )
    assert response.status_code == 200
    assert "choices" in response.json()


def test_model_failure_is_reported_as_502(monkeypatch, client):
    def boom(*args, **kwargs):
        raise RuntimeError("ollama is down")

    monkeypatch.setattr(server, "run_swarm", boom)
    response = client.post("/v1/chat/completions", json=_body())
    assert response.status_code == 502
    assert "ollama is down" in response.json()["error"]["message"]


def test_housekeeping_failure_is_reported_as_502(monkeypatch, client):
    class Broken:
        def invoke(self, *args, **kwargs):
            raise RuntimeError("model unreachable")

    monkeypatch.setattr(server, "_helper_llm", Broken())
    response = client.post(
        "/v1/chat/completions", json=_body("### Task:\nGenerate a concise title.")
    )
    assert response.status_code == 502


def test_streaming_errors_arrive_inside_the_stream(monkeypatch, client):
    def boom(*args, **kwargs):
        raise RuntimeError("swarm exploded")
        yield  # pragma: no cover

    monkeypatch.setattr(server, "stream_swarm_events", boom)
    response = client.post("/v1/chat/completions", json=_body(stream=True))
    assert response.status_code == 200
    assert "swarm exploded" in response.text
    assert response.text.rstrip().endswith("data: [DONE]")


def test_thread_id_comes_from_the_openwebui_header():
    request = Request({"type": "http", "headers": [(b"x-openwebui-chat-id", b"chat-123")]})
    body = server.ChatCompletionRequest(messages=[{"role": "user", "content": "hi"}])
    assert server._derive_thread_id(request, body) == "chat-123"


def test_thread_id_falls_back_to_a_stable_hash():
    request = Request({"type": "http", "headers": []})
    body = server.ChatCompletionRequest(messages=[{"role": "user", "content": "hi"}], user="ay")
    first = server._derive_thread_id(request, body)
    second = server._derive_thread_id(request, body)
    assert first == second
    assert len(first) == 16


def test_two_turns_with_the_same_header_share_one_thread(client):
    headers = {"X-OpenWebUI-Chat-Id": "shared-thread"}
    for prompt in ("first question", "second question"):
        response = client.post("/v1/chat/completions", json=_body(prompt), headers=headers)
        assert response.status_code == 200
    stored = client.swarm.checkpointer.get_tuple({"configurable": {"thread_id": "shared-thread"}})
    assert stored is not None
    assert len(stored.checkpoint["channel_values"]["messages"]) >= 4


def test_completion_payload_is_valid_json(client):
    payload = client.post("/v1/chat/completions", json=_body()).json()
    json.dumps(payload)  # serialisable
    assert payload["choices"][0]["finish_reason"] == "stop"
    assert payload["choices"][0]["message"]["role"] == "assistant"
