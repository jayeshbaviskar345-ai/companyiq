"""Tests for bounded, deterministic chart recommendations."""

from __future__ import annotations

import json
import math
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


def upload_frame(client: TestClient, frame: pd.DataFrame, name: str = "charts.csv") -> dict[str, object]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (name, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def request_charts(
    client: TestClient,
    dataset_id: str,
    params: list[tuple[str, str]] | None = None,
) -> dict[str, object]:
    response = client.get(f"/api/v1/datasets/{dataset_id}/charts", params=params or [])
    assert response.status_code == 200, response.text
    payload = response.json()
    json.dumps(payload, allow_nan=False)
    return payload


def sales_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [1, 1, 2, 3, 4, 5],
            "customer_id": [10, 10, 20, 30, 40, 50],
            "order_date": ["2024-01-01", "2024-01-15", "2024-02-01", "2024-03-01", "2024-04-01", "2024-05-01"],
            "region": ["North", "South", "North", "East", "South", "West"],
            "product": ["A", "B", "A", "C", "B", "C"],
            "revenue": [10.0, 20.0, 15.0, 25.0, 20.0, 30.0],
            "profit": [1.0, 4.0, 3.0, 5.0, 6.0, 10.0],
            "unit_price": [5.0, 10.0, 7.5, 8.0, 10.0, 15.0],
        }
    )


def test_sales_dataset_gets_time_category_distribution_numeric_and_relationship_charts(client: TestClient) -> None:
    metadata = upload_frame(client, sales_frame())
    payload = request_charts(client, str(metadata["dataset_id"]))
    charts = payload["charts"]
    types = {item["chart_type"] for item in charts}

    assert payload["chart_count"] == len(charts)
    assert {"line", "bar", "donut", "histogram", "scatter", "heatmap"} <= types
    assert len({item["chart_id"] for item in charts}) == len(charts)
    assert all(item["x_axis"]["data_key"] for item in charts)
    assert all(item["source_columns"] for item in charts)
    assert all(len(item["data"]) <= 500 for item in charts)

    revenue_bar = next(item for item in charts if item["chart_type"] == "bar" and "revenue" in item["source_columns"])
    assert revenue_bar["group_by"] in {"region", "product"}
    assert revenue_bar["y_axis"][0]["aggregation"] == "sum"
    assert "customer_id" not in revenue_bar["source_columns"]
    assert "order_id" not in revenue_bar["source_columns"]

    line = next(item for item in charts if item["chart_type"] == "line")
    assert line["x_axis"]["data_type"] == "date"
    assert line["source_columns"][0] == "order_date"

    histogram = next(item for item in charts if item["chart_type"] == "histogram")
    assert all(row["count"] >= 0 for row in histogram["data"])
    assert histogram["x_axis"]["data_key"] == "bin_start"


def test_chart_type_filter_caps_sorting_and_grouping_are_applied(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "segment": ["z", "a", "m", "z", "z", "a", "m", "z"],
            "metric": [8, 1, 3, 2, 4, 5, 6, 7],
            "record_id": range(1, 9),
        }
    )
    metadata = upload_frame(client, frame)
    payload = request_charts(
        client,
        str(metadata["dataset_id"]),
        [
            ("chart_types", "bar"),
            ("max_charts", "1"),
            ("max_categories", "2"),
            ("sort_by", "category"),
            ("sort_order", "asc"),
        ],
    )

    assert payload["chart_count"] == 1
    chart = payload["charts"][0]
    assert chart["chart_type"] == "bar"
    assert chart["group_by"] == "segment"
    assert chart["sort_by"] == "category"
    assert chart["sort_order"] == "asc"
    assert len(chart["data"]) <= 2
    categories = [item["category"] for item in chart["data"]]
    assert categories == sorted(categories)
    assert "record_id" not in chart["source_columns"]
    assert payload["applied_chart_types"] == ["bar"]


