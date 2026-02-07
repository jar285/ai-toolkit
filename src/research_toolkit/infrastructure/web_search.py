"""Web search adapter — implements ResearchGateway.

Provides two backends:
1. DuckDuckGo via ``ddgs`` (default, no API key required)
2. Serper.dev  (optional, higher quality, requires SERPER_API_KEY)

All network calls use httpx with retry (tenacity) and timeouts.
"""

from __future__ import annotations

import logging
import warnings
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from research_toolkit.domain.ports import ResearchGateway

logger = logging.getLogger("research_toolkit.infrastructure.web_search")

_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)
_RETRY_DECORATOR = retry(
    retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.ReadTimeout)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)


class DuckDuckGoSearchAdapter(ResearchGateway):
    """Search the web via the ``ddgs`` library (DuckDuckGo)."""

    def __init__(self, *, max_retries: int = 3) -> None:
        self._max_retries = max_retries

    @_RETRY_DECORATOR
    async def search(self, query: str, *, max_results: int = 10) -> list[dict[str, Any]]:
        # Try the modern `ddgs` package first, fall back to deprecated name.
        try:
            from ddgs import DDGS
        except ImportError:
            try:
                from duckduckgo_search import DDGS
            except ImportError:
                logger.error("Neither ddgs nor duckduckgo-search is installed")
                return []

        results: list[dict[str, Any]] = []
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)
                ddgs = DDGS()
                for r in ddgs.text(query, max_results=max_results):
                    results.append(
                        {
                            "title": r.get("title", ""),
                            "url": r.get("href", r.get("link", "")),
                            "snippet": r.get("body", r.get("snippet", "")),
                        }
                    )
        except Exception:
            logger.exception("DuckDuckGo search failed for query=%s", query)
        return results

    @_RETRY_DECORATOR
    async def fetch_content(self, url: str) -> str:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)
            async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
                resp = await client.get(
                    url,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/120.0.0.0 Safari/537.36"
                        ),
                    },
                )
                resp.raise_for_status()
                return resp.text[:50_000]  # cap to 50 KB of text


class SerperSearchAdapter(ResearchGateway):
    """Search the web via Serper.dev (Google Search API)."""

    API_URL = "https://google.serper.dev/search"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    @_RETRY_DECORATOR
    async def search(self, query: str, *, max_results: int = 10) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                self.API_URL,
                headers={"X-API-KEY": self._api_key, "Content-Type": "application/json"},
                json={"q": query, "num": max_results},
            )
            resp.raise_for_status()
            data = resp.json()

        results: list[dict[str, Any]] = []
        for r in data.get("organic", []):
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("link", ""),
                    "snippet": r.get("snippet", ""),
                }
            )
        return results

    @_RETRY_DECORATOR
    async def fetch_content(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            resp = await client.get(
                url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                },
            )
            resp.raise_for_status()
            return resp.text[:50_000]
