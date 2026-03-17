import base64
import os
import time
from abc import ABC, abstractmethod
from io import BytesIO
from typing import Dict, List, Optional, Tuple

import backoff
import openai
from google.api_core.exceptions import (
    BadRequest,
    InternalServerError,
    InvalidArgument,
    ResourceExhausted,
)
from PIL import Image
from requests.exceptions import SSLError

from mm_agents.utils.qwen_vl_utils import smart_resize

MAX_RETRY_TIMES = 5


class BaseVisionAgent(ABC):
    """
    Base class that encapsulates the common workflow for screenshot-based agents:
    1. preprocess the incoming observation (image, instruction, history)
    2. build multimodal messages for an LLM
    3. call the underlying model API
    4. parse the response into concrete actions (e.g. PyAutoGUI code)

    Subclasses only need to implement the model-specific prompts, response parsing,
    and LLM invocation logic.
    """

    def __init__(
        self,
        *,
        platform: str = "ubuntu",
        model: str,
        max_tokens: int = 2048,
        top_p: float = 0.9,
        temperature: float = 0.0,
        action_space: str = "pyautogui",
        observation_type: str = "screenshot",
        history_n: int = 8,
        add_thought_prefix: bool = False,
        openai_base_url: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ):
        assert action_space in ["pyautogui"], "Invalid action space"
        assert observation_type in ["screenshot"], "Invalid observation type"

        self.platform = platform
        self.model = model
        self.max_tokens = max_tokens
        self.top_p = top_p
        self.temperature = temperature
        self.action_space = action_space
        self.observation_type = observation_type
        self.history_n = history_n
        self.add_thought_prefix = add_thought_prefix
        self.openai_base_url = openai_base_url or os.environ.get(
            "OPENAI_BASE_URL", "https://api.openai.com/v1"
        )
        self.openai_api_key = openai_api_key or os.environ.get("OPENAI_API_KEY", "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")

        self.reset()

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------
    def reset(self, runtime_logger=None, **kwargs):
        self.logger = runtime_logger
        self.thoughts: List[str] = []
        self.action_descriptions: List[str] = []
        self.actions: List[str] = []
        self.observations: List[str] = []
        self.responses: List[str] = []
        self.screenshots: List[str] = []

    def predict(self, instruction: str, obs: Dict) -> Tuple[str, List[str]]:
        screenshot_bytes = obs["screenshot"]
        image_info = self._prepare_image(screenshot_bytes)

        # Capture latest textual observation (e.g., MCP result) for prompt
        latest_text = obs.get("mcp_output")
        if latest_text:
            self.observations.append(str(latest_text))
            # self.logger.info("latest action result: %s", latest_text)

        previous_summary = self._build_previous_actions_summary(len(self.actions))

        messages = self.build_messages(
            instruction=instruction,
            previous_actions=previous_summary,
            image_info=image_info,
            latest_tool_result=latest_text,
        )

        if self.add_thought_prefix:
            messages.append(
                {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "Thought:"}],
                }
            )

        payload = self.build_payload(messages)
        response = self.call_llm(payload, self.model)

        if self.logger:
            self.logger.info("%s Output: %s", self.__class__.__name__, response)

        self.responses.append(response)
        low_level_instruction, pyautogui_code = self.parse_response(
            response,
            original_width=image_info["original_width"],
            original_height=image_info["original_height"],
            processed_width=image_info["processed_width"],
            processed_height=image_info["processed_height"],
        )

        self.actions.append(low_level_instruction)
        return response, pyautogui_code

    # -------------------------------------------------------------------------
    # Hooks for subclasses
    # -------------------------------------------------------------------------
    @abstractmethod
    def build_messages(
        self,
        *,
        instruction: str,
        previous_actions: str,
        image_info: Dict,
        latest_tool_result: Optional[str] = None,
    ) -> List[Dict]:
        """
        Return a list of OpenAI-compatible messages with multimodal content.
        """

    def build_payload(self, messages: List[Dict]) -> Dict:
        return {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "top_p": self.top_p,
            "temperature": self.temperature,
        }

    @abstractmethod
    def parse_response(
        self,
        response: str,
        *,
        original_width: int,
        original_height: int,
        processed_width: int,
        processed_height: int,
    ) -> Tuple[str, List[str]]:
        """
        Convert raw LLM output into high-level instruction + actionable code.
        """

    @backoff.on_exception(
        backoff.constant,
        (
            SSLError,
            openai.RateLimitError,
            openai.BadRequestError,
            openai.InternalServerError,
            InvalidArgument,
            ResourceExhausted,
            InternalServerError,
            BadRequest,
        ),
        interval=30,
        max_tries=5,
    )
    def call_llm(self, payload: Dict, model: str) -> str:
        messages = payload.get("messages", [])
        max_tokens = payload.get("max_tokens", self.max_tokens)
        temperature = payload.get("temperature", self.temperature)
        top_p = payload.get("top_p", self.top_p)

        client = openai.OpenAI(
            base_url=self.openai_base_url,
            api_key=self.openai_api_key,
        )

        for attempt in range(1, MAX_RETRY_TIMES + 1):
            if self.logger:
                self.logger.info(
                    "Generating content with model %s (attempt %d/%d)",
                    model,
                    attempt,
                    MAX_RETRY_TIMES,
                )
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                )
                return response.choices[0].message.content
            except Exception as exc:
                if self.logger:
                    self.logger.error("Error calling model: %s", exc)
                if attempt < MAX_RETRY_TIMES:
                    time.sleep(5)
                    continue
                break
        return ""

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    def _prepare_image(self, image_bytes: bytes) -> Dict:
        image = Image.open(BytesIO(image_bytes))
        width, height = image.size

        processed_b64 = self.process_image(image_bytes)
        processed_image = Image.open(BytesIO(base64.b64decode(processed_b64)))
        processed_width, processed_height = processed_image.size

        self.screenshots.append(processed_b64)

        return {
            "original_width": width,
            "original_height": height,
            "processed_width": processed_width,
            "processed_height": processed_height,
            "processed_image_b64": processed_b64,
        }

    def _build_previous_actions_summary(self, current_step: int) -> str:
        """
        Summarize up to history_n prior actions. current_step is the number of
        actions already taken (len(self.actions)).
        """
        history_start_idx = max(0, current_step - self.history_n)
        entries = []
        for i in range(history_start_idx, len(self.actions)):
            entries.append(f"Step {i + 1}: {self.actions[i]}")
        return "\n".join(entries) if entries else "None"

    def process_image(self, image_bytes: bytes) -> str:
        """Default image preprocessing: resize with smart_resize and encode to base64 PNG."""
        image = Image.open(BytesIO(image_bytes))
        width, height = image.size
        resized_height, resized_width = smart_resize(height=height, width=width)
        resized_img = image.resize((resized_width, resized_height))
        buffer = BytesIO()
        resized_img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    # -------------------------------------------------------------------------
    # MCP utilities
    # -------------------------------------------------------------------------
    def _load_mcp_servers(self, enabled: bool) -> List[Dict]:
        """Shared helper to load MCP server definitions for agents that opt in."""
        if not enabled:
            return []

        try:
            from mcp_server.loader import MCPRegistry  # Lazy import to avoid hard dependency

            registry = MCPRegistry()
            servers = registry.list_servers()
            logger = getattr(self, "_logger", None)
            if logger:
                logger.info("Loaded %d MCP servers", len(servers))
            return servers
        except Exception as exc:  # pragma: no cover - registry failures are non-fatal
            logger = getattr(self, "_logger", None)
            if logger:
                logger.warning("Failed to load MCP registry: %s", exc)
            return []


