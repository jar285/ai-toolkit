"""Unit tests for application use-cases (mocked ports)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from research_toolkit.application.cite import RetrieveCitationUseCase
from research_toolkit.application.execute_query import ExecuteQueryUseCase
from research_toolkit.application.rebuild_index import RebuildIndexUseCase
from research_toolkit.application.refresh import RefreshResearchUseCase
from research_toolkit.application.status import GetStatusUseCase
from research_toolkit.domain.entities import (
    Citation,
    ConfidenceScore,
    ResearchItem,
)

# ── Helpers ────────────────────────────────────────────────────────


def _make_search_results(n: int = 3) -> list[dict[str, Any]]:
    return [
        {"title": f"Result {i}", "url": f"https://example.com/{i}", "snippet": f"Snippet {i}"}
        for i in range(n)
    ]


def _make_stale_item(item_id: str = "stale1") -> ResearchItem:
    return ResearchItem(
        item_id=item_id,
        title="Stale Item",
        url="https://example.com/stale",
        retrieval_timestamp=datetime.now(UTC) - timedelta(days=60),
        confidence=ConfidenceScore(value=0.8),
        project="test_project",
        query="stale query",
    )


# ── ExecuteQueryUseCase ───────────────────────────────────────────


class TestExecuteQuery:
    def test_full_pipeline(self) -> None:
        search = AsyncMock()
        search.search.return_value = _make_search_results(3)
        search.fetch_content.return_value = "Page content here."

        summariser = AsyncMock()
        summariser.summarise.return_value = "A concise summary."
        summariser.score_confidence.return_value = 0.8

        storage = MagicMock()
        index = MagicMock()

        uc = ExecuteQueryUseCase(search, summariser, storage, index)
        items = asyncio.run(uc.execute("test query", project="test", depth=2))

        assert len(items) == 2
        assert storage.save_item.call_count == 2
        storage.save_index.assert_called_once()
        storage.save_manifest.assert_called_once()
        index.upsert.assert_called_once()

    def test_no_results(self) -> None:
        search = AsyncMock()
        search.search.return_value = []

        summariser = AsyncMock()
        storage = MagicMock()

        uc = ExecuteQueryUseCase(search, summariser, storage)
        items = asyncio.run(uc.execute("nothing"))

        assert items == []
        storage.save_item.assert_not_called()

    def test_fetch_failure_uses_snippet(self) -> None:
        search = AsyncMock()
        search.search.return_value = _make_search_results(1)
        search.fetch_content.side_effect = Exception("Network error")

        summariser = AsyncMock()
        summariser.summarise.return_value = "Summary from snippet"
        summariser.score_confidence.return_value = 0.5

        storage = MagicMock()

        uc = ExecuteQueryUseCase(search, summariser, storage)
        items = asyncio.run(uc.execute("test", depth=1))

        assert len(items) == 1


# ── RefreshResearchUseCase ────────────────────────────────────────


class TestRefreshResearch:
    def test_refreshes_stale(self) -> None:
        search = AsyncMock()
        search.search.return_value = _make_search_results(1)
        search.fetch_content.return_value = "Updated content"

        summariser = AsyncMock()
        summariser.summarise.return_value = "Updated summary"
        summariser.score_confidence.return_value = 0.9

        storage = MagicMock()
        storage.list_items.return_value = [_make_stale_item()]

        uc = RefreshResearchUseCase(search, summariser, storage)
        result = asyncio.run(uc.execute("test_project", max_age_days=30))

        assert len(result) >= 1

    def test_nothing_to_refresh(self) -> None:
        search = AsyncMock()
        summariser = AsyncMock()
        storage = MagicMock()
        storage.list_items.return_value = [
            ResearchItem(
                title="Fresh",
                url="https://f.com",
                retrieval_timestamp=datetime.now(UTC),
                project="proj",
            )
        ]

        uc = RefreshResearchUseCase(search, summariser, storage)
        result = asyncio.run(uc.execute("proj"))

        assert result == []

    def test_empty_project(self) -> None:
        search = AsyncMock()
        summariser = AsyncMock()
        storage = MagicMock()
        storage.list_items.return_value = []

        uc = RefreshResearchUseCase(search, summariser, storage)
        result = asyncio.run(uc.execute("empty"))

        assert result == []


# ── RetrieveCitationUseCase ───────────────────────────────────────


class TestRetrieveCitation:
    def test_found(self) -> None:
        cit = Citation(item_id="x", title="T", url="https://t.com")
        storage = MagicMock()
        storage.load_citation.return_value = cit

        uc = RetrieveCitationUseCase(storage)
        assert uc.execute("x") == cit

    def test_not_found(self) -> None:
        storage = MagicMock()
        storage.load_citation.return_value = None

        uc = RetrieveCitationUseCase(storage)
        assert uc.execute("missing") is None


# ── RebuildIndexUseCase ───────────────────────────────────────────


class TestRebuildIndex:
    def test_rebuild(self) -> None:
        storage = MagicMock()
        storage.list_projects.return_value = ["proj1", "proj2"]
        storage.load_index.side_effect = [
            [{"item_id": "a"}],
            [{"item_id": "b"}, {"item_id": "c"}],
        ]
        index = MagicMock()

        uc = RebuildIndexUseCase(storage, index)
        report = uc.execute()

        assert report["total_items"] == 3
        assert report["projects"]["proj1"] == 1
        assert report["projects"]["proj2"] == 2
        index.rebuild.assert_called_once()


# ── GetStatusUseCase ──────────────────────────────────────────────


class TestGetStatus:
    def test_empty_library(self) -> None:
        storage = MagicMock()
        storage.list_projects.return_value = []

        uc = GetStatusUseCase(storage)
        report = uc.execute()

        assert report["library_projects"] == 0
        assert report["total_items"] == 0

    def test_with_items(self) -> None:
        fresh = ResearchItem(
            title="F",
            url="https://f.com",
            retrieval_timestamp=datetime.now(UTC),
        )
        stale = ResearchItem(
            title="S",
            url="https://s.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=60),
        )
        storage = MagicMock()
        storage.list_projects.return_value = ["proj"]
        storage.list_items.return_value = [fresh, stale]

        uc = GetStatusUseCase(storage)
        report = uc.execute()

        assert report["total_items"] == 2
        assert report["projects"][0]["fresh"] == 1
        assert report["projects"][0]["stale"] == 1
