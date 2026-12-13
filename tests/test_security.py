import pytest

from src.security import parse_math, resolve_workspace_path, validate_public_url
from src.tools.analysis import read_document_file
from src.tools.math import calculate_expression


@pytest.mark.parametrize("bad", ["__import__('os').system('id')", "().__class__", "9**9**9", "open('x')"])
def test_math_rejects_code_and_huge_powers(bad):
    with pytest.raises((ValueError, SyntaxError)):
        parse_math(bad)


def test_math_still_works():
    assert "34.4" in calculate_expression.invoke({"expression": "(125000 - 82000) / 125000 * 100"})
    assert "1000" in calculate_expression.invoke({"expression": "2*x + 500 = 2500"})


@pytest.mark.parametrize("bad", ["/etc/passwd", ".env", "knowledge/../server.py", "../x.txt", ""])
def test_files_outside_workspace_are_blocked(bad):
    with pytest.raises(PermissionError):
        resolve_workspace_path(bad)
    assert "Access denied" in read_document_file.invoke({"file_path": bad})


@pytest.mark.parametrize("bad", [
    "http://127.0.0.1:11434", "http://169.254.169.254/", "file:///etc/passwd",
    "http://localhost/", "http://user:pass@example.com/",
])
def test_internal_urls_are_blocked(bad):
    with pytest.raises(ValueError):
        validate_public_url(bad)
