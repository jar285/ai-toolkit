"""Logging with automatic secret redaction.

Every log record passes through ``RedactingFilter`` which replaces
any occurrence of known secret values with ``***REDACTED***``.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence


class RedactingFilter(logging.Filter):
    """Scrub secret values from log messages and arguments."""

    def __init__(self, patterns: Sequence[str] | None = None) -> None:
        super().__init__()
        # Compile patterns once; filter out empties
        self._patterns: list[re.Pattern[str]] = []
        for p in patterns or []:
            cleaned = p.strip()
            if cleaned and cleaned != "sk-REPLACE_ME":
                self._patterns.append(re.compile(re.escape(cleaned)))

    def _redact(self, msg: str) -> str:
        for pat in self._patterns:
            msg = pat.sub("***REDACTED***", msg)
        return msg

    def _redact_arg(self, arg: object) -> object:
        """Redact an argument only if it's a string; preserve numeric types."""
        if isinstance(arg, str):
            return self._redact(arg)
        return arg

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: self._redact_arg(v) for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(self._redact_arg(a) for a in record.args)
        return True


def setup_logging(
    level: str = "INFO",
    secrets: Sequence[str] | None = None,
) -> logging.Logger:
    """Configure and return the toolkit root logger with redaction."""
    logger = logging.getLogger("research_toolkit")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        logger.addHandler(handler)

    # Attach redacting filter to every handler
    redactor = RedactingFilter(patterns=list(secrets or []))
    for h in logger.handlers:
        h.addFilter(redactor)

    return logger
