"""Shared test fixtures."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from research_toolkit.domain.entities import (
    CitationAnchor,
    ConfidenceScore,
    Manifest,
    ResearchItem,
)
from research_toolkit.infrastructure.storage import FileStorageAdapter


@pytest.fixture()
def tmp_library(tmp_path: Path) -> Path:
    """Return a temporary research library root directory."""
    lib = tmp_path / "research_library"
    lib.mkdir()
    return lib


@pytest.fixture()
def storage(tmp_library: Path) -> FileStorageAdapter:
    """Return a FileStorageAdapter wired to a temp directory."""
    return FileStorageAdapter(library_root=tmp_library)


@pytest.fixture()
def sample_item() -> ResearchItem:
    """Return a fully-populated sample ResearchItem."""
    return ResearchItem(
        item_id="test_item_001",
        title="Test Research Item",
        url="https://example.com/article",
        source_type="web_article",
        retrieval_timestamp=datetime(2026, 2, 6, 12, 0, 0, tzinfo=UTC),
        summary="This is a test summary of the research item.",
        confidence=ConfidenceScore(value=0.85, rationale="High quality source"),
        tags=["test", "python", "research"],
        citation_anchors=[
            CitationAnchor(
                anchor_id="anch_test_01",
                text="Key finding from the test article.",
                section="Results",
            )
        ],
        raw_content="Full raw content of the test article goes here.",
        project="test_project",
        query="test query python",
    )


@pytest.fixture()
def sample_manifest() -> Manifest:
    return Manifest(
        project="test_project",
        query="test query python",
        depth=3,
        recency_days=30,
        item_count=1,
    )


@pytest.fixture()
def populated_library(
    tmp_library: Path,
    storage: FileStorageAdapter,
    sample_item: ResearchItem,
) -> Path:
    """Create a library with one saved item and return the root path."""
    storage.save_item(sample_item)
    storage.save_index(sample_item.project, [sample_item.to_index_entry()])
    manifest = Manifest(
        project=sample_item.project,
        query=sample_item.query,
        item_count=1,
    )
    storage.save_manifest(manifest)
    return tmp_library
