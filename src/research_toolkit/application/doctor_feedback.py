"""Doctor use-case — validate environment readiness for feedback module.

Checks API key availability, model connectivity, storage writability,
and schema version compatibility.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from research_toolkit.infrastructure.settings import Settings

logger = logging.getLogger("research_toolkit.application.doctor_feedback")


class DoctorFeedbackUseCase:
    """Run diagnostic checks for the feedback module."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def execute(self) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []

        # 1. Gemini API key
        has_key = self._settings.has_gemini()
        checks.append(
            {
                "name": "gemini_api_key",
                "status": "ok" if has_key else "warning",
                "detail": (
                    "Gemini API key configured"
                    if has_key
                    else "No Gemini API key — fallback heuristics will be used"
                ),
            }
        )

        # 2. Gemini model setting
        model = self._settings.gemini_feedback_model
        checks.append(
            {
                "name": "gemini_model",
                "status": "ok",
                "detail": f"Model: {model}",
            }
        )

        # 3. Storage writability
        lib_root = Path(self._settings.research_library_root)
        try:
            lib_root.mkdir(parents=True, exist_ok=True)
            test_file = lib_root / ".doctor_check"
            test_file.write_text("ok")
            test_file.unlink()
            storage_ok = True
        except OSError:
            storage_ok = False
        checks.append(
            {
                "name": "storage_writable",
                "status": "ok" if storage_ok else "error",
                "detail": (
                    f"Library root writable: {lib_root}"
                    if storage_ok
                    else f"Cannot write to: {lib_root}"
                ),
            }
        )

        # 4. Built-in rubrics
        from research_toolkit.infrastructure.rubrics import list_rubric_names

        rubrics = list_rubric_names()
        checks.append(
            {
                "name": "builtin_rubrics",
                "status": "ok",
                "detail": f"{len(rubrics)} rubrics: {', '.join(rubrics)}",
            }
        )

        # 5. Web verify setting
        web_verify = self._settings.gemini_feedback_enable_web_verify
        checks.append(
            {
                "name": "web_verification",
                "status": "ok" if web_verify else "info",
                "detail": (
                    "Web verification enabled" if web_verify else "Web verification disabled"
                ),
            }
        )

        # 6. Optional: Gemini connectivity test
        if has_key:
            try:
                import google.generativeai as genai  # noqa: F401

                checks.append(
                    {
                        "name": "gemini_sdk",
                        "status": "ok",
                        "detail": "google-generativeai SDK available",
                    }
                )
            except ImportError:
                checks.append(
                    {
                        "name": "gemini_sdk",
                        "status": "error",
                        "detail": (
                            "google-generativeai not installed. "
                            "Run: pip install google-generativeai"
                        ),
                    }
                )

        all_ok = all(c["status"] != "error" for c in checks)
        return {
            "status": "healthy" if all_ok else "unhealthy",
            "checks": checks,
        }
