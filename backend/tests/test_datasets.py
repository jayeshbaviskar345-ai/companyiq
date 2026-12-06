"""Integration tests for the local dataset upload and lifecycle API."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
import xlwt
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service


@pytest.fixture

def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(
        dataset_service,
        "repository",
        DatasetRepository(tmp_path / "metadata.sqlite3"),
    )
    return TestClient(app)


def upload_csv(client: TestClient, filename: str = "sales.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, b"product,units\nLamp,2\nDesk,3\nChair,4\n", "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_xlsx() -> bytes:
    buffer = BytesIO()
    pd.DataFrame({"product": ["Lamp", "Desk"], "units": [2, 3]}).to_excel(
        buffer, index=False, engine="openpyxl"
    )
    return buffer.getvalue()


def make_xlsx_with_different_active_sheet() -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"product": ["Lamp"], "units": [2]}).to_excel(
            writer, index=False, sheet_name="Data"
        )
        pd.DataFrame({"note": ["ignored"]}).to_excel(
            writer, index=False, sheet_name="Notes"
        )
        writer.book.active = 1
    return buffer.getvalue()


def make_xls() -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Sales")
    for column, value in enumerate(("product", "units")):
        sheet.write(0, column, value)
    sheet.write(1, 0, "Lamp")
    sheet.write(1, 1, 2)
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def test_upload_valid_csv_extracts_metadata_and_uses_safe_storage_name(client: TestClient) -> None:
    metadata = upload_csv(client, "../../outside.csv")

    assert metadata["original_filename"] == "outside.csv"
    assert metadata["file_format"] == "csv"
    assert metadata["total_rows"] == 3
    assert metadata["total_columns"] == 2
    assert metadata["column_names"] == ["product", "units"]
    assert metadata["data_types"]["units"].startswith("int")
    stored_files = list((dataset_service.storage_dir).glob("*.csv"))
    assert len(stored_files) == 1
    assert stored_files[0].name != metadata["original_filename"]


def test_upload_valid_xlsx(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sales.xlsx",
                make_xlsx(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["file_format"] == "xlsx"
    assert response.json()["total_rows"] == 2


def test_xlsx_uses_first_sheet_even_when_another_sheet_is_active(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sales.xlsx",
                make_xlsx_with_different_active_sheet(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["column_names"] == ["product", "units"]
    assert response.json()["total_rows"] == 1


def test_upload_valid_xls(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales.xls", make_xls(), "application/vnd.ms-excel")},
    )

    assert response.status_code == 201, response.text
    assert response.json()["file_format"] == "xls"
    assert response.json()["total_rows"] == 1


def test_upload_rejects_unsupported_extension(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("notes.txt", b"hello\nworld\n", "text/plain")},
    )

    assert response.status_code == 415
    assert "Unsupported file format" in response.json()["message"]


def test_upload_rejects_mismatched_mime_type(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales.csv", b"a,b\n1,2\n", "application/pdf")},
    )

    assert response.status_code == 415
    assert "file type" in response.json()["message"].lower()


def test_upload_enforces_configured_file_size_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("large.csv", b"a" * (1024 * 1024 + 1), "text/csv")},
    )

    assert response.status_code == 413
    assert "1 MB" in response.json()["message"]
    assert not list(dataset_service.storage_dir.glob("*.upload"))


def test_upload_rejects_empty_file(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert "empty" in response.json()["message"].lower()


def test_upload_rejects_corrupted_csv(client: TestClient) -> None:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("broken.csv", b'a,b\n1,"unterminated\n', "text/csv")},
    )

    assert response.status_code == 400
    assert "malformed" in response.json()["message"].lower()


def test_upload_rejects_corrupted_xlsx(client: TestClient) -> None:
    invalid_archive = BytesIO()
    import zipfile

    with zipfile.ZipFile(invalid_archive, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "broken.xlsx",
                invalid_archive.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 400
    assert "workbook" in response.json()["message"].lower() or "excel" in response.json()["message"].lower()


def test_preview_default_limit_and_pagination(client: TestClient) -> None:
    metadata = upload_csv(client)
    dataset_id = metadata["dataset_id"]

    default_preview = client.get(f"/api/v1/datasets/{dataset_id}/preview")
    paginated = client.get(f"/api/v1/datasets/{dataset_id}/preview", params={"limit": 1, "offset": 1})
    past_end = client.get(
        f"/api/v1/datasets/{dataset_id}/preview", params={"limit": 1, "offset": 10**12}
    )

    assert default_preview.status_code == 200
    assert default_preview.json()["returned_rows"] == 3
    assert len(default_preview.json()["rows"]) == 3
    assert paginated.status_code == 200
    assert paginated.json()["limit"] == 1
    assert paginated.json()["offset"] == 1
    assert paginated.json()["rows"] == [{"product": "Desk", "units": 3}]
    assert past_end.status_code == 200
    assert past_end.json()["rows"] == []
    assert past_end.json()["returned_rows"] == 0


def test_list_and_delete_dataset(client: TestClient) -> None:
    metadata = upload_csv(client)
    dataset_id = metadata["dataset_id"]

    listing = client.get("/api/v1/datasets")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["dataset_id"] == dataset_id

    stored_file = next(dataset_service.storage_dir.glob("*.csv"))
    deleted = client.delete(f"/api/v1/datasets/{dataset_id}")

    assert deleted.status_code == 204
    assert not stored_file.exists()
    assert client.get("/api/v1/datasets").json()["total"] == 0
    assert client.get(f"/api/v1/datasets/{dataset_id}/preview").status_code == 404
