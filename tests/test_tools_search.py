"""Unit tests for src/tools/search.py. The search client is stubbed, no network."""

import sys
import types

import pytest

from src.tools import search


def _fake_ddgs(monkeypatch, results=None, error=None):
    module = types.ModuleType("ddgs")

    class DDGS:
        def text(self, query, max_results=5):
            if error is not None:
                raise error
            return results or []

        def news(self, query, max_results=5):
            if error is not None:
                raise error
            return results or []

    module.DDGS = DDGS
    monkeypatch.setitem(sys.modules, "ddgs", module)


def test_web_search_formats_results(monkeypatch):
    _fake_ddgs(
        monkeypatch,
        results=[
            {"title": "Return rates", "href": "https://example.test/a", "body": "18%"},
            {"title": "Benchmarks", "href": "https://example.test/b", "body": "12%"},
        ],
    )
    text = search.web_search_tool.invoke({"query": "ecommerce return rate", "max_results": 2})
    assert "1. **Return rates**" in text
    assert "https://example.test/a" in text


def test_web_search_reports_no_results(monkeypatch):
    _fake_ddgs(monkeypatch, results=[])
    assert "No web search results" in search.web_search_tool.invoke({"query": "nothing"})


def test_web_search_reports_errors_instead_of_raising(monkeypatch):
    _fake_ddgs(monkeypatch, error=RuntimeError("network down"))
    assert search.web_search_tool.invoke({"query": "x"}).startswith("Web search error")


def test_news_search_formats_results(monkeypatch):
    _fake_ddgs(
        monkeypatch,
        results=[
            {
                "title": "Coffee prices rise",
                "url": "https://example.test/news",
                "date": "2026-12-01",
                "source": "Example",
                "body": "arabica up",
            }
        ],
    )
    text = search.news_search.invoke({"query": "coffee", "max_results": 1})
    assert "Coffee prices rise" in text
    assert "Example, 2026-12-01" in text


def test_news_search_reports_no_results(monkeypatch):
    _fake_ddgs(monkeypatch, results=[])
    assert "No news results" in search.news_search.invoke({"query": "x"})


def test_fetch_webpage_rejects_a_non_http_url():
    assert "Invalid URL" in search.fetch_webpage.invoke({"url": "file:///etc/passwd"})


def test_fetch_webpage_extracts_text(monkeypatch):
    class FakeResponse:
        text = "<html><head><title>Shop</title></head><body><script>x</script><p>Hello</p></body></html>"

        def raise_for_status(self):
            return None

    monkeypatch.setattr(search.requests, "get", lambda *a, **k: FakeResponse())
    text = search.fetch_webpage.invoke({"url": "https://example.test/page"})
    assert "Title: Shop" in text
    assert "Hello" in text
    assert "script" not in text


def test_fetch_webpage_reports_errors(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("timeout")

    monkeypatch.setattr(search.requests, "get", boom)
    assert "Failed to fetch webpage" in search.fetch_webpage.invoke({"url": "https://example.test"})


def test_search_tools_are_registered():
    names = {tool.name for tool in search.tools}
    assert names == {
        "web_search",
        "news_search",
        "arxiv_academic_search",
        "wikipedia_search",
        "fetch_webpage",
    }
