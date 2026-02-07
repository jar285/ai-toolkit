"""CLI tests for feedback commands."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from typer.testing import CliRunner

from research_toolkit.domain.entities import (
    CriterionScore,
    FeedbackIssue,
    FeedbackResult,
    IssueCategory,
    Severity,
)
from research_toolkit.interfaces.cli.app import app

runner = CliRunner()


def _mock_settings(tmp_path: Path) -> MagicMock:
    s = MagicMock()
    s.research_library_root = str(tmp_path)
    s.research_log_level = "WARNING"
    s.openai_api_key = ""
    s.serper_api_key = ""
    s.gemini_api_key = ""
    s.research_use_sqlite = False
    s.gemini_feedback_model = "gemini-2.0-flash"
    s.gemini_feedback_enable_web_verify = True
    s.gemini_feedback_min_score = 3.5
    s.gemini_feedback_fail_on_critical = True
    return s


def _sample_result() -> FeedbackResult:
    return FeedbackResult(
        run_id="cli_test_run_001",
        artifact_path="/test.png",
        rubric_name="general_quality",
        model_id="fallback-heuristic",
        overall_score=7.0,
        criterion_scores=[
            CriterionScore(criterion_name="accuracy", score=7.0, max_score=10.0),
        ],
        issues=[
            FeedbackIssue(
                severity=Severity.MINOR,
                category=IssueCategory.CLARITY,
                description="Test issue",
            ),
        ],
        recommendations=["Test recommendation"],
    )


class TestFeedbackEvalCommand:
    def test_eval_success(self, tmp_path: Path) -> None:
        artifact = tmp_path / "test.txt"
        artifact.write_text("test content")

        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)

            with patch(
                "research_toolkit.application.evaluate_artifact." "EvaluateArtifactUseCase.execute",
                new_callable=AsyncMock,
            ) as mock_exec:
                mock_exec.return_value = _sample_result()
                result = runner.invoke(
                    app, ["feedback", "eval", str(artifact), "--rubric", "general_quality"]
                )
                assert result.exit_code == 0
                assert "cli_test_run_001" in result.output

    def test_eval_file_not_found(self, tmp_path: Path) -> None:
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)
            result = runner.invoke(app, ["feedback", "eval", "/nonexistent/file.png"])
            assert result.exit_code == 1

    def test_eval_json_output(self, tmp_path: Path) -> None:
        artifact = tmp_path / "test.txt"
        artifact.write_text("test content")

        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)

            with patch(
                "research_toolkit.application.evaluate_artifact." "EvaluateArtifactUseCase.execute",
                new_callable=AsyncMock,
            ) as mock_exec:
                mock_exec.return_value = _sample_result()
                result = runner.invoke(app, ["feedback", "eval", str(artifact), "--json"])
                assert result.exit_code == 0
                data = json.loads(result.output)
                assert data["run_id"] == "cli_test_run_001"


class TestFeedbackSummarizeCommand:
    def test_summarize_not_found(self, tmp_path: Path) -> None:
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)
            result = runner.invoke(app, ["feedback", "summarize", "nonexistent_id"])
            assert result.exit_code == 1


class TestFeedbackDoctorCommand:
    def test_doctor_output(self, tmp_path: Path) -> None:
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)
            result = runner.invoke(app, ["feedback", "doctor"])
            assert result.exit_code == 0

    def test_doctor_json(self, tmp_path: Path) -> None:
        with patch("research_toolkit.interfaces.cli.app._build_settings") as mock_settings:
            mock_settings.return_value = _mock_settings(tmp_path)
            result = runner.invoke(app, ["feedback", "doctor", "--json"])
            assert result.exit_code == 0
            data = json.loads(result.output)
            assert "status" in data
            assert "checks" in data


class TestFeedbackHelpCommand:
    def test_help_output(self) -> None:
        result = runner.invoke(app, ["feedback", "help"])
        assert result.exit_code == 0
        assert "eval" in result.output.lower()
        assert "verify" in result.output.lower()
        assert "rubric" in result.output.lower()
