"""Optional SQLite full-text index — implements IndexPort.

This is an opt-in acceleration layer.  The canonical data lives in
the filesystem (index.json / sources / notes).  SQLite provides
fast keyword search across the entire research library.
"""

from __future__ import annotations

import contextlib
import json
import logging
from pathlib import Path
from typing import Any

from research_toolkit.domain.ports import IndexPort

logger = logging.getLogger("research_toolkit.infrastructure.sqlite_index")


class SqliteIndexAdapter(IndexPort):
    """Full-text searchable index backed by SQLite + sqlite-utils."""

    DB_NAME = "research_index.db"
    TABLE = "items"

    def __init__(self, library_root: Path) -> None:
        self._db_path = library_root / self.DB_NAME
        self._db: Any = None

    def _get_db(self) -> Any:
        if self._db is None:
            try:
                import sqlite_utils

                self._db = sqlite_utils.Database(str(self._db_path))
                if self.TABLE not in self._db.table_names():
                    self._db[self.TABLE].create(
                        {
                            "item_id": str,
                            "title": str,
                            "url": str,
                            "source_type": str,
                            "retrieval_timestamp": str,
                            "summary": str,
                            "confidence": float,
                            "tags": str,  # JSON-encoded list
                            "freshness": str,
                            "content_hash": str,
                            "project": str,
                            "query": str,
                        },
                        pk="item_id",
                    )
                    self._db[self.TABLE].enable_fts(
                        ["title", "summary", "tags", "query"],
                        create_triggers=True,
                    )
            except ImportError:
                logger.error("sqlite-utils is not installed — SQLite index unavailable")
                raise
        return self._db

    def upsert(self, entries: list[dict[str, Any]]) -> None:
        db = self._get_db()
        rows = []
        for e in entries:
            row = dict(e)
            if isinstance(row.get("tags"), list):
                row["tags"] = json.dumps(row["tags"])
            rows.append(row)
        db[self.TABLE].upsert_all(rows, pk="item_id")

    def search(self, query: str, *, project: str | None = None) -> list[dict[str, Any]]:
        db = self._get_db()
        sql = f"SELECT * FROM [{self.TABLE}] WHERE rowid IN (SELECT rowid FROM [{self.TABLE}_fts] WHERE [{self.TABLE}_fts] MATCH ?)"  # noqa: E501
        params: list[Any] = [query]
        if project:
            sql += " AND project = ?"
            params.append(project)
        list(db.execute(sql, params).fetchall())
        [d[0] for d in db.execute(f"PRAGMA table_info([{self.TABLE}])").fetchall()]
        # Actually use sqlite_utils row objects
        try:
            fts_sql = (
                f"rowid IN (SELECT rowid FROM [{self.TABLE}_fts]"
                f" WHERE [{self.TABLE}_fts] MATCH ?)"
            )
            results = list(db[self.TABLE].rows_where(fts_sql, [query]))
        except Exception:
            results = []
        if project:
            results = [r for r in results if r.get("project") == project]
        for r in results:
            if isinstance(r.get("tags"), str):
                with contextlib.suppress(json.JSONDecodeError, TypeError):
                    r["tags"] = json.loads(r["tags"])
        return results

    def rebuild(self, all_entries: list[dict[str, Any]]) -> None:
        db = self._get_db()
        # Drop and recreate
        if self.TABLE in db.table_names():
            db[self.TABLE].drop()
        self._db = None  # Force re-init
        self.upsert(all_entries)
        logger.info("SQLite index rebuilt with %d entries", len(all_entries))

    def get_by_id(self, item_id: str) -> dict[str, Any] | None:
        db = self._get_db()
        try:
            row = db[self.TABLE].get(item_id)
            if isinstance(row.get("tags"), str):
                with contextlib.suppress(json.JSONDecodeError, TypeError):
                    row["tags"] = json.loads(row["tags"])
            return dict(row)
        except Exception:
            return None
