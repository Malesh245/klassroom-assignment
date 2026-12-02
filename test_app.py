from __future__ import annotations

import json
from typing import Any, Dict

import httpx
import pytest
from fastapi.testclient import TestClient

from main import app
from metrics import classify_system_status, collect_system_metrics

client = TestClient(app)


@pytest.mark.parametrize(
    ("metrics", "expected"),
    [
        ({"cpu_percent": 20.0, "memory_percent": 50.0, "disk_percent": 70.0}, "HEALTHY"),
        ({"cpu_percent": 70.1, "memory_percent": 40.0, "disk_percent": 30.0}, "WARNING"),
        ({"cpu_percent": 40.0, "memory_percent": 85.0, "disk_percent": 30.0}, "WARNING"),
        ({"cpu_percent": 40.0, "memory_percent": 40.0, "disk_percent": 85.1}, "CRITICAL"),
    ],
)
def test_classify_system_status_thresholds(
    metrics: Dict[str, float], expected: str
) -> None:
    assert classify_system_status(metrics) == expected


def test_collect_system_metrics_shape() -> None:
    metrics = collect_system_metrics()
    assert set(metrics.keys()) == {"cpu_percent", "memory_percent", "disk_percent"}
    for value in metrics.values():
        assert isinstance(value, float)
        assert 0.0 <= value <= 100.0


def test_health_report_fallback_when_api_key_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    response = client.get("/api/health-report")
    assert response.status_code == 200

    body = response.json()
    assert body["timestamp"].endswith("Z")
    assert body["status"] in {"HEALTHY", "WARNING", "CRITICAL"}
    assert set(body["metrics"].keys()) == {"cpu_percent", "memory_percent", "disk_percent"}
    assert "API key is missing" in body["ai_analysis"]["summary"]
    assert body["ai_analysis"]["recommendation"]


def test_health_report_fallback_on_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")

    def fake_post(*args: Any, **kwargs: Any) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out")

    monkeypatch.setattr(httpx, "post", fake_post)

    response = client.get("/api/health-report")
    assert response.status_code == 200
    body = response.json()
    assert "timed out" in body["ai_analysis"]["summary"].lower()
    assert body["ai_analysis"]["recommendation"]


def test_health_report_with_valid_groq_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")

    fake_llm_payload = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "summary": "System metrics look steady overall.",
                            "recommendation": "No immediate action is needed.",
                        }
                    )
                }
            }
        ]
    }

    def fake_post(url: str, *args: Any, **kwargs: Any) -> httpx.Response:
        request = httpx.Request("POST", url)
        return httpx.Response(200, json=fake_llm_payload, request=request)

    monkeypatch.setattr(httpx, "post", fake_post)

    response = client.get("/api/health-report")
    assert response.status_code == 200
    body = response.json()
    assert body["ai_analysis"] == {
        "summary": "System metrics look steady overall.",
        "recommendation": "No immediate action is needed.",
    }


def test_health_report_fallback_on_malformed_llm_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")

    fake_llm_payload = {
        "choices": [{"message": {"content": "not valid json"}}]
    }

    def fake_post(url: str, *args: Any, **kwargs: Any) -> httpx.Response:
        request = httpx.Request("POST", url)
        return httpx.Response(200, json=fake_llm_payload, request=request)

    monkeypatch.setattr(httpx, "post", fake_post)

    response = client.get("/api/health-report")
    assert response.status_code == 200
    body = response.json()
    assert "AI analysis unavailable" in body["ai_analysis"]["summary"]
    assert body["ai_analysis"]["recommendation"]
