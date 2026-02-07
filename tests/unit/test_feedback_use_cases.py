"""Unit tests for feedback use-cases (mocked ports)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from research_toolkit.application.doctor_feedback import DoctorFeedbackUseCase
from research_toolkit.application.evaluate_artifact import EvaluateArtifactUseCase
from research_toolkit.application.summarize_feedback import SummarizeFeedbackUseCase
from research_toolkit.application.verify_feedback import VerifyFeedbackUseCase
from research_toolkit.domain.entities import (
    CriterionScore,
    FeedbackIssue,
    FeedbackResult,
    IssueCategory,
    Severity,
    VerificationResult,
)


def _sample_result(run_id: str = "test_run_001") -> FeedbackResult:
    return FeedbackResult(
        run_id=run_id,
        artifact_path="/test.png",
        rubric_name="general_quality",
        model_id="gemini-2.0-flash",
        overall_score=7.5,
        criterion_scores=[
            CriterionScore(criterion_name="accuracy", score=8.0, max_score=10.0),
            CriterionScore(criterion_name="clarity", score=7.0, max_score=10.0),
        ],
        issues=[
            FeedbackIssue(
                severity=Severity.MINOR,
                category=IssueCategory.CLARITY,
                description="Unclear labels",
                suggestion="Add descriptive labels",
            ),
        ],
        recommendations=["Add ARIA labels", "Increase contrast ratio"],
    )


class TestEvaluateArtifactUseCase:
    def test_full_pipeline(self, tmp_path: Path) -> None:
        # Create a test artifact
        artifact = tmp_path / "test_image.png"
        artifact.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        gateway = AsyncMock()
        gateway.evaluate.return_value = _sample_result()

        storage = MagicMock()
        storage.save_feedback_run.return_value = tmp_path / "feedback" / "test_run_001"

        uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=storage,
        )
        result = asyncio.run(uc.execute(str(artifact), rubric_name="general_quality"))

        assert result.overall_score == 7.5
        assert len(result.issues) == 1
        gateway.evaluate.assert_called_once()
        storage.save_feedback_run.assert_called_once()

    def test_file_not_found(self, tmp_path: Path) -> None:
        gateway = AsyncMock()
        storage = MagicMock()

        uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=storage,
        )
        import pytest

        with pytest.raises(FileNotFoundError):
            asyncio.run(uc.execute("/nonexistent/file.png"))

    def test_unknown_rubric(self, tmp_path: Path) -> None:
        artifact = tmp_path / "test.txt"
        artifact.write_text("hello")

        gateway = AsyncMock()
        storage = MagicMock()

        uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=storage,
        )
        import pytest

        with pytest.raises(ValueError, match="Unknown rubric"):
            asyncio.run(uc.execute(str(artifact), rubric_name="nonexistent"))


class TestVerifyFeedbackUseCase:
    def test_verify_with_web(self) -> None:
        original = _sample_result()
        fb_storage = MagicMock()
        fb_storage.load_feedback_run.return_value = original

        gateway = AsyncMock()
        gateway.verify_recommendation.return_value = VerificationResult(
            recommendation="test",
            still_current=True,
            confidence=0.9,
        )

        search = AsyncMock()
        search.search.return_value = [
            {"title": "Evidence", "url": "https://example.com", "snippet": "Supporting evidence"},
        ]

        uc = VerifyFeedbackUseCase(
            feedback_gateway=gateway,
            feedback_storage=fb_storage,
            search_gateway=search,
        )
        result = asyncio.run(uc.execute("test_run_001"))

        assert result.pass_number == 2
        assert len(result.verifications) == 2  # 2 recommendations
        fb_storage.save_feedback_run.assert_called_once()

    def test_run_not_found(self) -> None:
        fb_storage = MagicMock()
        fb_storage.load_feedback_run.return_value = None

        uc = VerifyFeedbackUseCase(
            feedback_gateway=AsyncMock(),
            feedback_storage=fb_storage,
            search_gateway=AsyncMock(),
        )
        import pytest

        with pytest.raises(ValueError, match="not found"):
            asyncio.run(uc.execute("nonexistent"))


class TestSummarizeFeedbackUseCase:
    def test_summarize(self) -> None:
        fb_storage = MagicMock()
        fb_storage.load_feedback_run.return_value = _sample_result()

        uc = SummarizeFeedbackUseCase(feedback_storage=fb_storage)
        report = uc.execute("test_run_001")

        assert report["run_id"] == "test_run_001"
        assert report["weighted_score"] == 7.5  # (8+7)/(10+10)*10
        assert report["passes_threshold"] is True
        assert report["total_issues"] == 1

    def test_run_not_found(self) -> None:
        fb_storage = MagicMock()
        fb_storage.load_feedback_run.return_value = None

        uc = SummarizeFeedbackUseCase(feedback_storage=fb_storage)
        import pytest

        with pytest.raises(ValueError, match="not found"):
            uc.execute("nonexistent")


class TestDoctorFeedbackUseCase:
    def test_healthy(self, tmp_path: Path) -> None:
        settings = MagicMock()
        settings.has_gemini.return_value = False
        settings.gemini_feedback_model = "gemini-2.0-flash"
        settings.research_library_root = str(tmp_path)
        settings.gemini_feedback_enable_web_verify = True

        uc = DoctorFeedbackUseCase(settings=settings)
        report = uc.execute()

        assert report["status"] == "healthy"
        assert len(report["checks"]) >= 4

    def test_unwritable_storage(self) -> None:
        settings = MagicMock()
        settings.has_gemini.return_value = False
        settings.gemini_feedback_model = "gemini-2.0-flash"
        settings.research_library_root = "/nonexistent/readonly/path"
        settings.gemini_feedback_enable_web_verify = True

        uc = DoctorFeedbackUseCase(settings=settings)
        report = uc.execute()

        storage_check = next(c for c in report["checks"] if c["name"] == "storage_writable")
        assert storage_check["status"] == "error"
