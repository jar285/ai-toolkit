"""Domain services — pure business logic with no I/O dependencies.

These operate on domain entities and encapsulate rules that don't
naturally belong to a single entity.
"""

from __future__ import annotations

from research_toolkit.domain.entities import FeedbackResult, ResearchItem, Severity


def deduplicate_items(items: list[ResearchItem]) -> list[ResearchItem]:
    """Remove near-identical items, keeping the higher-confidence version.

    Two items are considered duplicates when they share the same
    ``content_hash`` (derived from normalised title + URL).
    """
    seen: dict[str, ResearchItem] = {}
    for item in items:
        h = item.content_hash()
        if h in seen:
            # Keep the one with higher confidence
            if item.confidence.value > seen[h].confidence.value:
                seen[h] = item
        else:
            seen[h] = item
    return list(seen.values())


def rank_by_freshness_and_confidence(
    items: list[ResearchItem],
    *,
    max_age_days: int = 30,
) -> list[ResearchItem]:
    """Sort items: fresh + high-confidence first, stale + low-confidence last."""

    freshness_order = {"fresh": 0, "aging": 1, "stale": 2, "expired": 3}

    def sort_key(item: ResearchItem) -> tuple[int, float]:
        f = freshness_order.get(item.freshness(max_age_days).value, 4)
        # Negate confidence so higher values come first
        return (f, -item.confidence.value)

    return sorted(items, key=sort_key)


def find_stale_items(
    items: list[ResearchItem],
    *,
    max_age_days: int = 30,
) -> list[ResearchItem]:
    """Return items that are stale or expired, highest-confidence first.

    This supports the refresh policy: update high-impact stale items first.
    """
    stale = [i for i in items if i.is_stale(max_age_days)]
    return sorted(stale, key=lambda i: -i.confidence.value)


# ---------------------------------------------------------------------------
# Feedback domain services
# ---------------------------------------------------------------------------


def aggregate_feedback_scores(result: FeedbackResult) -> dict[str, float]:
    """Compute aggregate statistics from a feedback result.

    Returns a dict with ``weighted_score``, ``overall_score``,
    ``critical_count``, ``total_issues``, and per-severity counts.
    """
    return {
        "weighted_score": round(result.weighted_score(), 2),
        "overall_score": result.overall_score,
        "critical_count": result.critical_count(),
        "total_issues": len(result.issues),
        "critical": sum(1 for i in result.issues if i.severity == Severity.CRITICAL),
        "major": sum(1 for i in result.issues if i.severity == Severity.MAJOR),
        "minor": sum(1 for i in result.issues if i.severity == Severity.MINOR),
        "info": sum(1 for i in result.issues if i.severity == Severity.INFO),
    }


def filter_actionable_issues(
    result: FeedbackResult,
    *,
    min_severity: Severity = Severity.MINOR,
) -> list:
    """Return issues at or above *min_severity*.

    Severity ordering: CRITICAL > MAJOR > MINOR > INFO.
    """
    order = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.MINOR: 2, Severity.INFO: 3}
    threshold = order.get(min_severity, 2)
    return [i for i in result.issues if order.get(i.severity, 3) <= threshold]


def above_score_threshold(
    result: FeedbackResult,
    *,
    min_score: float = 5.0,
) -> bool:
    """Check whether the artifact passes the minimum quality bar."""
    return result.weighted_score() >= min_score
