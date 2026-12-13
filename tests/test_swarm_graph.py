"""End-to-end swarm tests: the real graph, a scripted fake model, no network."""

import pytest

from fake_llm import FINAL_ANSWER, FakeSwarmLLM
from src.llm import (
    ThreadHistory,
    create_swarm_app,
    run_swarm,
    run_swarm_result,
    stream_swarm_events,
)
from src.models import SwarmAnswer


@pytest.fixture
def swarm():
    return create_swarm_app(model=FakeSwarmLLM())


def test_the_graph_compiles_with_all_four_specialists(swarm):
    nodes = swarm.get_graph().nodes
    for name in ("business_agent", "search_agent", "math_agent", "analyst_agent"):
        assert name in nodes


def test_run_swarm_returns_the_historic_tuple(swarm):
    answer, visited, active = run_swarm("annual income please", thread_id="t-1", swarm_app=swarm)
    assert answer == FINAL_ANSWER
    assert active == "math_agent"
    assert visited == ["business_agent", "math_agent"]


def test_run_swarm_does_not_report_handoff_tools_as_agents(swarm):
    """Regression: `transfer_to_math_agent` ends in `_agent` and used to be listed as an agent."""
    _, visited, _ = run_swarm("annual income please", thread_id="t-2", swarm_app=swarm)
    assert not any(name.startswith("transfer_to_") for name in visited)


def test_run_swarm_result_is_typed_and_serialisable(swarm):
    result = run_swarm_result("annual income please", thread_id="t-3", swarm_app=swarm)
    assert isinstance(result, SwarmAnswer)
    assert result.thread_id == "t-3"
    assert result.answer == FINAL_ANSWER
    payload = result.model_dump_json()
    assert '"agents_visited"' in payload


def test_the_trace_records_the_handoff_and_the_tool_call(swarm):
    result = run_swarm_result("annual income please", thread_id="t-4", swarm_app=swarm)
    tool_calls = [step.content for step in result.steps if step.step_type == "tool_call"]
    assert any("transfer_to_math_agent" in call for call in tool_calls)
    assert any("calculate_annual_income" in call for call in tool_calls)


def test_the_math_tool_result_reaches_the_answer(swarm):
    result = run_swarm_result("annual income please", thread_id="t-5", swarm_app=swarm)
    tool_outputs = [step.content for step in result.steps if step.step_type == "tool"]
    assert any("94,860.00" in text for text in tool_outputs), "the tool must actually have run"


def test_a_direct_answer_never_leaves_the_first_agent():
    app = create_swarm_app(model=FakeSwarmLLM(handoff=False))
    answer, visited, active = run_swarm("hello", thread_id="t-6", swarm_app=app)
    assert answer == FINAL_ANSWER
    assert visited == ["business_agent"]
    assert active == "business_agent"


def test_the_second_turn_reuses_the_thread(swarm):
    run_swarm("first question", thread_id="t-7", swarm_app=swarm)
    run_swarm_result("second question", thread_id="t-7", swarm_app=swarm)
    history = swarm.checkpointer.get_tuple({"configurable": {"thread_id": "t-7"}})
    assert history is not None
    messages = history.checkpoint["channel_values"]["messages"]
    assert len([m for m in messages if getattr(m, "type", "") == "human"]) == 2


def test_stream_swarm_events_yields_status_then_final(swarm):
    events = list(stream_swarm_events("annual income please", thread_id="t-8", swarm_app=swarm))
    kinds = [kind for kind, _ in events]
    assert "status" in kinds
    assert kinds[-1] == "final"
    assert events[-1][1] == FINAL_ANSWER


def test_thread_history_evicts_the_least_recently_used_thread():
    """Regression: the in-memory checkpointer used to grow with every chat id."""
    app = create_swarm_app(model=FakeSwarmLLM(handoff=False))
    app.thread_history = ThreadHistory(checkpointer=app.checkpointer, max_threads=2)

    for thread_id in ("a", "b", "c"):
        run_swarm("hi", thread_id=thread_id, swarm_app=app)

    assert app.thread_history.tracked() == ["b", "c"]
    assert app.checkpointer.get_tuple({"configurable": {"thread_id": "a"}}) is None


def test_thread_history_keeps_recently_used_threads():
    app = create_swarm_app(model=FakeSwarmLLM(handoff=False))
    app.thread_history = ThreadHistory(checkpointer=app.checkpointer, max_threads=2)

    run_swarm("hi", thread_id="a", swarm_app=app)
    run_swarm("hi", thread_id="b", swarm_app=app)
    run_swarm("hi again", thread_id="a", swarm_app=app)  # a is used again
    run_swarm("hi", thread_id="c", swarm_app=app)  # b is now the oldest

    assert app.thread_history.tracked() == ["a", "c"]
    assert app.checkpointer.get_tuple({"configurable": {"thread_id": "b"}}) is None


def test_thread_history_without_a_checkpointer_is_harmless():
    history = ThreadHistory(checkpointer=None, max_threads=1)
    history.touch("a")
    history.touch("b")
    assert history.tracked() == ["b"]
