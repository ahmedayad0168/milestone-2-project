"""Static checks on the deployment files.

They cannot prove the image builds (that needs a Docker daemon), but they do
catch the mistakes that make a deploy unsafe: a root user, a missing
HEALTHCHECK, `.env` in the build context, or a key written into compose.
"""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _read(name: str) -> str:
    return (PROJECT_ROOT / name).read_text(encoding="utf-8")


def test_dockerfile_runs_as_a_non_root_user():
    text = _read("Dockerfile")
    assert re.search(r"^USER\s+appuser", text, re.MULTILINE)
    assert text.index("USER appuser") < text.index("ENTRYPOINT")


def test_dockerfile_installs_dependencies_before_copying_code():
    text = _read("Dockerfile")
    assert text.index("COPY requirements.txt") < text.index("COPY --chown=appuser:appuser src/")


def test_dockerfile_has_a_working_healthcheck():
    text = _read("Dockerfile")
    assert "HEALTHCHECK" in text
    assert "/health" in text
    assert "urllib.request" in text  # no curl in python:slim


def test_dockerfile_never_copies_the_whole_context():
    assert "COPY . ." not in _read("Dockerfile")


def test_dockerfile_has_entrypoint_and_cmd():
    text = _read("Dockerfile")
    assert "ENTRYPOINT" in text and "CMD" in text
    assert "uvicorn" in text


def test_dockerignore_excludes_secrets_and_caches():
    entries = {
        line.strip()
        for line in _read(".dockerignore").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert ".env" in entries
    assert ".env.*" in entries
    assert "!.env.example" in entries
    assert "__pycache__/" in entries
    assert ".pytest_cache/" in entries
    assert ".git/" in entries
    assert ".venv/" in entries


def test_compose_reads_values_from_the_environment():
    text = _read("docker-compose.yaml")
    assert "${TAVILY_API_KEY:-}" in text
    assert "${OLLAMA_BASE_URL:-" in text
    assert "${PROVIDER:-openrouter}" in text
    assert "${OPENROUTER_API_KEY:-}" in text
    assert "${OPENROUTER_MODEL:-" in text
    # no real key material anywhere in the file
    assert not re.search(r"(sk-|gsk_|tvly-)[A-Za-z0-9]{8,}", text)


def test_compose_waits_for_the_api_to_be_healthy():
    text = _read("docker-compose.yaml")
    assert "condition: service_healthy" in text
    assert "host.docker.internal:host-gateway" in text


def test_requirements_pin_the_runtime_stack():
    text = _read("requirements.txt")
    for package in (
        "langgraph-swarm",
        "langchain-openai",
        "langchain-ollama",
        "pydantic-settings",
        "fastapi",
        "uvicorn",
    ):
        assert package in text


def test_dev_requirements_carry_pytest_only():
    text = _read("requirements-dev.txt")
    assert "pytest" in text
    assert "httpx" in text
    assert "pytest" not in _read("requirements.txt")


def test_env_example_documents_the_provider_switch():
    text = _read(".env.example")
    assert "PROVIDER=openrouter" in text
    for name in ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "OPENROUTER_BASE_URL", "OLLAMA_MODEL"):
        assert name + "=" in text


def test_readme_documents_the_provider_switch():
    text = _read("README.md")
    assert "PROVIDER=ollama" in text
    assert "OPENROUTER_API_KEY" in text
    assert "supported_parameters" in text  # how to re-check the model list


def test_env_example_has_no_real_secret():
    text = _read(".env.example")
    assert "TAVILY_API_KEY=\n" in text or "TAVILY_API_KEY=" in text
    assert not re.search(r"(sk-|gsk_|tvly-)[A-Za-z0-9]{8,}", text)


def test_the_old_compose_file_name_is_gone():
    assert not (PROJECT_ROOT / "docker-compose.yml").exists()
