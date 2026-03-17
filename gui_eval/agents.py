from __future__ import annotations

from typing import Protocol

from .config import GuiEvalConfig
from mm_agents.qwen3vl_agent_v3 import Qwen3VLAgentV3
from mm_agents.qwen25vl_agent_v2 import Qwen25VLAgentV2


class Agent(Protocol):
    def reset(self, runtime_logger=None, **kwargs) -> None: ...
    def predict(self, instruction, obs): ...


class AgentFactory:
    """Factory that instantiates agents based on the requested profile."""

    def __init__(self, config: GuiEvalConfig) -> None:
        self._config = config

    def create(self, env) -> Agent:
        profile = self._config.agent_profile
        if profile == "qwen3vl":
            return Qwen3VLAgentV3(
                action_space=self._config.action_space,
                observation_type=self._config.observation_type,
                enable_mcp_tools=self._config.enable_mcp_tools,
            )
        if profile == "qwen25vl":
            return Qwen25VLAgentV2(
                action_space=self._config.action_space,
                observation_type=self._config.observation_type,
            )
        raise ValueError(f"Unknown agent profile: {profile}")


