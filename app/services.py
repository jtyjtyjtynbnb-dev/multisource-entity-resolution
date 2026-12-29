"""Use-case orchestration for dataset import, matching, review and export."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from .matching import FieldRule, MatchConfig, compare_records, generate_candidates, normalize
from .repositories import InMemoryRepository
from .schemas import ReviewInput, RunInput

MAX_PREVIEW_ROWS = 8
MAX_CANDIDATE_PAIRS = 20_000


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp with second precision."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dataset_metadata(dataset: dict[str, Any]) -> dict[str, Any]:
    """Return the public dataset shape without the full row set."""

    return {key: value for key, value in dataset.items() if key != "rows"}


def _record_label(row: dict[str, Any], index: int, prefix: str) -> str:
    raw = row.get("id")
    if raw is not None and str(raw).strip():
        return str(raw).strip()
    return f"{prefix}{index + 1}"


def _csv_safe(value: Any) -> Any:
    """Prevent spreadsheet formula injection in exported identifier cells."""

    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value


class DatasetService:
    def __init__(self, repository: InMemoryRepository) -> None:
        self.repository = repository

    def import_dataset(
        self,
        name: str,
        filename: str | None,
        columns: list[str],
        rows: list[dict[str, Any]],
    ) -> dict[str, Any]:
        dataset = {
            "id": self.repository.next_dataset_id(),
            "name": name,
            "filename": filename,
            "row_count": len(rows),
            "column_count": len(columns),
            "columns": columns,
            "quality": self._quality(rows, columns),
            "preview": [
                {column: row.get(column, "") for column in columns}
                for row in rows[:MAX_PREVIEW_ROWS]
            ],
            "created_at": utc_now(),
            "rows": rows,
        }
        self.repository.add_dataset(dataset)
        return _dataset_metadata(dataset)

    @staticmethod
    def _quality(rows: list[dict[str, Any]], columns: list[str]) -> dict[str, Any]:
        total = len(rows)
        missing: dict[str, float] = {}
        missing_cells = 0
        for column in columns:
            count = sum(1 for row in rows if not normalize(row.get(column)))
            missing_cells += count
            missing[column] = round(count / total, 4) if total else 0.0

        fingerprints = [
            json.dumps(row, ensure_ascii=False, sort_keys=True, default=str)
            for row in rows
        ]
        return {
            "missing": missing,
            "missing_cells": missing_cells,
            "cell_count": total * len(columns),
            "duplicate_rows": len(rows) - len(set(fingerprints)),
        }

    def list_datasets(self) -> list[dict[str, Any]]:
        return [_dataset_metadata(dataset) for dataset in self.repository.list_datasets()]


class MatchingService:
    def __init__(self, repository: InMemoryRepository) -> None:
        self.repository = repository

    def run(self, request: RunInput) -> dict[str, Any]:
        left = self.repository.get_dataset(request.left_dataset_id)
        if left is None:
            raise KeyError("左侧数据集不存在")
        right = self.repository.get_dataset(request.right_dataset_id)
        if right is None:
            raise KeyError("右侧数据集不存在")

        self._ensure_field(left, request.blocking_field, "左侧", "阻塞字段")
        self._ensure_field(right, request.blocking_field, "右侧", "阻塞字段")
        for rule in request.rules:
            self._ensure_field(left, rule.left, "左侧")
            self._ensure_field(right, rule.right, "右侧")

        config = MatchConfig(
            rules=[
                FieldRule(
                    left=rule.left,
                    right=rule.right,
                    method=rule.method,
                    weight=rule.weight,
                )
                for rule in request.rules
            ],
            high_threshold=request.high_threshold,
            review_threshold=request.review_threshold,
        )
        candidates = generate_candidates(
            left["rows"],
            right["rows"],
            request.blocking_field,
            max_candidate_pairs=MAX_CANDIDATE_PAIRS,
        )

        run_id = self.repository.next_run_id()
        results: list[dict[str, Any]] = []
        for left_index, right_index in candidates:
            left_row = left["rows"][left_index]
            right_row = right["rows"][right_index]
            evidence = compare_records(left_row, right_row, config)
            results.append(
                {
                    "id": self.repository.next_result_id(),
                    "run_id": run_id,
                    "left_id": _record_label(left_row, left_index, "L"),
                    "right_id": _record_label(right_row, right_index, "R"),
                    "left_row": left_index + 1,
                    "right_row": right_index + 1,
                    "blocking_key": normalize(left_row.get(request.blocking_field)),
                    "score": evidence.score,
                    "band": evidence.band,
                    "review_status": "pending",
                    "evidence": {
                        field: asdict(field_evidence)
                        for field, field_evidence in evidence.fields.items()
                    },
                    "audit": [],
                }
            )

        band_counts = Counter(result["band"] for result in results)
        run = {
            "id": run_id,
            "created_at": utc_now(),
            "status": "completed",
            "left_dataset": self._dataset_ref(left),
            "right_dataset": self._dataset_ref(right),
            "blocking_field": request.blocking_field,
            "rules": [rule.model_dump() for rule in request.rules],
            "thresholds": {
                "high": request.high_threshold,
                "review": request.review_threshold,
            },
            "result_count": len(results),
            "band_counts": {
                "high": band_counts.get("high", 0),
                "review": band_counts.get("review", 0),
                "low": band_counts.get("low", 0),
            },
            "results": results,
        }
        self.repository.add_run(run)
        return run

    @staticmethod
    def _dataset_ref(dataset: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": dataset["id"],
            "name": dataset["name"],
            "row_count": dataset["row_count"],
        }

    @staticmethod
    def _ensure_field(
        dataset: dict[str, Any],
        field: str,
        side: str,
        role: str = "字段",
    ) -> None:
        if field not in dataset["columns"]:
            raise ValueError(f"{side}数据集缺少{role}「{field}」")

    def get_run(self, run_id: str) -> dict[str, Any]:
        run = self.repository.get_run(run_id)
        if run is None:
            raise KeyError("运行记录不存在")
        return run

    def list_runs(self) -> list[dict[str, Any]]:
        runs = self.repository.list_runs()
        return [
            {
                "id": run["id"],
                "created_at": run["created_at"],
                "left_dataset": run["left_dataset"],
                "right_dataset": run["right_dataset"],
                "result_count": run["result_count"],
                "band_counts": run["band_counts"],
            }
            for run in runs
        ]


class ReviewService:
    def __init__(self, repository: InMemoryRepository) -> None:
        self.repository = repository

    def review(self, result_id: str, request: ReviewInput) -> dict[str, Any]:
        found = self.repository.get_result(result_id)
        if found is None:
            raise KeyError("匹配结果不存在")
        _, result = found
        result["review_status"] = (
            "confirmed" if request.decision == "confirm" else "rejected"
        )
        result["audit"].append(
            {
                "decision": request.decision,
                "reason": request.reason,
                "at": utc_now(),
            }
        )
        return result


class ExportService:
    def __init__(self, repository: InMemoryRepository) -> None:
        self.repository = repository

    def export_run(self, run_id: str) -> tuple[str, str]:
        run = self.repository.get_run(run_id)
        if run is None:
            raise KeyError("运行记录不存在")

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "result_id",
                "run_id",
                "left_id",
                "right_id",
                "left_row",
                "right_row",
                "blocking_key",
                "score",
                "band",
                "review_status",
                "evidence",
                "audit",
            ]
        )
        for result in run["results"]:
            writer.writerow(
                [
                    result["id"],
                    run_id,
                    _csv_safe(result["left_id"]),
                    _csv_safe(result["right_id"]),
                    result["left_row"],
                    result["right_row"],
                    _csv_safe(result["blocking_key"]),
                    f"{result['score']:.6f}",
                    result["band"],
                    result["review_status"],
                    json.dumps(result["evidence"], ensure_ascii=False),
                    json.dumps(result["audit"], ensure_ascii=False),
                ]
            )
        return "\ufeff" + output.getvalue(), f"{run_id}.csv"
