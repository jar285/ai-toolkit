"""Domain entities — the core data structures of the research toolkit.

These are pure data objects with no dependencies on infrastructure.
They represent the fundamental concepts of the research domain.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class SourceType(StrEnum):
    """Classification of where a research item originated."""

    WEB_ARTICLE = "web_article"
    DOCUMENTATION = "documentation"
    ACADEMIC_PAPER = "academic_paper"
    FORUM_POST = "forum_post"
    BLOG_POST = "blog_post"
    CODE_REPOSITORY = "code_repository"
    NEWS = "news"
    SOCIAL_MEDIA = "social_media"
    UNKNOWN = "unknown"


class FreshnessStatus(StrEnum):
    """How current a research item is considered to be."""

    FRESH = "fresh"
    AGING = "aging"
    STALE = "stale"
    EXPIRED = "expired"


# ---------------------------------------------------------------------------
# Value Objects
# ---------------------------------------------------------------------------


class CitationAnchor(BaseModel):
    """A specific quotable passage with location metadata."""

    anchor_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    text: str
    section: str = ""
    page_or_position: str = ""

    model_config = {"frozen": True}


class ConfidenceScore(BaseModel):
    """A bounded score [0.0, 1.0] with an optional rationale."""

    value: float = Field(ge=0.0, le=1.0)
    rationale: str = ""

    model_config = {"frozen": True}


# ---------------------------------------------------------------------------
# Core Entity — ResearchItem
# ---------------------------------------------------------------------------


class ResearchItem(BaseModel):
    """A single piece of researched information with full metadata."""

    item_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    title: str
    url: str
    source_type: SourceType = SourceType.UNKNOWN
    retrieval_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    summary: str = ""
    confidence: ConfidenceScore = Field(default_factory=lambda: ConfidenceScore(value=0.5))
    tags: list[str] = Field(default_factory=list)
    citation_anchors: list[CitationAnchor] = Field(default_factory=list)
    raw_content: str = ""
    project: str = ""
    query: str = ""

    # ── Freshness logic (domain rule) ──────────────────────────────
    def freshness(self, max_age_days: int = 30) -> FreshnessStatus:
        """Compute freshness based on retrieval age."""
        age = datetime.now(UTC) - self.retrieval_timestamp
        if age < timedelta(days=max_age_days // 3):
            return FreshnessStatus.FRESH
        if age < timedelta(days=max_age_days * 2 // 3):
            return FreshnessStatus.AGING
        if age < timedelta(days=max_age_days):
            return FreshnessStatus.STALE
        return FreshnessStatus.EXPIRED

    def is_stale(self, max_age_days: int = 30) -> bool:
        return self.freshness(max_age_days) in (FreshnessStatus.STALE, FreshnessStatus.EXPIRED)

    def content_hash(self) -> str:
        """Fingerprint for deduplication (title + url normalised)."""
        raw = f"{self.title.lower().strip()}|{self.url.lower().strip()}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def to_index_entry(self) -> dict[str, Any]:
        """Serialise the item for index.json."""
        return {
            "item_id": self.item_id,
            "title": self.title,
            "url": self.url,
            "source_type": self.source_type.value,
            "retrieval_timestamp": self.retrieval_timestamp.isoformat(),
            "summary": self.summary[:300],
            "confidence": self.confidence.value,
            "tags": self.tags,
            "freshness": self.freshness().value,
            "content_hash": self.content_hash(),
            "project": self.project,
            "query": self.query,
        }


# ---------------------------------------------------------------------------
# Citation entity
# ---------------------------------------------------------------------------


class Citation(BaseModel):
    """A citable reference extracted from a ResearchItem."""

    citation_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    item_id: str
    title: str
    url: str
    anchors: list[CitationAnchor] = Field(default_factory=list)
    access_date: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def format_apa(self) -> str:
        date_str = self.access_date.strftime("%Y, %B %d")
        return f"{self.title}. Retrieved {date_str}, from {self.url}"

    def format_markdown(self) -> str:
        return f"[{self.title}]({self.url})"


# ---------------------------------------------------------------------------
# Project entity
# ---------------------------------------------------------------------------


class Project(BaseModel):
    """A logical grouping of research activity."""

    name: str
    description: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tags: list[str] = Field(default_factory=list)
    item_ids: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Manifest metadata
# ---------------------------------------------------------------------------


class Manifest(BaseModel):
    """Metadata written to manifest.json for every research run."""

    schema_version: str = "1.0.0"
    tool_version: str = "0.1.0"
    project: str
    query: str = ""
    run_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    depth: int = 3
    recency_days: int = 30
    item_count: int = 0
    status: str = "complete"


# ---------------------------------------------------------------------------
# Feedback Enums
# ---------------------------------------------------------------------------


class Severity(StrEnum):
    """Issue severity for feedback."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class IssueCategory(StrEnum):
    """Categories for artifact quality issues."""

    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    CLARITY = "clarity"
    CONSISTENCY = "consistency"
    DESIGN = "design"
    ACCESSIBILITY = "accessibility"
    PERFORMANCE = "performance"
    SECURITY = "security"
    BEST_PRACTICE = "best_practice"
    OTHER = "other"


