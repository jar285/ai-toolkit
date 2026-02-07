"""Unit tests for secret redaction in logging."""

from __future__ import annotations

import logging

from research_toolkit.infrastructure.logging import RedactingFilter, setup_logging


class TestRedactingFilter:
    def test_redacts_known_secret(self) -> None:
        f = RedactingFilter(patterns=["sk-supersecretkey123"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Using key sk-supersecretkey123 for auth",
            args=None,
            exc_info=None,
        )
        f.filter(record)
        assert "sk-supersecretkey123" not in record.msg
        assert "***REDACTED***" in record.msg

    def test_redacts_in_args_tuple(self) -> None:
        f = RedactingFilter(patterns=["MY_SECRET_TOKEN"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Token: %s",
            args=("MY_SECRET_TOKEN",),
            exc_info=None,
        )
        f.filter(record)
        assert "MY_SECRET_TOKEN" not in str(record.args)

    def test_redacts_in_args_dict(self) -> None:
        f = RedactingFilter(patterns=["password123"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Auth: %s",
            args=None,
            exc_info=None,
        )
        # Manually set dict args after construction to avoid LogRecord __init__ KeyError
        record.args = {"pw": "password123"}
        record.msg = "Auth: %(pw)s"
        f.filter(record)
        assert "password123" not in str(record.args)
        # Verify it can still be formatted
        assert "REDACTED" in (record.msg % record.args)

    def test_no_patterns_passes_through(self) -> None:
        f = RedactingFilter(patterns=[])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Normal message",
            args=None,
            exc_info=None,
        )
        result = f.filter(record)
        assert result is True
        assert record.msg == "Normal message"

    def test_empty_secret_ignored(self) -> None:
        f = RedactingFilter(patterns=["", "  ", "sk-REPLACE_ME"])
        # Should not crash or redact normal text
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Normal message with sk-REPLACE_ME placeholder",
            args=None,
            exc_info=None,
        )
        f.filter(record)
        # sk-REPLACE_ME is excluded from patterns so it stays
        assert "sk-REPLACE_ME" in record.msg

    def test_multiple_secrets(self) -> None:
        f = RedactingFilter(patterns=["secret1", "secret2"])
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Found secret1 and secret2 in text",
            args=None,
            exc_info=None,
        )
        f.filter(record)
        assert "secret1" not in record.msg
        assert "secret2" not in record.msg
        assert record.msg.count("***REDACTED***") == 2


class TestSetupLogging:
    def test_returns_logger(self) -> None:
        logger = setup_logging(level="DEBUG", secrets=["test_key_123"])
        assert logger.name == "research_toolkit"
        assert logger.level == logging.DEBUG

    def test_redaction_integration(self) -> None:
        """Verify the full logging pipeline redacts secrets."""
        logger = setup_logging(level="DEBUG", secrets=["MY_API_KEY_XYZ"])
        # Get all handlers and check they have the filter
        for handler in logger.handlers:
            filters = handler.filters
            has_redactor = any(isinstance(f, RedactingFilter) for f in filters)
            assert has_redactor, "Handler should have a RedactingFilter"
