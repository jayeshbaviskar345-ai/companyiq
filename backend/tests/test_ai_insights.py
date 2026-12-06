"""Mocked Gemini tests for evidence-grounded AI business insight generation."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx2

from app.core.config import Settings, settings
from app.main import app
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service
from app.services import ai_insights_service as service_module


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(dataset_service, "storage_dir", tmp_path / "datasets")
    monkeypatch.setattr(dataset_service, "repository", DatasetRepository(tmp_path / "metadata.sqlite3"))
    monkeypatch.setattr(settings, "gemini_api_key", "test-api-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.8-flash")
    monkeypatch.setattr(settings, "gemini_max_input_chars", 100_000)
    return TestClient(app)


def upload_frame(client: TestClient, frame: pd.DataFrame, filename: str) -> dict[str, Any]:
    response = client.post(
        "/api/v1/datasets/upload",
        files={"file": (filename, frame.to_csv(index=False).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _structured_draft(prompt: str) -> str:
    """Create valid mock output using only IDs in the supplied evidence catalog."""
    marker = "ANALYTICS_JSON:\n"
    payload = json.loads(prompt.split(marker, 1)[1])
    catalog = payload["evidence_catalog"]
    ids = {item["evidence_id"] for item in catalog}
    kpi_ids = [item["evidence_id"] for item in catalog if item["kind"] == "kpi"]
    cited_kpi = kpi_ids[0] if kpi_ids else "overview_total_rows"
    summary_refs = ["overview_total_rows"]
    if "quality_overall" in ids:
        summary_refs.append("quality_overall")
    output = {
        "executive_summary": {
            "text": "The dataset contains measured activity and a calculated quality profile.",
            "evidence_ids": summary_refs,
        },
        "business_performance": {
            "text": "The available performance indicators should be interpreted within the dataset scope.",
            "evidence_ids": [cited_kpi],
        },
        "kpi_interpretations": [],
        "findings": [
            {
                "title": "Review the strongest observed indicator",
                "category": "strength",
                "priority": "medium",
                "observed_fact": "A calculated indicator is available for review.",
                "possible_explanation": None,
                "evidence_ids": [cited_kpi],
            }
        ],
        "recommendations": [
            {
                "title": "Validate the indicator in context",
                "priority": "medium",
                "action": "Compare the calculated indicator with an approved internal target.",
                "rationale": "The dataset contains a measured indicator but no external benchmark.",
                "evidence_ids": [cited_kpi],
            }
        ],
    }
    if kpi_ids:
        output["kpi_interpretations"] = [
            {
                "kpi_id": cited_kpi,
                "interpretation": "This calculated KPI is descriptive and should be compared with an approved target.",
                "evidence_ids": [cited_kpi],
            }
        ]
    return json.dumps(output)


class FakeModels:
    def __init__(self, response_text: str | None = None, error: Exception | None = None) -> None:
        self.response_text = response_text
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        response_text = self.response_text
        if response_text == "__GENERATE_FROM_PROMPT__":
            response_text = _structured_draft(kwargs["contents"])
        return SimpleNamespace(text=response_text)


class FakeClient:
    def __init__(self, models: FakeModels) -> None:
        self.models = models
        self.closed = False

    def close(self) -> None:
        self.closed = True


def install_fake(monkeypatch: pytest.MonkeyPatch, models: FakeModels) -> FakeClient:
    fake_client = FakeClient(models)
    monkeypatch.setattr(service_module.ai_insights_service, "client_factory", lambda: fake_client)
    return fake_client


@pytest.mark.parametrize(
    ("filename", "frame", "expected_category"),
    [
        (
            "sales.csv",
            pd.DataFrame(
                {
                    "order_id": range(1, 13),
                    "order_date": pd.date_range("2025-01-01", periods=12, freq="MS").strftime("%Y-%m-%d"),
                    "region": ["North", "South", "East", "West"] * 3,
                    "revenue": [100, 120, 115, 140, 150, 130, 160, 180, 175, 200, 210, 230],
                    "profit": [20, 24, 22, 28, 30, 26, 32, 36, 35, 40, 42, 46],
                }
            ),
            "sales",
        ),
        (
            "employees.csv",
            pd.DataFrame(
                {
                    "employee_id": [f"E{index:02d}" for index in range(12)],
                    "department": ["Sales", "Operations", "Finance"] * 4,
                    "salary": [60_000, 72_000, 75_000, 62_000, 70_000, 78_000, 65_000, 73_000, 81_000, 67_000, 76_000, 83_000],
                    "performance_score": [4.1, 3.6, 4.4, 3.8, 4.2, 3.7, 4.3, 3.9, 4.0, 3.8, 4.5, 4.1],
                }
            ),
            "hr",
        ),
    ],
)
def test_mocked_gemini_ai_insights_for_distinct_dataset_types(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    frame: pd.DataFrame,
    expected_category: str,
) -> None:
    models = FakeModels(response_text="__GENERATE_FROM_PROMPT__")
    fake_client = install_fake(monkeypatch, models)
    metadata = upload_frame(client, frame, filename)

    response = client.post(f"/api/v1/datasets/{metadata['dataset_id']}/ai-insights")

    assert response.status_code == 200, response.text
    payload = response.json()
    json.dumps(payload, allow_nan=False)
    assert payload["likely_dataset_category"] == expected_category
    assert payload["executive_summary"]["evidence_ids"]
    assert payload["supporting_metrics"]
    assert all(
        reference in {item["evidence_id"] for item in payload["supporting_metrics"]}
        for finding in payload["findings"]
        for reference in finding["evidence_ids"]
    )
    assert any(item["kind"] == "kpi" for item in payload["supporting_metrics"])
    assert "raw_rows" not in models.calls[0]["contents"]
    assert models.calls[0]["model"] == "gemini-3.8-flash"
    assert models.calls[0]["config"].response_mime_type == "application/json"
    assert fake_client.closed is True


def test_missing_key_returns_clear_unavailable_error_but_api_starts(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", None)
    metadata = upload_frame(client, pd.DataFrame({"label": ["a", "b"], "amount": [2, 4]}), "simple.csv")

    response = client.post(f"/api/v1/datasets/{metadata['dataset_id']}/ai-insights")
    health = client.get("/api/v1/health")

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["message"]
    assert health.status_code == 200
    assert client.get(f"/api/v1/datasets/{metadata['dataset_id']}/analysis").status_code == 200


def test_gemini_settings_are_read_from_backend_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "server-only-test-value")
    monkeypatch.setenv("GEMINI_MODEL", "configured-gemini-model")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "41")
    monkeypatch.setenv("GEMINI_MAX_INPUT_CHARS", "80000")

    configured = Settings.from_environment()

    assert configured.gemini_api_key == "server-only-test-value"
    assert configured.gemini_model == "configured-gemini-model"
    assert configured.gemini_timeout_seconds == 41
    assert configured.gemini_max_input_chars == 80000


def test_quota_and_timeout_errors_are_mapped_without_provider_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload_frame(client, pd.DataFrame({"department": ["a", "b"], "salary": [10, 12]}), "hr.csv")
    dataset_id = metadata["dataset_id"]

    quota_models = FakeModels(error=genai_errors.ClientError(429, {"message": "private quota detail"}))
    install_fake(monkeypatch, quota_models)
    quota_response = client.post(f"/api/v1/datasets/{dataset_id}/ai-insights")
    assert quota_response.status_code == 429
    assert "quota" in quota_response.json()["message"].lower()
    assert "private quota detail" not in quota_response.text

    timeout_models = FakeModels(error=httpx2.ReadTimeout("simulated timeout"))
    install_fake(monkeypatch, timeout_models)
    timeout_response = client.post(f"/api/v1/datasets/{dataset_id}/ai-insights")
    assert timeout_response.status_code == 504
    assert "timed out" in timeout_response.json()["message"].lower()


def test_invalid_or_ungrounded_response_is_rejected(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload_frame(client, pd.DataFrame({"product": ["a", "b", "c"], "units": [1, 2, 3]}), "ops.csv")
    dataset_id = metadata["dataset_id"]

    install_fake(monkeypatch, FakeModels(response_text="{not-json"))
    invalid_json = client.post(f"/api/v1/datasets/{dataset_id}/ai-insights")
    assert invalid_json.status_code == 502

    invalid_draft = json.loads(_structured_draft("ANALYTICS_JSON:\n" + json.dumps({"evidence_catalog": []})))
    invalid_draft["executive_summary"]["evidence_ids"] = ["invented_metric"]
    install_fake(monkeypatch, FakeModels(response_text=json.dumps(invalid_draft)))
    ungrounded = client.post(f"/api/v1/datasets/{dataset_id}/ai-insights")
    assert ungrounded.status_code == 502


def test_generated_numeric_claim_is_rejected(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload_frame(client, pd.DataFrame({"region": ["N", "S"], "revenue": [10, 20]}), "sales.csv")
    draft = json.loads(_structured_draft("ANALYTICS_JSON:\n" + json.dumps({"evidence_catalog": []})))
    draft["executive_summary"]["text"] = "Revenue increased by 25 percent."
    install_fake(monkeypatch, FakeModels(response_text=json.dumps(draft)))

    response = client.post(f"/api/v1/datasets/{metadata['dataset_id']}/ai-insights")

    assert response.status_code == 502
    assert "invalid" in response.json()["message"].lower()


def test_existing_analytics_endpoints_remain_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", None)
    metadata = upload_frame(
        client,
        pd.DataFrame(
            {
                "date": pd.date_range("2025-01-01", periods=4, freq="MS").strftime("%Y-%m-%d"),
                "department": ["Sales", "Finance", "Sales", "Operations"],
                "revenue": [10, 12, 14, 16],
            }
        ),
        "regression.csv",
    )
    dataset_id = metadata["dataset_id"]

    assert client.get(f"/api/v1/datasets/{dataset_id}/profile").status_code == 200
    assert client.get(f"/api/v1/datasets/{dataset_id}/quality").status_code == 200
    assert client.get(f"/api/v1/datasets/{dataset_id}/analysis").status_code == 200
    assert client.get(f"/api/v1/datasets/{dataset_id}/charts").status_code == 200
    assert client.get(f"/api/v1/datasets/{dataset_id}/business-insights").status_code == 200
    assert client.get("/api/v1/health").status_code == 200


def test_ai_insights_openapi_contract_is_registered(client: TestClient) -> None:
    operation = app.openapi()["paths"]["/api/v1/datasets/{dataset_id}/ai-insights"]["post"]
    assert operation["summary"] == "Generate evidence-grounded AI business insights"
    assert "200" in operation["responses"]
    assert "422" in operation["responses"]
