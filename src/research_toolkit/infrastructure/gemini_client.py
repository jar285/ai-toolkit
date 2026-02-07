"""Gemini multimodal feedback adapter — implements FeedbackGateway.

Uses the Google Generative AI SDK for multimodal evaluation (images,
PDFs, documents) and structured JSON feedback.

Falls back to ``FallbackFeedbackAdapter`` when no Gemini API key
is available.
"""

from __future__ import annotations

import json
import logging

from tenacity import retry, stop_after_attempt, wait_exponential

from research_toolkit.domain.entities import (
    ArtifactType,
    CriterionScore,
    FeedbackIssue,
    FeedbackResult,
    IssueCategory,
    Rubric,
    Severity,
    VerificationResult,
)
from research_toolkit.domain.ports import FeedbackGateway

logger = logging.getLogger("research_toolkit.infrastructure.gemini_client")

# Mime type → ArtifactType mapping
_MIME_MAP: dict[str, ArtifactType] = {
    "image/png": ArtifactType.IMAGE,
    "image/jpeg": ArtifactType.IMAGE,
    "image/webp": ArtifactType.IMAGE,
    "image/gif": ArtifactType.IMAGE,
    "application/pdf": ArtifactType.PDF,
    "text/plain": ArtifactType.DOCUMENT,
    "text/html": ArtifactType.DOCUMENT,
    "text/markdown": ArtifactType.DOCUMENT,
    "application/json": ArtifactType.CODE,
}


def _detect_artifact_type(mime_type: str) -> ArtifactType:
    """Map MIME type to our ArtifactType enum."""
    return _MIME_MAP.get(mime_type, ArtifactType.UNKNOWN)


def _build_eval_prompt(rubric: Rubric) -> str:
    """Build the system prompt for Pass 1 evaluation."""
    criteria_lines = ""
    for c in rubric.criteria:
        criteria_lines += (
            f"  - {c.name} (weight {c.weight}, max {c.max_score}): " f"{c.description}\n"
        )
    return (
        "You are an expert artifact evaluator. Assess the provided artifact "
        "using the rubric below. Return ONLY valid JSON matching this schema "
        "(no markdown fences, no commentary):\n\n"
        "{\n"
        '  "overall_score": <float 0-10>,\n'
        '  "criterion_scores": [\n'
        '    {"criterion_name": "<name>", "score": <float>, '
        '"max_score": <float>, "rationale": "<why>"}\n'
        "  ],\n"
        '  "issues": [\n'
        '    {"severity": "critical|major|minor|info", '
        '"category": "<category>", "description": "<what>", '
        '"suggestion": "<fix>", "location": "<where>"}\n'
        "  ],\n"
        '  "recommendations": ["<actionable step>", ...],\n'
        '  "patch_plan": "<markdown summary of fixes>"\n'
        "}\n\n"
        f"Rubric: {rubric.name}\n"
        f"Description: {rubric.description}\n"
        f"Criteria:\n{criteria_lines}"
    )


def _parse_feedback_json(
    raw: str,
    rubric: Rubric,
    artifact_path: str,
    model_id: str,
) -> FeedbackResult:
    """Parse model JSON output into a FeedbackResult."""
    # Strip markdown fences if the model wraps anyway
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
    if cleaned.endswith("```"):
        cleaned = cleaned.rsplit("```", 1)[0]
    cleaned = cleaned.strip()

    data = json.loads(cleaned)

    criterion_scores = [
        CriterionScore(
            criterion_name=cs.get("criterion_name", ""),
            score=float(cs.get("score", 0)),
            max_score=float(cs.get("max_score", 10)),
            rationale=cs.get("rationale", ""),
        )
        for cs in data.get("criterion_scores", [])
    ]

    issues = [
        FeedbackIssue(
            severity=Severity(iss.get("severity", "info")),
            category=IssueCategory(iss.get("category", "other")),
            description=iss.get("description", ""),
            suggestion=iss.get("suggestion", ""),
            location=iss.get("location", ""),
        )
        for iss in data.get("issues", [])
    ]

    return FeedbackResult(
        artifact_path=artifact_path,
        artifact_type=ArtifactType.UNKNOWN,
        rubric_name=rubric.name,
        model_id=model_id,
        pass_number=1,
        overall_score=float(data.get("overall_score", 0)),
        criterion_scores=criterion_scores,
        issues=issues,
        recommendations=data.get("recommendations", []),
        patch_plan=data.get("patch_plan", ""),
        raw_model_response=raw,
    )


