"""Batch Research Plan use-case.

Executes multiple research queries as a coordinated plan, deduplicating
results across queries and producing a unified library for a project.
"""

from __future__ import annotations

import logging
from typing import Any

from research_toolkit.application.execute_query import ExecuteQueryUseCase
from research_toolkit.domain.entities import ResearchItem
from research_toolkit.domain.ports import (
    IndexPort,
    ResearchGateway,
    StoragePort,
    SummarisationGateway,
)
from research_toolkit.domain.services import deduplicate_items

logger = logging.getLogger("research_toolkit.application.research_plan")


class ResearchPlanUseCase:
    """Execute a batch of research queries under a single project.

    Accepts a list of queries, runs them sequentially, deduplicates
    across all queries, and returns a consolidated report.
    """

    def __init__(
        self,
        search_gateway: ResearchGateway,
        summariser: SummarisationGateway,
        storage: StoragePort,
        index: IndexPort | None = None,
    ) -> None:
        self._query_uc = ExecuteQueryUseCase(
            search_gateway=search_gateway,
            summariser=summariser,
            storage=storage,
            index=index,
        )
        self._storage = storage

    async def execute(
        self,
        queries: list[str],
        *,
        project: str = "default",
        depth_per_query: int = 5,
        recency_days: int = 30,
    ) -> dict[str, Any]:
        """Run all queries and return a consolidated report.

        Returns
        -------
        dict with keys: project, queries_executed, total_items,
        items_per_query, all_items (list of index entries).
        """
        logger.info(
            "Research plan: %d queries for project '%s' (depth=%d)",
            len(queries),
            project,
            depth_per_query,
        )

        all_items: list[ResearchItem] = []
        items_per_query: dict[str, int] = {}
        errors: list[dict[str, str]] = []

        for q in queries:
            logger.info("Running query: '%s'", q)
            try:
                items = await self._query_uc.execute(
                    q,
                    project=project,
                    depth=depth_per_query,
                    recency_days=recency_days,
                )
                items_per_query[q] = len(items)
                all_items.extend(items)
            except Exception as exc:
                logger.error("Query '%s' failed: %s", q, exc)
                items_per_query[q] = 0
                errors.append({"query": q, "error": str(exc)})

        # Cross-query deduplication
        unique = deduplicate_items(all_items)
        logger.info(
            "Plan complete: %d total items, %d unique after dedup",
            len(all_items),
            len(unique),
        )

        return {
            "project": project,
            "queries_executed": len(queries),
            "queries": queries,
            "total_items": len(unique),
            "duplicates_removed": len(all_items) - len(unique),
            "items_per_query": items_per_query,
            "errors": errors,
            "all_items": [i.to_index_entry() for i in unique],
        }
