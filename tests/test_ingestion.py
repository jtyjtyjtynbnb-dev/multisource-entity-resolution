from __future__ import annotations

from fastapi.testclient import TestClient


def test_csv_upload_returns_quality_metadata(
    client: TestClient, upload
) -> None:
    response = upload(
        "left",
        b"id,name,email\n1,Alice,a@example.com\n2,Alice,\n",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["id"].startswith("ds-")
    assert body["row_count"] == 2
    assert body["column_count"] == 3
    assert body["columns"] == ["id", "name", "email"]
    assert body["quality"]["missing"]["email"] == 0.5
    assert body["quality"]["duplicate_rows"] == 0
    assert body["preview"][0]["name"] == "Alice"
    assert body["preview"][1]["email"] == ""


def test_gb18030_csv_is_decoded(client: TestClient, upload) -> None:
    response = upload(
        "客户表",
        "id,姓名,城市\n1,张三,北京\n".encode("gb18030"),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["columns"] == ["id", "姓名", "城市"]
    assert body["preview"][0]["姓名"] == "张三"


def test_json_array_import(client: TestClient, upload) -> None:
    response = upload(
        "people",
        b'{"data":[{"id":1,"name":"Alice"},{"id":2,"name":"Bob"}]}',
        filename="people.json",
        content_type="application/json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["row_count"] == 2
    assert body["columns"] == ["id", "name"]


def test_unknown_extension_is_rejected(client: TestClient, upload) -> None:
    response = upload("bad", b"MZ", filename="payload.exe")
    assert response.status_code == 415


def test_malformed_json_is_rejected(client: TestClient, upload) -> None:
    response = upload(
        "bad",
        b'{"data": [}',
        filename="bad.json",
        content_type="application/json",
    )
    assert response.status_code == 400


def test_empty_file_is_rejected(client: TestClient, upload) -> None:
    response = upload("empty", b"")
    assert response.status_code == 400


def test_duplicate_csv_headers_are_rejected(
    client: TestClient, upload
) -> None:
    response = upload("bad", b"id,name,name\n1,Alice,Bob\n")
    assert response.status_code == 400


def test_blank_dataset_name_is_rejected(client: TestClient, upload) -> None:
    response = upload("   ", b"id,name\n1,Alice\n")
    assert response.status_code == 422


def test_list_datasets_excludes_rows(client: TestClient, upload) -> None:
    upload("left", b"id,name\n1,Alice\n")
    response = client.get("/api/datasets")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert "rows" not in body[0]
    assert body[0]["preview"][0] == {"id": "1", "name": "Alice"}
