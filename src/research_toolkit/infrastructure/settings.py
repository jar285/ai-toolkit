"""Typed settings loaded from ``.env`` via pydantic-settings.

Security rules
--------------
* Never print / log / persist raw secret values.
* ``__repr__`` redacts any field whose name contains "key" or "secret".
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> str:
    """Walk upward from CWD looking for .env; return path or empty string."""
    current = Path.cwd()
    for parent in [current, *current.parents]:
        candidate = parent / ".env"
        if candidate.is_file():
            return str(candidate)
    return ""


class Settings(BaseSettings):
    """Application-wide configuration — single source of truth."""

    model_config = SettingsConfigDict(
        env_file=_find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── API keys ──────────────────────────────────────────────────
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    serper_api_key: str = Field(default="", alias="SERPER_API_KEY")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")

    # ── Behavioural defaults ──────────────────────────────────────
    research_default_depth: int = Field(default=3, alias="RESEARCH_DEFAULT_DEPTH")
    research_default_recency_days: int = Field(default=30, alias="RESEARCH_DEFAULT_RECENCY_DAYS")
    research_log_level: str = Field(default="INFO", alias="RESEARCH_LOG_LEVEL")
    research_use_sqlite: bool = Field(default=False, alias="RESEARCH_USE_SQLITE")
    research_http_timeout: int = Field(default=30, alias="RESEARCH_HTTP_TIMEOUT_SECONDS")
    research_max_retries: int = Field(default=3, alias="RESEARCH_MAX_RETRIES")

    # ── Paths ─────────────────────────────────────────────────────
    research_library_root: str = Field(
        default_factory=lambda: str(Path.cwd() / "research_library"),
        alias="RESEARCH_LIBRARY_ROOT",
    )

    # ── Gemini feedback ───────────────────────────────────────────
    gemini_feedback_model: str = Field(
        default="gemini-2.0-flash",
        alias="GEMINI_FEEDBACK_MODEL",
    )
    gemini_feedback_enable_web_verify: bool = Field(
        default=True,
        alias="GEMINI_FEEDBACK_ENABLE_WEB_VERIFY",
    )
    gemini_feedback_min_score: float = Field(
        default=3.5,
        alias="GEMINI_FEEDBACK_MIN_SCORE",
    )
    gemini_feedback_fail_on_critical: bool = Field(
        default=True,
        alias="GEMINI_FEEDBACK_FAIL_ON_CRITICAL",
    )

    # ── Helpers ───────────────────────────────────────────────────
    @property
    def library_path(self) -> Path:
        return Path(self.research_library_root)

    def has_openai(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key != "sk-REPLACE_ME")

    def has_serper(self) -> bool:
        return bool(self.serper_api_key)

    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key != "AIzaSy-REPLACE_WITH_REAL_KEY")

    def __repr__(self) -> str:
        """Redacted repr — never leak secrets."""
        safe = {}
        for k, v in self.model_dump().items():
            if any(secret in k.lower() for secret in ("key", "secret", "token", "password")):
                safe[k] = "***REDACTED***" if v else ""
            else:
                safe[k] = v
        return f"Settings({safe})"
