from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_endpoint_reports_runtime_capabilities(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["storage"] == "memory"
    assert body["max_candidate_pairs"] > 0
    assert body["version"]
