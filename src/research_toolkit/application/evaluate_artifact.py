"""Evaluate Artifact use-case — Pass 1 multimodal judge.

Reads an artifact from disk, selects a rubric, calls the
FeedbackGateway, and persists the raw + normalised output.
"""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

from research_toolkit.domain.entities import FeedbackResult
from research_toolkit.domain.ports import FeedbackGateway, FeedbackStoragePort
from research_toolkit.infrastructure.rubrics import BUILTIN_RUBRICS, get_rubric

logger = logging.getLogger("research_toolkit.application.evaluate_artifact")


class EvaluateArtifactUseCase:
    """Orchestrate Pass 1 — multimodal artifact evaluation."""

    def __init__(
        self,
        feedback_gateway: FeedbackGateway,
        feedback_storage: FeedbackStoragePort,
    ) -> None:
        self._gateway = feedback_gateway
        self._storage = feedback_storage

    async def execute(
        self,
        artifact_path: str,
        *,
        rubric_name: str = "general_quality",
        project: str = "default",
        model_id: str = "",
    ) -> FeedbackResult:
        logger.info(
            "Evaluating artifact=%s rubric=%s project=%s",
            artifact_path,
            rubric_name,
            project,
        )

        # Resolve artifact
        path = Path(artifact_path)
        if not path.exists():
            raise FileNotFoundError(f"Artifact not found: {artifact_path}")

        artifact_bytes = path.read_bytes()
        mime_type, _ = mimetypes.guess_type(str(path))
        mime_type = mime_type or "application/octet-stream"

        # Resolve rubric
        rubric = get_rubric(rubric_name)
        if rubric is None:
            available = ", ".join(BUILTIN_RUBRICS.keys())
            raise ValueError(f"Unknown rubric '{rubric_name}'. " f"Available: {available}")

        # Pass 1 — multimodal evaluation
        result = await self._gateway.evaluate(
            artifact_bytes,
            mime_type,
            rubric,
            artifact_path=str(path),
        )
        if model_id:
            result = result.model_copy(update={"model_id": model_id})

        # Persist
        run_dir = self._storage.save_feedback_run(project, result)
        logger.info("Feedback run %s persisted to %s", result.run_id, run_dir)

        return result
