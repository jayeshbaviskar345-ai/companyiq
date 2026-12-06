"""Upload extension, MIME hint, signature, and Excel archive validation."""

from __future__ import annotations

import zipfile
from pathlib import Path

from app.core.config import settings
from app.schemas.datasets import FileFormat
from app.services.errors import DatasetServiceError

_CFB_SIGNATURE = bytes.fromhex("D0 CF 11 E0 A1 B1 1A E1")
_ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    "csv": {
        "text/csv",
        "application/csv",
        "text/plain",
        "application/octet-stream",
        "application/vnd.ms-excel",
    },
    "xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    "xls": {"application/vnd.ms-excel", "application/octet-stream"},
}


def validate_file(path: Path, filename: str, content_type: str | None) -> FileFormat:
    """Validate file suffix, declared MIME type, and actual on-disk signature."""

    suffix = Path(filename).suffix.lower()
    formats: dict[str, FileFormat] = {".csv": "csv", ".xlsx": "xlsx", ".xls": "xls"}
    file_format = formats.get(suffix)
    if file_format is None:
        raise DatasetServiceError(415, "Unsupported file format. Upload a CSV, XLSX, or XLS file.")

    declared_type = (content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if declared_type not in _ALLOWED_MIME_TYPES[file_format]:
        raise DatasetServiceError(415, "The uploaded file type does not match a supported format.")

    with path.open("rb") as uploaded:
        header = uploaded.read(8192)

    if not header:
        raise DatasetServiceError(400, "The uploaded file is empty.")

    if file_format == "csv":
        if b"\x00" in header:
            raise DatasetServiceError(415, "The file content is binary and is not a valid CSV upload.")
        try:
            header.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise DatasetServiceError(400, "CSV files must use UTF-8 or UTF-8 with a byte-order mark.") from error
        return file_format

    if file_format == "xls":
        if not header.startswith(_CFB_SIGNATURE):
            raise DatasetServiceError(415, "The file content does not match the XLS format.")
        return file_format

    if not header.startswith(b"PK") or not zipfile.is_zipfile(path):
        raise DatasetServiceError(415, "The file content does not match the XLSX format.")

    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise DatasetServiceError(400, "The XLSX archive is missing workbook data.")
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise DatasetServiceError(415, "Macro-enabled Excel files are not supported.")
            expanded_size = sum(entry.file_size for entry in entries)
            if expanded_size > settings.max_excel_uncompressed_bytes:
                raise DatasetServiceError(413, "The expanded Excel workbook exceeds the configured safety limit.")
    except zipfile.BadZipFile as error:
        raise DatasetServiceError(400, "The XLSX archive is corrupted or invalid.") from error

    return file_format
