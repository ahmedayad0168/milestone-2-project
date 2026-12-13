"""External search and webpage reading tools with bounded network access."""

from typing import Optional
from urllib.parse import urljoin

import arxiv
import requests
from bs4 import BeautifulSoup
from langchain_community.tools import WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper
from langchain_core.tools import tool

from src.config import get_settings
from src.security import validate_public_url

settings = get_settings()
MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_SEARCH_RESULTS = 8


def _bounded_count(value: int, default: int = 5) -> int:
    try:
        return max(1, min(int(value), MAX_SEARCH_RESULTS))
    except (TypeError, ValueError):
        return default


def _ddgs_text_search(query: str, max_results: int = 5) -> str:
    """Search DuckDuckGo, returning only fields actually supplied by the service."""
    try:
        from ddgs import DDGS
    except ImportError:
        return "Web search is unavailable: install the 'ddgs' package."

    try:
        results = list(DDGS().text(query[:500], max_results=_bounded_count(max_results)))
        if not results:
            return f"No web search results found for: {query}"
        formatted = []
        for index, item in enumerate(results, start=1):
            title = item.get("title") or "Untitled source"
            href = item.get("href") or item.get("link") or ""
            body = item.get("body") or item.get("snippet") or "No snippet supplied"
            date = item.get("date") or item.get("published")
            date_text = f"\n   Published: {date}" if date else ""
            formatted.append(f"{index}. {title}\n   URL: {href}{date_text}\n   Snippet: {body}")
        return "\n\n".join(formatted)
    except Exception as exc:
        return f"Web search failed ({type(exc).__name__}). Try again or configure TAVILY_API_KEY."


if settings.tavily_api_key:
    from langchain_tavily import TavilySearch

    web_search_tool = TavilySearch(
        max_results=5,
        name="web_search",
        tavily_api_key=settings.tavily_api_key,
    )
else:

    @tool("web_search")
    def web_search_tool(query: str, max_results: int = 5) -> str:
        """Search the public web for current information, market data, competitors, and sources."""
        if not query.strip():
            return "Error: search query is required."
        return _ddgs_text_search(query=query, max_results=max_results)


@tool
def news_search(query: str, max_results: int = 5) -> str:
    """Search news results and report publication dates exactly as returned by the provider."""
    if not query.strip():
        return "Error: news query is required."
    try:
        from ddgs import DDGS
    except ImportError:
        return "News search is unavailable: install the 'ddgs' package."
    try:
        results = list(DDGS().news(query[:500], max_results=_bounded_count(max_results)))
        if not results:
            return f"No news results found for: {query}"
        formatted = []
        for index, item in enumerate(results, start=1):
            title = item.get("title") or "Untitled article"
            url = item.get("url") or item.get("href") or ""
            publication_date = item.get("date") or item.get("published") or "Not supplied"
            publisher = item.get("source") or "Publisher not supplied"
            summary = item.get("body") or "No summary supplied"
            formatted.append(
                f"{index}. {title} ({publisher})\n   Publication date: {publication_date}\n   URL: {url}\n   Summary: {summary}"
            )
        return "\n\n".join(formatted)
    except Exception as exc:
        return f"News search failed ({type(exc).__name__}). Try again."


@tool
def arxiv_academic_search(query: str) -> str:
    """Search academic papers on arXiv and include publication dates and canonical links."""
    if not query.strip():
        return "Error: academic search query is required."
    try:
        search_request = arxiv.Search(query=query[:300], max_results=4, sort_by=arxiv.SortCriterion.Relevance)
        papers = [
            f"Title: {result.title}\nPublished: {result.published.date()}\nURL: {result.entry_id}\nAbstract: {result.summary[:700]}"
            for result in arxiv.Client().results(search_request)
        ]
        return "\n\n".join(papers) if papers else f"No papers found for: {query}"
    except Exception as exc:
        return f"Academic search failed ({type(exc).__name__})."


wiki_wrapper = WikipediaAPIWrapper(top_k_results=3, doc_content_chars_max=2500)
wiki_tool = WikipediaQueryRun(
    api_wrapper=wiki_wrapper,
    name="wikipedia_search",
    description="Search Wikipedia for general background, concepts, and history. Do not use it as the sole source for current benchmarks or policy.",
)


@tool
def fetch_webpage(url: str, max_chars: Optional[int] = 6000) -> str:
    """Fetch readable text from a public HTTP(S) webpage after validating each redirect."""
    if max_chars is None:
        max_chars = 6000
    if isinstance(max_chars, bool) or not 1 <= max_chars <= 20_000:
        return "Error: max_chars must be between 1 and 20000."

    current_url = url
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BusinessSwarm/2.0; +https://example.invalid)"}
    try:
        for _ in range(4):
            validate_public_url(current_url)
            response = requests.get(
                current_url,
                headers=headers,
                timeout=(5, 15),
                stream=True,
                allow_redirects=False,
            )
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    return "Redirect response did not include a Location header."
                current_url = urljoin(current_url, location)
                continue
            break
        else:
            return "Too many redirects (maximum 4)."

        with response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").lower()
            if content_type and not any(kind in content_type for kind in ["text/", "application/xhtml+xml", "application/xml"]):
                return f"Unsupported webpage content type: {content_type}."
            body = response.raw.read(MAX_PAGE_BYTES + 1, decode_content=True)
            if len(body) > MAX_PAGE_BYTES:
                body = body[:MAX_PAGE_BYTES]
            soup = BeautifulSoup(body, "html.parser")
            for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "form"]):
                tag.decompose()
            title = soup.title.get_text(" ", strip=True) if soup.title else current_url
            clean_text = "\n".join(
                line.strip() for line in soup.get_text(separator="\n").splitlines() if line.strip()
            )
            if not clean_text:
                return f"No readable page text found. Title: {title}\nURL: {current_url}"
            if len(clean_text) > max_chars:
                clean_text = clean_text[:max_chars] + "\n...[truncated]"
            return f"Title: {title}\nURL: {current_url}\n\n{clean_text}"
    except requests.RequestException as exc:
        return f"Failed to fetch webpage ({type(exc).__name__})."
    except ValueError as exc:
        return f"Blocked webpage URL: {exc}"
    except Exception as exc:
        return f"Webpage extraction failed ({type(exc).__name__})."


tools = [web_search_tool, news_search, arxiv_academic_search, wiki_tool, fetch_webpage]
