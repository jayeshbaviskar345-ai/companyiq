"""Dataset ingestion, metadata extraction, local storage, and preview service."""

from __future__ import annotations

import logging
import json
import os
import re
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

import pandas as pd

from app.core.config import BACKEND_ROOT, settings
from app.schemas.datasets import (
    DatasetListResponse,
    DatasetMetadata,
    DatasetPreviewResponse,
    FileFormat,
    StoredDataset,
)
from app.services.dataset_repository import DatasetRepository
from app.services.errors import DatasetServiceError
from app.utils.file_validation import validate_file

logger = logging.getLogger(__name__)


class DatasetService:
    """Own upload validation and local dataset lifecycle operations."""

    def __init__(self) -> None:
        self.storage_dir = self._resolve_backend_path(settings.dataset_storage_dir)
        self.repository = DatasetRepository(
            self._resolve_backend_path(settings.metadata_database_path)
        )

    @staticmethod
    def _resolve_backend_path(value: str) -> Path:
        path = Path(value).expanduser()
        return path.resolve() if path.is_absolute() else (BACKEND_ROOT / path).resolve()

    def _safe_storage_path(self, storage_filename: str) -> Path:
        candidate = (self.storage_dir / storage_filename).resolve()
        if candidate.parent != self.storage_dir.resolve():
            raise DatasetServiceError(404, "Dataset storage record is invalid.")
        return candidate

    def upload(
        self, source: BinaryIO, original_filename: str | None, content_type: str | None
    ) -> DatasetMetadata:
        """Stream, validate, parse and atomically persist one user dataset."""

        safe_name = self._display_filename(original_filename)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        dataset_id = uuid.uuid4().hex
        temporary_path: Path | None = None
        final_path: Path | None = None
        record_persisted = False

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=f".{dataset_id}.", suffix=".upload", dir=self.storage_dir, delete=False
            ) as target:
                temporary_path = Path(target.name)
                self._copy_limited(source, target)

            file_format = validate_file(temporary_path, safe_name, content_type)
            rows, column_names, data_types = self._read_metadata(temporary_path, file_format)
            stored_filename = f"{dataset_id}.{file_format}"
            final_path = self._safe_storage_path(stored_filename)
            os.replace(temporary_path, final_path)
            temporary_path = None

            record = StoredDataset(
                dataset_id=dataset_id,
                original_filename=safe_name,
                file_format=file_format,
                file_size=final_path.stat().st_size,
                total_rows=rows,
                total_columns=len(column_names),
                column_names=column_names,
                data_types=data_types,
                uploaded_at=datetime.now(UTC),
                storage_filename=stored_filename,
            )
            self.repository.add(record)
            record_persisted = True
            return DatasetMetadata.model_validate(record.model_dump(exclude={"storage_filename"}))
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Dataset upload failed")
            raise DatasetServiceError(500, "The dataset could not be processed or stored.") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            # If metadata persistence fails after the atomic move, do not leave an orphaned file.
            if final_path is not None and not record_persisted:
                final_path.unlink(missing_ok=True)

    @staticmethod
    def _display_filename(filename: str | None) -> str:
        normalized = (filename or "").replace("\\", "/")
        display_name = re.sub(r"[\x00-\x1f\x7f]", "", Path(normalized).name).strip()
        if not display_name or display_name in {".", ".."}:
            raise DatasetServiceError(400, "A valid filename is required.")
        if len(display_name) > 255:
            raise DatasetServiceError(400, "The filename must be 255 characters or fewer.")
        return display_name

    @staticmethod
    def _copy_limited(source: BinaryIO, target: BinaryIO) -> int:
        source.seek(0)
        total = 0
        chunk_size = 1024 * 1024
        while chunk := source.read(chunk_size):
            total += len(chunk)
            if total > settings.max_upload_size_bytes:
                raise DatasetServiceError(
                    413,
                    f"The upload exceeds the {settings.max_upload_size_mb} MB size limit.",
                )
            target.write(chunk)
        if total == 0:
            raise DatasetServiceError(400, "The uploaded file is empty.")
        return total

    def _read_metadata(self, path: Path, file_format: FileFormat) -> tuple[int, list[str], dict[str, str]]:
        if file_format == "csv":
            return self._read_csv_metadata(path)
        return self._read_excel_metadata(path, file_format)

    @staticmethod
    def _check_dimensions(rows: int, columns: int) -> None:
        if columns > settings.max_dataset_columns:
            raise DatasetServiceError(
                413, f"The dataset exceeds the {settings.max_dataset_columns}-column safety limit."
            )
        if rows > settings.max_dataset_rows:
            raise DatasetServiceError(
                413, f"The dataset exceeds the {settings.max_dataset_rows}-row safety limit."
            )
        if rows * columns > settings.max_dataset_cells:
            raise DatasetServiceError(413, "The dataset exceeds the configured cell-count safety limit.")

    def _read_csv_metadata(self, path: Path) -> tuple[int, list[str], dict[str, str]]:
        rows = 0
        column_names: list[str] | None = None
        data_types: dict[str, str] = {}
        try:
            chunks = pd.read_csv(
                path,
                encoding="utf-8-sig",
                chunksize=settings.csv_chunk_rows,
                on_bad_lines="error",
            )
            for chunk in chunks:
                if column_names is None:
                    column_names = [str(name) for name in chunk.columns]
                    if not column_names:
                        raise DatasetServiceError(400, "The CSV file must contain a header row.")
                self._check_dimensions(rows + len(chunk), len(column_names))
                rows += len(chunk)
                for name, dtype in chunk.dtypes.items():
                    detected = str(dtype)
                    data_types[str(name)] = (
                        detected if str(name) not in data_types or data_types[str(name)] == detected else "mixed"
                    )
        except DatasetServiceError:
            raise
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as error:
            raise DatasetServiceError(400, "The CSV file is malformed, empty, or not valid UTF-8.") from error
        if column_names is None or rows == 0:
            raise DatasetServiceError(400, "The CSV file must contain a header and at least one data row.")
        return rows, column_names, data_types

    def _read_excel_metadata(
        self, path: Path, file_format: FileFormat
    ) -> tuple[int, list[str], dict[str, str]]:
        engine = "openpyxl" if file_format == "xlsx" else "xlrd"
        try:
            with pd.ExcelFile(path, engine=engine) as workbook:
                if not workbook.sheet_names:
                    raise DatasetServiceError(400, "The Excel workbook contains no worksheets.")
                if file_format == "xlsx":
                    sheet = workbook.book.worksheets[0]
                    physical_rows = int(sheet.max_row or 0)
                    physical_columns = int(sheet.max_column or 0)
                else:
                    sheet = workbook.book.sheet_by_index(0)
                    physical_rows = int(sheet.nrows)
                    physical_columns = int(sheet.ncols)
                data_rows = max(physical_rows - 1, 0)
                self._check_dimensions(data_rows, physical_columns)
                if physical_columns == 0 or data_rows == 0:
                    raise DatasetServiceError(400, "The Excel workbook must contain a header and at least one data row.")
            frame = pd.read_excel(
                path,
                engine=engine,
                sheet_name=0,
                nrows=settings.max_dataset_rows + 1,
            )
        except DatasetServiceError:
            raise
        except Exception as error:
            raise DatasetServiceError(400, "The Excel file is corrupted, malformed, or cannot be parsed.") from error
        if frame.empty or len(frame.columns) == 0:
            raise DatasetServiceError(400, "The Excel workbook must contain a header and at least one data row.")
        self._check_dimensions(len(frame), len(frame.columns))
        column_names = [str(name) for name in frame.columns]
        data_types = {str(name): str(dtype) for name, dtype in frame.dtypes.items()}
        return len(frame), column_names, data_types

    def list_datasets(self) -> DatasetListResponse:
        records = self.repository.list()
        items = [DatasetMetadata.model_validate(item.model_dump(exclude={"storage_filename"})) for item in records]
        return DatasetListResponse(items=items, total=len(items))

    def preview(self, dataset_id: str, limit: int, offset: int) -> DatasetPreviewResponse:
        record = self._get_record(dataset_id)
        path = self._safe_storage_path(record.storage_filename)
        if not path.is_file():
            raise DatasetServiceError(404, "The stored dataset file is unavailable.")
        try:
            if offset >= record.total_rows:
                frame = pd.DataFrame(columns=record.column_names)
            elif record.file_format == "csv":
                frame = pd.read_csv(
                    path,
                    encoding="utf-8-sig",
                    on_bad_lines="error",
                    skiprows=range(1, offset + 1),
                    nrows=limit,
                )
            else:
                engine = "openpyxl" if record.file_format == "xlsx" else "xlrd"
                frame = pd.read_excel(
                    path,
                    engine=engine,
                    sheet_name=0,
                    skiprows=range(1, offset + 1),
                    nrows=limit,
                )
        except Exception as error:
            logger.exception("Stored dataset preview failed for ID %s", dataset_id)
            raise DatasetServiceError(400, "The stored dataset could not be previewed.") from error
        dataset_rows = json.loads(frame.to_json(orient="records", date_format="iso", force_ascii=False))
        metadata = DatasetMetadata.model_validate(record.model_dump(exclude={"storage_filename"}))
        return DatasetPreviewResponse(
            metadata=metadata,
            column_names=record.column_names,
            data_types=record.data_types,
            rows=dataset_rows,
            limit=limit,
            offset=offset,
            returned_rows=len(dataset_rows),
        )

    def delete(self, dataset_id: str) -> None:
        record = self._get_record(dataset_id)
        path = self._safe_storage_path(record.storage_filename)
        staged_path = path.with_name(f".{path.name}.deleting")
        try:
            if path.exists():
                os.replace(path, staged_path)
            if not self.repository.delete(dataset_id):
                if staged_path.exists():
                    os.replace(staged_path, path)
                raise DatasetServiceError(404, "Dataset not found.")
        except DatasetServiceError:
            raise
        except Exception as error:
            if staged_path.exists() and not path.exists():
                os.replace(staged_path, path)
            logger.exception("Dataset deletion failed for ID %s", dataset_id)
            raise DatasetServiceError(500, "The dataset could not be deleted.") from error
        try:
            from app.services.conversation_repository import ConversationRepository

            ConversationRepository(self.repository.database_path).delete_for_dataset(dataset_id)
        except Exception:
            logger.warning("Conversation cleanup failed after deleting dataset %s", dataset_id)
        try:
            from app.services.report_service import report_service

            report_service.delete_for_dataset(dataset_id)
        except Exception:
            logger.warning("Report cleanup failed after deleting dataset %s", dataset_id)
        try:
            staged_path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Deleted dataset left a staging file for cleanup: %s", staged_path.name)

    def get_stored_source(self, dataset_id: str) -> tuple[StoredDataset, Path]:
        """Return validated metadata and its contained local file path for internal services."""

        record = self._get_record(dataset_id)
        path = self._safe_storage_path(record.storage_filename)
        if not path.is_file():
            raise DatasetServiceError(404, "The stored dataset file is unavailable.")
        return record, path

    def save_derived_frame(
        self,
        frame: pd.DataFrame,
        source_filename: str,
        source_format: FileFormat,
        version_number: int,
    ) -> DatasetMetadata:
        """Persist a cleaned DataFrame as a new safe dataset version."""

        if version_number < 1:
            raise DatasetServiceError(422, "The cleaned dataset version must be positive.")
        frame = frame.copy(deep=False)
        frame.columns = [str(column) for column in frame.columns]
        if len(set(frame.columns)) != len(frame.columns):
            raise DatasetServiceError(422, "Cleaned column names must be unique after normalization.")
        self._check_dimensions(len(frame), len(frame.columns))

        cleaned_format: FileFormat = "csv" if source_format == "csv" else "xlsx"
        extension = ".csv" if cleaned_format == "csv" else ".xlsx"
        display_source_name = self._display_filename(source_filename)
        suffix = f"_cleaned_v{version_number}{extension}"
        safe_stem = Path(display_source_name).stem[: 255 - len(suffix)] or "dataset"
        output_name = f"{safe_stem}{suffix}"
        dataset_id = uuid.uuid4().hex
        stored_filename = f"{dataset_id}.{cleaned_format}"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        final_path: Path | None = None
        record_persisted = False

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{dataset_id}.",
                suffix=".derived",
                dir=self.storage_dir,
                delete=False,
            ) as target:
                temporary_path = Path(target.name)
            if cleaned_format == "csv":
                frame.to_csv(temporary_path, index=False, encoding="utf-8")
                content_type = "text/csv"
            else:
                frame.to_excel(temporary_path, index=False, engine="openpyxl")
                content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

            if temporary_path.stat().st_size > settings.max_upload_size_bytes:
                raise DatasetServiceError(
                    413, "The cleaned dataset exceeds the configured file-size limit."
                )
            validate_file(temporary_path, output_name, content_type)
            final_path = self._safe_storage_path(stored_filename)
            file_size = temporary_path.stat().st_size
            os.replace(temporary_path, final_path)
            temporary_path = None

            record = StoredDataset(
                dataset_id=dataset_id,
                original_filename=output_name,
                file_format=cleaned_format,
                file_size=file_size,
                total_rows=len(frame),
                total_columns=len(frame.columns),
                column_names=list(frame.columns),
                data_types={str(name): str(dtype) for name, dtype in frame.dtypes.items()},
                uploaded_at=datetime.now(UTC),
                storage_filename=stored_filename,
            )
            self.repository.add(record)
            record_persisted = True
            return DatasetMetadata.model_validate(
                record.model_dump(exclude={"storage_filename"})
            )
        except DatasetServiceError:
            raise
        except Exception as error:
            logger.exception("Saving a cleaned dataset version failed")
            raise DatasetServiceError(500, "The cleaned dataset version could not be saved.") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            if final_path is not None and not record_persisted:
                final_path.unlink(missing_ok=True)

    def _get_record(self, dataset_id: str) -> StoredDataset:
        if not re.fullmatch(r"[a-f0-9]{32}", dataset_id):
            raise DatasetServiceError(404, "Dataset not found.")
        record = self.repository.get(dataset_id)
        if record is None:
            raise DatasetServiceError(404, "Dataset not found.")
        return record


dataset_service = DatasetService()
