"""Tests for deterministic data quality scoring and API behavior."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service
from app.services.profiling_service import profiling_service
from app.services.quality_service import DataQualityService


@pytest.fixture

def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(
        dataset_service,
        "repository",
        DatasetRepository(tmp_path / "metadata.sqlite3"),
    )
    return TestClient(app)


def upload_frame(client: TestClient, frame: pd.DataFrame, filename: str = "quality.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_report(frame: pd.DataFrame):
    record = SimpleNamespace(
        dataset_id="d" * 32,
        original_filename="quality.csv",
        file_format="csv",
    )
    profile = profiling_service._build_profile(
        dataset_id=record.dataset_id,
        original_filename=record.original_filename,
        file_format=record.file_format,
        frame=frame,
    )
    return DataQualityService._build_report(record, frame, profile)


def test_dimension_formulas_overall_score_and_quality_levels() -> None:
    frame = pd.DataFrame({"value": [1, 1, 2, None], "category": ["x", "x", "y", "z"]})
    report = make_report(frame)

    assert report.dimensions.completeness.score == pytest.approx(87.5)
    assert report.dimensions.completeness.metrics["missing_values"] == 1
    assert report.dimensions.uniqueness.score == pytest.approx(
        round(100 * (1 - (0.5 * 25 / 100 + 0.5 * 2 / 7)), 2)
    )
    assert report.dimensions.validity.score == 100
    assert report.dimensions.consistency.score == 100
    assert report.dimensions.accuracy_indicator.score == 100
    expected_overall = round(
        (
            report.dimensions.completeness.score
            + report.dimensions.uniqueness.score
            + report.dimensions.validity.score
            + report.dimensions.consistency.score
            + report.dimensions.accuracy_indicator.score
        )
        / 5,
        2,
    )
    assert report.quality_score == expected_overall
    assert report.quality_level == "Excellent"
    assert DataQualityService._level(90) == "Excellent"
    assert DataQualityService._level(75) == "Good"
    assert DataQualityService._level(50) == "Fair"
    assert DataQualityService._level(49.99) == "Poor"
    assert "equal weight (20%)" in report.scoring_method


def test_quality_detects_actionable_issues_in_severity_order() -> None:
    frame = pd.DataFrame(
        {
            "customer_id": [1, 1, 2, 3, 4, 1],
            "amount": [10, 10, 11, 12, 13, 1000],
            "segment": ["Retail", "Retail", " retail ", "RETAIL", "Wholesale", "Retail"],
            "order_date": [
                "2024-01-01",
                "2024-01-01",
                "not-a-date",
                "2024-01-03",
                "2024-01-04",
                "2024-01-05",
            ],
            "notes": ["ok", "ok", " ", None, "ok", "ok"],
        }
    )
    report = make_report(frame)
    codes = {issue.code for issue in report.issues}

    assert {
        "missing_values",
        "duplicate_rows",
        "duplicate_values",
        "inconsistent_text_formatting",
        "invalid_date_values",
        "potential_numeric_outliers",
    } <= codes
    assert [
        {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}[issue.severity]
        for issue in report.issues
    ] == sorted(
        {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}[issue.severity]
        for issue in report.issues
    )
    assert all(issue.recommendation.strip() for issue in report.issues)
    assert all(set(issue.columns) <= set(map(str, frame.columns)) for issue in report.issues)
    outlier = next(issue for issue in report.issues if issue.code == "potential_numeric_outliers")
    assert outlier.columns == ["amount"]
    assert "not proof" in outlier.message
    assert "cannot be verified" in report.accuracy_disclaimer


def test_empty_and_zero_column_frames_are_explicitly_unscorable_and_json_safe() -> None:
    for frame in (pd.DataFrame(), pd.DataFrame(columns=["empty_a", "empty_b"])):
        report = make_report(frame)
        assert report.quality_score == 0
        assert report.quality_level == "Poor"
        assert all(
            getattr(report.dimensions, dimension).score == 0
            for dimension in (
                "completeness",
                "uniqueness",
                "validity",
                "consistency",
                "accuracy_indicator",
            )
        )
        assert report.issues[0].code == "dataset_empty"
        json.dumps(report.model_dump(mode="json"), allow_nan=False)


def test_mixed_values_and_non_string_column_labels_are_handled() -> None:
    mixed = pd.Series([1, "two", 2.0, None], dtype=object)
    mixed_report = make_report(pd.DataFrame({"mixed": mixed}))
    assert any(issue.code == "mixed_value_types" and issue.columns == ["mixed"] for issue in mixed_report.issues)

    numeric_text = pd.DataFrame({1: [str(number) for number in range(19)] + ["unparsed"]})
    numeric_report = make_report(numeric_text)
    invalid_issue = next(issue for issue in numeric_report.issues if issue.code == "invalid_numeric_text_values")
    assert invalid_issue.columns == ["1"]
    assert invalid_issue.affected_count == 1
    json.dumps(numeric_report.model_dump(mode="json"), allow_nan=False)


def test_quality_endpoint_returns_json_safe_report_and_preserves_source(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame(
            {
                "amount": [10, 11, 12, 13, 1000],
                "region": ["East", "east", "West", " West ", "South"],
                "order_date": ["2024-01-01", "invalid", "2024-01-03", "2024-01-04", "2024-01-05"],
            }
        ),
    )
    dataset_id = str(metadata["dataset_id"])
    _, stored_path = dataset_service.get_stored_source(dataset_id)
    original_bytes = stored_path.read_bytes()

    response = client.get(f"/api/v1/datasets/{dataset_id}/quality")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["dataset_id"] == dataset_id
    assert payload["quality_level"] in {"Excellent", "Good", "Fair", "Poor"}
    assert set(payload["dimensions"]) == {
        "completeness",
        "uniqueness",
        "validity",
        "consistency",
        "accuracy_indicator",
    }
    assert all(0 <= item["score"] <= 100 for item in payload["dimensions"].values())
    assert isinstance(payload["issues"], list)
    assert "cleaning_comparison" in payload
    json.dumps(payload, allow_nan=False)
    assert stored_path.read_bytes() == original_bytes


def test_quality_endpoint_compares_cleaning_history(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"quantity": [1, None, 2, 3]}))
    dataset_id = str(metadata["dataset_id"])
    apply_response = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/apply",
        json={
            "operations": [
                {"type": "fill_missing", "strategy": "custom", "replacement_value": 4, "columns": ["quantity"]}
            ]
        },
    )
    assert apply_response.status_code == 201, apply_response.text

    response = client.get(f"/api/v1/datasets/{dataset_id}/quality")

    assert response.status_code == 200, response.text
    comparison = response.json()["cleaning_comparison"]
    assert comparison["version_number"] == 1
    assert comparison["before"]["dataset_id"] == dataset_id
    assert comparison["after"]["dataset_id"] == apply_response.json()["cleaned_dataset_id"]
    assert comparison["after"]["dimensions"]["completeness"]["score"] > comparison["before"]["dimensions"]["completeness"]["score"]
    assert comparison["score_delta"] > 0


def test_quality_endpoint_unknown_dataset_returns_existing_error_shape(client: TestClient) -> None:
    response = client.get(f"/api/v1/datasets/{'a' * 32}/quality")

    assert response.status_code == 404
    assert response.json()["message"] == "Dataset not found."


def test_quality_route_is_registered_in_openapi() -> None:
    operation = app.openapi()["paths"]["/api/v1/datasets/{dataset_id}/quality"]["get"]

    assert operation["summary"] == "Calculate data quality scores and issues"
    assert "200" in operation["responses"]
