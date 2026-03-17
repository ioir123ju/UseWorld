import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence

import yaml

DEFAULT_DOMAINS = ("all",)
SUPPORTED_PROVIDERS = ("aws", "docker", "azure", "gcp", "aliyun", "volcengine")


@dataclass(frozen=True)
class GuiEvalConfig:
    """Immutable configuration describing a GUI evaluation run."""

    task_meta_path: str
    task_config_base_dir: str
    domains: Sequence[str]
    result_dir: str
    provider_name: str
    region: str
    path_to_vm: str | None
    snapshot_name: str | None
    headless: bool
    action_space: str
    observation_type: str
    max_steps: int
    sleep_after_execution: float
    client_password: str
    screen_width: int
    screen_height: int
    agent_profile: str
    agent_server_url: str
    max_trajectory_length: int
    log_level: str
    run_id: str
    base_result_dir: str
    worker_count: int
    enable_mcp_tools: bool

    @classmethod
    def from_yaml(cls, path: str) -> "GuiEvalConfig":
        """Build a configuration from the given YAML file."""

        with open(Path(path), "r", encoding="utf-8") as fh:
            payload = yaml.safe_load(fh)

        if payload is None:
            raise ValueError("config file is empty")

        def normalize_domains(raw) -> Sequence[str]:
            if isinstance(raw, str):
                return tuple(part.strip() for part in raw.split(",") if part.strip())
            if isinstance(raw, Sequence):
                return tuple(str(item).strip() for item in raw if str(item).strip())
            raise ValueError("domains must be a string or sequence")

        base_result_dir = payload["result_dir"]
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
        result_dir = os.path.join(base_result_dir, run_id)
        os.makedirs(result_dir, exist_ok=True)

        provider = payload["provider_name"]
        if provider not in SUPPORTED_PROVIDERS:
            raise ValueError(f"unsupported provider {provider}")

        return cls(
            task_meta_path=payload["task_meta_path"],
            task_config_base_dir=payload["task_config_base_dir"],
            domains=normalize_domains(payload["domains"]),
            result_dir=result_dir,
            provider_name=provider,
            region=payload["region"],
            path_to_vm=payload.get("path_to_vm"),
            snapshot_name=payload.get("snapshot_name"),
            headless=bool(payload["headless"]),
            action_space=payload["action_space"],
            observation_type=payload["observation_type"],
            max_steps=int(payload["max_steps"]),
            sleep_after_execution=float(payload["sleep_after_execution"]),
            client_password=payload["client_password"],
            screen_width=int(payload["screen_width"]),
            screen_height=int(payload["screen_height"]),
            agent_profile=payload["agent_profile"],
            agent_server_url=payload["agent_server_url"],
            max_trajectory_length=int(payload["max_trajectory_length"]),
            log_level=payload["log_level"],
            run_id=run_id,
            base_result_dir=base_result_dir,
            worker_count=int(payload["worker_count"]),
            enable_mcp_tools=bool(payload["enable_mcp_tools"]),
        )


def build_default_config() -> GuiEvalConfig:
    """
    Construct the default configuration using a YAML file (path from env).
    """

    path = "config/gui_eval.yaml"
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"GUI eval config not found: {path}")
    return GuiEvalConfig.from_yaml(path)
