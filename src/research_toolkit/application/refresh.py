"""Refresh Research use-case.

Finds stale or high-impact items and re-runs the research pipeline
to get updated information.
"""

from __future__ import annotations

import logging

from research_toolkit.application.execute_query import ExecuteQueryUseCase
from research_toolkit.domain.entities import ResearchItem
from research_toolkit.domain.ports import (
    IndexPort,
    ResearchGateway,
    StoragePort,
    SummarisationGateway,
)
from research_toolkit.domain.services import find_stale_items

logger = logging.getLogger("research_toolkit.application.refresh")


class RefreshResearchUseCase:
    """Re-research stale items, prioritising high-impact ones."""

    def __init__(
        self,
        search_gateway: ResearchGateway,
        summariser: SummarisationGateway,
        storage: StoragePort,
        index: IndexPort | None = None,
    ) -> None:
        self._search = search_gateway
        self._summariser = summariser
        self._storage = storage
        self._index = index

    async def execute(
        self,
        project: str,
        *,
        max_age_days: int = 30,
        max_refresh: int = 5,
    ) -> list[ResearchItem]:
        logger.info("Refreshing project '%s' (max_age=%dd)", project, max_age_days)

        existing = self._storage.list_items(project)
        if not existing:
            logger.info("No existing items in project '%s' — nothing to refresh", project)
            return []

        stale = find_stale_items(existing, max_age_days=max_age_days)
        if not stale:
            logger.info("All items in project '%s' are fresh", project)
            return []

        to_refresh = stale[:max_refresh]
        logger.info("Found %d stale items, refreshing top %d", len(stale), len(to_refresh))

        query_uc = ExecuteQueryUseCase(self._search, self._summariser, self._storage, self._index)

        refreshed: list[ResearchItem] = []
        for item in to_refresh:
            query_text = item.query or item.title
            new_items = await query_uc.execute(
                query_text,
                project=project,
                depth=1,
                recency_days=max_age_days,
            )
            refreshed.extend(new_items)

        logger.info("Refresh complete — %d items updated", len(refreshed))
        return refreshed
