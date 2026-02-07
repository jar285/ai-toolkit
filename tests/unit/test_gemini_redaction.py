"""Tests for Gemini API key redaction in logs and stored payloads."""

from __future__ import annotations

import logging

from research_toolkit.infrastructure.logging import RedactingFilter, setup_logging


class TestGeminiKeyRedaction:
    def test_redacts_gemini_key_in_message(self) -> None:
        f = RedactingFilter(patterns=["AIzaSyB1234567890abcdef"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Using key AIzaSyB1234567890abcdef for API",
            args=None,
            exc_info=None,
        )
        f.filter(record)
        assert "AIzaSyB1234567890abcdef" not in record.msg
        assert "***REDACTED***" in record.msg

    def test_redacts_gemini_key_in_args(self) -> None:
        f = RedactingFilter(patterns=["AIzaSyTestKey999"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Key: %s",
            args=None,
            exc_info=None,
        )
        record.args = ("AIzaSyTestKey999",)
        record.msg = "Key: %s"
        f.filter(record)
        assert "AIzaSyTestKey999" not in str(record.args)

    def test_gemini_key_in_setup_logging(self) -> None:
        """Verify setup_logging with Gemini secret adds redaction."""
        logger = setup_logging(
            level="DEBUG",
            secrets=["", "AIzaSyIntegrationTestKey"],
        )
        # The filter should be installed on at least one handler.
        # Multiple calls to setup_logging accumulate filters, so
        # search ALL RedactingFilter instances across ALL handlers.
        found = False
        for handler in logger.handlers:
            for filt in handler.filters:
                if isinstance(filt, RedactingFilter) and any(
                    "AIzaSyIntegrationTestKey" in p.pattern for p in filt._patterns
                ):
                    found = True
                    break
            if found:
                break
        assert found, "RedactingFilter with Gemini key not found on logger handlers"
