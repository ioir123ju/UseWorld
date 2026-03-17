from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence

from .config import GuiEvalConfig


@dataclass(frozen=True)
class TaskSpec:
    domain: str
    example_id: str
    payload: dict

    @property
    def instruction(self) -> str:
        return self.payload.get("instruction", "")


class TaskRepository:
    """Loads evaluation tasks from the standard OSWorld layout."""

    def __init__(self, config: GuiEvalConfig) -> None:
        self._config = config

    def load(self) -> List[TaskSpec]:
        meta = self._read_meta()
        domains = self._resolve_domains(meta)
        specs: List[TaskSpec] = []
        for domain in domains:
            example_ids = meta.get(domain, [])
            for example_id in example_ids:
                payload = self._read_example(domain, example_id)
                specs.append(TaskSpec(domain, example_id, payload))
        return specs

    def _read_meta(self) -> dict:
        with open(self._config.task_meta_path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def _resolve_domains(self, meta: dict) -> Sequence[str]:
        if "all" in self._config.domains:
            return tuple(meta.keys())
        return tuple(domain for domain in self._config.domains if domain in meta)

    def _read_example(self, domain: str, example_id: str) -> dict:
        base_dir = Path(self._config.task_config_base_dir)
        example_path = base_dir / "examples" / domain / f"{example_id}.json"
        if not example_path.exists():
            raise FileNotFoundError(f"Example not found: {example_path}")
        with open(example_path, "r", encoding="utf-8") as fh:
            return json.load(fh)


