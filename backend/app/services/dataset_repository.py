"""Small SQLite metadata repository for local development storage."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.schemas.datasets import StoredDataset


class DatasetRepository:
    """Persist dataset metadata in SQLite without storing user paths."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS datasets (
                dataset_id TEXT PRIMARY KEY,
                uploaded_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            )"""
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

    def add(self, dataset: StoredDataset) -> None:
        """Create a metadata row; duplicate IDs fail rather than overwrite."""

        with self._connection() as connection:
            connection.execute(
                "INSERT INTO datasets (dataset_id, uploaded_at, metadata_json) VALUES (?, ?, ?)",
                (dataset.dataset_id, dataset.uploaded_at.isoformat(), dataset.model_dump_json()),
            )

    def get(self, dataset_id: str) -> StoredDataset | None:
        """Look up one dataset by its opaque identifier."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT metadata_json FROM datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
        return StoredDataset.model_validate_json(row[0]) if row else None

    def list(self) -> list[StoredDataset]:
        """Return metadata newest first, with a deterministic ID tie-breaker."""

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT metadata_json FROM datasets ORDER BY uploaded_at DESC, dataset_id"
            ).fetchall()
        return [StoredDataset.model_validate_json(row[0]) for row in rows]

    def delete(self, dataset_id: str) -> bool:
        """Delete one metadata row and report whether it existed."""

        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM datasets WHERE dataset_id = ?", (dataset_id,))
            return cursor.rowcount > 0
