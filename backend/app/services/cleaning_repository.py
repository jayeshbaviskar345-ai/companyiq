"""SQLite persistence for cleaned dataset version history."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from app.schemas.cleaning import (
    CleaningChangeSummary,
    CleaningHistoryEntry,
    CleaningStatistics,
)


class CleaningRepository:
    """Persist reproducible clean-run lineage alongside the dataset repository."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute(
            """CREATE TABLE IF NOT EXISTS cleaning_runs (
                run_id TEXT PRIMARY KEY,
                root_dataset_id TEXT NOT NULL,
                input_dataset_id TEXT NOT NULL,
                cleaned_dataset_id TEXT NOT NULL UNIQUE,
                version_number INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                operations_json TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                before_json TEXT NOT NULL,
                after_json TEXT NOT NULL,
                UNIQUE(root_dataset_id, version_number)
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

    def root_for(self, dataset_id: str) -> str:
        """Return the original dataset ID for a cleaned version, or itself for a root."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT root_dataset_id FROM cleaning_runs WHERE cleaned_dataset_id = ?",
                (dataset_id,),
            ).fetchone()
        return str(row[0]) if row else dataset_id

    def next_version(self, root_dataset_id: str) -> int:
        """Return the next monotonically increasing version for a root dataset."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version_number), 0) + 1 FROM cleaning_runs WHERE root_dataset_id = ?",
                (root_dataset_id,),
            ).fetchone()
        return int(row[0])

    def add(self, entry: CleaningHistoryEntry) -> None:
        """Atomically append a cleaning run to the local version history."""

        with self._connection() as connection:
            connection.execute(
                """INSERT INTO cleaning_runs (
                    run_id, root_dataset_id, input_dataset_id, cleaned_dataset_id,
                    version_number, created_at, operations_json, summary_json,
                    before_json, after_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry.run_id,
                    entry.root_dataset_id,
                    entry.input_dataset_id,
                    entry.cleaned_dataset_id,
                    entry.version_number,
                    entry.created_at.isoformat(),
                    json.dumps(entry.operations, allow_nan=False),
                    json.dumps(
                        [item.model_dump(mode="json") for item in entry.summary],
                        allow_nan=False,
                    ),
                    entry.before_statistics.model_dump_json(),
                    entry.after_statistics.model_dump_json(),
                ),
            )

    def list_for_root(self, root_dataset_id: str) -> list[CleaningHistoryEntry]:
        """Return all versions for a dataset lineage in version order."""

        with self._connection() as connection:
            rows = connection.execute(
                """SELECT run_id, root_dataset_id, input_dataset_id, cleaned_dataset_id,
                          version_number, created_at, operations_json, summary_json,
                          before_json, after_json
                   FROM cleaning_runs
                   WHERE root_dataset_id = ?
                   ORDER BY version_number ASC""",
                (root_dataset_id,),
            ).fetchall()
        return [self._entry_from_row(row) for row in rows]

    @staticmethod
    def _entry_from_row(row: tuple[object, ...]) -> CleaningHistoryEntry:
        (
            run_id,
            root_dataset_id,
            input_dataset_id,
            cleaned_dataset_id,
            version_number,
            created_at,
            operations_json,
            summary_json,
            before_json,
            after_json,
        ) = row
        return CleaningHistoryEntry(
            run_id=str(run_id),
            root_dataset_id=str(root_dataset_id),
            input_dataset_id=str(input_dataset_id),
            cleaned_dataset_id=str(cleaned_dataset_id),
            version_number=int(version_number),
            created_at=datetime.fromisoformat(str(created_at)),
            operations=json.loads(str(operations_json)),
            summary=[
                CleaningChangeSummary.model_validate(item)
                for item in json.loads(str(summary_json))
            ],
            before_statistics=CleaningStatistics.model_validate_json(str(before_json)),
            after_statistics=CleaningStatistics.model_validate_json(str(after_json)),
        )
