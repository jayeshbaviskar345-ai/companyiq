"""Tests for deterministic automated EDA and KPI discovery."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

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


def upload_frame(client: TestClient, frame: pd.DataFrame, filename: str = "analysis.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def analyze(client: TestClient, dataset_id: str, query: str = "") -> dict[str, object]:
    response = client.get(f"/api/v1/datasets/{dataset_id}/analysis{query}")
    assert response.status_code == 200, response.text
    payload = response.json()
    json.dumps(payload, allow_nan=False)
    return payload


def sales_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [1, 1, 2, 3],
            "customer_id": [10, 10, 20, 30],
            "order_date": ["2024-01-01", "2024-01-15", "2024-02-01", "2024-03-01"],
            "product": ["A", "B", "A", "C"],
            "revenue": [100.0, 50.0, 200.0, 50.0],
            "profit": [20.0, 10.0, 50.0, 5.0],
            "units_sold": [1, 2, 2, 1],
        }
    )


def test_sales_dataset_classification_kpis_descriptive_stats_and_chart_data(client: TestClient) -> None:
    metadata = upload_frame(client, sales_data())
    _, stored_path = dataset_service.get_stored_source(str(metadata["dataset_id"]))
    original_bytes = stored_path.read_bytes()
    payload = analyze(client, str(metadata["dataset_id"]))

    classification = payload["classification"]
    assert classification["likely_category"] == "sales"
    assert "order_id" in classification["identifier_columns"]
    assert "order_date" in classification["time_columns"]
    assert {"revenue", "profit", "units_sold"} <= set(classification["measure_columns"])
    assert "product" in classification["dimension_columns"]

    kpis = {item["name"]: item for item in payload["kpis"]}
    assert kpis["Total revenue"]["value"] == pytest.approx(400)
    assert kpis["Profit margin"]["value"] == pytest.approx(21.25)
    assert kpis["Average order value"]["value"] == pytest.approx(400 / 3)
    assert kpis["Distinct customers"]["value"] == 3
    assert kpis["Total units_sold"]["value"] == 6
    assert kpis["Profit margin"]["formula"] == "sum(profit) / sum(revenue) × 100"
    assert kpis["Profit margin"]["source_columns"] == ["profit", "revenue"]

    revenue_stats = next(item for item in payload["numeric_distributions"] if item["column_name"] == "revenue")
    assert revenue_stats["mean"] == pytest.approx(100)
    assert revenue_stats["median"] == pytest.approx(75)
    assert revenue_stats["minimum"] == pytest.approx(50)
    assert revenue_stats["maximum"] == pytest.approx(200)
    assert len(next(item for item in payload["categorical_distributions"] if item["column_name"] == "product")["top_values"]) == 3
    assert payload["time_trends"]
    revenue_trend = next(item for item in payload["time_trends"] if item["metric_column"] == "revenue")
    assert sum(point["value"] for point in revenue_trend["points"]) == pytest.approx(400)
    assert payload["correlations"]
    assert payload["data_quality_summary"]["dataset_id"] == metadata["dataset_id"]
    assert "association and do not establish causation" in payload["analysis_notes"][1]
    assert stored_path.read_bytes() == original_bytes


def test_date_filter_applies_to_statistics_kpis_and_trends(client: TestClient) -> None:
    metadata = upload_frame(client, sales_data())
    payload = analyze(
        client,
        str(metadata["dataset_id"]),
        "?date_column=order_date&start_date=2024-02-01&end_date=2024-02-29",
    )

    assert payload["scope"]["total_rows"] == 4
    assert payload["scope"]["analyzed_rows"] == 1
    assert payload["scope"]["date_column"] == "order_date"
    assert payload["scope"]["start_date"] == "2024-02-01"
    kpis = {item["name"]: item["value"] for item in payload["kpis"]}
    assert kpis["Total revenue"] == pytest.approx(200)
    assert payload["time_trends"]
    assert sum(point["value"] for point in next(item for item in payload["time_trends"] if item["metric_column"] == "revenue")["points"]) == pytest.approx(200)


def test_marketing_conversion_rate_is_only_emitted_when_both_columns_exist(client: TestClient) -> None:
    frame = pd.DataFrame(
        {"campaign": ["spring", "summer"], "clicks": [100, 200], "conversions": [5, 10], "cost": [20, 40]}
    )
    metadata = upload_frame(client, frame)
    payload = analyze(client, str(metadata["dataset_id"]))

    assert payload["classification"]["likely_category"] == "marketing"
    conversion_rate = next(item for item in payload["kpis"] if item["name"] == "Conversion rate")
    assert conversion_rate["value"] == pytest.approx(5)
    assert conversion_rate["source_columns"] == ["conversions", "clicks"]

    incomplete = upload_frame(client, pd.DataFrame({"campaign": ["spring"], "conversions": [2]}), "incomplete.csv")
    incomplete_payload = analyze(client, str(incomplete["dataset_id"]))
    unavailable = next(item for item in incomplete_payload["unavailable_kpis"] if item["name"] == "Conversion rate")
    assert "no numeric clicks" in unavailable["reason"]
    assert not any(item["name"] == "Conversion rate" for item in incomplete_payload["kpis"])


def test_finance_and_hr_datasets_get_category_appropriate_metrics(client: TestClient) -> None:
    finance = upload_frame(
        client,
        pd.DataFrame({"account_code": ["A", "B"], "revenue": [500, 700], "net_income": [50, 140], "operating_expense": [300, 400]}),
        "finance.csv",
    )
    finance_payload = analyze(client, str(finance["dataset_id"]))
    assert finance_payload["classification"]["likely_category"] == "finance"
    finance_kpis = {item["name"]: item["value"] for item in finance_payload["kpis"]}
    assert finance_kpis["Profit margin"] == pytest.approx(15.83, abs=0.01)
    assert "Average order value" not in finance_kpis

    hr = upload_frame(
        client,
        pd.DataFrame({"employee_id": [101, 102, 103], "department": ["Ops", "Sales", "Ops"], "salary": [60000, 72000, 68000]}),
        "employees.csv",
    )
    hr_payload = analyze(client, str(hr["dataset_id"]))
    assert hr_payload["classification"]["likely_category"] == "hr"
    hr_kpis = {item["name"]: item["value"] for item in hr_payload["kpis"]}
    assert hr_kpis["Distinct employees"] == 3
    assert "Total revenue" not in hr_kpis


def test_operations_and_general_data_do_not_assume_revenue(client: TestClient) -> None:
    operations = upload_frame(
        client,
        pd.DataFrame({"warehouse": ["North", "South"], "inventory_stock": [20, 15], "shipment_date": ["2024-01-01", "2024-01-02"]}),
        "operations.csv",
    )
    operations_payload = analyze(client, str(operations["dataset_id"]))
    assert operations_payload["classification"]["likely_category"] == "operations"
    assert not any(item["name"] == "Total revenue" for item in operations_payload["kpis"])

    general = upload_frame(client, pd.DataFrame({"temperature": [10, 12, 14], "group": ["x", "y", "x"]}), "general.csv")
    general_payload = analyze(client, str(general["dataset_id"]))
    assert general_payload["classification"]["likely_category"] == "general"
    assert any(item["name"] == "Average temperature" for item in general_payload["kpis"])
    assert not any(item["name"] == "Total revenue" for item in general_payload["kpis"])


def test_correlations_trends_patterns_and_output_limits(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "record_date": pd.date_range("2024-01-01", periods=12, freq="MS").strftime("%Y-%m-%d"),
            "measure_x": list(range(1, 13)),
            "measure_y": [2 * value for value in range(1, 13)],
            "label": ["a"] * 11 + ["b"],
        }
    )
    metadata = upload_frame(client, frame)
    payload = analyze(client, str(metadata["dataset_id"]), "?max_trend_points=1&max_correlations=1&top_categories=1")

    assert len(payload["time_trends"][0]["points"]) == 1
    assert len(payload["correlations"]) == 1
    assert payload["correlations"][0]["coefficient"] == pytest.approx(1)
    pattern_codes = {item["code"] for item in payload["patterns"]}
    assert "strong_pairwise_correlation" in pattern_codes
    assert "dominant_category" in pattern_codes


def test_empty_and_mixed_type_datasets_are_json_safe_and_explain_unavailable_metrics(client: TestClient) -> None:
    source = upload_frame(client, pd.DataFrame({"category": ["only-row"], "amount": [None]}), "empty-source.csv")
    cleaned = client.post(
        f"/api/v1/datasets/{source['dataset_id']}/clean/apply",
        json={"operations": [{"type": "drop_missing"}]},
    )
    assert cleaned.status_code == 201, cleaned.text
    empty_payload = analyze(client, str(cleaned.json()["cleaned_dataset_id"]))
    assert empty_payload["scope"]["total_rows"] == 0
    assert empty_payload["kpis"] == []
    assert empty_payload["unavailable_kpis"]
    assert empty_payload["data_quality_summary"]["quality_level"] == "Poor"

    mixed = upload_frame(client, pd.DataFrame({"segment": ["A", "B", "C"], "score": [1, 2, 3]}), "mixed.csv")
    mixed_payload = analyze(client, str(mixed["dataset_id"]))
    assert mixed_payload["numeric_distributions"]
    assert all(np.isfinite(item["mean"]) for item in mixed_payload["numeric_distributions"] if item["mean"] is not None)
    json.dumps(mixed_payload, allow_nan=False)

    numeric_text_values = [str(value) for value in range(1, 20)] + ["not-recorded"]
    numeric_text = upload_frame(client, pd.DataFrame({"revenue": numeric_text_values}), "mixed-numeric-text.csv")
    numeric_text_payload = analyze(client, str(numeric_text["dataset_id"]))
    assert "revenue" in numeric_text_payload["classification"]["measure_columns"]
    revenue_distribution = numeric_text_payload["numeric_distributions"][0]
    assert revenue_distribution["count"] == 19
    assert revenue_distribution["invalid_value_count"] == 1
    assert revenue_distribution["missing_count"] == 0
    total_revenue = next(item for item in numeric_text_payload["kpis"] if item["name"] == "Total revenue")
    assert total_revenue["value"] == pytest.approx(sum(range(1, 20)))


def test_analysis_rejects_invalid_date_filters_and_enforces_query_validation(client: TestClient) -> None:
    metadata = upload_frame(client, sales_data())
    dataset_id = str(metadata["dataset_id"])

    reversed_range = client.get(f"/api/v1/datasets/{dataset_id}/analysis?start_date=2024-03-01&end_date=2024-01-01")
    assert reversed_range.status_code == 422
    assert "on or before" in reversed_range.json()["message"]

    invalid_column = client.get(f"/api/v1/datasets/{dataset_id}/analysis?date_column=revenue")
    assert invalid_column.status_code == 422

    no_dates = upload_frame(client, pd.DataFrame({"metric": [1, 2, 3]}), "no_date.csv")
    needs_date = client.get(f"/api/v1/datasets/{no_dates['dataset_id']}/analysis?start_date=2024-01-01")
    assert needs_date.status_code == 422

    bad_limit = client.get(f"/api/v1/datasets/{dataset_id}/analysis?top_categories=1000")
    assert bad_limit.status_code == 422


def test_unknown_dataset_and_openapi_contract(client: TestClient) -> None:
    missing = client.get(f"/api/v1/datasets/{'f' * 32}/analysis")
    assert missing.status_code == 404
    assert missing.json()["message"] == "Dataset not found."

    operation = app.openapi()["paths"]["/api/v1/datasets/{dataset_id}/analysis"]["get"]
    assert operation["summary"] == "Run automated exploratory data analysis"
    assert "200" in operation["responses"]
