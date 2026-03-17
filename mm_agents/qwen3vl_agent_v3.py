import json
import logging
import os
from typing import Dict, List, Tuple, Optional

from mm_agents.base_vision_agent import BaseVisionAgent


class Qwen3VLAgentV3(BaseVisionAgent):
    """
    Refactored Qwen3VL agent that reuses BaseVisionAgent for common logic.
    Supports multiple tool types including computer_use and MCP tools.
    """

    def __init__(
        self,
        platform: str = "ubuntu",
        model: str = "qwen3-vl-plus",
        max_tokens: int = 2048,
        top_p: float = 1.0,
        temperature: float = 0.0,
        action_space: str = "pyautogui",
        observation_type: str = "screenshot",
        history_n: int = 8,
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
        self._logger = logging.getLogger("desktopenv.qwen3vl_agent_v3")
        self._mcp_servers = self._load_mcp_servers(enable_mcp_tools)
        self._mcp_tool_defs = self._convert_mcp_servers_to_tools(self._mcp_servers)

    # ------------------------------------------------------------------ hooks
    def build_messages(
        self,
        *,
        instruction: str,
        previous_actions: str,
        image_info: Dict,
        latest_tool_result: Optional[str] = None,
    ) -> List[Dict]:
        processed_width = image_info["processed_width"]
        processed_height = image_info["processed_height"]
        processed_image = image_info["processed_image_b64"]

        latest_action = self.actions[-1] if self.actions else None

        system_prompt = self._build_system_prompt(processed_width, processed_height)
        instruction_prompt = self._build_instruction_prompt(instruction, previous_actions)
        print(instruction_prompt, 111111111111111111111111111111111111111111)
        print(latest_tool_result, 222222222222222222222222222222222222222222)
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
                if latest_tool_result:
                    assistant_text = (history_responses[idx] + 
                                    "If the action will download the file, the file has been saved in the ~/OSWorld/results path"
                                    "\nterminal result: " + latest_tool_result +
                                    "\nIf terminal result or downloaded file already satisfies the latest action, prohibit repeating the latest action; proceed only to next step or report completion.")
                else:
                    assistant_text = history_responses[idx]
                messages.append(
                    {
                        "role": "assistant",
                        "content": [
                            {
                                "type": "text", 
                                "text": assistant_text
                            }
                        ]
                    }
                )
            messages.append({
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": instruction_prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{processed_image}"}
                    }
                ]
            })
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

        def process_computer_use_tool_call(json_str: str) -> None:
            """Process computer_use tool calls and convert to pyautogui code."""
            try:
                tool_call = json.loads(json_str)
                if tool_call.get("name") != "gui_computer_use":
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
                self._logger.error("Failed to parse computer_use tool call: %s", exc)

        def process_other_tool_call(json_str: str) -> None:
            """Process other tool calls (MCP tools) and format as loader.py format."""
            try:
                tool_call = json.loads(json_str)
                tool_name = tool_call.get("name", "")
                if tool_name == "gui_computer_use":
                    return
                
                # Format as loader.py (40-49) format
                tool_calls_format = {
                    "tool_calls": [{
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "arguments": json.dumps(tool_call.get("arguments", {}))
                        }
                    }]
                }
                pyautogui_code.append(tool_calls_format)
            except (json.JSONDecodeError, KeyError) as exc:
                self._logger.error("Failed to parse other tool call: %s", exc)

        def process_tool_call(json_str: str) -> None:
            """Route tool calls to appropriate processor based on tool name."""
            try:
                tool_call = json.loads(json_str)
                tool_name = tool_call.get("name", "")
                if tool_name == "gui_computer_use":
                    process_computer_use_tool_call(json_str)
                else:
                    process_other_tool_call(json_str)
            except json.JSONDecodeError as exc:
                self._logger.error("Failed to parse tool call JSON: %s, %s", exc, json_str)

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
            # Check if it's a computer_use action or other tool
            first_code = pyautogui_code[0]
            if first_code.startswith("pyautogui.") or first_code in ["WAIT", "DONE"]:
                action_type = first_code.split(".", 1)[1].split("(", 1)[0] if "." in first_code else first_code
                low_level_instruction = f"Performing {action_type} action"
            else:
                # It's an MCP tool call
                try:
                    tool_call_data = json.loads(first_code)
                    tool_name = tool_call_data.get("tool_calls", [{}])[0].get("function", {}).get("name", "unknown")
                    low_level_instruction = f"Calling tool: {tool_name}"
                except:
                    low_level_instruction = "Calling external tool"

        return low_level_instruction, pyautogui_code

    # ------------------------------------------------------------------ helpers
    def _build_system_prompt(self, processed_width: int, processed_height: int) -> str:
        # Build tool definitions
        tools_defs = [self._build_computer_use_tool_def(processed_width, processed_height)]
        if self._mcp_tool_defs:
            tools_defs.extend(self._mcp_tool_defs)
        
        total_tools = len(tools_defs)
        mcp_tools_count = len(self._mcp_tool_defs) if self._mcp_tool_defs else 0
        
        tool_selection_guidance = ""
        if total_tools > 1:
            tool_selection_guidance = (
                f"\n# Tool Selection Guidance\n\n"
                f"You have access to {total_tools} tools total: "
                f"**When to use which tool:**\n"
                f"- Precise Tool Matching: Select the tool whose functionality exactly matches the user's request—never force a mismatched tool to fit.\n"
                f"- Uniqueness: Only one tool may be selected and invoked per turn—the single most relevant one.\n"
                f"- Parameter Completeness: Ensure the user has provided sufficient information to populate all required parameters for the tool call.\n"
                f"- Tool Priority: If multiple methods are available to accomplish this step, prioritize using MCP tools first, then write Python scripts, then bash commands, and finally computer_use tool.\n"
                f"- Bash Python Usage: Never use 'python -c' in bash as it often causes invalid syntax errors; use proper Python files instead!!!\n"
                f"- File Saving: If you need to save the files, place them in the ~/OSWorld/results directory.\n"
            )
        
        return (
            "You are an AI assistant that can use various tools to help users accomplish their tasks.\n\n"
            "You are provided with function signatures within <tools></tools> XML tags:\n"
            "<tools>\n"
            f"{json.dumps(tools_defs, indent=2, ensure_ascii=False)}\n"
            "</tools>\n\n"
            f"{tool_selection_guidance}"
            "# Response Format\n\n"
            "For each function call, return a JSON object with function name and arguments within <tool_call></tool_call> XML tags:\n"
            "<tool_call>\n"
            '{"name": <function-name>, "arguments": <args-json-object>}\n'
            "</tool_call>\n\n"
            "Response format for every step:\n"
            "1) Action: a short imperative describing what you're doing.\n"
            "2) A single <tool_call>...</tool_call> block containing only the JSON: {\"name\": <function-name>, \"arguments\": <args-json-object>}.\n\n"
            "Example:"
            "Action: Finish the task\n"
            "<tool_call>\n"
            '{"name": "gui_computer_use", "arguments": {"action": "terminate", "status": "success"}}\n'
            "</tool_call>\n\n"
            "Rules:\n"
            "- Output exactly in the order: Action, <tool_call>.\n"
            "- Be brief: one sentence for Action.\n"
            "- Do not output anything else outside those parts.\n"
            "- If finishing a GUI task, use action=terminate in the gui_computer_use tool call.\n"
        )

    def _build_instruction_prompt(self, instruction: str, previous_actions: str) -> str:
        return (
            "Please determine the next action using the available MCP tools, considering the current UI screenshot, user instruction, and prior steps.\n\n"
            f"Instruction: {instruction}\n\n"
            f"Previous actions:\n{previous_actions}"
        )

    def _build_computer_use_tool_def(self, processed_width: int, processed_height: int) -> Dict:
        """Build computer_use tool definition with all GUI-related descriptions included."""
        resolution_info = f"{processed_width}x{processed_height}" if self.coordinate_type == "absolute" else "1000x1000 (normalized)"
        description_prompt = (
            "GUI interaction tool for desktop operations. "
            f"Screen resolution: {resolution_info}. "
            "Click desktop icons to start apps. Consult screenshots for coordinates. "
            "Click elements at their center. Wait for apps to load if needed."
        )
        
        action_description_prompt = (
            "Action type: `key` (keyboard shortcuts), `type` (text input), "
            "`mouse_move` (move cursor), `left_click`/`right_click`/`middle_click`/`double_click` (mouse clicks), "
            "`left_click_drag` (drag), `scroll` (scroll wheel), `wait` (pause), `terminate` (finish task)."
        )
        
        return {
            "type": "function",
            "function": {
                "name_for_human": "gui_computer_use",
                "name": "gui_computer_use",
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
                        "keys": {"description": "Required only by `action=key`. Array of key names to press.", "type": "array"},
                        "text": {"description": "Required only by `action=type`. The text string to type.", "type": "string"},
                        "coordinate": {"description": "Required for mouse actions. The [x, y] coordinates for mouse actions.", "type": "array"},
                        "pixels": {"description": "Required only by `action=scroll`. The amount of scrolling (positive for down, negative for up).", "type": "number"},
                        "time": {"description": "Required only by `action=wait`. The seconds to wait.", "type": "number"},
                        "status": {
                            "description": "Required only by `action=terminate`. The status of the task.",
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
                "name_for_human": tool['name'],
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



