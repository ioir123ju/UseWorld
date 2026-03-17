import json
import logging
import os
from typing import Dict, List, Tuple, Optional

from mm_agents.base_vision_agent import BaseVisionAgent


class Qwen3VLAgentV2(BaseVisionAgent):
    """
    Refactored Qwen3VL agent that reuses BaseVisionAgent for common logic.
    """

    def __init__(
        self,
        platform: str = "ubuntu",
        model: str = "qwen3-vl-flash",
        max_tokens: int = 2048,
        top_p: float = 0.9,
        temperature: float = 0.0,
        action_space: str = "pyautogui",
        observation_type: str = "screenshot",
        history_n: int = 4,
        add_thought_prefix: bool = False,
        coordinate_type: str = "relative",
        enable_mcp_tools: bool = False,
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
        assert coordinate_type in ["relative", "absolute"]
        self.coordinate_type = coordinate_type
        self._logger = logging.getLogger("desktopenv.qwen3vl_agent_v2")
        self._mcp_servers = self._load_mcp_servers(enable_mcp_tools)
        self._mcp_tool_defs = self._convert_mcp_servers_to_tools(self._mcp_servers)

    # ------------------------------------------------------------------ hooks
    def build_messages(
        self,
        *,
        instruction: str,
        previous_actions: str,
        image_info: Dict,
    ) -> List[Dict]:
        processed_width = image_info["processed_width"]
        processed_height = image_info["processed_height"]
        processed_image = image_info["processed_image_b64"]

        system_prompt = self._build_system_prompt(processed_width, processed_height)

        instruction_prompt = self._build_instruction_prompt(instruction, previous_actions)
        messages: List[Dict] = [
            {
                "role": "system",
                "content": [
                    {"type": "text", "text": system_prompt},
                ],
            }
        ]

        history_len = min(self.history_n, len(self.responses))
        if history_len > 0:
            history_responses = self.responses[-history_len:]
            history_screenshots = self.screenshots[-history_len - 1 : -1]

            for idx in range(history_len):
                if idx < len(history_screenshots):
                    img_url = f"data:image/png;base64,{history_screenshots[idx]}"
                    user_payload = [{"type": "image_url", "image_url": {"url": img_url}}]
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
                            "image_url": {"url": f"data:image/png;base64,{processed_image}"},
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
            if not (original_width and original_height):
                return int(x), int(y)
            if self.coordinate_type == "absolute":
                if processed_width and processed_height:
                    x_scale = original_width / processed_width
                    y_scale = original_height / processed_height
                    return int(x * x_scale), int(y * y_scale)
                return int(x), int(y)
            x_scale = original_width / 999
            y_scale = original_height / 999
            return int(x * x_scale), int(y * y_scale)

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

            if line.lower().startswith(("action:")):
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
    def _build_system_prompt(self, processed_width: int, processed_height: int) -> str:
        description_prompt_lines = [
            "Use a mouse and keyboard to interact with a computer, and take screenshots.",
            "* This is an interface to a desktop GUI. You do not have access to a terminal or applications menu. You must click on desktop icons to start applications.",
            "* Some applications may take time to start or process actions, so you may need to wait and take successive screenshots to see the results of your actions. E.g. if you click on Firefox and a window doesn't open, try wait and taking another screenshot.",
            (
                f"* The screen's resolution is {processed_width}x{processed_height}."
                if self.coordinate_type == "absolute"
                else "* The screen's resolution is 1000x1000."
            ),
            "* Whenever you intend to move the cursor to click on an element like an icon, you should consult a screenshot to determine the coordinates of the element before moving the cursor.",
            "* If you tried clicking on a program or link but it failed to load even after waiting, try adjusting your cursor position so that the tip of the cursor visually falls on the element that you want to click.",
            "* Make sure to click any buttons, links, icons, etc with the cursor tip in the center of the element. Don't click boxes on their edges unless asked.",
        ]
        description_prompt = "\n".join(description_prompt_lines)
        action_description_prompt = """
* `key`: Performs key down presses on the arguments passed in order, then performs key releases in reverse order.
* `type`: Type a string of text on the keyboard.
* `mouse_move`: Move the cursor to a specified (x, y) pixel coordinate on the screen.
* `left_click`: Click the left mouse button at a specified (x, y) pixel coordinate on the screen.
* `left_click_drag`: Click and drag the cursor to a specified (x, y) pixel coordinate on the screen.
* `right_click`: Click the right mouse button at a specified (x, y) pixel coordinate on the screen.
* `middle_click`: Click the middle mouse button at a specified (x, y) pixel coordinate on the screen.
* `double_click`: Double-click the left mouse button at a specified (x, y) pixel coordinate on the screen.
* `triple_click`: Triple-click the left mouse button at a specified (x, y) pixel coordinate on the screen (simulated as double-click since it's the closest action).
* `scroll`: Performs a scroll of the mouse scroll wheel.
* `hscroll`: Performs a horizontal scroll (mapped to regular scroll).
* `wait`: Wait specified seconds for the change to happen.
* `terminate`: Terminate the current task and report its completion status.
* `answer`: Answer a question.
        """
        tools_defs = [self._build_computer_use_tool_def(description_prompt, action_description_prompt)]
        if self._mcp_tool_defs:
            tools_defs.extend(self._mcp_tool_defs)
        return (
            "You may call one or more functions to assist with the user query.\n\n"
            "You are provided with function signatures within <tools></tools> XML tags:\n"
            "<tools>\n"
            f"{json.dumps(tools_defs)}\n"
            "</tools>\n\n"
            "For each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:\n"
            "<tool_call>\n"
            '{"name": <function-name>, "arguments": <args-json-object>}\n'
            "</tool_call>\n\n"
            "# Response format\n\n"
            "Response format for every step:\n"
            "1) Action: a short imperative describing what to do in the UI.\n"
            "2) A single <tool_call>...</tool_call> block containing only the JSON: {\"name\": <function-name>, \"arguments\": <args-json-object>}.\n\n"
            "Rules:\n"
            "- Output exactly in the order: Action, <tool_call>.\n"
            "- Be brief: one sentence for Action.\n"
            "- Do not output anything else outside those parts.\n"
            "- If finishing, use action=terminate in the tool call."
        )

    def _build_instruction_prompt(self, instruction: str, previous_actions: str) -> str:
        return (
            "Please generate the next move according to the UI screenshot, instruction and previous actions.\n\n"
            f"Instruction: {instruction}\n\n"
            f"Previous actions:\n{previous_actions}"
        )

    def _build_computer_use_tool_def(self, description_prompt: str, action_description_prompt: str) -> Dict:
        return {
            "type": "function",
            "function": {
                "name_for_human": "computer_use",
                "name": "computer_use",
                "description": description_prompt,
                "parameters": {
                    "properties": {
                        "action": {
                            "description": action_description_prompt,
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
                        "keys": {"description": "Required only by `action=key`.", "type": "array"},
                        "text": {"description": "Required only by `action=type`.", "type": "string"},
                        "coordinate": {"description": "The x,y coordinates for mouse actions.", "type": "array"},
                        "pixels": {"description": "The amount of scrolling.", "type": "number"},
                        "time": {"description": "The seconds to wait.", "type": "number"},
                        "status": {
                            "description": "The status of the task.",
                            "type": "string",
                            "enum": ["success", "failure"],
                        },
                    },
                    "required": ["action"],
                    "type": "object",
                },
                "args_format": "Format the arguments as a JSON object.",
            },
        }

    def _convert_mcp_servers_to_tools(self, servers: List[Dict]) -> List[Dict]:
        tool_defs: List[Dict] = []
        for server in servers:
            for tool in server.get("tools", []):
                tool_defs.append(self._convert_mcp_tool(server, tool))
        if tool_defs:
            self._logger.info("Loaded %d MCP tools into Qwen3VL", len(tool_defs))
        return tool_defs

    def _convert_mcp_tool(self, server: Dict, tool: Dict) -> Dict:
        schema = tool.get("inputSchema")
        if not schema:
            schema = {"type": "object", "properties": {}}
        tool_name = f"mcp::{server['name']}::{tool['name']}"
        description = tool.get("description") or f"MCP tool {tool['name']} from {server['name']}."
        return {
            "type": "function",
            "function": {
                "name_for_human": tool_name,
                "name": tool_name,
                "description": description,
                "parameters": schema,
                "args_format": "Format the arguments as a JSON object.",
            },
        }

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



