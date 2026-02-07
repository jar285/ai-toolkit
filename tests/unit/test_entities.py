"""Unit tests for domain entities."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pydantic
import pytest

from research_toolkit.domain.entities import (
    Citation,
    ConfidenceScore,
    FreshnessStatus,
    Manifest,
    Project,
    ResearchItem,
    SourceType,
)


class TestResearchItem:
    """Tests for the ResearchItem entity."""

    def test_create_minimal(self) -> None:
        item = ResearchItem(title="Test", url="https://example.com")
        assert item.title == "Test"
        assert item.url == "https://example.com"
        assert item.source_type == SourceType.UNKNOWN
        assert len(item.item_id) == 16

    def test_create_full(self, sample_item: ResearchItem) -> None:
        assert sample_item.item_id == "test_item_001"
        assert sample_item.confidence.value == 0.85
        assert len(sample_item.tags) == 3
        assert len(sample_item.citation_anchors) == 1

    def test_freshness_fresh(self) -> None:
        item = ResearchItem(
            title="Fresh",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=2),
        )
        assert item.freshness(max_age_days=30) == FreshnessStatus.FRESH

    def test_freshness_aging(self) -> None:
        item = ResearchItem(
            title="Aging",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=15),
        )
        assert item.freshness(max_age_days=30) == FreshnessStatus.AGING

    def test_freshness_stale(self) -> None:
        item = ResearchItem(
            title="Stale",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=25),
        )
        assert item.freshness(max_age_days=30) == FreshnessStatus.STALE

    def test_freshness_expired(self) -> None:
        item = ResearchItem(
            title="Expired",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=60),
        )
        assert item.freshness(max_age_days=30) == FreshnessStatus.EXPIRED

    def test_is_stale(self) -> None:
        stale = ResearchItem(
            title="Old",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=25),
        )
        assert stale.is_stale(max_age_days=30) is True

        fresh = ResearchItem(
            title="New",
            url="https://example.com",
            retrieval_timestamp=datetime.now(UTC) - timedelta(days=1),
        )
        assert fresh.is_stale(max_age_days=30) is False

    def test_content_hash_deterministic(self) -> None:
        item1 = ResearchItem(title="Same Title", url="https://example.com/same")
        item2 = ResearchItem(title="Same Title", url="https://example.com/same")
        assert item1.content_hash() == item2.content_hash()

    def test_content_hash_case_insensitive(self) -> None:
        item1 = ResearchItem(title="TITLE", url="https://EXAMPLE.COM/PATH")
        item2 = ResearchItem(title="title", url="https://example.com/path")
        assert item1.content_hash() == item2.content_hash()

    def test_content_hash_differs(self) -> None:
        item1 = ResearchItem(title="Title A", url="https://example.com/a")
        item2 = ResearchItem(title="Title B", url="https://example.com/b")
        assert item1.content_hash() != item2.content_hash()

    def test_to_index_entry(self, sample_item: ResearchItem) -> None:
        entry = sample_item.to_index_entry()
        assert entry["item_id"] == "test_item_001"
        assert entry["title"] == "Test Research Item"
        assert entry["confidence"] == 0.85
        assert "test" in entry["tags"]
        assert entry["source_type"] == "web_article"
        assert "retrieval_timestamp" in entry
        assert "content_hash" in entry


class TestConfidenceScore:
    def test_valid_range(self) -> None:
        score = ConfidenceScore(value=0.75)
        assert score.value == 0.75

    def test_out_of_range_high(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ConfidenceScore(value=1.5)

    def test_out_of_range_low(self) -> None:
        with pytest.raises(pydantic.ValidationError):
            ConfidenceScore(value=-0.1)

    def test_boundary_values(self) -> None:
        assert ConfidenceScore(value=0.0).value == 0.0
        assert ConfidenceScore(value=1.0).value == 1.0


class TestCitation:
    def test_format_apa(self) -> None:
        cit = Citation(
            item_id="item1",
            title="Python Docs",
            url="https://docs.python.org",
            access_date=datetime(2026, 2, 6, tzinfo=UTC),
        )
        apa = cit.format_apa()
        assert "Python Docs" in apa
        assert "2026" in apa
        assert "https://docs.python.org" in apa

    def test_format_markdown(self) -> None:
        cit = Citation(
            item_id="item1",
            title="Python Docs",
            url="https://docs.python.org",
        )
        md = cit.format_markdown()
        assert md == "[Python Docs](https://docs.python.org)"


class TestProject:
    def test_create(self) -> None:
        proj = Project(name="test-project", tags=["python"])
        assert proj.name == "test-project"
        assert "python" in proj.tags


class TestManifest:
    def test_defaults(self) -> None:
        m = Manifest(project="test")
        assert m.schema_version == "1.0.0"
        assert m.tool_version == "0.1.0"
        assert m.status == "complete"
