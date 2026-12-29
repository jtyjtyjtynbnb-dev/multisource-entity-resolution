"""HTTP adapter for the multi-source record-linkage workbench.

The route handlers below only parse/validate transport input and translate
domain errors into HTTP responses.  Matching and persistence live in
``services`` and ``repositories``.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .matching import normalize
from .repositories import InMemoryRepository
from .schemas import ReviewInput, RunInput
from .services import (
    MAX_CANDIDATE_PAIRS,
    DatasetService,
    ExportService,
    MatchingService,
    ReviewService,
)

APP_VERSION = "0.2.0"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI(title="多源数据关联建模软件", version=APP_VERSION)

repository = InMemoryRepository()
dataset_service = DatasetService(repository)
matching_service = MatchingService(repository)
review_service = ReviewService(repository)
export_service = ExportService(repository)

app.state.repository = repository


def _decode_text(content: bytes, *, encodings: tuple[str, ...]) -> str:
    for encoding in encodings:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("文件编码无法识别，请使用 UTF-8 或 GB18030")


def _parse_csv(content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    text = _decode_text(content, encodings=("utf-8-sig", "gb18030"))
    if not text.strip():
        raise ValueError("CSV 文件为空")

    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    raw_columns = reader.fieldnames or []
    columns = [str(column).strip() for column in raw_columns]
    if not columns or any(not column for column in columns):
        raise ValueError("CSV 缺少表头或表头包含空字段名")
    if len(set(columns)) != len(columns):
        raise ValueError("CSV 表头存在重复字段名")

    rows: list[dict[str, Any]] = []
    for line_number, raw_row in enumerate(reader, start=2):
        if None in raw_row:
            raise ValueError(f"CSV 第 {line_number} 行的列数多于表头")
        row = {
            column: ("" if raw_row.get(original) is None else raw_row[original])
            for original, column in zip(raw_columns, columns)
        }
        if any(normalize(value) for value in row.values()):
            rows.append(row)
    return columns, rows


def _parse_json(content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    text = _decode_text(content, encodings=("utf-8-sig", "utf-8"))
    payload = json.loads(text)
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        rows = payload["data"]
    else:
        raise ValueError("JSON 必须是对象数组，或包含 data 数组的对象")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("JSON 数组中的每一项都必须是对象")

    columns = list(
        dict.fromkeys(str(key) for row in rows for key in row.keys())
    )
    if any(not column.strip() for column in columns):
        raise ValueError("JSON 字段名不能为空")
    return columns, rows


def parse_rows(filename: str, content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return _parse_csv(content)
    if suffix == ".json":
        return _parse_json(content)
    raise HTTPException(status_code=415, detail="仅支持 CSV 或 JSON 文件")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": APP_VERSION,
        "storage": "memory",
        "max_candidate_pairs": MAX_CANDIDATE_PAIRS,
    }


@app.get("/api/datasets")
def list_datasets() -> list[dict[str, Any]]:
    return dataset_service.list_datasets()


@app.post("/api/datasets/import", status_code=201)
async def import_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
) -> dict[str, Any]:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=422, detail="数据集名称不能为空")
    if len(cleaned_name) > 80:
        raise HTTPException(status_code=422, detail="数据集名称不能超过 80 个字符")

    filename = Path(file.filename or "").name
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20 MB 限制")

    try:
        columns, rows = parse_rows(filename, content)
    except HTTPException:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, csv.Error) as exc:
        raise HTTPException(status_code=400, detail=f"无法解析文件: {exc}") from exc

    if not columns:
        raise HTTPException(status_code=400, detail="文件缺少表头或数据字段")
    return dataset_service.import_dataset(cleaned_name, filename, columns, rows)


@app.post("/api/runs", status_code=201)
def create_run(request: RunInput) -> dict[str, Any]:
    try:
        return matching_service.run(request)
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=exc.args[0] if exc.args else "资源不存在"
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    return matching_service.list_runs()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    try:
        return matching_service.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=exc.args[0] if exc.args else "运行记录不存在"
        ) from exc


@app.post("/api/results/{result_id}/review")
def review_result(result_id: str, request: ReviewInput) -> dict[str, Any]:
    try:
        return review_service.review(result_id, request)
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=exc.args[0] if exc.args else "匹配结果不存在"
        ) from exc


@app.get("/api/runs/{run_id}/export")
def export_run(run_id: str) -> Response:
    try:
        content, filename = export_service.export_run(run_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=exc.args[0] if exc.args else "运行记录不存在"
        ) from exc
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{filename}"; '
            f"filename*=UTF-8''{quote(filename)}"
        )
    }
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers=headers,
    )


# The Vue build is generated by Vite into frontend/dist.  Assets and samples are
# mounted explicitly, then a catch-all route provides history-mode fallback for
# the SPA while leaving unknown /api/* requests as JSON 404s.
app.mount(
    "/assets",
    StaticFiles(directory=FRONTEND_DIST / "assets", check_dir=False),
    name="assets",
)
app.mount(
    "/samples",
    StaticFiles(directory=FRONTEND_DIST / "samples", check_dir=False),
    name="samples",
)


@app.get("/favicon.svg", include_in_schema=False)
def favicon() -> FileResponse:
    icon = FRONTEND_DIST / "favicon.svg"
    if not icon.is_file():
        raise HTTPException(status_code=404, detail="图标不存在")
    return FileResponse(icon)


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str) -> FileResponse:
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="接口不存在")
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(
            status_code=503,
            detail="前端尚未构建，请在 frontend 目录运行 pnpm install && pnpm build",
        )
    return FileResponse(index)
