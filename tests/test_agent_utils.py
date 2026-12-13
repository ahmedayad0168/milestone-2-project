"""Unit tests for src/agents/utils.py: response cleaning, trimming, model config."""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from src.agents import utils

# built piecewise so the literal tag never appears in this file
OPEN_THINK = "<" "think" ">"
CLOSE_THINK = "<" "/think" ">"


def test_extract_clean_text_returns_the_last_ai_message():
    result = {"messages": [HumanMessage(content="q"), AIMessage(content="the answer")]}
    assert utils.extract_clean_text(result) == "the answer"


def test_extract_clean_text_skips_empty_ai_messages():
    result = {"messages": [AIMessage(content="first"), AIMessage(content="   ")]}
    assert utils.extract_clean_text(result) == "first"


def test_extract_clean_text_strips_a_paired_think_block():
    """Regression: the old pattern matched between two closing tags and removed nothing."""
    answer = f"Answer: 42. {OPEN_THINK}internal reasoning{CLOSE_THINK} Done."
    cleaned = utils.extract_clean_text(answer)
    assert "internal reasoning" not in cleaned
    assert "Answer: 42." in cleaned


def test_extract_clean_text_strips_a_stray_tag():
    text = f"hello {OPEN_THINK} there"
    assert utils.extract_clean_text(text) == "hello  there"


def test_extract_clean_text_joins_block_content():
    message = AIMessage(content=[{"type": "text", "text": "block text"}])
    assert utils.extract_clean_text({"messages": [message]}) == "block text"


def test_extract_clean_text_falls_back_to_reasoning_content():
    message = AIMessage(content="", additional_kwargs={"reasoning_content": "reasoned answer"})
    assert utils.extract_clean_text({"messages": [message]}) == "reasoned answer"


def test_extract_clean_text_handles_an_empty_history():
    assert utils.extract_clean_text({"messages": []}) == "No response generated."


def test_select_recent_messages_keeps_a_short_history_untouched():
    messages = [HumanMessage(content="a"), AIMessage(content="b")]
    assert utils.select_recent_messages(messages, max_messages=10) == messages


def test_select_recent_messages_starts_on_a_human_message():
    messages = [
        HumanMessage(content="old"),
        AIMessage(content="old answer"),
        HumanMessage(content="new"),
        AIMessage(content="call", tool_calls=[{"name": "t", "args": {}, "id": "1"}]),
        ToolMessage(content="result", tool_call_id="1", name="t"),
    ]
    trimmed = utils.select_recent_messages(messages, max_messages=2)
    assert trimmed[0].type == "human"
    assert trimmed[-1].type == "tool"


def test_select_recent_messages_never_returns_an_orphaned_tool_message():
    messages = [
        HumanMessage(content="q"),
        AIMessage(content="call", tool_calls=[{"name": "t", "args": {}, "id": "1"}]),
        ToolMessage(content="result", tool_call_id="1", name="t"),
    ]
    trimmed = utils.select_recent_messages(messages, max_messages=1)
    # no human message in the window, so the full history is returned instead
    assert len(trimmed) == 3


def test_history_trimming_middleware_rewrites_only_the_model_request():
    """Regression: under LangChain 1.x the old pre_model_hook was silently ignored."""
    from langchain.agents import create_agent
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatResult
    from pydantic import Field

    class CountingModel(BaseChatModel):
        seen: list = Field(default_factory=list)

        @property
        def _llm_type(self):
            return "counting"

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.seen.append(len(messages))
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="ok"))])

    model = CountingModel()
    agent = create_agent(
        model=model,
        tools=[],
        system_prompt="test",
        name="trimmed_agent",
        middleware=[utils.build_history_trimming_middleware(max_messages=4)],
    )
    history = []
    for index in range(6):
        history.append(HumanMessage(content=f"q{index}"))
        history.append(AIMessage(content=f"a{index}"))

    out = agent.invoke({"messages": history})

    assert model.seen and model.seen[0] < 12, "the model must only see the trimmed window"
    assert len(out["messages"]) == 13, "saved history must stay complete"


def test_get_chat_model_uses_settings(settings):
    settings(PROVIDER="ollama", OLLAMA_MODEL="test-model", OLLAMA_NUM_CTX="2048", OLLAMA_NUM_PREDICT="256")
    model = utils.get_chat_model(temperature=0.0)
    assert model.model == "test-model"
    assert model.num_ctx == 2048
    assert model.num_predict == 256
    assert model.temperature == 0.0


def test_build_swarm_member_returns_a_runnable_agent():
    from fake_llm import FakeSwarmLLM

    member = utils.build_swarm_member(
        model=FakeSwarmLLM(),
        tools=[],
        system_prompt="You are a test agent.",
        name="test_agent",
    )
    assert hasattr(member, "invoke")
    out = member.invoke({"messages": [HumanMessage(content="hi")]})
    assert out["messages"][-1].content


def test_system_messages_are_not_treated_as_history():
    messages = [SystemMessage(content="sys"), HumanMessage(content="q")]
    assert len(utils.select_recent_messages(messages, max_messages=10)) == 2
