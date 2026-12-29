from __future__ import annotations

from fastapi.testclient import TestClient


def review(
    client: TestClient,
    result_id: str,
    decision: str = "confirm",
    reason: str = "人工核验一致",
):
    return client.post(
        f"/api/results/{result_id}/review",
        json={"decision": decision, "reason": reason},
    )


def test_review_requires_reason_and_persists_decision(
    client: TestClient, matched_run: dict
) -> None:
    result_id = matched_run["results"][0]["id"]

    missing = client.post(
        f"/api/results/{result_id}/review", json={"decision": "confirm"}
    )
    assert missing.status_code == 422

    too_short = review(client, result_id, reason="x")
    assert too_short.status_code == 422

    confirmed = review(client, result_id, reason="姓名、邮箱一致")
    assert confirmed.status_code == 200
    body = confirmed.json()
    assert body["review_status"] == "confirmed"
    assert body["audit"][-1]["decision"] == "confirm"
    assert body["audit"][-1]["reason"] == "姓名、邮箱一致"

    detail = client.get(f"/api/runs/{matched_run['id']}").json()
    assert detail["results"][0]["review_status"] == "confirmed"

    rejected = review(client, result_id, decision="reject", reason="证件号不一致")
    assert rejected.status_code == 200
    body = rejected.json()
    assert body["review_status"] == "rejected"
    assert len(body["audit"]) == 2

    missing_result = review(client, "result-missing")
    assert missing_result.status_code == 404


def test_export_is_excel_friendly_csv(
    client: TestClient, matched_run: dict
) -> None:
    result_id = matched_run["results"][0]["id"]
    review(client, result_id, reason="人工核验一致")

    response = client.get(f"/api/runs/{matched_run['id']}/export")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.content.startswith(b"\xef\xbb\xbf")

    text = response.content.decode("utf-8-sig")
    lines = text.splitlines()
    assert lines[0].startswith("result_id,run_id,left_id,right_id")
    assert result_id in text
    assert "confirmed" in text
    assert "人工核验一致" in text

    missing = client.get("/api/runs/run-missing/export")
    assert missing.status_code == 404