class ArtifactType(StrEnum):
    """Classifies the kind of artifact being evaluated."""

    IMAGE = "image"
    PDF = "pdf"
    DOCUMENT = "document"
    CODE = "code"
    UI_SCREENSHOT = "ui_screenshot"
    CHART = "chart"
    INFOGRAPHIC = "infographic"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# Feedback Value Objects
# ---------------------------------------------------------------------------


class FeedbackIssue(BaseModel):
    """A single quality issue found during artifact evaluation."""

    issue_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:10])
    severity: Severity
    category: IssueCategory
    description: str
    suggestion: str = ""
    location: str = ""  # e.g. "page 2", "top-left quadrant", "line 42"

    model_config = {"frozen": True}


class RubricCriterion(BaseModel):
    """A single criterion within a rubric."""

    name: str
    description: str
    weight: float = Field(default=1.0, ge=0.0)
    max_score: float = Field(default=10.0, ge=0.0)

    model_config = {"frozen": True}


class Rubric(BaseModel):
    """Evaluation rubric — defines what to assess and how."""

    name: str
    description: str = ""
    criteria: list[RubricCriterion] = Field(default_factory=list)
    version: str = "1.0"


class CriterionScore(BaseModel):
    """Score for a single rubric criterion."""

    criterion_name: str
    score: float = Field(ge=0.0)
    max_score: float = Field(default=10.0, ge=0.0)
    rationale: str = ""

    model_config = {"frozen": True}


class VerificationResult(BaseModel):
    """Result of web-grounding a single recommendation."""

    recommendation: str
    web_evidence: list[str] = Field(default_factory=list)
    still_current: bool = True
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    sources_checked: list[str] = Field(default_factory=list)
    notes: str = ""

    model_config = {"frozen": True}


# ---------------------------------------------------------------------------
# Core Feedback Entity
# ---------------------------------------------------------------------------


class FeedbackResult(BaseModel):
    """Complete evaluation result for an artifact (Pass 1 or combined)."""

    run_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    artifact_path: str
    artifact_type: ArtifactType = ArtifactType.UNKNOWN
    rubric_name: str = ""
    model_id: str = ""
    pass_number: int = 1  # 1 = multimodal judge, 2 = web-verified

    # Scores
    overall_score: float = Field(default=0.0, ge=0.0, le=10.0)
    criterion_scores: list[CriterionScore] = Field(default_factory=list)

    # Issues & recommendations
    issues: list[FeedbackIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    patch_plan: str = ""

    # Verification (populated in Pass 2)
    verifications: list[VerificationResult] = Field(default_factory=list)

    # Metadata
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    raw_model_response: str = ""

    def critical_count(self) -> int:
        """Number of critical-severity issues."""
        return sum(1 for i in self.issues if i.severity == Severity.CRITICAL)

    def weighted_score(self) -> float:
        """Weighted average of criterion scores, or overall_score if none."""
        if not self.criterion_scores:
            return self.overall_score
        total_w = sum(cs.max_score for cs in self.criterion_scores)
        if total_w == 0:
            return self.overall_score
        return sum(cs.score for cs in self.criterion_scores) / total_w * 10.0
