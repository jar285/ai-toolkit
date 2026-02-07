"""Feedback storage adapter — persists feedback runs to filesystem.

Layout
------
research_library/
  {project}/
    {YYYY-MM-DD}/
      feedback/
        {run_id}/
          input_manifest.json    ← artifact metadata + rubric used
          raw_response.json      ← raw model output
          normalized_feedback.json ← schema-validated FeedbackResult
          verifications.json     ← Pass 2 web-grounding results
          run_metadata.json      ← timing, model, status
          patch_plan.md          ← actionable fix summary
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from research_toolkit.domain.entities import FeedbackResult
from research_toolkit.domain.ports import FeedbackStoragePort

logger = logging.getLogger("research_toolkit.infrastructure.feedback_storage")


class FeedbackFileStorageAdapter(FeedbackStoragePort):
    """Persist feedback evaluation runs to the local filesystem."""

    def __init__(self, library_root: Path) -> None:
        self._root = library_root

    def _ensure(self, path: Path) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_feedback_run(
        self,
        project: str,
        result: FeedbackResult,
    ) -> Path:
        """Persist all feedback artifacts and return the run directory."""
        dt = result.timestamp or datetime.now(UTC)
        date_str = dt.strftime("%Y-%m-%d")
        run_dir = self._root / project / date_str / "feedback" / result.run_id
        self._ensure(run_dir)

        # 1. input_manifest.json
        manifest = {
            "run_id": result.run_id,
            "artifact_path": result.artifact_path,
            "artifact_type": result.artifact_type.value,
            "rubric_name": result.rubric_name,
            "model_id": result.model_id,
            "timestamp": dt.isoformat(),
            "pass_number": result.pass_number,
        }
        (run_dir / "input_manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )

        # 2. raw_response.json
        (run_dir / "raw_response.json").write_text(
            json.dumps({"raw": result.raw_model_response}, indent=2),
            encoding="utf-8",
        )

        # 3. normalized_feedback.json (full schema-validated output)
        (run_dir / "normalized_feedback.json").write_text(
            result.model_dump_json(indent=2), encoding="utf-8"
        )

        # 4. verifications.json (Pass 2 results)
        if result.verifications:
            verif_data = [v.model_dump(mode="json") for v in result.verifications]
            (run_dir / "verifications.json").write_text(
                json.dumps(verif_data, indent=2, default=str),
                encoding="utf-8",
            )

        # 5. run_metadata.json
        from research_toolkit.domain.services import aggregate_feedback_scores

        meta = {
            "run_id": result.run_id,
            "project": project,
            "status": "complete",
            "pass_number": result.pass_number,
            "model_id": result.model_id,
            "timestamp": dt.isoformat(),
            **aggregate_feedback_scores(result),
        }
        (run_dir / "run_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        # 6. patch_plan.md
        if result.patch_plan:
            (run_dir / "patch_plan.md").write_text(
                f"# Patch Plan — {result.run_id}\n\n{result.patch_plan}\n",
                encoding="utf-8",
            )

        logger.info("Saved feedback run %s to %s", result.run_id, run_dir)
        return run_dir

    def load_feedback_run(self, run_id: str) -> FeedbackResult | None:
        """Load a feedback result by run_id (searches all projects)."""
        for fb_file in self._root.glob("*/*/feedback/*/normalized_feedback.json"):
            if fb_file.parent.name == run_id:
                data = json.loads(fb_file.read_text(encoding="utf-8"))
                return FeedbackResult.model_validate(data)
        return None

    def list_feedback_runs(
        self,
        project: str | None = None,
    ) -> list[dict[str, Any]]:
        """List feedback runs, optionally filtered by project."""
        runs: list[dict[str, Any]] = []
        pattern = "*/*/feedback/*/run_metadata.json"
        if project:
            pattern = f"{project}/*/feedback/*/run_metadata.json"
        for meta_file in sorted(self._root.glob(pattern), reverse=True):
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                runs.append(data)
            except (json.JSONDecodeError, OSError):
                logger.warning("Corrupt metadata: %s", meta_file)
        return runs