class GeminiFeedbackAdapter(FeedbackGateway):
    """Multimodal feedback via Google Gemini API."""

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash") -> None:
        self._api_key = api_key
        self._model = model

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=15),
        reraise=True,
    )
    async def evaluate(
        self,
        artifact_bytes: bytes,
        mime_type: str,
        rubric: Rubric,
        *,
        artifact_path: str = "",
    ) -> FeedbackResult:
        import google.generativeai as genai

        genai.configure(api_key=self._api_key)
        model = genai.GenerativeModel(self._model)

        prompt = _build_eval_prompt(rubric)
        artifact_type = _detect_artifact_type(mime_type)

        # Build multimodal content parts
        parts: list = [prompt]
        if artifact_bytes:
            parts.append({"mime_type": mime_type, "data": artifact_bytes})

        logger.info(
            "Gemini eval: model=%s rubric=%s artifact=%s (%s)",
            self._model,
            rubric.name,
            artifact_path,
            mime_type,
        )
        response = await model.generate_content_async(
            parts,
            generation_config={"temperature": 0.2, "max_output_tokens": 4096},
        )

        raw = response.text or "{}"
        result = _parse_feedback_json(raw, rubric, artifact_path, self._model)
        result = result.model_copy(update={"artifact_type": artifact_type})
        return result

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=15),
        reraise=True,
    )
    async def verify_recommendation(
        self,
        recommendation: str,
        *,
        context: str = "",
        web_evidence: list[str] | None = None,
    ) -> VerificationResult:
        import google.generativeai as genai

        genai.configure(api_key=self._api_key)
        model = genai.GenerativeModel(self._model)

        evidence_text = "\n".join(web_evidence or [])
        prompt = (
            "You are a fact-checker. Given this recommendation and web evidence, "
            "determine if the recommendation is still current and valid.\n\n"
            f"Recommendation: {recommendation}\n"
            f"Context: {context}\n"
            f"Web evidence:\n{evidence_text}\n\n"
            "Return ONLY valid JSON (no markdown fences):\n"
            "{\n"
            '  "still_current": true/false,\n'
            '  "confidence": <float 0-1>,\n'
            '  "notes": "<explanation>"\n'
            "}"
        )

        response = await model.generate_content_async(
            prompt,
            generation_config={"temperature": 0.1, "max_output_tokens": 1024},
        )
        raw = (response.text or "{}").strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]

        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError:
            data = {}

        return VerificationResult(
            recommendation=recommendation,
            web_evidence=web_evidence or [],
            still_current=data.get("still_current", True),
            confidence=float(data.get("confidence", 0.5)),
            notes=data.get("notes", ""),
        )


class FallbackFeedbackAdapter(FeedbackGateway):
    """Heuristic fallback when no Gemini API key is configured.

    Performs basic file-size, type, and structure checks.
    """

    async def evaluate(
        self,
        artifact_bytes: bytes,
        mime_type: str,
        rubric: Rubric,
        *,
        artifact_path: str = "",
    ) -> FeedbackResult:
        artifact_type = _detect_artifact_type(mime_type)
        issues: list[FeedbackIssue] = []
        score = 5.0  # baseline

        # Basic heuristics
        size_kb = len(artifact_bytes) / 1024
        if size_kb < 1:
            issues.append(
                FeedbackIssue(
                    severity=Severity.MAJOR,
                    category=IssueCategory.COMPLETENESS,
                    description="Artifact is very small (< 1 KB), may be empty or truncated.",
                    suggestion="Verify the artifact was generated completely.",
                )
            )
            score -= 2.0
        elif size_kb > 10_000:
            issues.append(
                FeedbackIssue(
                    severity=Severity.MINOR,
                    category=IssueCategory.PERFORMANCE,
                    description=f"Large artifact ({size_kb:.0f} KB) may impact performance.",
                    suggestion="Consider optimising or compressing the artifact.",
                )
            )
            score -= 0.5

        if artifact_type == ArtifactType.UNKNOWN:
            issues.append(
                FeedbackIssue(
                    severity=Severity.INFO,
                    category=IssueCategory.OTHER,
                    description=f"Unrecognised MIME type: {mime_type}",
                    suggestion="Ensure the artifact format is supported.",
                )
            )
            score -= 0.5

        # Generate basic criterion scores from rubric
        criterion_scores = [
            CriterionScore(
                criterion_name=c.name,
                score=score,
                max_score=c.max_score,
                rationale="Heuristic fallback — no AI evaluation available.",
            )
            for c in rubric.criteria
        ]

        return FeedbackResult(
            artifact_path=artifact_path,
            artifact_type=artifact_type,
            rubric_name=rubric.name,
            model_id="fallback-heuristic",
            pass_number=1,
            overall_score=max(0.0, min(10.0, score)),
            criterion_scores=criterion_scores,
            issues=issues,
            recommendations=[
                "Configure GEMINI_API_KEY for full multimodal evaluation.",
            ],
            raw_model_response="(fallback heuristic — no model call)",
        )

    async def verify_recommendation(
        self,
        recommendation: str,
        *,
        context: str = "",
        web_evidence: list[str] | None = None,
    ) -> VerificationResult:
        return VerificationResult(
            recommendation=recommendation,
            web_evidence=web_evidence or [],
            still_current=True,
            confidence=0.3,
            notes="Fallback: no AI verification performed. "
            "Configure GEMINI_API_KEY for web-grounded verification.",
        )
