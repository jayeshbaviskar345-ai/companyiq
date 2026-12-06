"""Final integration smoke tests across three dataset categories."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.ai_insights import AIInsightsResponse, EvidenceLinkedText
from app.services import ai_insights_service as insights_module
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service

SAMPLE_DIR = Path(__file__).parents[1] / "sample_data"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(dataset_service, "repository", DatasetRepository(tmp_path / "metadata.sqlite3"))
    monkeypatch.setattr(settings, "report_storage_dir", str(tmp_path / "reports"))
    return TestClient(app)


def fake_ai(dataset_id: str) -> AIInsightsResponse:
    return AIInsightsResponse(
        dataset_id=dataset_id,
        original_filename="sample.csv",
        generated_at=datetime.now(UTC),
        model="integration-test-model",
        likely_dataset_category="general",
        executive_summary=EvidenceLinkedText(text="The uploaded dataset has calculated evidence available for review.", evidence_ids=["overview_total_rows"]),
        business_performance=EvidenceLinkedText(text="The calculated measures should be reviewed with their source context.", evidence_ids=["overview_columns"]),
        kpi_interpretations=[],
        findings=[],
        recommendations=[],
        supporting_metrics=[],
        limitations=["Integration test response; no generated figures are added to prose."],
    )


@pytest.mark.parametrize("filename", ["sales_demo.csv", "hr_demo.csv", "marketing_demo.csv"])
def test_complete_dataset_to_report_workflow(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, filename: str
) -> None:
    monkeypatch.setattr(insights_module.ai_insights_service, "generate", lambda dataset_id: fake_ai(dataset_id))
    source = SAMPLE_DIR / filename
    upload = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, source.read_bytes(), "text/csv")},
    )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["dataset_id"]

    preview = client.get(f"/api/v1/datasets/{dataset_id}/preview?limit=3")
    profile = client.get(f"/api/v1/datasets/{dataset_id}/profile")
    quality = client.get(f"/api/v1/datasets/{dataset_id}/quality")
    clean_preview = client.post(
        f"/api/v1/datasets/{dataset_id}/clean/preview",
        json={"operations": [{"type": "trim_whitespace"}]},
    )
    analysis = client.get(f"/api/v1/datasets/{dataset_id}/analysis")
    charts = client.get(f"/api/v1/datasets/{dataset_id}/charts")
    business = client.get(f"/api/v1/datasets/{dataset_id}/business-insights")
    ai = client.post(f"/api/v1/datasets/{dataset_id}/ai-insights")

    for response in (preview, profile, quality, clean_preview, analysis, charts, business, ai):
        assert response.status_code == 200, response.text
    assert preview.json()["returned_rows"] == 3
    assert analysis.json()["scope"]["analyzed_rows"] > 0
    assert charts.json()["dataset_id"] == dataset_id
    assert business.json()["dataset_id"] == dataset_id
    assert ai.json()["dataset_id"] == dataset_id

    report = client.post(f"/api/v1/datasets/{dataset_id}/reports", json={})
    assert report.status_code == 201, report.text
    report_id = report.json()["report_id"]
    download = client.get(f"/api/v1/datasets/{dataset_id}/reports/{report_id}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")
