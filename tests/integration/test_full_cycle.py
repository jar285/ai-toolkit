"""Integration tests — query → store → retrieve → refresh cycle.

These use the real FileStorageAdapter against a tmp directory
but mock the network (search + summarisation) gateways.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

from research_toolkit.application.cite import RetrieveCitationUseCase
from research_toolkit.application.execute_query import ExecuteQueryUseCase
from research_toolkit.application.rebuild_index import RebuildIndexUseCase
from research_toolkit.application.refresh import RefreshResearchUseCase
from research_toolkit.application.status import GetStatusUseCase
from research_toolkit.domain.entities import ConfidenceScore, ResearchItem
from research_toolkit.infrastructure.storage import FileStorageAdapter


def _mock_search(results: list[dict[str, Any]] | None = None) -> AsyncMock:
    m = AsyncMock()
    m.search.return_value = results or [
        {
            "title": "Integration Test Article",
            "url": "https://example.com/int-test",
            "snippet": "Test snippet content",
        },
        {
            "title": "Second Result",
            "url": "https://example.com/second",
            "snippet": "Another snippet",
        },
    ]
    m.fetch_content.return_value = "Full article content for integration testing."
    return m


def _mock_summariser() -> AsyncMock:
    m = AsyncMock()
    m.summarise.return_value = "Summarised content for integration test."
    m.score_confidence.return_value = 0.82
    return m


class TestQueryStoreRetrieveCycle:
    """Full cycle: query → store → retrieve citation → check status."""

    def test_full_cycle(self, tmp_library: Path) -> None:
        storage = FileStorageAdapter(library_root=tmp_library)
        search = _mock_search()
        summariser = _mock_summariser()

        # 1. Execute query
        query_uc = ExecuteQueryUseCase(search, summariser, storage)
        items = asyncio.run(query_uc.execute("test topic", project="integ", depth=2))

        assert len(items) == 2
        assert items[0].project == "integ"

        # 2. Verify files on disk
        project_dir = tmp_library / "integ"
        assert project_dir.exists()
        date_dirs = list(project_dir.iterdir())
        assert len(date_dirs) == 1

        date_dir = date_dirs[0]
        assert (date_dir / "index.json").exists()
        assert (date_dir / "manifest.json").exists()
        assert (date_dir / "sources").is_dir()
        assert (date_dir / "notes").is_dir()
        assert (date_dir / "citations").is_dir()

        # 3. Verify index.json completeness
        index_data = json.loads((date_dir / "index.json").read_text())
        assert len(index_data) == 2
        for entry in index_data:
            assert "item_id" in entry
            assert "title" in entry
            assert "url" in entry
            assert "source_type" in entry
            assert "retrieval_timestamp" in entry
            assert "summary" in entry
            assert "confidence" in entry
            assert "tags" in entry
            assert "freshness" in entry
            assert "content_hash" in entry

        # 4. Verify manifest.json
        manifest = json.loads((date_dir / "manifest.json").read_text())
        assert manifest["project"] == "integ"
        assert manifest["item_count"] == 2
        assert manifest["schema_version"] == "1.0.0"

        # 5. Retrieve citation
        cite_uc = RetrieveCitationUseCase(storage)
        citation = cite_uc.execute(items[0].item_id)
        assert citation is not None
        assert citation.url == items[0].url

        # 6. Check status
        status_uc = GetStatusUseCase(storage)
        report = status_uc.execute()
        assert report["library_projects"] == 1
        assert report["total_items"] == 2

    def test_rebuild_index(self, tmp_library: Path) -> None:
        storage = FileStorageAdapter(library_root=tmp_library)
        search = _mock_search()
        summariser = _mock_summariser()

        # Populate
        query_uc = ExecuteQueryUseCase(search, summariser, storage)
        asyncio.run(query_uc.execute("topic A", project="proj_a", depth=1))
        asyncio.run(query_uc.execute("topic B", project="proj_b", depth=1))

        # Rebuild
        rebuild_uc = RebuildIndexUseCase(storage)
        report = rebuild_uc.execute()

        assert report["total_items"] == 2
        assert "proj_a" in report["projects"]
        assert "proj_b" in report["projects"]


class TestRefreshCycle:
    """Test the refresh workflow with stale items."""

    def test_refresh_stale_items(self, tmp_library: Path) -> None:
        storage = FileStorageAdapter(library_root=tmp_library)

        # Create a "stale" item by backdating timestamps
        stale_item = ResearchItem(
            item_id="stale_001",
            title="Old Research",
            url="https://example.com/old",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=60),
            summary="Old summary",
            confidence=ConfidenceScore(value=0.7),
            project="refresh_test",
            query="old topic",
            raw_content="Old content",
        )
        storage.save_item(stale_item)
        storage.save_index("refresh_test", [stale_item.to_index_entry()])

        # Now refresh
        search = _mock_search()
        summariser = _mock_summariser()
        refresh_uc = RefreshResearchUseCase(search, summariser, storage)
        refreshed = asyncio.run(refresh_uc.execute("refresh_test", max_age_days=30))

        assert len(refreshed) >= 1


class TestMetadataCompleteness:
    """Verify every stored item has all required metadata fields."""

    REQUIRED_FIELDS = [
        "item_id",
        "title",
        "url",
        "source_type",
        "retrieval_timestamp",
        "summary",
        "confidence",
        "tags",
        "freshness",
        "content_hash",
    ]

    def test_all_fields_present(self, tmp_library: Path) -> None:
        storage = FileStorageAdapter(library_root=tmp_library)
        search = _mock_search()
        summariser = _mock_summariser()

        query_uc = ExecuteQueryUseCase(search, summariser, storage)
        asyncio.run(query_uc.execute("metadata test", project="meta", depth=2))

        entries = storage.load_index("meta")
        assert len(entries) == 2

        for entry in entries:
            for field in self.REQUIRED_FIELDS:
                assert field in entry, f"Missing field: {field} in {entry}"
                assert entry[field] is not None, f"Null field: {field}"
