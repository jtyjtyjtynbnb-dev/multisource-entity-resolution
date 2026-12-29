from __future__ import annotations

from fastapi.testclient import TestClient


def create_pair(client: TestClient, upload) -> tuple[str, str]:
    left = upload(
        "left",
        b"id,name,email,phone\n"
        b"1,Alice,a@example.com,13800000001\n"
        b"2,Bob,b@example.com,13800000002\n",
    ).json()["id"]
    right = upload(
        "right",
        b"id,full_name,email,mobile\n"
        b"r1,Alice,a@example.com,13800000001\n"
        b"r2,Robert,x@example.com,13800000009\n",
    ).json()["id"]
    return left, right


def run_payload(left: str, right: str) -> dict:
    return {
        "left_dataset_id": left,
        "right_dataset_id": right,
        "blocking_field": "email",
        "rules": [
            {"left": "name", "right": "full_name", "method": "jaro_winkler", "weight": 0.7},
            {"left": "email", "right": "email", "method": "exact", "weight": 0.3},
        ],
        "high_threshold": 0.86,
        "review_threshold": 0.65,
    }


def test_run_returns_explainable_results(
    client: TestClient, upload
) -> None:
    left, right = create_pair(client, upload)
    response = client.post("/api/runs", json=run_payload(left, right))
    assert response.status_code == 201
    body = response.json()

    assert body["status"] == "completed"
    assert body["result_count"] == 1
    assert body["band_counts"] == {"high": 1, "review": 0, "low": 0}
    assert body["left_dataset"]["id"] == left
    assert body["blocking_field"] == "email"

    result = body["results"][0]
    assert result["run_id"] == body["id"]
    assert result["band"] == "high"
    assert result["review_status"] == "pending"
    assert result["left_id"] == "1"
    assert result["right_id"] == "r1"
    assert result["evidence"]["email"]["matched"] is True
    assert result["evidence"]["email"]["right_field"] == "email"
    assert result["evidence"]["name"]["left_value"] == "Alice"
    assert result["evidence"]["name"]["right_value"] == "Alice"


def test_run_without_candidates_is_completed(
    client: TestClient, upload
) -> None:
    left = upload("left", b"id,email\n1,a@example.com\n").json()["id"]
    right = upload("right", b"id,email\n2,x@example.com\n").json()["id"]
    payload = {
        "left_dataset_id": left,
        "right_dataset_id": right,
        "blocking_field": "email",
        "rules": [
            {"left": "email", "right": "email", "method": "exact", "weight": 1}
        ],
    }
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "completed"
    assert body["result_count"] == 0
    assert body["results"] == []
    assert body["band_counts"] == {"high": 0, "review": 0, "low": 0}


def test_unknown_dataset_returns_404(client: TestClient, upload) -> None:
    left, right = create_pair(client, upload)
    payload = run_payload(left, right)
    payload["right_dataset_id"] = "ds-missing"
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 404


def test_missing_blocking_field_returns_422(
    client: TestClient, upload
) -> None:
    left, right = create_pair(client, upload)
    payload = run_payload(left, right)
    payload["blocking_field"] = "not_a_column"
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 422
    assert "阻塞字段" in response.json()["detail"]


def test_missing_rule_field_returns_422(client: TestClient, upload) -> None:
    left, right = create_pair(client, upload)
    payload = run_payload(left, right)
    payload["rules"][0]["right"] = "not_a_column"
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 422


def test_invalid_threshold_order_returns_422(
    client: TestClient, upload
) -> None:
    left, right = create_pair(client, upload)
    payload = run_payload(left, right)
    payload["high_threshold"] = 0.4
    payload["review_threshold"] = 0.8
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 422


def test_duplicate_left_rule_returns_422(client: TestClient, upload) -> None:
    left, right = create_pair(client, upload)
    payload = run_payload(left, right)
    payload["rules"].append(
        {"left": "name", "right": "name", "method": "exact", "weight": 0.2}
    )
    response = client.post("/api/runs", json=payload)
    assert response.status_code == 422


def test_get_run_and_list_runs(client: TestClient, upload) -> None:
    left, right = create_pair(client, upload)
    created = client.post("/api/runs", json=run_payload(left, right)).json()

    detail = client.get(f"/api/runs/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["result_count"] == 1

    listing = client.get("/api/runs")
    assert listing.status_code == 200
    body = listing.json()
    assert len(body) == 1
    assert body[0]["id"] == created["id"]
    assert "results" not in body[0]

    missing = client.get("/api/runs/run-missing")
    assert missing.status_code == 404
