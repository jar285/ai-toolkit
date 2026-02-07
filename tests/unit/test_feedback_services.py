"""Unit tests for feedback domain services."""

from __future__ import annotations

from research_toolkit.domain.entities import (
    CriterionScore,
    FeedbackIssue,
    FeedbackResult,
    IssueCategory,
    Severity,
)
from research_toolkit.domain.services import (
    above_score_threshold,
    aggregate_feedback_scores,
    filter_actionable_issues,
)


def _make_result(
    score: float = 5.0,
    issues: list[FeedbackIssue] | None = None,
    criteria: list[CriterionScore] | None = None,
) -> FeedbackResult:
    return FeedbackResult(
        artifact_path="/test.png",
        overall_score=score,
        issues=issues or [],
        criterion_scores=criteria or [],
    )


class TestAggregateScores:
    def test_empty_result(self) -> None:
        result = _make_result(score=7.0)
        agg = aggregate_feedback_scores(result)
        assert agg["overall_score"] == 7.0
        assert agg["total_issues"] == 0
        assert agg["critical"] == 0

    def test_with_issues(self) -> None:
        result = _make_result(
            score=4.0,
            issues=[
                FeedbackIssue(
                    severity=Severity.CRITICAL,
                    category=IssueCategory.SECURITY,
                    description="Secret exposed",
                ),
                FeedbackIssue(
                    severity=Severity.MAJOR,
                    category=IssueCategory.ACCURACY,
                    description="Wrong data",
                ),
                FeedbackIssue(
                    severity=Severity.MINOR,
                    category=IssueCategory.CLARITY,
                    description="Unclear",
                ),
            ],
        )
        agg = aggregate_feedback_scores(result)
        assert agg["total_issues"] == 3
        assert agg["critical"] == 1
        assert agg["major"] == 1
        assert agg["minor"] == 1
        assert agg["info"] == 0

    def test_weighted_score_from_criteria(self) -> None:
        result = _make_result(
            score=5.0,
            criteria=[
                CriterionScore(criterion_name="a", score=9.0, max_score=10.0),
                CriterionScore(criterion_name="b", score=7.0, max_score=10.0),
            ],
        )
        agg = aggregate_feedback_scores(result)
        assert agg["weighted_score"] == 8.0  # (9+7)/(10+10)*10


class TestFilterActionable:
    def test_minor_threshold(self) -> None:
        result = _make_result(
            issues=[
                FeedbackIssue(
                    severity=Severity.CRITICAL,
                    category=IssueCategory.SECURITY,
                    description="A",
                ),
                FeedbackIssue(
                    severity=Severity.INFO,
                    category=IssueCategory.OTHER,
                    description="B",
                ),
                FeedbackIssue(
                    severity=Severity.MINOR,
                    category=IssueCategory.CLARITY,
                    description="C",
                ),
            ],
        )
        actionable = filter_actionable_issues(result, min_severity=Severity.MINOR)
        assert len(actionable) == 2  # CRITICAL + MINOR, not INFO

    def test_critical_only(self) -> None:
        result = _make_result(
            issues=[
                FeedbackIssue(
                    severity=Severity.CRITICAL,
                    category=IssueCategory.SECURITY,
                    description="A",
                ),
                FeedbackIssue(
                    severity=Severity.MAJOR,
                    category=IssueCategory.ACCURACY,
                    description="B",
                ),
            ],
        )
        actionable = filter_actionable_issues(result, min_severity=Severity.CRITICAL)
        assert len(actionable) == 1


class TestAboveThreshold:
    def test_above(self) -> None:
        result = _make_result(score=8.0)
        assert above_score_threshold(result, min_score=5.0) is True

    def test_below(self) -> None:
        result = _make_result(score=2.0)
        assert above_score_threshold(result, min_score=5.0) is False

    def test_equal(self) -> None:
        result = _make_result(score=5.0)
        assert above_score_threshold(result, min_score=5.0) is True
