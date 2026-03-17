from __future__ import annotations

from typing import Optional, Tuple

from desktop_env.desktop_env import DesktopEnv
from .config import GuiEvalConfig


class EnvironmentFactory:
    """Creates DesktopEnv instances with sane defaults."""

    def __init__(self, config: GuiEvalConfig) -> None:
        self._config = config

    def create(self) -> DesktopEnv:
        snapshot = self._resolve_snapshot()
        screen_size: Tuple[int, int] = (self._config.screen_width, self._config.screen_height)
        return DesktopEnv(
            provider_name=self._config.provider_name,
            region=self._config.region,
            path_to_vm=self._config.path_to_vm,
            snapshot_name=snapshot,
            action_space=self._config.action_space,
            headless=self._config.headless,
            screen_size=screen_size,
            require_a11y_tree=self._config.observation_type in {"a11y_tree", "screenshot_a11y_tree", "som"},
            client_password=self._config.client_password,
        )

    def _resolve_snapshot(self) -> Optional[str]:
        if self._config.snapshot_name:
            return self._config.snapshot_name
        if self._config.provider_name == "aws":
            from desktop_env.providers.aws.manager import IMAGE_ID_MAP

            region_images = IMAGE_ID_MAP.get(self._config.region, {})
            screen_key = (self._config.screen_width, self._config.screen_height)
            if screen_key in region_images:
                return region_images[screen_key]
            # fall back to 1920x1080 if explicit size not available
            return region_images.get((1920, 1080))
        return None


