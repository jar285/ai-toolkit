"""Domain ports — abstract interfaces that outer layers must implement.

These define the *contracts* that infrastructure adapters fulfil.
The domain and application layers depend ONLY on these abstractions,
never on concrete implementations (Dependency Inversion Principle).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from research_toolkit.domain.entities import (
    Citation,
    FeedbackResult,
    Manifest,
    ResearchItem,
    Rubric,
    VerificationResult,
)

# ---------------------------------------------------------------------------
# Research / Search Gateway
# ---------------------------------------------------------------------------


class ResearchGateway(ABC):
    """Port for performing web-based research queries."""

    @abstractmethod
    async def search(self, query: str, *, max_results: int = 10) -> list[dict[str, Any]]:
        """Return raw search results (title, url, snippet) for *query*."""

    @abstractmethod
    async def fetch_content(self, url: str) -> str:
        """Fetch the textual content of a single URL."""


# ---------------------------------------------------------------------------
# Summarisation / AI Gateway
# ---------------------------------------------------------------------------


class SummarisationGateway(ABC):
    """Port for AI-powered summarisation and scoring."""

    @abstractmethod
    async def summarise(self, text: str, *, query_context: str = "") -> str:
        """Return a concise summary of *text*."""

    @abstractmethod
    async def score_confidence(self, text: str, *, query_context: str = "") -> float:
        """Return a confidence score in [0.0, 1.0] for relevance/authority."""


# ---------------------------------------------------------------------------
# Storage Port
# ---------------------------------------------------------------------------


class StoragePort(ABC):
    """Port for persisting and retrieving research artefacts on disk."""

    @abstractmethod
    def save_item(self, item: ResearchItem) -> None:
        """Persist a single research item (source, note, citation files)."""

    @abstractmethod
    def load_item(self, item_id: str, project: str) -> ResearchItem | None:
        """Load a research item by ID within a project."""

    @abstractmethod
    def list_items(self, project: str) -> list[ResearchItem]:
        """List all items for a project."""

    @abstractmethod
    def save_citation(self, citation: Citation) -> None:
        """Persist a citation."""

    @abstractmethod
    def load_citation(self, citation_id: str) -> Citation | None:
        """Load a citation by ID (searches all projects)."""

    @abstractmethod
    def save_manifest(self, manifest: Manifest) -> None:
        """Write a manifest.json for a research run."""

    @abstractmethod
    def save_index(self, project: str, entries: list[dict[str, Any]]) -> None:
        """Write / overwrite the index.json for a project date folder."""

    @abstractmethod
    def load_index(self, project: str) -> list[dict[str, Any]]:
        """Load the merged index entries across all dates for a project."""

    @abstractmethod
    def list_projects(self) -> list[str]:
        """Return names of all projects in the research library."""


# ---------------------------------------------------------------------------
# Index Port (optional SQLite acceleration)
# ---------------------------------------------------------------------------


class IndexPort(ABC):
    """Port for an indexed / searchable research catalogue."""

    @abstractmethod
    def upsert(self, entries: list[dict[str, Any]]) -> None:
        """Insert or update index entries."""

    @abstractmethod
    def search(self, query: str, *, project: str | None = None) -> list[dict[str, Any]]:
        """Full-text or keyword search across stored entries."""

    @abstractmethod
    def rebuild(self, all_entries: list[dict[str, Any]]) -> None:
        """Drop and rebuild the entire index from *all_entries*."""

    @abstractmethod
    def get_by_id(self, item_id: str) -> dict[str, Any] | None:
        """Retrieve a single entry by item_id."""


# ---------------------------------------------------------------------------
# Feedback Gateway
# ---------------------------------------------------------------------------


class FeedbackGateway(ABC):
    """Port for multimodal artifact evaluation (Gemini or fallback)."""

    @abstractmethod
    async def evaluate(
        self,
        artifact_bytes: bytes,
        mime_type: str,
        rubric: Rubric,
        *,
        artifact_path: str = "",
    ) -> FeedbackResult:
        """Pass 1 — Evaluate an artifact against a rubric.

        Returns a schema-locked FeedbackResult with scores, issues,
        and recommendations.
        """

    @abstractmethod
    async def verify_recommendation(
        self,
        recommendation: str,
        *,
        context: str = "",
        web_evidence: list[str] | None = None,
    ) -> VerificationResult:
        """Pass 2 — Web-ground a single recommendation.

        Checks whether a recommendation is still current and aligned
        with latest standards/practices.
        """


# ---------------------------------------------------------------------------
# Feedback Storage Port
# ---------------------------------------------------------------------------


class FeedbackStoragePort(ABC):
    """Port for persisting and retrieving feedback runs."""

    @abstractmethod
    def save_feedback_run(
        self,
        project: str,
        result: FeedbackResult,
    ) -> Path:
        """Persist all feedback artifacts and return the run directory."""

    @abstractmethod
    def load_feedback_run(self, run_id: str) -> FeedbackResult | None:
        """Load a feedback result by run_id (searches all projects)."""

    @abstractmethod
    def list_feedback_runs(
        self,
        project: str | None = None,
    ) -> list[dict[str, Any]]:
        """List feedback runs, optionally filtered by project."""
