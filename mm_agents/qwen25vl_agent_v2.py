import json
import logging
import os
from typing import Dict, List, Tuple, Optional

from mm_agents.base_vision_agent import BaseVisionAgent


class Qwen25VLAgentV2(BaseVisionAgent):
    """
    Refactored Qwen2.5-VL agent that reuses BaseVisionAgent for shared workflow.
    """

    def __init__(
        self,
        platform: str = "ubuntu",
        model: str = "qwen2.5-vl-72b-instruct",
        max_tokens: int = 1500,
        top_p: float = 0.9,
        temperature: float = 0.5,
        action_space: str = "pyautogui",
        observation_type: str = "screenshot",
        history_n: int = 4,
        add_thought_prefix: bool = False,
    ):
        super().__init__(
            platform=platform,
            model=model,
            max_tokens=max_tokens,
            top_p=top_p,
            temperature=temperature,
            action_space=action_space,
            observation_type=observation_type,
            history_n=history_n,
            add_thought_prefix=add_thought_prefix,
            openai_base_url=os.environ.get(
                "DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
            ),
            openai_api_key=os.environ.get("DASHSCOPE_API_KEY", "sk-123"),
        )
        self._logger = logging.getLogger("desktopenv.qwen25vl_agent_v2")

    # ------------------------------------------------------------------ hooks
    def build_messages(
        self,
        *,
        instruction: str,
        previous_actions: str,
        image_info: Dict,
        latest_tool_result: Optional[str] = None,
    ) -> List[Dict]:
        processed_image = image_info["processed_image_b64"]

        system_prompt = self._build_system_prompt()
        instruction_prompt = self._build_instruction_prompt(instruction, previous_actions)
        messages = [
            {
                "role": "system",
                "content": [{"type": "text", "text": system_prompt}],
            }
        ]

        history_len = min(self.history_n, len(self.responses))
        if history_len > 0:
            history_responses = self.responses[-history_len:]
            history_screenshots = self.screenshots[-history_len - 1 : -1]

            for idx in range(history_len):
                if idx < len(history_screenshots):
                    screenshot_b64 = history_screenshots[idx]
                    user_payload = [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{screenshot_b64}"
                            },
                        }
                    ]
                    if idx == 0:
                        user_payload.append(
                            {"type": "text", "text": instruction_prompt}
                        )
                    messages.append({"role": "user", "content": user_payload})

                messages.append(
                    {
                        "role": "assistant",
                        "content": [{"type": "text", "text": history_responses[idx]}],
                    }
                )

            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{processed_image}"
                            },
                        }
                    ],
                }
            )
        else:
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{processed_image}"
                            },
                        },
                        {"type": "text", "text": instruction_prompt},
                    ],
                }
            )

        return messages

    def parse_response(
        self,
        response: str,
        *,
        original_width: int,
        original_height: int,
        processed_width: int,
        processed_height: int,
    ) -> Tuple[str, List[str]]:
        low_level_instruction = ""
        pyautogui_code: List[str] = []

        if response is None or not response.strip():
            return low_level_instruction, pyautogui_code

        def adjust_coordinates(x: float, y: float) -> Tuple[int, int]:
            if all([original_width, original_height, processed_width, processed_height]):
                x_scale = original_width / processed_width
                y_scale = original_height / processed_height
                return int(x * x_scale), int(y * y_scale)
            return int(x), int(y)

        def process_tool_call(json_str: str) -> None:
            try:
                tool_call = json.loads(json_str)
                if tool_call.get("name") != "computer_use":
                    return
                args = tool_call["arguments"]
                action = args["action"]

                if action == "left_click":
                    pyautogui_code.append(
                        self._format_click("pyautogui.click", args, adjust_coordinates)
                    )
                elif action == "right_click":
                    pyautogui_code.append(
                        self._format_click(
                            "pyautogui.rightClick", args, adjust_coordinates
                        )
                    )
                elif action == "middle_click":
                    pyautogui_code.append(
                        self._format_click(
                            "pyautogui.middleClick", args, adjust_coordinates
                        )
                    )
                elif action == "double_click":
                    pyautogui_code.append(
                        self._format_click(
                            "pyautogui.doubleClick", args, adjust_coordinates
                        )
                    )
                elif action == "mouse_move":
                    pyautogui_code.append(
                        self._format_move(args, adjust_coordinates)
                    )
                elif action == "left_click_drag":
                    pyautogui_code.append(
                        self._format_drag(args, adjust_coordinates)
                    )
                elif action == "scroll":
                    pixels = args.get("pixels", 0)
                    pyautogui_code.append(f"pyautogui.scroll({pixels})")
                elif action == "type":
                    text = args.get("text", "")
                    pyautogui_code.append(f"pyautogui.typewrite({repr(text)})")
                elif action == "key":
                    keys = args.get("keys", [])
                    keys = [k.strip() for k in keys if isinstance(k, str)]
                    if len(keys) > 1:
                        keys_str = ", ".join(repr(k) for k in keys)
                        pyautogui_code.append(f"pyautogui.hotkey({keys_str})")
                    elif keys:
                        pyautogui_code.append(f"pyautogui.press({repr(keys[0])})")
                elif action == "wait":
                    pyautogui_code.append("WAIT")
                elif action == "terminate":
                    pyautogui_code.append("DONE")
            except (json.JSONDecodeError, KeyError) as exc:
                self._logger.error("Failed to parse tool call: %s", exc)

        lines = response.split("\n")
        inside_tool_call = False
        current_tool_call: List[str] = []

        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.lower().startswith("action:"):
                if not low_level_instruction:
                    low_level_instruction = line.split("Action:")[-1].strip()
                continue
            if line.startswith("<tool_call>"):
                inside_tool_call = True
                continue
            if line.startswith("</tool_call>"):
                if current_tool_call:
                    process_tool_call("\n".join(current_tool_call))
                    current_tool_call = []
                inside_tool_call = False
                continue
            if inside_tool_call:
                current_tool_call.append(line)
                continue
            if line.startswith("{") and line.endswith("}"):
                process_tool_call(line)

        if current_tool_call:
            process_tool_call("\n".join(current_tool_call))

        if not low_level_instruction and pyautogui_code:
            action_type = pyautogui_code[0].split(".", 1)[1].split("(", 1)[0]
            low_level_instruction = f"Performing {action_type} action"

        return low_level_instruction, pyautogui_code

    # ------------------------------------------------------------------ helpers
    def _build_system_prompt(self) -> str:
        tools_def = {
            "type": "function",
            "function": {
                "name_for_human": "computer_use",
                "name": "computer_use",
                "description": "Use a mouse and keyboard to interact with a computer, and take screenshots.",
                "parameters": {
                    "properties": {
                        "action": {
                            "description": "The action to perform.",
                            "enum": [
                                "key",
                                "type",
                                "mouse_move",
                                "left_click",
                                "left_click_drag",
                                "right_click",
                                "middle_click",
                                "double_click",
                                "scroll",
                                "wait",
                                "terminate",
                            ],
                            "type": "string",
                        },
                        "keys": {"type": "array"},
                        "text": {"type": "string"},
                        "coordinate": {"type": "array"},
                        "pixels": {"type": "number"},
                        "time": {"type": "number"},
                        "status": {"type": "string", "enum": ["success", "failure"]},
                    },
                    "required": ["action"],
                    "type": "object",
                },
                "args_format": "Format the arguments as a JSON object.",
            },
        }
        return (
            "You are a helpful assistant.\n\n"
            "# Tools\n\n"
            "You may call one or more functions to assist with the user query.\n"
            "You are provided with function signatures within <tools></tools> tags:\n"
            "<tools>\n"
            f"{json.dumps(tools_def)}\n"
            "</tools>\n\n"
            "For each function call, return a json object with function name and arguments "
            "within <tool_call></tool_call> tags."
        )

    def _build_instruction_prompt(self, instruction: str, previous_actions: str, latest_tool_result: Optional[str] = None) -> str:
        return (
            "Please generate the next move according to the UI screenshot, instruction and previous actions.\n\n"
            f"Instruction: {instruction}\n\n"
            f"Previous actions:\n{previous_actions}\n"
            f"Latest tool result:\n{latest_tool_result if latest_tool_result else 'None'}"
        )

    def _format_click(self, fn_name: str, args: Dict, adjust_fn):
        if "coordinate" in args:
            x, y = args["coordinate"]
            adj_x, adj_y = adjust_fn(x, y)
            return f"{fn_name}({adj_x}, {adj_y})"
        return f"{fn_name}()"

    def _format_move(self, args: Dict, adjust_fn):
        if "coordinate" in args:
            x, y = args["coordinate"]
            adj_x, adj_y = adjust_fn(x, y)
            return f"pyautogui.moveTo({adj_x}, {adj_y})"
        return "pyautogui.moveTo(0, 0)"

    def _format_drag(self, args: Dict, adjust_fn):
        if "coordinate" in args:
            x, y = args["coordinate"]
            adj_x, adj_y = adjust_fn(x, y)
            duration = args.get("duration", 0.5)
            return f"pyautogui.dragTo({adj_x}, {adj_y}, duration={duration})"
        return "pyautogui.dragTo(0, 0)"


