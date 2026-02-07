"""Execute Query use-case.

Orchestrates: search → fetch → summarise → score → deduplicate → persist → index.

Fetching and processing are done concurrently for speed.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from research_toolkit.domain.entities import (
    CitationAnchor,
    ConfidenceScore,
    Manifest,
    ResearchItem,
    SourceType,
)
from research_toolkit.domain.ports import (
    IndexPort,
    ResearchGateway,
    StoragePort,
    SummarisationGateway,
)
from research_toolkit.domain.services import deduplicate_items, rank_by_freshness_and_confidence

logger = logging.getLogger("research_toolkit.application.execute_query")

# Per-item timeout for fetch + summarise + score
_ITEM_TIMEOUT = 45.0  # seconds


def _classify_source(url: str) -> SourceType:
    """Best-effort source-type classification from URL."""
    url_lower = url.lower()
    if any(d in url_lower for d in ("arxiv.org", "doi.org", "scholar.google")):
        return SourceType.ACADEMIC_PAPER
    if any(d in url_lower for d in ("docs.", "documentation", "readthedocs", "devdocs")):
        return SourceType.DOCUMENTATION
    if any(d in url_lower for d in ("github.com", "gitlab.com", "bitbucket.org")):
        return SourceType.CODE_REPOSITORY
    if any(d in url_lower for d in ("stackoverflow.com", "reddit.com", "discourse")):
        return SourceType.FORUM_POST
    if any(d in url_lower for d in ("medium.com", "dev.to", "hashnode", "blog")):
        return SourceType.BLOG_POST
    if any(d in url_lower for d in ("news", "techcrunch", "theverge", "arstechnica")):
        return SourceType.NEWS
    return SourceType.WEB_ARTICLE


class ExecuteQueryUseCase:
    """Run a research query end-to-end."""

    def __init__(
        self,
        search_gateway: ResearchGateway,
        summariser: SummarisationGateway,
        storage: StoragePort,
        index: IndexPort | None = None,
    ) -> None:
        self._search = search_gateway
        self._summariser = summariser
        self._storage = storage
        self._index = index

    async def execute(
        self,
        query: str,
        *,
        project: str = "default",
        depth: int = 3,
        recency_days: int = 30,
    ) -> list[ResearchItem]:
        logger.info("Executing query: '%s' for project '%s' (depth=%d)", query, project, depth)

        # 1. Search
        raw_results = await self._search.search(query, max_results=depth * 3)
        if not raw_results:
            logger.warning("No search results for query: %s", query)
            return []
        logger.info("Got %d raw search results", len(raw_results))

        # 2. Fetch + summarise + score (concurrently for speed)
        candidates = raw_results[: depth * 2]

        async def _process_one(result: dict[str, Any]) -> ResearchItem | None:
            url = result.get("url", "")
            title = result.get("title", "Untitled")
            snippet = result.get("snippet", "")

            try:
                return await asyncio.wait_for(
                    self._process_item(url, title, snippet, query, project),
                    timeout=_ITEM_TIMEOUT,
                )
            except TimeoutError:
                logger.warning("Timed out processing %s — using snippet", url)
                return self._build_item_from_snippet(url, title, snippet, query, project)
            except Exception:
                logger.warning("Failed processing %s — using snippet", url)
                return self._build_item_from_snippet(url, title, snippet, query, project)

        tasks = [_process_one(r) for r in candidates]
        results = await asyncio.gather(*tasks)
        items: list[ResearchItem] = [r for r in results if r is not None]

        # 3. Deduplicate
        items = deduplicate_items(items)

        # 4. Rank
        items = rank_by_freshness_and_confidence(items, max_age_days=recency_days)

        # 5. Trim to depth
        items = items[:depth]

        # 6. Persist
        index_entries: list[dict[str, Any]] = []
        for item in items:
            self._storage.save_item(item)
            index_entries.append(item.to_index_entry())

        self._storage.save_index(project, index_entries)

        # 7. Manifest
        manifest = Manifest(
            project=project,
            query=query,
            depth=depth,
            recency_days=recency_days,
            item_count=len(items),
        )
        self._storage.save_manifest(manifest)

        # 8. Optional SQLite index
        if self._index:
            self._index.upsert(index_entries)

        logger.info("Query complete — %d items stored for project '%s'", len(items), project)
        return items

    async def _process_item(
        self,
        url: str,
        title: str,
        snippet: str,
        query: str,
        project: str,
    ) -> ResearchItem:
        """Fetch, summarise, and score a single result."""
        # Fetch
        try:
            content = await self._search.fetch_content(url)
        except Exception:
            logger.warning("Failed to fetch %s — using snippet", url)
            content = snippet

        # Summarise
        try:
            summary = await self._summariser.summarise(content, query_context=query)
        except Exception:
            logger.warning("Summarisation failed for %s — using snippet", url)
            summary = snippet[:500]

        # Score
        try:
            conf_value = await self._summariser.score_confidence(content, query_context=query)
        except Exception:
            conf_value = 0.5

        # Build citation anchor from snippet
        anchors = []
        if snippet:
            anchors.append(CitationAnchor(text=snippet[:300]))

        return ResearchItem(
            title=title,
            url=url,
            source_type=_classify_source(url),
            retrieval_timestamp=datetime.now(UTC),
            summary=summary,
            confidence=ConfidenceScore(value=round(conf_value, 2)),
            tags=query.lower().split()[:5],
            citation_anchors=anchors,
            raw_content=content[:20_000],
            project=project,
            query=query,
        )

    @staticmethod
    def _build_item_from_snippet(
        url: str, title: str, snippet: str, query: str, project: str
    ) -> ResearchItem:
        """Build a minimal ResearchItem from the search snippet (fallback)."""
        return ResearchItem(
            title=title,
            url=url,
            source_type=_classify_source(url),
            retrieval_timestamp=datetime.now(UTC),
            summary=snippet[:500] if snippet else "Content unavailable.",
            confidence=ConfidenceScore(value=0.3),
            tags=query.lower().split()[:5],
            citation_anchors=[CitationAnchor(text=snippet[:300])] if snippet else [],
            raw_content=snippet,
            project=project,
            query=query,
        )
