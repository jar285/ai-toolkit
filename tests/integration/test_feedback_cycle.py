"""Integration tests for the feedback pipeline — eval → verify → persist.

Uses FallbackFeedbackAdapter (no API key needed) with real
FeedbackFileStorageAdapter for filesystem persistence.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from research_toolkit.application.evaluate_artifact import EvaluateArtifactUseCase
from research_toolkit.application.summarize_feedback import SummarizeFeedbackUseCase
from research_toolkit.application.verify_feedback import VerifyFeedbackUseCase
from research_toolkit.infrastructure.feedback_storage import FeedbackFileStorageAdapter
from research_toolkit.infrastructure.gemini_client import FallbackFeedbackAdapter


@pytest.fixture()
def feedback_storage(tmp_path: Path) -> FeedbackFileStorageAdapter:
    lib = tmp_path / "research_library"
    lib.mkdir()
    return FeedbackFileStorageAdapter(library_root=lib)


@pytest.fixture()
def test_artifact(tmp_path: Path) -> Path:
    """Create a simple test artifact."""
    artifact = tmp_path / "test_report.md"
    artifact.write_text("# Test Report\n\nThis is test content for evaluation.\n")
    return artifact


class TestFeedbackFullCycle:
    """End-to-end: eval → verify → summarize with real storage."""

    def test_eval_persist_summarize(
        self,
        feedback_storage: FeedbackFileStorageAdapter,
        test_artifact: Path,
    ) -> None:
        # Pass 1 — Evaluate
        gateway = FallbackFeedbackAdapter()
        eval_uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=feedback_storage,
        )
        result = asyncio.run(
            eval_uc.execute(str(test_artifact), rubric_name="general_quality", project="test")
        )
        assert result.run_id
        assert result.rubric_name == "general_quality"
        assert result.model_id == "fallback-heuristic"

        # Verify persistence
        loaded = feedback_storage.load_feedback_run(result.run_id)
        assert loaded is not None
        assert loaded.run_id == result.run_id
        assert loaded.overall_score == result.overall_score

        # Summarize
        sum_uc = SummarizeFeedbackUseCase(feedback_storage=feedback_storage)
        report = sum_uc.execute(result.run_id)
        assert report["run_id"] == result.run_id
        assert "weighted_score" in report
        assert "passes_threshold" in report

    def test_eval_verify_cycle(
        self,
        feedback_storage: FeedbackFileStorageAdapter,
        test_artifact: Path,
    ) -> None:
        # Evaluate
        gateway = FallbackFeedbackAdapter()
        eval_uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=feedback_storage,
        )
        result = asyncio.run(
            eval_uc.execute(str(test_artifact), rubric_name="general_quality", project="test")
        )

        # Verify (with mock search — no real web calls)
        search = AsyncMock()
        search.search.return_value = [
            {"title": "Evidence", "url": "https://example.com", "snippet": "Test evidence"},
        ]
        verify_uc = VerifyFeedbackUseCase(
            feedback_gateway=gateway,
            feedback_storage=feedback_storage,
            search_gateway=search,
        )
        verified = asyncio.run(verify_uc.execute(result.run_id, project="test"))
        assert verified.pass_number == 2
        assert len(verified.verifications) == len(result.recommendations)

    def test_storage_layout_completeness(
        self,
        feedback_storage: FeedbackFileStorageAdapter,
        test_artifact: Path,
    ) -> None:
        """Verify all expected files are written."""
        gateway = FallbackFeedbackAdapter()
        eval_uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=feedback_storage,
        )
        asyncio.run(
            eval_uc.execute(str(test_artifact), rubric_name="general_quality", project="test")
        )

        # Find the run directory
        run_dirs = list(feedback_storage._root.glob("*/*/feedback/*"))
        assert len(run_dirs) == 1
        run_dir = run_dirs[0]

        assert (run_dir / "input_manifest.json").exists()
        assert (run_dir / "raw_response.json").exists()
        assert (run_dir / "normalized_feedback.json").exists()
        assert (run_dir / "run_metadata.json").exists()

        # Validate JSON is valid
        for json_file in run_dir.glob("*.json"):
            data = json.loads(json_file.read_text())
            assert isinstance(data, (dict, list))

    def test_list_feedback_runs(
        self,
        feedback_storage: FeedbackFileStorageAdapter,
        test_artifact: Path,
    ) -> None:
        gateway = FallbackFeedbackAdapter()
        eval_uc = EvaluateArtifactUseCase(
            feedback_gateway=gateway,
            feedback_storage=feedback_storage,
        )
        # Create two runs
        asyncio.run(
            eval_uc.execute(str(test_artifact), rubric_name="general_quality", project="proj_a")
        )
        asyncio.run(
            eval_uc.execute(str(test_artifact), rubric_name="code_output", project="proj_b")
        )

        all_runs = feedback_storage.list_feedback_runs()
        assert len(all_runs) == 2

        proj_a_runs = feedback_storage.list_feedback_runs(project="proj_a")
        assert len(proj_a_runs) == 1
