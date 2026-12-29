"""Small in-memory repository used by the local MVP.

Every public method takes the same lock so concurrent requests cannot observe a
half-written run.  The interface is intentionally narrow: a SQLite or
SQLAlchemy implementation can replace this class without changing services.
"""

from __future__ import annotations

import threading
from typing import Any


class InMemoryRepository:
    def __init__(self) -> None:
        self.datasets: dict[str, dict[str, Any]] = {}
        self.runs: dict[str, dict[str, Any]] = {}
        self._dataset_sequence = 0
        self._run_sequence = 0
        self._result_sequence = 0
        self._lock = threading.RLock()

    def clear(self) -> None:
        """Drop all data and reset generated identifiers (used by tests)."""

        with self._lock:
            self.datasets.clear()
            self.runs.clear()
            self._dataset_sequence = 0
            self._run_sequence = 0
            self._result_sequence = 0

    def next_dataset_id(self) -> str:
        with self._lock:
            self._dataset_sequence += 1
            return f"ds-{self._dataset_sequence}"

    def next_run_id(self) -> str:
        with self._lock:
            self._run_sequence += 1
            return f"run-{self._run_sequence}"

    def next_result_id(self) -> str:
        with self._lock:
            self._result_sequence += 1
            return f"result-{self._result_sequence}"

    def add_dataset(self, dataset: dict[str, Any]) -> None:
        with self._lock:
            self.datasets[dataset["id"]] = dataset

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self.datasets.get(dataset_id)

    def list_datasets(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.datasets.values())

    def add_run(self, run: dict[str, Any]) -> None:
        with self._lock:
            self.runs[run["id"]] = run

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self.runs.get(run_id)

    def list_runs(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.runs.values())

    def get_result(self, result_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
        with self._lock:
            for run in self.runs.values():
                for result in run["results"]:
                    if result["id"] == result_id:
                        return run, result
            return None
