"""Tests for deterministic profiling of uploaded CSV and Excel datasets."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xlwt
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.profiles import DatasetProfileResponse
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service
from app.services.profiling_service import profiling_service


@pytest.fixture

def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(
        dataset_service,
        "repository",
        DatasetRepository(tmp_path / "metadata.sqlite3"),
    )
    return TestClient(app)


def upload(client: TestClient, name: str, content: bytes, mime: str) -> dict[str, object]:
    response = client.post("/api/v1/datasets/upload", files={"file": (name, content, mime)})
    assert response.status_code == 201, response.text
    return response.json()


def make_xlsx() -> bytes:
    output = BytesIO()
    pd.DataFrame({"revenue": [2, 4], "group": ["A", "B"]}).to_excel(
        output, index=False, engine="openpyxl"
    )
    return output.getvalue()


def make_xls() -> bytes:
    workbook = xlwt.Workbook()
    sheet = workbook.add_sheet("Data")
    for column, value in enumerate(("revenue", "group")):
        sheet.write(0, column, value)
    sheet.write(1, 0, 2)
    sheet.write(1, 1, "A")
    sheet.write(2, 0, 4)
    sheet.write(2, 1, "B")
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def sample_csv() -> bytes:
    return (
        "amount,segment,order_date,notes,flag\n"
        '10," Retail",2024-01-01,alpha,true\n'
        '20,retail,2024-01-02," ",false\n'
        "30,Enterprise,2024-01-03,,true\n"
        "40,Retail,not-a-date,beta,false\n"
        "1000,Enterprise,2024-01-05,beta,true\n"
        "30,Enterprise,2024-01-03,,true\n"
    ).encode()


def test_profile_csv_calculates_expected_statistics_and_warnings(client: TestClient) -> None:
    metadata = upload(client, "profile.csv", sample_csv(), "text/csv")
    response = client.get(f"/api/v1/datasets/{metadata['dataset_id']}/profile")

    assert response.status_code == 200, response.text
    profile = response.json()
    stats = profile["statistics"]
    assert stats["total_rows"] == 6
    assert stats["total_columns"] == 5
    assert stats["total_missing_cells"] == 2
    assert stats["missing_cell_percentage"] == pytest.approx(2 / 30 * 100)
    assert stats["total_duplicate_rows"] == 1
    assert stats["memory_usage_bytes"] > 0
    assert stats["numeric_columns"] == 1
    assert stats["categorical_columns"] == 3
    assert stats["date_columns"] == 1

    columns = {column["column_name"]: column for column in profile["columns"]}
    amount = columns["amount"]["numeric_statistics"]
    assert columns["amount"]["detected_data_type"] == "numeric"
    assert amount["non_null_numeric_count"] == 6
    assert amount["mean"] == pytest.approx(188.3333333333)
    assert amount["median"] == 30
    assert amount["mode"] == 30
    assert amount["minimum"] == 10
    assert amount["maximum"] == 1000
    assert amount["standard_deviation"] == pytest.approx(397.7645869942)
    assert amount["variance"] == pytest.approx(158216.6666666667)
    assert amount["first_quartile"] == pytest.approx(22.5)
    assert amount["third_quartile"] == pytest.approx(37.5)
    assert amount["interquartile_range"] == pytest.approx(15)
    assert amount["outlier_count"] == 1
    assert amount["outlier_lower_bound"] == pytest.approx(0)
    assert amount["outlier_upper_bound"] == pytest.approx(60)

    segment = columns["segment"]["categorical_statistics"]
    assert segment["unique_category_count"] == 4
    assert segment["inconsistent_formatting_count"] == 3
    assert segment["frequency_distribution"][0] == {
        "value": "Enterprise",
        "count": 3,
        "percentage": 50.0,
    }
    notes = columns["notes"]["categorical_statistics"]
    assert columns["notes"]["missing_count"] == 2
    assert notes["empty_strings_count"] == 1
    assert len(notes["frequency_distribution"]) <= 10

    dates = columns["order_date"]["date_statistics"]
    assert columns["order_date"]["detected_data_type"] == "date"
    assert dates["earliest_date"].startswith("2024-01-01")
    assert dates["latest_date"].startswith("2024-01-05")
    assert dates["date_range_days"] == pytest.approx(4)
    assert dates["invalid_date_count"] == 1
    assert dates["missing_date_count"] == 0

    warning_codes = {warning["code"] for warning in profile["warnings"]}
    assert {
        "duplicate_rows",
        "potential_numeric_outliers",
        "high_missing_percentage",
        "invalid_dates",
        "date_values_stored_as_text",
        "inconsistent_category_formatting",
    } <= warning_codes
    json.dumps(profile, allow_nan=False)


def test_profile_excel_workbooks(client: TestClient) -> None:
    xlsx = upload(
        client,
        "profile.xlsx",
        make_xlsx(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    xls = upload(client, "profile.xls", make_xls(), "application/vnd.ms-excel")

    for metadata in (xlsx, xls):
        response = client.get(f"/api/v1/datasets/{metadata['dataset_id']}/profile")
        assert response.status_code == 200, response.text
        profile = response.json()
        assert profile["statistics"]["total_rows"] == 2
        assert profile["statistics"]["numeric_columns"] == 1
        assert next(column for column in profile["columns"] if column["column_name"] == "revenue")[
            "numeric_statistics"
        ]["mean"] == pytest.approx(3)


def test_profile_of_empty_frame_has_zero_percentages_and_finite_values() -> None:
    profile: DatasetProfileResponse = profiling_service._build_profile(
        dataset_id="a" * 32,
        original_filename="empty.csv",
        file_format="csv",
        frame=pd.DataFrame(),
    )

    assert profile.statistics.total_rows == 0
    assert profile.statistics.total_columns == 0
    assert profile.statistics.missing_cell_percentage == 0
    assert profile.statistics.total_duplicate_rows == 0
    assert profile.columns == []
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)


def test_profile_emits_type_constant_and_cardinality_warnings() -> None:
    frame = pd.DataFrame(
        {
            "amount_text": [str(value) for value in range(27)] + ["unknown"] * 3,
            "customer_id": [f"{value:04d}" for value in range(30)],
            "constant": ["same"] * 30,
            "high_cardinality": [f"item-{value}" for value in range(30)],
        }
    )
    profile = profiling_service._build_profile(
        dataset_id="b" * 32,
        original_filename="warnings.csv",
        file_format="csv",
        frame=frame,
    )
    warnings = profile.warnings
    assert any(
        warning.code == "potentially_incorrect_data_type" and warning.column_name == "amount_text"
        for warning in warnings
    )
    assert not any(
        warning.code == "potentially_incorrect_data_type" and warning.column_name == "customer_id"
        for warning in warnings
    )
    customer_id = next(
        column for column in profile.columns if column.column_name == "customer_id"
    )
    assert customer_id.detected_data_type == "categorical"
    assert any(
        warning.code == "constant_column" and warning.column_name == "constant"
        for warning in warnings
    )
    assert any(
        warning.code == "high_cardinality_category" and warning.column_name == "high_cardinality"
        for warning in warnings
    )


def test_profile_converts_non_finite_numeric_statistics_to_null() -> None:
    profile = profiling_service._build_profile(
        dataset_id="c" * 32,
        original_filename="non-finite.csv",
        file_format="csv",
        frame=pd.DataFrame({"metric": [1.0, np.inf, -np.inf, np.nan]}),
    )
    metric = profile.columns[0].numeric_statistics

    assert metric is not None
    assert metric.non_null_numeric_count == 3
    assert metric.mean == 1
    assert metric.standard_deviation is None
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)


def test_profile_rejects_unknown_dataset(client: TestClient) -> None:
    response = client.get(f"/api/v1/datasets/{'a' * 32}/profile")

    assert response.status_code == 404
    assert response.json()["message"] == "Dataset not found."
