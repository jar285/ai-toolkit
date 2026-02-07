"""Export / Report use-case.

Consolidates all research items in a project into a single structured
report that an agent can consume in one shot.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from research_toolkit.domain.ports import StoragePort

logger = logging.getLogger("research_toolkit.application.export_report")


class ExportReportUseCase:
    """Generate a consolidated research report from a project library."""

    def __init__(self, storage: StoragePort) -> None:
        self._storage = storage

    def execute(
        self,
        project: str = "default",
        *,
        fmt: str = "markdown",
        min_confidence: float = 0.0,
    ) -> dict[str, Any]:
        """Build and return a report.

        Parameters
        ----------
        project : str
            Project name in the research library.
        fmt : str
            "markdown" or "json".
        min_confidence : float
            Filter items below this confidence score.

        Returns
        -------
        dict with keys: project, item_count, format, content
        """
        items = self._storage.list_items(project)

        # Filter by confidence
        if min_confidence > 0:
            items = [i for i in items if i.confidence.value >= min_confidence]

        # Sort by confidence descending
        items.sort(key=lambda i: i.confidence.value, reverse=True)

        if fmt == "json":
            content = self._to_json(project, items)
        else:
            content = self._to_markdown(project, items)

        return {
            "project": project,
            "item_count": len(items),
            "format": fmt,
            "content": content,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _to_markdown(project: str, items: list) -> str:
        lines = [
            f"# Research Report: {project}",
            f"*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
            f"**{len(items)} items** collected.\n",
            "---\n",
        ]

        for idx, item in enumerate(items, 1):
            lines.append(f"## {idx}. {item.title or 'Untitled'}")
            lines.append(f"- **URL:** {item.url}")
            lines.append(f"- **Confidence:** {item.confidence.value:.2f}")
            if item.query:
                lines.append(f"- **Query:** {item.query}")
            if item.retrieval_timestamp:
                lines.append(f"- **Retrieved:** {item.retrieval_timestamp.isoformat()}")
            lines.append("")
            if item.summary:
                lines.append(f"### Summary\n{item.summary}\n")
            lines.append("---\n")

        return "\n".join(lines)

    @staticmethod
    def _to_json(project: str, items: list) -> str:
        return json.dumps(
            {
                "project": project,
                "generated": datetime.now().isoformat(),
                "item_count": len(items),
                "items": [i.to_index_entry() for i in items],
            },
            indent=2,
            default=str,
        )
