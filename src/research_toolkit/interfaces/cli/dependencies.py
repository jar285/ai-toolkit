"""Composition root — wires infrastructure adapters to use-case ports.

This is the ONLY place where concrete implementations are chosen.
Everything else depends on abstractions.
"""

from __future__ import annotations

from pathlib import Path

from research_toolkit.domain.ports import (
    FeedbackGateway,
    FeedbackStoragePort,
    IndexPort,
    ResearchGateway,
    StoragePort,
    SummarisationGateway,
)
from research_toolkit.infrastructure.logging import setup_logging
from research_toolkit.infrastructure.settings import Settings
from research_toolkit.infrastructure.storage import FileStorageAdapter
from research_toolkit.infrastructure.summariser import FallbackSummariser, OpenAISummariser
from research_toolkit.infrastructure.web_search import DuckDuckGoSearchAdapter, SerperSearchAdapter


def _build_settings() -> Settings:
    return Settings()


def build_logger(settings: Settings | None = None) -> None:
    s = settings or _build_settings()
    secrets = [s.openai_api_key, s.serper_api_key, s.gemini_api_key]
    setup_logging(level=s.research_log_level, secrets=secrets)


def build_search_gateway(settings: Settings | None = None) -> ResearchGateway:
    s = settings or _build_settings()
    if s.has_serper():
        return SerperSearchAdapter(api_key=s.serper_api_key)
    return DuckDuckGoSearchAdapter()


def build_summariser(settings: Settings | None = None) -> SummarisationGateway:
    s = settings or _build_settings()
    if s.has_openai():
        return OpenAISummariser(api_key=s.openai_api_key)
    return FallbackSummariser()


def build_storage(settings: Settings | None = None) -> StoragePort:
    s = settings or _build_settings()
    return FileStorageAdapter(library_root=Path(s.research_library_root))


def build_index(settings: Settings | None = None) -> IndexPort | None:
    s = settings or _build_settings()
    if s.research_use_sqlite:
        from research_toolkit.infrastructure.sqlite_index import SqliteIndexAdapter

        return SqliteIndexAdapter(library_root=Path(s.research_library_root))
    return None


def build_feedback_gateway(settings: Settings | None = None) -> FeedbackGateway:
    s = settings or _build_settings()
    if s.has_gemini():
        from research_toolkit.infrastructure.gemini_client import GeminiFeedbackAdapter

        return GeminiFeedbackAdapter(
            api_key=s.gemini_api_key,
            model=s.gemini_feedback_model,
        )
    from research_toolkit.infrastructure.gemini_client import FallbackFeedbackAdapter

    return FallbackFeedbackAdapter()


def build_feedback_storage(settings: Settings | None = None) -> FeedbackStoragePort:
    s = settings or _build_settings()
    from research_toolkit.infrastructure.feedback_storage import FeedbackFileStorageAdapter

    return FeedbackFileStorageAdapter(library_root=Path(s.research_library_root))
