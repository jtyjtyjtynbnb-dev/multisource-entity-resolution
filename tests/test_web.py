from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def test_root_serves_the_vue_shell(client: TestClient) -> None:
    if not (DIST / "index.html").is_file():
        pytest.fail("frontend/dist is missing; run `pnpm build` in frontend/")
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<div id="app"></div>' in response.text
    assert "/assets/" in response.text


def test_history_fallback_serves_the_shell(client: TestClient) -> None:
    response = client.get("/workbench")
    assert response.status_code == 200
    assert '<div id="app"></div>' in response.text


def test_sample_files_are_served(client: TestClient) -> None:
    response = client.get("/samples/customers_left.csv")
    assert response.status_code == 200
    assert "张伟" in response.text


def test_unknown_api_route_is_json_404(client: TestClient) -> None:
    response = client.get("/api/not-a-route")
    assert response.status_code == 404
    assert response.json()["detail"] == "接口不存在"


def test_favicon_and_docs(client: TestClient) -> None:
    icon = client.get("/favicon.svg")
    assert icon.status_code == 200
    assert "svg" in icon.headers["content-type"]

    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "text/html" in docs.headers["content-type"]
