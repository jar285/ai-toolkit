"""Rebuild Index use-case.

Walks the entire research_library/ tree and regenerates
index.json files and (optionally) the SQLite full-text index.
"""

from __future__ import annotations

import logging
from typing import Any

from research_toolkit.domain.ports import IndexPort, StoragePort

logger = logging.getLogger("research_toolkit.application.rebuild_index")


class RebuildIndexUseCase:
    """Re-index all persisted research items."""

    def __init__(self, storage: StoragePort, index: IndexPort | None = None) -> None:
        self._storage = storage
        self._index = index

    def execute(self) -> dict[str, Any]:
        projects = self._storage.list_projects()
        total = 0
        per_project: dict[str, int] = {}

        all_entries: list[dict[str, Any]] = []
        for proj in projects:
            entries = self._storage.load_index(proj)
            per_project[proj] = len(entries)
            total += len(entries)
            all_entries.extend(entries)

        if self._index:
            self._index.rebuild(all_entries)
            logger.info(
                "SQLite index rebuilt with %d entries across %d projects",
                total,
                len(projects),
            )

        report = {
            "projects": per_project,
            "total_items": total,
            "sqlite_rebuilt": self._index is not None,
        }
        logger.info("Index rebuild complete: %s", report)
        return report
