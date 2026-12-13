"""Search tools for web, news, academic papers, Wikipedia, and webpage reading."""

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

TAVILY_API_KEY = get_settings().tavily_api_key
MAX_PAGE_BYTES = 2 * 1024 * 1024


def _ddgs_text_search(query: str, max_results: int = 5) -> str:
    """Internal helper for DuckDuckGo web search via the ddgs package."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return (
                "Error: Neither 'ddgs' nor 'duckduckgo-search' is installed. "
                "Install with: pip install ddgs"
            )

    try:
        results = list(DDGS().text(query, max_results=max_results))
        if not results:
            return f"No web search results found for: {query}"
        formatted = []
        for idx, item in enumerate(results, start=1):
            title = item.get("title", "No Title")
            href = item.get("href", item.get("link", ""))
            body = item.get("body", item.get("snippet", ""))
            formatted.append(f"{idx}. **{title}**\n   URL: {href}\n   Snippet: {body}")
        return "\n\n".join(formatted)
    except Exception as exc:
        return f"Web search error: {exc}"


# 1. Web Search Tool (uses Tavily if API key is set, otherwise DuckDuckGo via ddgs)
if TAVILY_API_KEY:
    from langchain_tavily import TavilySearch

    web_search_tool = TavilySearch(
        max_results=5,
        name="web_search",
        tavily_api_key=TAVILY_API_KEY,
    )
else:

    @tool("web_search")
    def web_search_tool(query: str, max_results: int = 5) -> str:
        """Search the web for current information, market data, competitors, and resources with URLs."""
        return _ddgs_text_search(query=query, max_results=max_results)


# 2. News Search Tool (for recent business, industry, and economic news)
@tool
def news_search(query: str, max_results: int = 5) -> str:
    """Search recent news articles for market trends, company updates, and economic events."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return "Error: 'ddgs' package is not installed. Install with: pip install ddgs"

    try:
        results = list(DDGS().news(query, max_results=max_results))
        if not results:
            return f"No news results found for: {query}"
        formatted = []
        for idx, item in enumerate(results, start=1):
            title = item.get("title", "No Title")
            url = item.get("url", "")
            date = item.get("date", "Unknown date")
            source = item.get("source", "Unknown source")
            body = item.get("body", "")
            formatted.append(
                f"{idx}. **{title}** ({source}, {date})\n   URL: {url}\n   Summary: {body}"
            )
        return "\n\n".join(formatted)
    except Exception as exc:
        return f"News search error: {exc}"


# 3. Academic ArXiv Search Tool
@tool
def arxiv_academic_search(query: str) -> str:
    """Search academic papers on ArXiv (AI, economics, quantitative finance, math, computer science)."""
    try:
        search = arxiv.Search(query=query[:300], max_results=4)
        papers = [
            f"**{r.title}** ({r.published.date()})\n{r.entry_id}\n{r.summary[:500]}"
            for r in arxiv.Client().results(search)
        ]
        return "\n\n".join(papers) or f"No papers found for: {query}"
    except Exception as exc:
        return f"ArXiv search error: {exc}"


# 4. Wikipedia Search Tool
wiki_wrapper = WikipediaAPIWrapper(top_k_results=3, doc_content_chars_max=2500)
wiki_tool = WikipediaQueryRun(
    api_wrapper=wiki_wrapper,
    name="wikipedia_search",
    description="Search Wikipedia for detailed summaries, history, business concepts, definitions, and biographies.",
)


# 5. Webpage Reader Tool (fetches full text from a URL found in search)
@tool
def fetch_webpage(url: str, max_chars: Optional[int] = 6000) -> str:
    """Fetch and extract readable text content from a webpage URL for deeper research and verification."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; BusinessSwarm/1.0)"}
        for _ in range(4):  # follow redirects by hand so every hop is checked
            validate_public_url(url)
            response = requests.get(url, headers=headers, timeout=12, stream=True, allow_redirects=False)
            if not response.is_redirect:
                break
            url = urljoin(url, response.headers["location"])
        else:
            return "Too many redirects."
        response.raise_for_status()
        body = response.raw.read(MAX_PAGE_BYTES, decode_content=True)
        soup = BeautifulSoup(body, "html.parser")
        for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
            tag.decompose()
        title = soup.title.string.strip() if soup.title and soup.title.string else url
        lines = [line.strip() for line in soup.get_text(separator="\n").splitlines()]
        clean_text = "\n".join(line for line in lines if line)
        limit = max_chars or 6000
        if len(clean_text) > limit:
            clean_text = clean_text[:limit] + "\n...[truncated]"
        return f"Title: {title}\nURL: {url}\n\n{clean_text}"
    except Exception as exc:
        return f"Failed to fetch webpage '{url}': {exc}"


tools = [web_search_tool, news_search, arxiv_academic_search, wiki_tool, fetch_webpage]