"""Unit tests for domain services."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from research_toolkit.domain.entities import ConfidenceScore, ResearchItem
from research_toolkit.domain.services import (
    deduplicate_items,
    find_stale_items,
    rank_by_freshness_and_confidence,
)


def _make_item(
    title: str = "Item",
    url: str = "https://example.com",
    confidence: float = 0.5,
    age_days: int = 0,
) -> ResearchItem:
    return ResearchItem(
        title=title,
        url=url,
        confidence=ConfidenceScore(value=confidence),
        retrieval_timestamp=datetime.now(UTC) - timedelta(days=age_days),
    )


class TestDeduplication:
    def test_removes_exact_duplicates(self) -> None:
        items = [
            _make_item("Same Title", "https://same.com", confidence=0.6),
            _make_item("Same Title", "https://same.com", confidence=0.8),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1
        assert result[0].confidence.value == 0.8  # kept higher confidence

    def test_keeps_distinct_items(self) -> None:
        items = [
            _make_item("Title A", "https://a.com"),
            _make_item("Title B", "https://b.com"),
        ]
        result = deduplicate_items(items)
        assert len(result) == 2

    def test_empty_list(self) -> None:
        assert deduplicate_items([]) == []

    def test_case_insensitive_dedup(self) -> None:
        items = [
            _make_item("SAME", "HTTPS://EXAMPLE.COM", confidence=0.3),
            _make_item("same", "https://example.com", confidence=0.7),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1
        assert result[0].confidence.value == 0.7


class TestRanking:
    def test_fresh_before_stale(self) -> None:
        fresh = _make_item("Fresh", "https://f.com", age_days=1)
        stale = _make_item("Stale", "https://s.com", age_days=25)
        result = rank_by_freshness_and_confidence([stale, fresh], max_age_days=30)
        assert result[0].title == "Fresh"

    def test_high_confidence_before_low(self) -> None:
        high = _make_item("High", "https://h.com", confidence=0.9, age_days=1)
        low = _make_item("Low", "https://l.com", confidence=0.3, age_days=1)
        result = rank_by_freshness_and_confidence([low, high])
        assert result[0].title == "High"

    def test_empty(self) -> None:
        assert rank_by_freshness_and_confidence([]) == []


class TestFindStale:
    def test_finds_stale_items(self) -> None:
        stale = _make_item("Stale", "https://s.com", confidence=0.9, age_days=25)
        fresh = _make_item("Fresh", "https://f.com", age_days=2)
        result = find_stale_items([stale, fresh], max_age_days=30)
        assert len(result) == 1
        assert result[0].title == "Stale"

    def test_sorts_by_confidence(self) -> None:
        low = _make_item("Low", "https://l.com", confidence=0.3, age_days=28)
        high = _make_item("High", "https://h.com", confidence=0.9, age_days=28)
        result = find_stale_items([low, high], max_age_days=30)
        assert result[0].title == "High"

    def test_no_stale(self) -> None:
        fresh = _make_item("Fresh", "https://f.com", age_days=1)
        assert find_stale_items([fresh]) == []
