"""Unit tests for the Settings module."""

from __future__ import annotations

import pytest

from research_toolkit.infrastructure.settings import Settings


class TestSettings:
    def test_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "")
        monkeypatch.setenv("SERPER_API_KEY", "")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.research_default_depth == 3
        assert s.research_log_level == "INFO"
        assert s.research_use_sqlite is False

    def test_has_openai_false_for_placeholder(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-REPLACE_ME")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.has_openai() is False

    def test_has_openai_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-real-key-12345")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.has_openai() is True

    def test_has_serper(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERPER_API_KEY", "")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.has_serper() is False
        monkeypatch.setenv("SERPER_API_KEY", "serper-key-abc")
        s2 = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s2.has_serper() is True

    def test_repr_redacts_secrets(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-actual-secret")
        monkeypatch.setenv("SERPER_API_KEY", "serp-key")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        r = repr(s)
        assert "sk-actual-secret" not in r
        assert "serp-key" not in r
        assert "REDACTED" in r

    def test_library_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("RESEARCH_LIBRARY_ROOT", "/tmp/test_lib")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.library_path.name == "test_lib"
