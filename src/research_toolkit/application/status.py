"""Get Status use-case — summary of the research library."""

from __future__ import annotations

import logging
from typing import Any

from research_toolkit.domain.ports import StoragePort

logger = logging.getLogger("research_toolkit.application.status")


class GetStatusUseCase:
    """Return a summary of the research library state."""

    def __init__(self, storage: StoragePort) -> None:
        self._storage = storage

    def execute(self) -> dict[str, Any]:
        projects = self._storage.list_projects()
        details: list[dict[str, Any]] = []
        total_items = 0

        for proj in projects:
            items = self._storage.list_items(proj)
            fresh = sum(1 for i in items if not i.is_stale())
            stale = len(items) - fresh
            total_items += len(items)
            details.append(
                {
                    "project": proj,
                    "total_items": len(items),
                    "fresh": fresh,
                    "stale": stale,
                }
            )

        return {
            "library_projects": len(projects),
            "total_items": total_items,
            "projects": details,
        }
