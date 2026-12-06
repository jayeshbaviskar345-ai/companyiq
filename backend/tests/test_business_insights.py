"""Tests for deterministic business intelligence findings."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(dataset_service, "repository", DatasetRepository(tmp_path / "metadata.sqlite3"))
    return TestClient(app)


def upload_frame(client: TestClient, frame: pd.DataFrame, filename: str = "insights.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def get_insights(
    client: TestClient,
    dataset_id: str,
    params: list[tuple[str, str]] | None = None,
) -> dict[str, object]:
    response = client.get(f"/api/v1/datasets/{dataset_id}/business-insights", params=params or [])
    assert response.status_code == 200, response.text
    payload = response.json()
    json.dumps(payload, allow_nan=False)
    return payload


def test_sales_insights_use_measured_periods_costs_and_segment_chart_data(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "order_id": list(range(1, 13)),
            "customer_id": [f"C{index % 3}" for index in range(12)],
            "order_date": pd.date_range("2024-01-01", periods=12, freq="MS").strftime("%Y-%m-%d"),
            "region": ["North", "South", "East", "West"] * 3,
            "product": ["A", "B", "C"] * 4,
            "revenue": [100, 110, 120, 130, 50, 40, 35, 30, 25, 20, 18, 15],
            "profit": [20, 22, 24, 26, 5, 4, 3, 2, 1, 0, -1, -2],
            "operating_cost": [50, 52, 54, 56, 70, 75, 80, 85, 90, 95, 100, 110],
        }
    )
    metadata = upload_frame(client, frame)
    payload = get_insights(client, str(metadata["dataset_id"]))

    assert payload["likely_dataset_category"] == "sales"
    assert payload["scope"]["analyzed_rows"] == 12
    assert payload["quality_context"]["quality_score"] <= 100
    assert payload["finding_count"] == len(payload["findings"])
    categories = {finding["category"] for finding in payload["findings"]}
    assert "Risk" in categories
    assert "Performance" in categories
    assert "Opportunity" in categories
    trends = [finding for finding in payload["findings"] if "latest-period change" in finding["supporting_metric"].lower()]
    assert any("revenue" in finding["supporting_metric"].lower() and finding["metric_value"] < 0 for finding in trends)
    assert any("operating_cost" in finding["supporting_metric"].lower() and finding["metric_value"] > 0 for finding in trends)
    cost_trend = next(finding for finding in trends if "operating_cost" in finding["supporting_metric"].lower())
    assert "increased" in cost_trend["title"]
    assert cost_trend["category"] == "Risk"
    assert all(finding["source_columns"] for finding in payload["findings"] if finding["category"] != "Risk" or finding["supporting_metric"] != "duplicate_rows")
    assert payload["findings"] == sorted(
        payload["findings"],
        key=lambda item: (-item["importance_score"], -item["evidence_strength"], item["title"].casefold(), item["finding_id"]),
    )
    assert any("No external targets" in item for item in payload["limitations"])


def test_customer_concentration_is_only_reported_when_customer_and_revenue_data_support_it(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "customer_id": ["A"] * 8 + ["B", "C", "D", "E"],
            "order_id": range(12),
            "revenue": [100] * 8 + [20, 15, 10, 5],
            "region": ["North", "South", "East", "West"] * 3,
        }
    )
    metadata = upload_frame(client, frame)
    payload = get_insights(client, str(metadata["dataset_id"]))
    concentration = next(item for item in payload["findings"] if item["supporting_metric"] == "Largest customer share of positive revenue")
    assert concentration["metric_value"] == pytest.approx(8 * 100 / 850 * 100)
    assert concentration["source_columns"] == ["customer_id", "revenue"]
    assert "not evidence that the relationship is at risk" in concentration["explanation"]
    assert "customer_id" not in concentration["explanation"]
    assert "largest_customer" not in concentration["evidence"]

    unsupported = upload_frame(
        client,
        pd.DataFrame({"customer_id": ["A", "B", "C"], "revenue": [100, 20, 10]}),
        "small-customers.csv",
    )
    unsupported_payload = get_insights(client, str(unsupported["dataset_id"]))
    assert not any(item["supporting_metric"] == "Largest customer share of positive revenue" for item in unsupported_payload["findings"])


def test_hr_data_does_not_invent_revenue_and_reports_scope_limitations(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame(
            {
                "employee_id": [101, 102, 103, 104],
                "department": ["Sales", "Operations", "Sales", "Finance"],
                "salary": [60000, 72000, 68000, 75000],
                "performance_score": [4.1, 3.6, 4.4, 3.9],
            }
        ),
        "employees.csv",
    )
    payload = get_insights(client, str(metadata["dataset_id"]))
    assert payload["likely_dataset_category"] == "hr"
    assert not any("revenue" in finding["supporting_metric"].lower() for finding in payload["findings"])
    assert any("No valid date/time" in item for item in payload["limitations"])
    assert any("Fewer than 10 rows" in item for item in payload["limitations"])
    assert payload["cleaning_context"]["has_cleaning_history"] is False


def test_finance_and_marketing_findings_reuse_calculated_business_kpis(client: TestClient) -> None:
    finance = upload_frame(
        client,
        pd.DataFrame(
            {
                "account_code": ["A", "B", "C", "D", "E"],
                "revenue": [100, 110, 120, 90, 80],
                "net_income": [-10, -5, 2, -12, -8],
                "operating_expense": [115, 120, 125, 110, 105],
            }
        ),
        "finance.csv",
    )
    finance_payload = get_insights(client, str(finance["dataset_id"]))
    assert finance_payload["likely_dataset_category"] == "finance"
    negative_margin = next(item for item in finance_payload["findings"] if item["supporting_metric"] == "Profit margin")
    assert negative_margin["metric_value"] < 0
    assert negative_margin["category"] == "Risk"

    marketing = upload_frame(
        client,
        pd.DataFrame(
            {
                "campaign": ["A", "B", "C", "D", "E"],
                "clicks": [100, 120, 90, 140, 110],
                "conversions": [5, 6, 3, 7, 5],
                "spend": [20, 24, 18, 28, 22],
            }
        ),
        "marketing.csv",
    )
    marketing_payload = get_insights(client, str(marketing["dataset_id"]))
    assert marketing_payload["likely_dataset_category"] == "marketing"
    assert not any("revenue" in item["supporting_metric"].lower() for item in marketing_payload["findings"])
    assert marketing_payload["classification"]["likely_category"] == "marketing"


def test_date_filter_applies_to_period_comparison_and_max_findings(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "report_date": pd.date_range("2024-01-01", periods=8, freq="MS").strftime("%Y-%m-%d"),
            "revenue": [10, 20, 30, 40, 35, 30, 25, 20],
            "operating_cost": [30, 35, 40, 45, 55, 65, 75, 85],
        }
    )
    metadata = upload_frame(client, frame)
    payload = get_insights(
        client,
        str(metadata["dataset_id"]),
        [("date_column", "report_date"), ("start_date", "2024-03-01"), ("end_date", "2024-08-31"), ("max_findings", "1")],
    )
    assert payload["scope"]["analyzed_rows"] == 6
    assert payload["scope"]["date_column"] == "report_date"
    assert payload["scope"]["start_date"] == "2024-03-01"
    assert payload["finding_count"] <= 1
    assert "full stored dataset" in payload["quality_context"]["scope_note"]
    assert any("capped at 1" in item for item in payload["limitations"])


def test_large_observed_period_change_is_flagged_as_anomaly_without_a_causal_claim(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame(
            {
                "event_date": pd.date_range("2025-01-01", periods=5, freq="MS").strftime("%Y-%m-%d"),
                "revenue": [10, 11, 10, 100, 250],
            }
        ),
    )
    payload = get_insights(client, str(metadata["dataset_id"]))
    anomaly = next(item for item in payload["findings"] if item["category"] == "Anomaly")
    assert anomaly["metric_value"] >= 50
    assert anomaly["source_columns"] == ["event_date", "revenue"]
    assert "does not establish a cause" in anomaly["explanation"]


def test_neutral_metric_period_change_is_reported_without_assuming_business_direction(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame(
            {
                "event_date": pd.date_range("2025-01-01", periods=5, freq="MS").strftime("%Y-%m-%d"),
                "temperature": [10, 11, 12, 13, 15],
            }
        ),
    )
    payload = get_insights(client, str(metadata["dataset_id"]))
    trend = next(item for item in payload["findings"] if item["supporting_metric"] == "Latest-period change in temperature")
    assert trend["category"] == "Trend"
    assert "increased" in trend["title"]
    assert "improved" not in trend["title"]


def test_dataset_with_no_interpretable_signal_returns_limitations_and_json_safe_output(client: TestClient) -> None:
    metadata = upload_frame(client, pd.DataFrame({"label": ["x", "y", "z"], "value": [1, 1, 1]}))
    payload = get_insights(client, str(metadata["dataset_id"]))
    assert payload["findings"] == []
    assert payload["finding_count"] == 0
    assert any("No finding met" in item for item in payload["limitations"])
    json.dumps(payload, allow_nan=False)


def test_cleaning_lineage_is_included_and_route_validation_is_stable(client: TestClient) -> None:
    metadata = upload_frame(
        client,
        pd.DataFrame({"region": ["North", "North", "South"], "revenue": [100, 100, 50]}),
    )
    dataset_id = str(metadata["dataset_id"])
    applied = client.post(f"/api/v1/datasets/{dataset_id}/clean/apply", json={"operations": [{"type": "drop_duplicates"}]})
    assert applied.status_code == 201, applied.text
    cleaned_id = str(applied.json()["cleaned_dataset_id"])
    payload = get_insights(client, cleaned_id)
    assert payload["cleaning_context"]["has_cleaning_history"] is True
    assert payload["cleaning_context"]["latest_cleaned_dataset_id"] == cleaned_id
    assert any("Cleaning history indicates" in item for item in payload["limitations"])

    missing = client.get(f"/api/v1/datasets/{'f' * 32}/business-insights")
    assert missing.status_code == 404
    assert missing.json()["message"] == "Dataset not found."
    invalid_limit = client.get(f"/api/v1/datasets/{dataset_id}/business-insights?max_findings=0")
    assert invalid_limit.status_code == 422
    invalid_date = client.get(f"/api/v1/datasets/{dataset_id}/business-insights?date_column=revenue")
    assert invalid_date.status_code == 422
    operation = app.openapi()["paths"]["/api/v1/datasets/{dataset_id}/business-insights"]["get"]
    assert operation["summary"] == "Generate deterministic business insights"
    assert "200" in operation["responses"]
