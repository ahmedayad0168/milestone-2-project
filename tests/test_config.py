"""Unit tests for src/config.py."""

from pathlib import Path

from src.config import PROJECT_ROOT, Settings, get_settings


def test_defaults_point_at_the_project_folder():
    cfg = Settings()
    assert cfg.provider == "openrouter"
    assert cfg.openrouter_model.endswith(":free")
    assert cfg.openrouter_base_url == "https://openrouter.ai/api/v1"
    assert cfg.ollama_model
    assert cfg.ollama_base_url.startswith("http")
    assert cfg.ollama_num_ctx > 0
    assert cfg.knowledge_dir == PROJECT_ROOT / "knowledge"
    assert cfg.knowledge_dir.is_dir()


def test_environment_variables_override_defaults(monkeypatch):
    monkeypatch.setenv("PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2:3b")
    monkeypatch.setenv("OLLAMA_NUM_CTX", "4096")
    monkeypatch.setenv("MAX_HISTORY_MESSAGES", "4")
    monkeypatch.setenv("RECURSION_LIMIT", "9")
    cfg = Settings()
    assert cfg.provider == "ollama"
    assert cfg.ollama_model == "llama3.2:3b"
    assert cfg.ollama_num_ctx == 4096
    assert cfg.max_history_messages == 4
    assert cfg.recursion_limit == 9


def test_tavily_key_is_optional(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert Settings().tavily_api_key == ""


def test_allowed_roots_start_with_the_project_root(monkeypatch):
    monkeypatch.setenv("EXTRA_ALLOWED_ROOTS", '["/tmp/uploads"]')
    roots = Settings().allowed_file_roots
    assert roots[0] == PROJECT_ROOT.resolve()
    assert Path("/tmp/uploads").resolve() in roots


def test_settings_are_cached():
    assert get_settings() is get_settings()


def test_settings_tolerate_unknown_env_keys(monkeypatch):
    monkeypatch.setenv("SOMETHING_UNRELATED", "1")
    assert Settings().app_env  # did not raise on the extra key


def test_openrouter_settings_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/model:free")
    monkeypatch.setenv("OPENROUTER_MAX_TOKENS", "512")
    cfg = Settings()
    assert cfg.openrouter_api_key == "sk-or-test"
    assert cfg.active_model == "vendor/model:free"
    assert cfg.openrouter_max_tokens == 512


def test_openrouter_key_is_optional_at_load_time(monkeypatch):
    """A missing key must not stop settings loading: the factory raises instead."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    assert Settings().openrouter_api_key == ""


def test_active_model_follows_the_provider(monkeypatch):
    monkeypatch.setenv("PROVIDER", "ollama")
    assert Settings().active_model == Settings().ollama_model
    monkeypatch.setenv("PROVIDER", "openrouter")
    assert Settings().active_model == Settings().openrouter_model
