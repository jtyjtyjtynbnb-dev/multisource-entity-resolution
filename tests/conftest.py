from __future__ import annotations

from io import BytesIO
from typing import Callable

import pytest
from fastapi.testclient import TestClient

from app.main import app, repository


@pytest.fixture()
def client() -> TestClient:
    repository.clear()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def upload(client: TestClient) -> Callable[..., object]:
    def _upload(
        name: str,
        content: bytes,
        filename: str | None = None,
        content_type: str = "text/csv",
    ):
        return client.post(
            "/api/datasets/import",
            files={
                "file": (
                    filename or f"{name}.csv",
                    BytesIO(content),
                    content_type,
                )
            },
            data={"name": name},
        )

    return _upload


@pytest.fixture()
def matched_run(client: TestClient, upload) -> dict:
    left = upload(
        "left",
        b"id,name,email\n1,Alice,a@example.com\n2,Bob,b@example.com\n",
    ).json()["id"]
    right = upload(
        "right",
        b"id,full_name,email\nr1,Alice,a@example.com\nr2,Robert,x@example.com\n",
    ).json()["id"]
    response = client.post(
        "/api/runs",
        json={
            "left_dataset_id": left,
            "right_dataset_id": right,
            "blocking_field": "email",
            "rules": [
                {
                    "left": "name",
                    "right": "full_name",
                    "method": "jaro_winkler",
                    "weight": 0.7,
                },
                {
                    "left": "email",
                    "right": "email",
                    "method": "exact",
                    "weight": 0.3,
                },
            ],
        },
    )
    assert response.status_code == 201
    return response.json()

