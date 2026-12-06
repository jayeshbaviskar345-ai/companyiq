"""Mocked Gemini integration tests for dataset-grounded analyst conversations."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx2
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors

from app.core.config import settings
from app.main import app
from app.services.dataset_repository import DatasetRepository
from app.services.dataset_service import dataset_service
from app.services import ai_insights_service as insights_module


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


def draft_for_prompt(prompt: str, *, missing: bool = False, numeric: bool = False) -> str:
    payload = json.loads(prompt.split("CONTEXT_JSON:\n", 1)[1])
    evidence = payload["evidence_catalog"]
    ids = {item["evidence_id"] for item in evidence}
    kpis = [item["evidence_id"] for item in evidence if item["kind"] == "kpi"]
    reference = kpis[0] if kpis else "overview_total_rows"
    if reference not in ids:
        reference = next(iter(ids))
    summary = "The available calculations describe this dataset and its current analytical scope."
    if numeric:
        summary = "The dataset shows a 999 percent increase that is not in the evidence."
    output: dict[str, Any] = {
        "summary": {"text": summary, "evidence_ids": [reference]},
        "facts": [{"text": "A calculated business indicator is available for review.", "evidence_ids": [reference]}],
        "possible_explanations": [],
        "recommended_actions": [],
        "missing_information": [],
    }
    if missing:
        column_evidence = next((item["evidence_id"] for item in evidence if item["kind"] == "column"), reference)
        output["summary"] = {
            "text": "The available dataset fields do not establish the requested business fact.",
            "evidence_ids": [column_evidence],
        }
        output["facts"] = []
        output["missing_information"] = [{
            "text": "A directly measured outcome or verified reference source is needed to answer this question.",
            "evidence_ids": [column_evidence],
        }]
    return json.dumps(output)


class FakeModels:
    def __init__(self, *, response_text: str | None = None, error: Exception | None = None) -> None:
        self.response_text = response_text
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        response = self.response_text
        if response == "__GENERATE_FROM_PROMPT__":
            response = draft_for_prompt(kwargs["contents"])
        elif response == "__MISSING_FROM_PROMPT__":
            response = draft_for_prompt(kwargs["contents"], missing=True)
        elif response == "__NUMERIC_FROM_PROMPT__":
            response = draft_for_prompt(kwargs["contents"], numeric=True)
        return SimpleNamespace(text=response)


class FakeClient:
    def __init__(self, models: FakeModels) -> None:
        self.models = models
        self.closed = False

    def close(self) -> None:
        self.closed = True


def install_fake(monkeypatch: pytest.MonkeyPatch, models: FakeModels) -> FakeClient:
    client = FakeClient(models)
    monkeypatch.setattr(insights_module.ai_insights_service, "client_factory", lambda: client)
    return client


@pytest.mark.parametrize(
    ("filename", "frame", "expected_category"),
    [
        (
            "sales.csv",
            pd.DataFrame({
                "order_id": range(1, 13),
                "order_date": pd.date_range("2025-01-01", periods=12, freq="MS").strftime("%Y-%m-%d"),
                "product": ["A", "B", "C"] * 4,
                "revenue": [100, 120, 115, 140, 150, 130, 160, 180, 175, 200, 210, 230],
                "profit": [20, 24, 22, 28, 30, 26, 32, 36, 35, 40, 42, 46],
            }),
            "sales",
        ),
        (
            "employees.csv",
            pd.DataFrame({
                "employee_id": [f"E{index:02d}" for index in range(12)],
                "department": ["Sales", "Operations", "Finance"] * 4,
                "salary": [60000, 72000, 75000, 62000, 70000, 78000, 65000, 73000, 81000, 67000, 76000, 83000],
                "performance_score": [4.1, 3.6, 4.4, 3.8, 4.2, 3.7, 4.3, 3.9, 4.0, 3.8, 4.5, 4.1],
            }),
            "hr",
        ),
    ],
)
def test_chat_uses_the_selected_sales_or_hr_dataset(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    frame: pd.DataFrame,
    expected_category: str,
) -> None:
    models = FakeModels(response_text="__GENERATE_FROM_PROMPT__")
    fake_client = install_fake(monkeypatch, models)
    metadata = upload_frame(client, frame, filename)

    response = client.post(
        f"/api/v1/datasets/{metadata['dataset_id']}/chat",
        json={"question": "Summarize the most important calculated results."},
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["dataset_id"] == metadata["dataset_id"]
    assert result["assistant_message"]["supporting_metrics"]
    assert result["assistant_message"]["facts"]
    context = json.loads(models.calls[0]["contents"].split("CONTEXT_JSON:\n", 1)[1])
    assert context["dataset_overview"]["likely_category"] == expected_category
    assert context["dataset_overview"]["dataset_id"] == metadata["dataset_id"]
    expected_dimension = "product" if expected_category == "sales" else "department"
    grouped = [item for item in context["category_performance"] if item["group_by"] == expected_dimension]
    assert grouped
    assert all(item["evidence_id"] in {metric["evidence_id"] for metric in result["assistant_message"]["supporting_metrics"]} for item in grouped[:1])
    assert "category_performance" in context
    assert models.calls[0]["model"] == "gemini-3.8-flash"
    assert models.calls[0]["config"].response_mime_type == "application/json"
    assert fake_client.closed is True


def test_follow_up_context_history_listing_and_delete_are_persisted(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    models = FakeModels(response_text="__GENERATE_FROM_PROMPT__")
    install_fake(monkeypatch, models)
    metadata = upload_frame(client, pd.DataFrame({"product": ["A", "B", "C"], "revenue": [20, 35, 48]}), "sales.csv")
    dataset_id = metadata["dataset_id"]

    first = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "Which measures are available?"})
    conversation_id = first.json()["conversation_id"]
    second = client.post(
        f"/api/v1/datasets/{dataset_id}/chat",
        json={"question": "Can you explain that simply?", "conversation_id": conversation_id},
    )
    assert second.status_code == 200, second.text
    second_context = json.loads(models.calls[1]["contents"].split("CONTEXT_JSON:\n", 1)[1])
    assert len(second_context["prior_conversation"]) == 2
    assert second_context["prior_conversation"][0]["content"] == "Which measures are available?"
    assert second_context["prior_conversation"][1]["content"] == first.json()["assistant_message"]["content"]

    history = client.get(f"/api/v1/datasets/{dataset_id}/chat/{conversation_id}")
    listing = client.get(f"/api/v1/datasets/{dataset_id}/conversations")
    assert history.status_code == 200
    assert [item["role"] for item in history.json()["messages"]] == ["user", "assistant", "user", "assistant"]
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["message_count"] == 4

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}/chat/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/datasets/{dataset_id}/conversations").json()["items"] == []
    assert client.get(f"/api/v1/datasets/{dataset_id}/chat/{conversation_id}").status_code == 404


def test_unsupported_question_returns_a_cited_missing_data_explanation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_fake(monkeypatch, FakeModels(response_text="__MISSING_FROM_PROMPT__"))
    metadata = upload_frame(client, pd.DataFrame({"department": ["Sales", "Finance"], "salary": [60, 80]}), "hr.csv")

    response = client.post(
        f"/api/v1/datasets/{metadata['dataset_id']}/chat",
        json={"question": "What is customer satisfaction and why did it fall?"},
    )

    assert response.status_code == 200, response.text
    answer = response.json()["assistant_message"]
    assert answer["missing_information"]
    evidence_ids = {item["evidence_id"] for item in answer["supporting_metrics"]}
    assert all(ref in evidence_ids for item in answer["missing_information"] for ref in item["evidence_ids"])
    assert "customer satisfaction" not in answer["content"].lower()


def test_conversation_ids_are_isolated_to_the_associated_dataset(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_fake(monkeypatch, FakeModels(response_text="__GENERATE_FROM_PROMPT__"))
    first_dataset = upload_frame(client, pd.DataFrame({"product": ["A", "B"], "revenue": [10, 14]}), "one.csv")
    second_dataset = upload_frame(client, pd.DataFrame({"department": ["Sales", "HR"], "salary": [50, 70]}), "two.csv")
    first_id, second_id = first_dataset["dataset_id"], second_dataset["dataset_id"]
    turn = client.post(f"/api/v1/datasets/{first_id}/chat", json={"question": "Summarize these results."})
    conversation_id = turn.json()["conversation_id"]

    assert client.get(f"/api/v1/datasets/{second_id}/chat/{conversation_id}").status_code == 404
    assert client.get(f"/api/v1/datasets/{second_id}/conversations").json()["items"] == []
    assert client.delete(f"/api/v1/datasets/{second_id}/chat/{conversation_id}").status_code == 404
    cross_post = client.post(
        f"/api/v1/datasets/{second_id}/chat",
        json={"question": "Continue that answer", "conversation_id": conversation_id},
    )
    assert cross_post.status_code == 404
    assert client.get(f"/api/v1/datasets/{first_id}/conversations").json()["total"] == 1


def test_gemini_provider_and_invalid_claim_errors_are_safe(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = upload_frame(client, pd.DataFrame({"region": ["N", "S"], "revenue": [10, 20]}), "sales.csv")
    dataset_id = metadata["dataset_id"]

    install_fake(monkeypatch, FakeModels(error=genai_errors.ClientError(429, {"message": "private quota detail"})))
    quota = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "How is revenue doing?"})
    assert quota.status_code == 429
    assert "private quota detail" not in quota.text
    assert client.get(f"/api/v1/datasets/{dataset_id}/conversations").json()["total"] == 0

    install_fake(monkeypatch, FakeModels(error=httpx2.ReadTimeout("simulated timeout")))
    timeout = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "How is revenue doing?"})
    assert timeout.status_code == 504

    install_fake(monkeypatch, FakeModels(response_text="__NUMERIC_FROM_PROMPT__"))
    fabricated = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "What changed?"})
    assert fabricated.status_code == 502


def test_missing_key_keeps_deterministic_analytics_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", None)
    metadata = upload_frame(client, pd.DataFrame({"amount": [2, 4, 6]}), "general.csv")
    dataset_id = metadata["dataset_id"]

    response = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "What is happening?"})

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["message"]
    assert client.get(f"/api/v1/datasets/{dataset_id}/analysis").status_code == 200
    assert client.get("/api/v1/health").status_code == 200


def test_dataset_delete_cleans_its_conversations(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_fake(monkeypatch, FakeModels(response_text="__GENERATE_FROM_PROMPT__"))
    metadata = upload_frame(client, pd.DataFrame({"department": ["Sales", "HR"], "salary": [20, 30]}), "staff.csv")
    dataset_id = metadata["dataset_id"]
    turn = client.post(f"/api/v1/datasets/{dataset_id}/chat", json={"question": "Summarize the data."})
    assert turn.status_code == 200

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/datasets/{dataset_id}/conversations").status_code == 404


def test_chat_openapi_routes_are_registered(client: TestClient) -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/datasets/{dataset_id}/chat" in paths
    assert "/api/v1/datasets/{dataset_id}/chat/{conversation_id}" in paths
    assert "/api/v1/datasets/{dataset_id}/conversations" in paths
    assert "post" in paths["/api/v1/datasets/{dataset_id}/chat"]
    assert {"get", "delete"}.issubset(paths["/api/v1/datasets/{dataset_id}/chat/{conversation_id}"])
