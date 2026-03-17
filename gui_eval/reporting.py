from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Sequence

from .config import GuiEvalConfig
from .execution import TaskResult


class ResultAggregator:
    """Writes compact summaries for downstream dashboards."""

    def __init__(self, config: GuiEvalConfig) -> None:
        self._summary_path = Path(config.result_dir) / "summary" / "results.json"
        self._summary_path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, results: Sequence[TaskResult]) -> None:
        payload = {
            "total_tasks": len(results),
            "average_score": statistics.fmean([r.score for r in results]) if results else 0.0,
            "details": [
                {
                    "domain": r.domain,
                    "example_id": r.example_id,
                    "score": r.score,
                    "result_dir": str(r.result_dir),
                }
                for r in results
            ],
        }
        with open(self._summary_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)

