"""Summarize Feedback use-case — aggregate and report on a feedback run.

Loads a run + verification data, computes aggregate scores via
domain services, and returns a summary dict for CLI / JSON output.
"""

from __future__ import annotations

import logging
from typing import Any

from research_toolkit.domain.ports import FeedbackStoragePort
from research_toolkit.domain.services import (
    above_score_threshold,
    aggregate_feedback_scores,
    filter_actionable_issues,
)

logger = logging.getLogger("research_toolkit.application.summarize_feedback")


class SummarizeFeedbackUseCase:
    """Produce a summary report for a feedback run."""

    def __init__(self, feedback_storage: FeedbackStoragePort) -> None:
        self._storage = feedback_storage

    def execute(
        self,
        run_id: str,
        *,
        min_score: float = 3.5,
    ) -> dict[str, Any]:
        logger.info("Summarising feedback run=%s", run_id)

        result = self._storage.load_feedback_run(run_id)
        if result is None:
            raise ValueError(f"Feedback run not found: {run_id}")

        scores = aggregate_feedback_scores(result)
        actionable = filter_actionable_issues(result)
        passes = above_score_threshold(result, min_score=min_score)

        verification_summary: dict[str, Any] = {}
        if result.verifications:
            total = len(result.verifications)
            current = sum(1 for v in result.verifications if v.still_current)
            verification_summary = {
                "total_recommendations": total,
                "still_current": current,
                "outdated": total - current,
                "avg_confidence": round(
                    sum(v.confidence for v in result.verifications) / max(total, 1),
                    2,
                ),
            }

        return {
            "run_id": result.run_id,
            "artifact_path": result.artifact_path,
            "artifact_type": result.artifact_type.value,
            "rubric_name": result.rubric_name,
            "model_id": result.model_id,
            "pass_number": result.pass_number,
            "passes_threshold": passes,
            "min_score": min_score,
            **scores,
            "actionable_issues": len(actionable),
            "recommendations": result.recommendations,
            "verification": verification_summary,
            "patch_plan": result.patch_plan,
        }