def test_date_filter_is_inclusive_and_line_charts_require_valid_dates(client: TestClient) -> None:
    metadata = upload_frame(client, sales_frame())
    payload = request_charts(
        client,
        str(metadata["dataset_id"]),
        [
            ("date_column", "order_date"),
            ("start_date", "2024-02-01"),
            ("end_date", "2024-03-01"),
            ("chart_types", "line"),
        ],
    )
    assert payload["chart_count"] >= 1
    assert payload["date_column"] == "order_date"
    assert payload["start_date"] == "2024-02-01"
    assert payload["end_date"] == "2024-03-01"
    assert all(len(item["data"]) <= 500 for item in payload["charts"])

    no_date = upload_frame(
        client,
        pd.DataFrame({"segment": ["A", "B", "A", "B"], "score": [1, 2, 3, 4]}),
        "no-date.csv",
    )
    no_date_payload = request_charts(
        client,
        str(no_date["dataset_id"]),
        [("chart_types", "line")],
    )
    assert no_date_payload["chart_count"] == 0
    assert any("No valid date/time" in note for note in no_date_payload["notes"])


def test_date_only_dataset_uses_record_count_without_inventing_source_column(client: TestClient) -> None:
    dated = upload_frame(
        client,
        pd.DataFrame({"event_date": ["2024-01-01", "2024-02-01", "2024-03-01"]}),
        "date-only.csv",
    )
    payload = request_charts(client, str(dated["dataset_id"]), [("chart_types", "line")])
    line = next(item for item in payload["charts"] if item["chart_type"] == "line")
    assert line["y_axis"][0]["aggregation"] == "count"
    assert line["source_columns"] == ["event_date"]
    assert all("record_count" in point for point in line["data"])

    one_period = upload_frame(
        client,
        pd.DataFrame({"event_date": ["2024-01-01"]}),
        "one-period.csv",
    )
    one_period_payload = request_charts(
        client, str(one_period["dataset_id"]), [("chart_types", "line")]
    )
    assert one_period_payload["chart_count"] == 0
    assert any("at least two valid" in note for note in one_period_payload["notes"])


def test_small_categories_get_donut_but_high_cardinality_does_not(client: TestClient) -> None:
    small = upload_frame(
        client,
        pd.DataFrame({"status": ["open", "closed", "open", "pending", "closed"]}),
        "small-categories.csv",
    )
    small_payload = request_charts(client, str(small["dataset_id"]), [("chart_types", "donut")])
    donut = next(item for item in small_payload["charts"] if item["chart_type"] == "donut")
    assert sum(row["percentage"] for row in donut["data"]) == pytest.approx(100)
    assert all(row["count"] >= 0 for row in donut["data"])

    high = upload_frame(
        client,
        pd.DataFrame({"category": [f"category-{index % 12}" for index in range(36)]}),
        "high-cardinality.csv",
    )
    high_payload = request_charts(client, str(high["dataset_id"]), [("chart_types", "donut")])
    assert high_payload["chart_count"] == 0


def test_histograms_and_scatter_points_are_json_safe_for_missing_invalid_and_infinite_values(client: TestClient) -> None:
    frame = pd.DataFrame(
        {
            "group": ["A", "A", "B", "B", "C", "C", "A", "B"],
            "measure_a": [1.0, 2.0, 3.0, np.inf, 5.0, 6.0, np.nan, 8.0],
            "measure_b": [2.0, 4.0, 5.0, 8.0, 10.0, 11.0, 13.0, 16.0],
        }
    )
    metadata = upload_frame(client, frame)
    payload = request_charts(
        client,
        str(metadata["dataset_id"]),
        [("max_data_points", "3")],
    )

    assert all(len(item["data"]) <= 3 for item in payload["charts"] if item["chart_type"] == "scatter")
    for chart in payload["charts"]:
        for row in chart["data"]:
            for value in row.values():
                assert not isinstance(value, float) or math.isfinite(value)
    json.dumps(payload, allow_nan=False)


def test_chart_query_validation_unknown_dataset_and_openapi_contract(client: TestClient) -> None:
    unknown = client.get(f"/api/v1/datasets/{'f' * 32}/charts")
    assert unknown.status_code == 404

    metadata = upload_frame(client, sales_frame())
    dataset_id = str(metadata["dataset_id"])
    invalid_type = client.get(f"/api/v1/datasets/{dataset_id}/charts?chart_types=radar")
    assert invalid_type.status_code == 422
    invalid_limit = client.get(f"/api/v1/datasets/{dataset_id}/charts?max_charts=0")
    assert invalid_limit.status_code == 422
    invalid_date_column = client.get(f"/api/v1/datasets/{dataset_id}/charts?date_column=revenue")
    assert invalid_date_column.status_code == 422

    operation = app.openapi()["paths"]["/api/v1/datasets/{dataset_id}/charts"]["get"]
    assert operation["summary"] == "Recommend charts for a dataset"
    assert "200" in operation["responses"]
