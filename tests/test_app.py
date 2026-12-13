from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

import server
from src.agents.utils import trim_window
from src.graph import create_swarm_app
from src.knowledge import search

AUTH = {"Authorization": "Bearer test-key"}


class FakeModel(GenericFakeChatModel):
    disable_streaming: bool = True

    def bind_tools(self, tools, **kwargs):
        return self


def client_with(monkeypatch, *replies):
    swarm = create_swarm_app(model=FakeModel(messages=iter(replies)))
    monkeypatch.setattr(server, "get_swarm", lambda: swarm)
    return TestClient(server.app)


def ask(client, **extra):
    body = {"messages": [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "OLD ANSWER"},
        {"role": "user", "content": "what next?"},
    ], **extra}
    return client.post("/v1/chat/completions", json=body, headers=AUTH)


def test_api_key_required(monkeypatch):
    client = client_with(monkeypatch)
    assert client.get("/v1/models").status_code == 401
    assert client.get("/v1/models", headers=AUTH).status_code == 200


def test_api_fails_closed_if_key_is_missing(monkeypatch):
    client = client_with(monkeypatch)
    old = server.settings.api_key
    try:
        server.settings.api_key = ""
        assert client.get("/v1/models", headers=AUTH).status_code == 503
    finally:
        server.settings.api_key = old


def test_answer_does_not_repeat_history(monkeypatch):
    client = client_with(monkeypatch, AIMessage(content="NEW ANSWER"))
    text = ask(client).json()["choices"][0]["message"]["content"]
    assert "NEW ANSWER" in text and "OLD ANSWER" not in text


def test_unknown_model_is_rejected(monkeypatch):
    client = client_with(monkeypatch)
    body = {"model": "wrong-model", "messages": [{"role": "user", "content": "hello"}]}
    assert client.post("/v1/chat/completions", json=body, headers=AUTH).status_code == 404


def test_streaming_with_handoff(monkeypatch):
    handoff = AIMessage(content="", tool_calls=[{"name": "transfer_to_math_agent", "args": {}, "id": "c1"}])
    client = client_with(monkeypatch, handoff, AIMessage(content="The total is 42"))
    body = ask(client, stream=True).text
    assert "math_agent" in body and "42" in body and "OLD ANSWER" not in body
    assert body.endswith("data: [DONE]\n\n")


def test_errors_are_not_leaked(monkeypatch):
    client = client_with(monkeypatch)
    text = ask(client).json()["choices"][0]["message"]["content"]
    assert "request could not be completed" in text and "StopIteration" not in text


def test_trim_keeps_tool_pairs():
    turn = [HumanMessage("q"), AIMessage(content="", tool_calls=[{"name": "t", "args": {}, "id": "1"}]),
            ToolMessage("r", tool_call_id="1"), AIMessage("a")]
    old = [HumanMessage("old"), AIMessage("old")]
    assert trim_window(old + turn, 2) == turn


def test_knowledge_search_excludes_archived_inventory_policy():
    assert search("inventory stock reorder formula weekly lead time")[0][0] == "inventory_and_purchasing_sop.md"
    assert all(filename != "inventory_and_reorder_sop.md" for filename, _ in search("inventory reorder formula"))
    assert search("zzzzqqq") == []
