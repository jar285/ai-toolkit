"""Unit tests for feedback domain entities — schema validation and serialisation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from research_toolkit.domain.entities import (
    ArtifactType,
    CriterionScore,
    FeedbackIssue,
    FeedbackResult,
    IssueCategory,
    Rubric,
    RubricCriterion,
    Severity,
    VerificationResult,
)


class TestFeedbackIssue:
    def test_create_minimal(self) -> None:
        issue = FeedbackIssue(
            severity=Severity.MAJOR,
            category=IssueCategory.ACCURACY,
            description="Inaccurate data",
        )
        assert issue.severity == Severity.MAJOR
        assert issue.category == IssueCategory.ACCURACY
        assert issue.issue_id  # auto-generated

    def test_frozen(self) -> None:
        issue = FeedbackIssue(
            severity=Severity.MINOR,
            category=IssueCategory.CLARITY,
            description="Unclear text",
        )
        with pytest.raises(ValidationError):
            issue.severity = Severity.CRITICAL  # type: ignore[misc]


class TestRubric:
    def test_create_with_criteria(self) -> None:
        rubric = Rubric(
            name="test_rubric",
            description="A test rubric",
            criteria=[
                RubricCriterion(name="accuracy", description="Is it accurate?", weight=2.0),
                RubricCriterion(name="clarity", description="Is it clear?", weight=1.0),
            ],
        )
        assert rubric.name == "test_rubric"
        assert len(rubric.criteria) == 2
        assert rubric.criteria[0].weight == 2.0


class TestCriterionScore:
    def test_create(self) -> None:
        cs = CriterionScore(criterion_name="accuracy", score=8.5, max_score=10.0)
        assert cs.score == 8.5

    def test_score_non_negative(self) -> None:
        with pytest.raises(ValidationError):
            CriterionScore(criterion_name="x", score=-1.0)


class TestVerificationResult:
    def test_create(self) -> None:
        vr = VerificationResult(
            recommendation="Use HTTPS",
            still_current=True,
            confidence=0.9,
        )
        assert vr.still_current is True
        assert vr.confidence == 0.9

    def test_confidence_bounds(self) -> None:
        with pytest.raises(ValidationError):
            VerificationResult(recommendation="x", confidence=1.5)


class TestFeedbackResult:
    def test_create_minimal(self) -> None:
        result = FeedbackResult(artifact_path="/test.png")
        assert result.run_id
        assert result.overall_score == 0.0
        assert result.pass_number == 1

    def test_critical_count(self) -> None:
        result = FeedbackResult(
            artifact_path="/test.png",
            issues=[
                FeedbackIssue(
                    severity=Severity.CRITICAL,
                    category=IssueCategory.SECURITY,
                    description="Exposed secret",
                ),
                FeedbackIssue(
                    severity=Severity.MINOR,
                    category=IssueCategory.CLARITY,
                    description="Unclear label",
                ),
                FeedbackIssue(
                    severity=Severity.CRITICAL,
                    category=IssueCategory.ACCURACY,
                    description="Wrong data",
                ),
            ],
        )
        assert result.critical_count() == 2

    def test_weighted_score_from_criteria(self) -> None:
        result = FeedbackResult(
            artifact_path="/test.png",
            overall_score=5.0,
            criterion_scores=[
                CriterionScore(criterion_name="a", score=8.0, max_score=10.0),
                CriterionScore(criterion_name="b", score=6.0, max_score=10.0),
            ],
        )
        # (8 + 6) / (10 + 10) * 10 = 7.0
        assert result.weighted_score() == 7.0

    def test_weighted_score_fallback(self) -> None:
        result = FeedbackResult(artifact_path="/test.png", overall_score=6.5)
        assert result.weighted_score() == 6.5

    def test_serialisation_roundtrip(self) -> None:
        result = FeedbackResult(
            artifact_path="/test.png",
            artifact_type=ArtifactType.IMAGE,
            rubric_name="ui_design",
            overall_score=7.5,
            issues=[
                FeedbackIssue(
                    severity=Severity.MINOR,
                    category=IssueCategory.DESIGN,
                    description="Spacing inconsistent",
                ),
            ],
            recommendations=["Increase padding"],
        )
        json_str = result.model_dump_json()
        reloaded = FeedbackResult.model_validate_json(json_str)
        assert reloaded.run_id == result.run_id
        assert reloaded.overall_score == 7.5
        assert len(reloaded.issues) == 1

    def test_overall_score_bounds(self) -> None:
        with pytest.raises(ValidationError):
            FeedbackResult(artifact_path="/test.png", overall_score=11.0)
