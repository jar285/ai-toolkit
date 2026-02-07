"""File-system storage adapter — implements StoragePort.

Persistence layout
------------------
research_library/
  {project}/
    {YYYY-MM-DD}/
      sources/          ← raw fetched artefacts (.md)
      notes/            ← normalised summaries (.md)
      citations/        ← citation snippets (.json)
      index.json        ← searchable metadata for this date
      manifest.json     ← run metadata
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from research_toolkit.domain.entities import Citation, Manifest, ResearchItem
from research_toolkit.domain.ports import StoragePort

logger = logging.getLogger("research_toolkit.infrastructure.storage")


class FileStorageAdapter(StoragePort):
    """Persist research artefacts to the local filesystem."""

    def __init__(self, library_root: Path) -> None:
        self._root = library_root

    # ── helpers ────────────────────────────────────────────────────

    def _date_dir(self, project: str, dt: datetime | None = None) -> Path:
        dt = dt or datetime.now(UTC)
        return self._root / project / dt.strftime("%Y-%m-%d")

    def _ensure(self, path: Path) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def _safe_filename(text: str, max_len: int = 80) -> str:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in text)
        return safe[:max_len]

    # ── StoragePort implementation ────────────────────────────────

    def save_item(self, item: ResearchItem) -> None:
        base = self._date_dir(item.project, item.retrieval_timestamp)

        # sources/
        src_dir = self._ensure(base / "sources")
        src_file = src_dir / f"{item.item_id}.md"
        src_file.write_text(
            f"# {item.title}\n\n"
            f"URL: {item.url}\n"
            f"Retrieved: {item.retrieval_timestamp.isoformat()}\n\n"
            f"{item.raw_content[:20_000]}\n",
            encoding="utf-8",
        )

        # notes/
        notes_dir = self._ensure(base / "notes")
        notes_file = notes_dir / f"{item.item_id}.md"
        notes_file.write_text(
            f"# {item.title}\n\n"
            f"**Confidence:** {item.confidence.value:.2f}\n"
            f"**Tags:** {', '.join(item.tags)}\n"
            f"**Freshness:** {item.freshness().value}\n\n"
            f"## Summary\n\n{item.summary}\n",
            encoding="utf-8",
        )

        # citations/
        cit_dir = self._ensure(base / "citations")
        cit_file = cit_dir / f"{item.item_id}.json"
        citation = Citation(
            item_id=item.item_id,
            title=item.title,
            url=item.url,
            anchors=item.citation_anchors,
            access_date=item.retrieval_timestamp,
        )
        cit_file.write_text(citation.model_dump_json(indent=2), encoding="utf-8")

        logger.info("Saved item %s to %s", item.item_id, base)

    def load_item(self, item_id: str, project: str) -> ResearchItem | None:
        for date_dir in sorted(self._root.glob(f"{project}/*"), reverse=True):
            note_file = date_dir / "notes" / f"{item_id}.md"
            cit_file = date_dir / "citations" / f"{item_id}.json"
            if cit_file.exists():
                cit_data = json.loads(cit_file.read_text(encoding="utf-8"))
                # Also check index for full metadata
                idx_file = date_dir / "index.json"
                idx_entry: dict[str, Any] = {}
                if idx_file.exists():
                    entries = json.loads(idx_file.read_text(encoding="utf-8"))
                    for e in entries:
                        if e.get("item_id") == item_id:
                            idx_entry = e
                            break
                summary = ""
                if note_file.exists():
                    summary = note_file.read_text(encoding="utf-8")
                return ResearchItem(
                    item_id=item_id,
                    title=cit_data.get("title", idx_entry.get("title", "")),
                    url=cit_data.get("url", idx_entry.get("url", "")),
                    summary=summary,
                    project=project,
                    tags=idx_entry.get("tags", []),
                )
        return None

    def list_items(self, project: str) -> list[ResearchItem]:
        items: list[ResearchItem] = []
        project_dir = self._root / project
        if not project_dir.exists():
            return items
        for idx_file in sorted(project_dir.glob("*/index.json"), reverse=True):
            entries = json.loads(idx_file.read_text(encoding="utf-8"))
            for e in entries:
                items.append(
                    ResearchItem(
                        item_id=e["item_id"],
                        title=e.get("title", ""),
                        url=e.get("url", ""),
                        source_type=e.get("source_type", "unknown"),
                        retrieval_timestamp=datetime.fromisoformat(e["retrieval_timestamp"]),
                        summary=e.get("summary", ""),
                        confidence={"value": e.get("confidence", 0.5)},
                        tags=e.get("tags", []),
                        project=project,
                        query=e.get("query", ""),
                    )
                )
        return items

    def save_citation(self, citation: Citation) -> None:
        # Persist under the first matching project or fallback
        for proj_dir in self._root.iterdir():
            if proj_dir.is_dir():
                for date_dir in sorted(proj_dir.iterdir(), reverse=True):
                    cit_dir = self._ensure(date_dir / "citations")
                    cit_file = cit_dir / f"{citation.citation_id}.json"
                    cit_file.write_text(citation.model_dump_json(indent=2), encoding="utf-8")
                    return
        logger.warning("No project directory found to save citation %s", citation.citation_id)

    def load_citation(self, citation_id: str) -> Citation | None:
        for cit_file in self._root.glob("*/*/citations/*.json"):
            data = json.loads(cit_file.read_text(encoding="utf-8"))
            if (
                data.get("citation_id") == citation_id
                or data.get("item_id") == citation_id
                or cit_file.stem == citation_id
            ):
                return Citation.model_validate(data)
        return None

    def save_manifest(self, manifest: Manifest) -> None:
        base = self._date_dir(manifest.project, manifest.run_timestamp)
        self._ensure(base)
        mf = base / "manifest.json"
        mf.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    def save_index(self, project: str, entries: list[dict[str, Any]]) -> None:
        if not entries:
            return
        ts = entries[0].get("retrieval_timestamp", datetime.now(UTC).isoformat())
        try:
            dt = datetime.fromisoformat(ts)
        except (ValueError, TypeError):
            dt = datetime.now(UTC)
        base = self._date_dir(project, dt)
        self._ensure(base)
        idx = base / "index.json"

        # Merge with existing entries (avoid overwriting previous queries)
        existing: list[dict[str, Any]] = []
        if idx.exists():
            try:
                existing = json.loads(idx.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                existing = []

        # Deduplicate by item_id — new entries take priority
        seen_ids = {e["item_id"] for e in entries}
        merged = [e for e in existing if e.get("item_id") not in seen_ids]
        merged.extend(entries)

        idx.write_text(json.dumps(merged, indent=2, default=str), encoding="utf-8")

    def load_index(self, project: str) -> list[dict[str, Any]]:
        all_entries: list[dict[str, Any]] = []
        project_dir = self._root / project
        if not project_dir.exists():
            return all_entries
        for idx_file in sorted(project_dir.glob("*/index.json")):
            entries = json.loads(idx_file.read_text(encoding="utf-8"))
            all_entries.extend(entries)
        return all_entries

    def list_projects(self) -> list[str]:
        if not self._root.exists():
            return []
        return [
            d.name
            for d in sorted(self._root.iterdir())
            if d.is_dir() and not d.name.startswith(".")
        ]
