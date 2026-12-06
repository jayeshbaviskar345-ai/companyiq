"""Integration tests for deterministic cleaning and immutable dataset versions."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
import xlwt
from fastapi.testclient import TestClient

from app.main import app
from app.services.cleaning_repository import CleaningRepository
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


def upload_frame(client: TestClient, frame: pd.DataFrame, filename: str = "source.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def apply(client: TestClient, dataset_id: str, operations: list[dict[str, object]]) -> dict[str, object]:
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/apply",
        json={"operations": operations},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_mean_median_mode_and_custom_imputation(client: TestClient) -> None:
    cases = [
        ("mean", pd.DataFrame({"amount": [2.0, 4.0, None]}), "amount", 3.0),
        ("median", pd.DataFrame({"amount": [1.0, 3.0, 20.0, None]}), "amount", 3.0),
        ("mode", pd.DataFrame({"region": ["east", "east", None]}), "region", "east"),
    ]
    for strategy, frame, column, expected in cases:
        metadata = upload_frame(client, frame, f"{strategy}.csv")
        result = apply(
            client,
            str(metadata["dataset_id"]),
            [{"type": "fill_missing", "strategy": strategy, "columns": [column]}],
        )
        _, path = dataset_service.get_stored_source(str(result["cleaned_dataset_id"]))
        cleaned = pd.read_csv(path)
        assert cleaned.loc[cleaned[column].notna(), column].iloc[-1] == expected
        assert result["before_statistics"]["missing_values"] == 1
        assert result["after_statistics"]["missing_values"] == 0

    custom_source = upload_frame(client, pd.DataFrame({"region": ["west", None]}), "custom.csv")
    custom = apply(
        client,
        str(custom_source["dataset_id"]),
        [{"type": "fill_missing", "strategy": "custom", "replacement_value": "unknown", "columns": ["region"]}],
    )
    _, path = dataset_service.get_stored_source(str(custom["cleaned_dataset_id"]))
    assert pd.read_csv(path)["region"].tolist() == ["west", "unknown"]


def test_duplicate_detection_and_removal(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame({"order": ["a", "a", "b"], "units": [2, 2, 3]}),
    )
    dataset_id = str(metadata["dataset_id"])
    preview = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={
            "operations": [
                {"type": "detect_duplicates"},
                {"type": "drop_duplicates", "keep": "first"},
            ]
        },
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["duplicate_records_affected"] == 1
    assert preview.json()["projected_rows"] == 2
    assert preview.json()["proposed_changes"][0]["affected_rows"] == 1

    result = apply(client, dataset_id, [{"type": "drop_duplicates"}])
    _, path = dataset_service.get_stored_source(str(result["cleaned_dataset_id"]))
    assert len(pd.read_csv(path)) == 2
    assert result["after_statistics"]["duplicate_rows"] == 0


def test_outlier_preview_capping_approved_removal_and_unapproved_rejection(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"amount": [1, 2, 3, 4, 1000]}))
    dataset_id = str(metadata["dataset_id"])
    unapproved_operation = {"type": "handle_outliers", "method": "remove", "columns": ["amount"]}
    preview = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [unapproved_operation]},
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["requires_outlier_removal_approval"] is True
    assert preview.json()["projected_rows"] == 4
    assert preview.json()["outliers_affected"] == 1

    rejected = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/apply",
        json={"operations": [unapproved_operation]},
    )
    assert rejected.status_code == 422
    assert "approval" in rejected.json()["message"].lower()
    assert client.get("/api/v1/datasets").json()["total"] == 1

    capped = apply(
        client,
        dataset_id,
        [{"type": "handle_outliers", "method": "cap", "columns": ["amount"]}],
    )
    _, capped_path = dataset_service.get_stored_source(str(capped["cleaned_dataset_id"]))
    assert pd.read_csv(capped_path)["amount"].max() == pytest.approx(7)
    boundaries = capped["summary"][0]["details"]["boundaries"]["amount"]
    assert boundaries["lower_bound"] == pytest.approx(-1)
    assert boundaries["upper_bound"] == pytest.approx(7)

    removed = apply(
        client,
        dataset_id,
        [{"type": "handle_outliers", "method": "remove", "columns": ["amount"], "approved": True}],
    )
    assert removed["after_statistics"]["total_rows"] == 4
    assert removed["version_number"] == 2


def test_date_conversion_and_text_standardization(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame({"date_text": ["2025-02-03", "not-a-date"], "region": [" Retail ", "ENTERPRISE"]}),
    )
    dataset_id = str(metadata["dataset_id"])
    preview = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={
            "operations": [
                {"type": "convert_date", "columns": ["date_text"], "errors": "coerce"},
                {"type": "trim_whitespace", "columns": ["region"]},
                {"type": "standardize_text", "columns": ["region"], "case": "lower"},
            ]
        },
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["projected_missing_values"] == 1
    assert set(preview.json()["columns_modified"]) == {"date_text", "region"}

    result = apply(
        client,
        dataset_id,
        [
            {"type": "convert_date", "columns": ["date_text"], "errors": "coerce"},
            {"type": "trim_whitespace", "columns": ["region"]},
            {"type": "standardize_text", "columns": ["region"], "case": "lower"},
        ],
    )
    assert result["cleaned_dataset"]["data_types"]["date_text"].startswith("datetime64")
    _, path = dataset_service.get_stored_source(str(result["cleaned_dataset_id"]))
    saved = pd.read_csv(path)
    assert saved["region"].tolist() == ["retail", "enterprise"]
    assert pd.isna(saved["date_text"].iloc[1])


def test_preview_does_not_modify_original_file_or_create_dataset_or_history(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"quantity": [1.0, None], "name": ["A", "B"]}))
    dataset_id = str(metadata["dataset_id"])
    original, path = dataset_service.get_stored_source(dataset_id)
    original_bytes = path.read_bytes()

    preview = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "fill_missing", "strategy": "mean", "columns": ["quantity"]}]},
    )
    assert preview.status_code == 200, preview.text
    assert path.read_bytes() == original_bytes
    assert original.dataset_id == dataset_id
    assert client.get("/api/v1/datasets").json()["total"] == 1
    history = client.get(f"/api/v1/datasets/{dataset_id}/clean/history")
    assert history.status_code == 200
    assert history.json()["cleaning_history"] == []


def test_apply_preserves_source_and_increments_lineage_versions(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"name": [" A ", " B "], "value": [1, 2]}))
    source_id = str(metadata["dataset_id"])
    _, original_path = dataset_service.get_stored_source(source_id)
    original_bytes = original_path.read_bytes()

    first = apply(
        client,
        source_id,
        [{"type": "trim_whitespace", "columns": ["name"]}],
    )
    second = apply(
        client,
        str(first["cleaned_dataset_id"]),
        [{"type": "standardize_text", "columns": ["name"], "case": "lower"}],
    )

    assert first["cleaned_dataset_id"] != source_id
    assert first["version_number"] == 1
    assert second["version_number"] == 2
    assert second["root_dataset_id"] == source_id
    assert original_path.exists() and original_path.read_bytes() == original_bytes
    assert client.get("/api/v1/datasets").json()["total"] == 3

    history = client.get(f"/api/v1/datasets/{source_id}/clean/history")
    assert history.status_code == 200, history.text
    runs = history.json()["cleaning_history"]
    assert [run["version_number"] for run in runs] == [1, 2]
    assert runs[1]["input_dataset_id"] == first["cleaned_dataset_id"]
    assert runs[1]["cleaned_dataset_id"] == second["cleaned_dataset_id"]


def test_invalid_columns_values_and_outlier_parameters_are_rejected(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"amount": [1, 2], "date_text": ["bad", "2024-01-01"]}))
    dataset_id = str(metadata["dataset_id"])

    unknown = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "fill_missing", "strategy": "mean", "columns": ["missing"]}]},
    )
    assert unknown.status_code == 422
    assert "Unknown column" in unknown.json()["message"]

    invalid_strategy = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "fill_missing", "strategy": "arbitrary", "columns": ["amount"]}]},
    )
    assert invalid_strategy.status_code == 422

    missing_custom = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "fill_missing", "strategy": "custom", "columns": ["amount"]}]},
    )
    assert missing_custom.status_code == 422

    invalid_multiplier = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "handle_outliers", "method": "cap", "multiplier": -1}]},
    )
    assert invalid_multiplier.status_code == 422

    unparseable = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "convert_date", "columns": ["date_text"], "errors": "raise"}]},
    )
    assert unparseable.status_code == 422


def test_xls_cleaned_output_is_xlsx_while_original_xls_is_preserved(client: TestClient) -> None:
    workbook = xlwt.Workbook()
    sheet = workbook.add_sheet("Data")
    sheet.write(0, 0, "name")
    sheet.write(1, 0, " A ")
    sheet.write(2, 0, "B")
    output = BytesIO()
    workbook.save(output)
    uploaded = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "source.xls",
                output.getvalue(),
                "application/vnd.ms-excel",
            )
        },
    )
    assert uploaded.status_code == 201, uploaded.text
    source_id = uploaded.json()["dataset_id"]
    assert uploaded.json()["file_format"] == "xls"
    _, source_path = dataset_service.get_stored_source(source_id)
    source_bytes = source_path.read_bytes()

    result = apply(client, source_id, [{"type": "trim_whitespace", "columns": ["name"]}])
    assert result["cleaned_dataset"]["file_format"] == "xlsx"
    assert source_path.exists() and source_path.read_bytes() == source_bytes
    _, cleaned_path = dataset_service.get_stored_source(result["cleaned_dataset_id"])
    assert pd.read_excel(cleaned_path, engine="openpyxl")["name"].tolist() == ["A", "B"]


def test_drop_missing_and_numeric_conversion(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame({"metric_text": ["10", "not-a-number", "30"], "optional": ["x", None, "y"]}),
    )
    dataset_id = str(metadata["dataset_id"])
    result = apply(
        client,
        dataset_id,
        [
            {"type": "convert_numeric", "columns": ["metric_text"], "errors": "coerce"},
            {"type": "drop_missing", "columns": ["metric_text"]},
        ],
    )
    assert result["after_statistics"]["total_rows"] == 2
    assert result["after_statistics"]["missing_values"] == 0
    assert result["summary"][0]["details"]["invalid_values_coerced"] == 1
    _, path = dataset_service.get_stored_source(str(result["cleaned_dataset_id"]))
    cleaned = pd.read_csv(path)
    assert cleaned["metric_text"].tolist() == [10, 30]


def test_custom_imputation_handles_an_entirely_empty_column(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"notes": [None, None]}))
    result = apply(
        client,
        str(metadata["dataset_id"]),
        [{"type": "fill_missing", "strategy": "custom", "replacement_value": "review", "columns": ["notes"]}],
    )
    _, path = dataset_service.get_stored_source(str(result["cleaned_dataset_id"]))
    assert pd.read_csv(path)["notes"].tolist() == ["review", "review"]
    assert result["after_statistics"]["missing_values"] == 0


def test_failed_history_persistence_rolls_back_derived_dataset(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload_frame(client, pd.DataFrame({"value": [1, 2]}))
    dataset_id = str(metadata["dataset_id"])

    def fail_history_insert(self: CleaningRepository, entry: object) -> None:
        raise OSError("private database detail")

    monkeypatch.setattr(CleaningRepository, "add", fail_history_insert)
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/apply",
        json={"operations": [{"type": "trim_whitespace"}]},
    )

    assert response.status_code == 500
    assert "private database detail" not in response.text
    assert client.get("/api/v1/datasets").json()["total"] == 1
    assert len(list(dataset_service.storage_dir.glob("*.csv"))) == 1
