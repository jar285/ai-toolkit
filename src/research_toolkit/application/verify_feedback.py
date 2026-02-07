"""Verify Feedback use-case — Pass 2 web-grounded freshness check.

Loads a previous feedback run, calls the FeedbackGateway +
ResearchGateway (web search) for each recommendation, and
persists the verified result.
"""

from __future__ import annotations

import logging

from research_toolkit.domain.entities import FeedbackResult
from research_toolkit.domain.ports import (
    FeedbackGateway,
    FeedbackStoragePort,
    ResearchGateway,
)

logger = logging.getLogger("research_toolkit.application.verify_feedback")


class VerifyFeedbackUseCase:
    """Orchestrate Pass 2 — web-ground each recommendation."""

    def __init__(
        self,
        feedback_gateway: FeedbackGateway,
        feedback_storage: FeedbackStoragePort,
        search_gateway: ResearchGateway,
    ) -> None:
        self._gateway = feedback_gateway
        self._storage = feedback_storage
        self._search = search_gateway

    async def execute(
        self,
        run_id: str,
        *,
        project: str = "default",
        with_web: bool = True,
    ) -> FeedbackResult:
        logger.info("Verifying feedback run=%s with_web=%s", run_id, with_web)

        # Load the previous run
        result = self._storage.load_feedback_run(run_id)
        if result is None:
            raise ValueError(f"Feedback run not found: {run_id}")

        verifications = []
        for rec in result.recommendations:
            # Gather web evidence
            evidence: list[str] = []
            sources: list[str] = []
            if with_web:
                try:
                    search_results = await self._search.search(rec, max_results=3)
                    for sr in search_results:
                        sources.append(sr.get("url", ""))
                        evidence.append(f"{sr.get('title', '')}: " f"{sr.get('snippet', '')}")
                except Exception:
                    logger.warning(
                        "Web search failed for recommendation: %s",
                        rec[:80],
                    )

            # Ask the feedback gateway to verify
            vr = await self._gateway.verify_recommendation(
                rec,
                context=f"Artifact: {result.artifact_path}",
                web_evidence=evidence,
            )
            # Attach sources
            vr = vr.model_copy(update={"sources_checked": sources})
            verifications.append(vr)

        # Create updated result with Pass 2 data
        verified = result.model_copy(
            update={
                "pass_number": 2,
                "verifications": verifications,
            }
        )

        # Re-persist with verification data
        self._storage.save_feedback_run(project, verified)
        logger.info(
            "Verification complete: %d/%d recommendations still current",
            sum(1 for v in verifications if v.still_current),
            len(verifications),
        )

        return verified
