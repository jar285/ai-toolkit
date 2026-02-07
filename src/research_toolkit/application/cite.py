"""Retrieve Citation use-case."""

from __future__ import annotations

import logging

from research_toolkit.domain.entities import Citation
from research_toolkit.domain.ports import StoragePort

logger = logging.getLogger("research_toolkit.application.cite")


class RetrieveCitationUseCase:
    """Look up a citation by ID and return formatted output."""

    def __init__(self, storage: StoragePort) -> None:
        self._storage = storage

    def execute(self, item_id: str) -> Citation | None:
        logger.info("Looking up citation for item_id=%s", item_id)
        citation = self._storage.load_citation(item_id)
        if citation:
            logger.info("Found citation: %s", citation.citation_id)
        else:
            logger.warning("No citation found for %s", item_id)
        return citation
