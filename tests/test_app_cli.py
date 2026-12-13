"""Tests for the terminal CLI in app.py. No network, fake model."""

import pytest

import app as cli
from fake_llm import FINAL_ANSWER, FakeSwarmLLM
from src.llm import create_swarm_app


BOX_CHARS = "│╭╮╰╯─"


def flat(text: str) -> str:
    """Drop rich's panel borders and wrapping so a whole sentence can be matched."""
    for char in BOX_CHARS:
        text = text.replace(char, " ")
    return " ".join(text.split())


@pytest.fixture
def fake_swarm(monkeypatch):
    monkeypatch.setattr(cli, "create_swarm_app", lambda *a, **k: create_swarm_app(model=FakeSwarmLLM()))


def test_single_query_prints_the_answer_and_the_swarm_path(fake_swarm, capsys):
    assert cli.main(["-q", "what is our annual income?"]) == 0
    out = flat(capsys.readouterr().out)
    assert FINAL_ANSWER in out
    assert "business_agent -> math_agent" in out


def test_single_query_uses_the_requested_thread(fake_swarm, capsys):
    assert cli.main(["-q", "hello", "--thread", "cli-thread"]) == 0
    assert FINAL_ANSWER in flat(capsys.readouterr().out)


def test_interactive_exit(fake_swarm, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda *a: "/exit")
    assert cli.main([]) == 0
    assert "Goodbye" in capsys.readouterr().out


def test_interactive_help_lists_the_commands(fake_swarm, monkeypatch, capsys):
    answers = iter(["/help", "/exit"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "/files" in out
    assert "/new" in out


def test_interactive_files_lists_project_files(fake_swarm, monkeypatch, capsys):
    answers = iter(["/files", "/exit"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "server.py" in out
    assert "knowledge/" in out


def test_interactive_new_thread_reports_the_new_id(fake_swarm, monkeypatch, capsys):
    answers = iter(["/new", "/exit"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert cli.main([]) == 0
    assert "Started new conversation thread" in capsys.readouterr().out


def test_interactive_question_is_answered(fake_swarm, monkeypatch, capsys):
    answers = iter(["what is our annual income?", "/exit"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert cli.main([]) == 0
    assert FINAL_ANSWER in flat(capsys.readouterr().out)


def test_interactive_eof_quits_cleanly(fake_swarm, monkeypatch, capsys):
    def raise_eof(*args):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    assert cli.main([]) == 0
    assert "Goodbye" in capsys.readouterr().out


def test_initialisation_failure_exits_1(monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise RuntimeError("ollama missing")

    monkeypatch.setattr(cli, "create_swarm_app", boom)
    assert cli.main(["-q", "hi"]) == 1
    assert "Failed to initialize Swarm app" in capsys.readouterr().out


def test_query_failure_exits_1(fake_swarm, monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise RuntimeError("model timeout")

    monkeypatch.setattr(cli, "run_swarm", boom)
    assert cli.main(["-q", "hi"]) == 1
    out = flat(capsys.readouterr().out)
    assert "Error running query" in out
    assert "model timeout" in out
