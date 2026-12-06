"""SQLite repository for generated report metadata."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.schemas.reports import ReportMetadata


class ReportRepository:
    """Persist report metadata while keeping storage paths internal."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS reports (
                report_id TEXT PRIMARY KEY,
                dataset_id TEXT NOT NULL,
                generated_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                storage_filename TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_reports_dataset ON reports(dataset_id, generated_at DESC)"
        )
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def add(self, metadata: ReportMetadata, storage_filename: str) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO reports (report_id, dataset_id, generated_at, metadata_json, storage_filename) VALUES (?, ?, ?, ?, ?)",
                (
                    metadata.report_id,
                    metadata.dataset_id,
                    metadata.generated_at.isoformat(),
                    metadata.model_dump_json(),
                    storage_filename,
                ),
            )

    def get(self, dataset_id: str, report_id: str) -> tuple[ReportMetadata, str] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT metadata_json, storage_filename FROM reports WHERE dataset_id = ? AND report_id = ?",
                (dataset_id, report_id),
            ).fetchone()
        if not row:
            return None
        return ReportMetadata.model_validate_json(row[0]), str(row[1])

    def list_for_dataset(self, dataset_id: str) -> list[ReportMetadata]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT metadata_json FROM reports WHERE dataset_id = ? ORDER BY generated_at DESC, report_id",
                (dataset_id,),
            ).fetchall()
        return [ReportMetadata.model_validate_json(row[0]) for row in rows]

    def delete(self, dataset_id: str, report_id: str) -> tuple[ReportMetadata, str] | None:
        found = self.get(dataset_id, report_id)
        if found is None:
            return None
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM reports WHERE dataset_id = ? AND report_id = ?",
                (dataset_id, report_id),
            )
        return found

    def delete_for_dataset(self, dataset_id: str) -> list[str]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT storage_filename FROM reports WHERE dataset_id = ?", (dataset_id,)
            ).fetchall()
            connection.execute("DELETE FROM reports WHERE dataset_id = ?", (dataset_id,))
        return [str(row[0]) for row in rows]
