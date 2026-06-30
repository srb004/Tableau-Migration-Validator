"""Local SQLite persistence - drop-in replacement for the Databricks Delta table."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, List, Optional

from backend.models import ValidationResult, ValidationStatus

logger = logging.getLogger(__name__)


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS validation_results (
    validation_id     TEXT PRIMARY KEY,
    session_id        TEXT,
    source_tool       TEXT,
    target_tool       TEXT,
    source_file_path  TEXT,
    target_file_path  TEXT,
    stage1_model      TEXT,
    stage2_model      TEXT,
    detailed_analysis TEXT,
    executive_summary TEXT,
    validation_status TEXT,
    timestamp         TEXT,
    duration_ms       INTEGER,
    error             TEXT
);

CREATE INDEX IF NOT EXISTS idx_session ON validation_results(session_id);
CREATE INDEX IF NOT EXISTS idx_timestamp ON validation_results(timestamp);
"""


def _migrate_add_target_tool(conn: sqlite3.Connection) -> None:
    """Add target_tool column to pre-existing DBs that don't have it yet."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(validation_results)").fetchall()}
    if "target_tool" not in cols:
        conn.execute("ALTER TABLE validation_results ADD COLUMN target_tool TEXT")
        logger.info("Migrated validation_results: added target_tool column")


class ValidationStore:
    """Append-only store of validation runs, queryable by the UI."""

    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as c:
            c.executescript(SCHEMA_SQL)
            _migrate_add_target_tool(c)

    def save(self, result: ValidationResult) -> None:
        with self._conn() as c:
            c.execute(
                """
                INSERT OR REPLACE INTO validation_results (
                    validation_id, session_id, source_tool, target_tool,
                    source_file_path, target_file_path,
                    stage1_model, stage2_model,
                    detailed_analysis, executive_summary,
                    validation_status, timestamp, duration_ms, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.validation_id,
                    result.session_id,
                    result.source_tool,
                    result.target_tool,
                    result.source_file_path,
                    result.target_file_path,
                    result.stage1_model,
                    result.stage2_model,
                    result.detailed_analysis,
                    result.executive_summary,
                    result.validation_status if isinstance(result.validation_status, str)
                    else result.validation_status.value,
                    result.timestamp.isoformat(),
                    result.duration_ms,
                    result.error,
                ),
            )
            logger.info("Saved validation_id=%s", result.validation_id)

    def get(self, validation_id: str) -> Optional[ValidationResult]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM validation_results WHERE validation_id = ?",
                (validation_id,),
            ).fetchone()
        return self._row_to_model(row) if row else None

    def list_recent(self, limit: int = 50) -> List[ValidationResult]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM validation_results ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_model(r) for r in rows]

    def by_session(self, session_id: str) -> List[ValidationResult]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM validation_results WHERE session_id = ? ORDER BY timestamp DESC",
                (session_id,),
            ).fetchall()
        return [self._row_to_model(r) for r in rows]

    @staticmethod
    def _row_to_model(row: sqlite3.Row) -> ValidationResult:
        keys = set(row.keys())
        return ValidationResult(
            validation_id=row["validation_id"],
            session_id=row["session_id"],
            source_tool=row["source_tool"] or "",
            target_tool=(row["target_tool"] if "target_tool" in keys else None) or "PowerBI",
            source_file_path=row["source_file_path"] or "",
            target_file_path=row["target_file_path"] or "",
            stage1_model=row["stage1_model"] or "",
            stage2_model=row["stage2_model"] or "",
            detailed_analysis=row["detailed_analysis"],
            executive_summary=row["executive_summary"],
            validation_status=ValidationStatus(row["validation_status"]),
            timestamp=datetime.fromisoformat(row["timestamp"]),
            duration_ms=row["duration_ms"] or 0,
            error=row["error"],
        )
