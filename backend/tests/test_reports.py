"""Executive report lifecycle tests with deterministic analytics and mocked Gemini."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.ai_insights import AIInsightsResponse, EvidenceLinkedText
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service
from app.services.errors import DatasetServiceError
from app.services import ai_insights_service as insights_module


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(dataset_service, "repository", DatasetRepository(tmp_path / "metadata.sqlite3"))
    monkeypatch.setattr(settings, "report_storage_dir", str(tmp_path / "reports"))
    return TestClient(app)


def upload(client: TestClient, filename: str = "sales.csv") -> dict[str, Any]:
    frame = pd.DataFrame(
        {
            "order_date": pd.date_range("2025-01-01", periods=6, freq="MS").strftime("%Y-%m-%d"),
            "product": ["A", "B", "A", "B", "C", "A"],
            "revenue": [100, 120, 110, 140, 150, 180],
            "profit": [20, 24, 22, 28, 30, 36],
        }
    )
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode(), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def fake_ai(dataset_id: str) -> AIInsightsResponse:
    return AIInsightsResponse(
        dataset_id=dataset_id,
        original_filename="sales.csv",
        generated_at=pd.Timestamp.utcnow().to_pydatetime(),
        model="test-model",
        likely_dataset_category="sales",
        executive_summary=EvidenceLinkedText(text="The calculated dataset results are available for review.", evidence_ids=["overview_total_rows"]),
        business_performance=EvidenceLinkedText(text="The observed business measures should be reviewed alongside data quality.", evidence_ids=["quality_overall"]),
        kpi_interpretations=[],
        findings=[],
        recommendations=[],
        supporting_metrics=[],
        limitations=["This report uses deterministic test analytics."],
    )


def test_report_generate_list_download_and_delete(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = upload(client)
    dataset_id = metadata["dataset_id"]
    monkeypatch.setattr(insights_module.ai_insights_service, "generate", lambda selected_id: fake_ai(selected_id))

    created = client.post(f"/api/v1/datasets/{dataset_id}/reports", json={})
    assert created.status_code == 201, created.text
    report = created.json()
    assert report["dataset_id"] == dataset_id
    assert report["file_size"] > 100

    listing = client.get(f"/api/v1/datasets/{dataset_id}/reports")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    downloaded = client.get(f"/api/v1/datasets/{dataset_id}/reports/{report['report_id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith("application/pdf")
    assert downloaded.content.startswith(b"%PDF")

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}/reports/{report['report_id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/datasets/{dataset_id}/reports").json()["items"] == []
    assert client.get(f"/api/v1/datasets/{dataset_id}/reports/{report['report_id']}/download").status_code == 404


def test_report_ids_are_dataset_scoped_and_dataset_delete_cleans_reports(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(insights_module.ai_insights_service, "generate", lambda selected_id: fake_ai(selected_id))
    first = upload(client, "one.csv")
    second = upload(client, "two.csv")
    created = client.post(f"/api/v1/datasets/{first['dataset_id']}/reports", json={})
    assert created.status_code == 201
    report_id = created.json()["report_id"]

    assert client.get(f"/api/v1/datasets/{second['dataset_id']}/reports/{report_id}/download").status_code == 404
    assert client.delete(f"/api/v1/datasets/{second['dataset_id']}/reports/{report_id}").status_code == 404
    assert client.delete(f"/api/v1/datasets/{first['dataset_id']}").status_code == 204
    assert client.get(f"/api/v1/datasets/{first['dataset_id']}/reports").status_code == 404


def test_report_generation_returns_safe_error_when_gemini_is_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload(client)

    def unavailable(_: str) -> AIInsightsResponse:
        raise DatasetServiceError(503, "Gemini AI insights are unavailable because GEMINI_API_KEY is not configured on the backend.")

    monkeypatch.setattr(insights_module.ai_insights_service, "generate", unavailable)
    response = client.post(f"/api/v1/datasets/{metadata['dataset_id']}/reports", json={})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["message"]
    assert client.get(f"/api/v1/datasets/{metadata['dataset_id']}/reports").json()["items"] == []
