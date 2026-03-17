from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

import mcp.types as types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.sse import sse_client
from mcp.shared.exceptions import McpError
from mcp.types import ErrorData

DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parent / "registry.json"

"""
{
    'name': 'add_numbers',
    'description': 'Return the sum of two numbers.',
    'inputSchema': {
        'properties': {
            'a': {'title': 'A', 'type': 'number'},  # 参数a，数字类型
            'b': {'title': 'B', 'type': 'number'}   # 参数b，数字类型
        },
        'required': ['a', 'b'], 
        'title': 'add_numbersArguments',
        'type': 'object'
    },
    'outputSchema': {
        'properties': {
            'result': {'title': 'Result', 'type': 'number'}  # 返回结果，数字类型
        },
        'required': ['result'],
        'title': 'add_numbersOutput', 
        'type': 'object'
    }
}
"""
"""
{
  "tool_calls": [{
    "id": "call_001",
    "type": "function",
    "function": {
      "name": "get_weather",
      "arguments": "{\"city\": \"北京\"}"
    }
  }]
}
"""

logger = logging.getLogger("desktopenv.mcp_loader")


class MCPServerClient:
    """
    MCP Server Client supporting both stdio and URL (SSE) transport types.
    
    For stdio servers, use:
        {
            "command": "python",
            "args": ["path/to/server.py"]
        }
    
    For URL/SSE servers, use:
        {
            "url": "https://example.com/mcp",
            "headers": {"Authorization": "Bearer token"},  # Optional
            "auth": None  # Optional httpx.Auth object
        }
    """
    def __init__(self, name: str, spec: Dict[str, Any]) -> None:
        self.name = name
        self.spec = spec
        
        # Determine server type: stdio (command-based) or URL (SSE-based)
        if "url" in spec:
            self.server_type = "url"
            self.url = spec["url"]
            self.headers = spec.get("headers", {})
            self.auth = spec.get("auth")  # Can be None or httpx.Auth object
        elif "command" in spec:
            self.server_type = "stdio"
            self.params = StdioServerParameters(
                command=spec["command"],
                args=spec.get("args", []),
                env={k: str(v) for k, v in spec.get("env", {}).items()} or None,
                cwd=spec.get("cwd"),
            )
        else:
            raise ValueError(f"Invalid MCP server spec for '{name}': must have either 'command' or 'url'")
        
        self.tools: List[dict] = []
        self.resources: List[dict] = []
        self.prompts: List[dict] = []
        try:
            asyncio.run(self._load_inventory())
        except Exception as e:
            # Log error but don't fail initialization; include spec for debugging.
            logger.exception(
                "Failed to load inventory for MCP server '%s' (spec=%s): %s",
                name,
                spec,
                e,
            )
            # Keep empty lists for tools/resources/prompts

    def describe(self) -> Dict[str, Any]:
        if self.server_type == "stdio":
            return {
                "name": self.name,
                "type": "stdio",
                "command": self.params.command,
                "args": list(self.params.args or []),
                "cwd": self.params.cwd,
                "env": dict(self.params.env or {}),
                "tools": self.tools,
                "resources": self.resources,
                "prompts": self.prompts,
            }
        else:
            return {
                "name": self.name,
                "type": "url",
                "url": self.url,
                "headers": self.headers,
                "tools": self.tools,
                "resources": self.resources,
                "prompts": self.prompts,
            }

    def call_tool(self, tool_name: str, arguments: Optional[dict] = None) -> dict:
        return asyncio.run(self._invoke_tool(tool_name, arguments or {}))

    async def _load_inventory(self) -> None:
        if self.server_type == "stdio":
            async with stdio_client(self.params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await self._gather(session.list_tools, "tools")
                    self.tools = [t.model_dump(mode="json", exclude_none=True) for t in tools]

                    resources = await self._safe_list_resources(session)
                    self.resources = [r.model_dump(mode="json", exclude_none=True) for r in resources]

                    prompt_items = await self._safe_list_prompts(session)
                    self.prompts = [
                        p.model_dump(mode="json", exclude_none=True) for p in prompt_items
                    ]
        else:  # URL/SSE type
            async with sse_client(self.url, headers=self.headers, auth=self.auth) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await self._gather(session.list_tools, "tools")
                    self.tools = [t.model_dump(mode="json", exclude_none=True) for t in tools]

                    resources = await self._safe_list_resources(session)
                    self.resources = [r.model_dump(mode="json", exclude_none=True) for r in resources]

                    prompt_items = await self._safe_list_prompts(session)
                    self.prompts = [
                        p.model_dump(mode="json", exclude_none=True) for p in prompt_items
                    ]

    async def _invoke_tool(self, tool_name: str, arguments: dict) -> dict:
        if self.server_type == "stdio":
            async with stdio_client(self.params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    response = await session.call_tool(tool_name, arguments)
                    result_unstructured = response.content[0] if response.content else None
                    text_output = (
                        result_unstructured.text
                        if isinstance(result_unstructured, types.TextContent)
                        else None
                    )
                    structured_output = response.structuredContent
                    return {
                        "text": text_output,
                        "structured": structured_output,
                    }
        else:  # URL/SSE type
            async with sse_client(self.url, headers=self.headers, auth=self.auth) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    response = await session.call_tool(tool_name, arguments)
                    result_unstructured = response.content[0] if response.content else None
                    text_output = (
                        result_unstructured.text
                        if isinstance(result_unstructured, types.TextContent)
                        else None
                    )
                    structured_output = response.structuredContent
                    return {
                        "text": text_output,
                        "structured": structured_output,
                    }

    async def _safe_list_prompts(self, session: ClientSession):
        try:
            return await self._gather(session.list_prompts, "prompts")
        except McpError as exc:
            error_data = getattr(exc, "error", None)
            if isinstance(error_data, ErrorData) and error_data.code == -32601:
                return []
            raise

    async def _safe_list_resources(self, session: ClientSession):
        """
        Some MCP servers do not implement list_resources; treat "Method not found"
        (-32601) as empty resources instead of failing the whole registry load.
        """
        try:
            return await self._gather(session.list_resources, "resources")
        except McpError as exc:
            error_data = getattr(exc, "error", None)
            if isinstance(error_data, ErrorData) and error_data.code == -32601:
                logger.warning("list_resources not supported by this server, skipping.")
                return []
            raise

    async def _gather(
        self,
        fetch_fn: Callable[[types.PaginatedRequestParams | None], Awaitable[Any]],
        attr: str,
    ):
        cursor = None
        items = []
        while True:
            params = types.PaginatedRequestParams(cursor=cursor) if cursor else None
            result = await fetch_fn(params)
            chunk = getattr(result, attr)
            items.extend(chunk)
            cursor = getattr(result, "nextCursor", None)
            if not cursor:
                break
        return items


class MCPRegistry:
    def __init__(self, registry_path: Path | str = DEFAULT_REGISTRY_PATH) -> None:
        self._path = Path(registry_path)
        self._clients = self._build_clients()

    def list_servers(self) -> List[Dict[str, Any]]:
        return [client.describe() for client in self._clients.values()]

    def call_tool(self, server_name: str, tool_name: str, arguments: Optional[dict] = None) -> dict:
        client = self._clients.get(server_name)
        if client is None:
            raise KeyError(f"Unknown MCP server '{server_name}'")
        return client.call_tool(tool_name, arguments or {})

    # ------------------------------------------------------------------
    # High-level helpers for GUI agents / environments
    # ------------------------------------------------------------------
    def parse_tool_call(self, action: Dict[str, Any]) -> Optional[tuple[str, str, dict]]:
        """
        Parse a generic MCP-style tool call payload and resolve to (server, tool, arguments).

        Expected format example:
        {
          "tool_calls": [{
            "id": "call_001",
            "type": "function",
            "function": {
              "name": "mcp::local_adder::add_numbers",
              "arguments": "{\"a\": 5, \"b\": 3}"
            }
          }]
        }
        """
        tool_calls = action.get("tool_calls") or []
        if not tool_calls:
            return None

        tool_call = tool_calls[0]
        fn = tool_call.get("function", {})
        name = fn.get("name", "")
        raw_args = fn.get("arguments", "{}")

        # Parse arguments: allow either JSON string or already-parsed dict
        if isinstance(raw_args, str):
            try:
                arguments = json.loads(raw_args)
            except json.JSONDecodeError:
                arguments = {}
        elif isinstance(raw_args, dict):
            arguments = raw_args
        else:
            arguments = {}

        # Resolve server and tool name. Prefer explicit "mcp::server::tool",
        # otherwise fall back to searching by tool name across servers.
        server_name: Optional[str] = None
        tool_name = name
        if isinstance(name, str) and name.startswith("mcp::"):
            parts = name.split("::", 2)
            if len(parts) == 3:
                _, server_name, tool_name = parts
        servers = self.list_servers()
        if server_name is None:
            candidates: List[str] = []
            for srv in servers:
                for t in srv.get("tools", []):
                    if t.get("name") == tool_name:
                        candidates.append(srv["name"])
                        break
            if not candidates:
                return None
            if len(candidates) > 1:
                return None
            server_name = candidates[0]
        else:
            # Validate that server/tool exists; if not, return None
            if server_name not in {s["name"] for s in servers}:
                return None
            matching = [
                t
                for s in servers
                if s["name"] == server_name
                for t in s.get("tools", [])
                if t.get("name") == tool_name
            ]
            if not matching:
                return None
        return server_name, tool_name, arguments

    def execute_tool_call(self, action: Dict[str, Any]) -> Optional[dict]:
        """
        Convenience helper: parse and execute a MCP-style tool call action.
        Returns the MCP tool result dict or None if parsing / resolution fails.
        """
        parsed = self.parse_tool_call(action)
        if parsed is None:
            return None
        server_name, tool_name, arguments = parsed
        return self.call_tool(server_name, tool_name, arguments)

    def _build_clients(self) -> Dict[str, MCPServerClient]:
        if not self._path.exists():
            raise FileNotFoundError(f"MCP registry not found at {self._path}")
        with open(self._path, "r", encoding="utf-8") as fp:
            payload = json.load(fp)
        servers: Dict[str, Any] = payload.get("mcpServers", {})
        clients = {}
        for name, spec in servers.items():
            try:
                clients[name] = MCPServerClient(name, spec)
            except Exception as e:
                logger.exception(
                    "Failed to initialize MCP server '%s' (spec=%s): %s", name, spec, e
                )
                # Continue with other servers
        return clients


def _demo():
    print("=== MCP Registry Demo ===")
    registry = MCPRegistry()
    servers = registry.list_servers()
    if not servers:
        print("No servers registered.")
        return

    for server in servers:
        tool_names = [tool["name"] for tool in server["tools"]]
        print(f"- {server['name']} -> tools: {tool_names}")
        print(server)

    try:
        # result = registry.call_tool("arxiv-mcp-server", 'search_papers', {
        #     "query": "transformer architecture",
        #     "max_results": 10,
        #     "date_from": "2023-01-01",
        #     "categories": ["cs.AI", "cs.LG"]
        # })
        result = registry.execute_tool_call({
            "tool_calls": [{
                "type": "function",
                "function": {
                    "name": "mcp::arxiv-mcp-server::search_papers",
                    "arguments": "{\"query\": \"transformer architecture\", \"max_results\": 10, \"date_from\": \"2023-01-01\", \"categories\": [\"cs.AI\", \"cs.LG\"]}"
                }
            }]
        })
        # basic_params = {"data": [{"category": "Ning Li", "value": 1},
        #                 {"category": "Chaoyun Zhang", "value": 1}, 
        #                 {"category": "Dongping Chen", "value": 1}, 
        #                 {"category": "Liujian Tang", "value": 1}, 
        #                 {"category": "Bin Xie", "value": 1}, 
        #                 {"category": "SeokJoo Kwak", "value": 1}, 
        #                 {"category": "Zhong Zhang", "value": 1}, 
        #                 {"category": "Guangyi Liu", "value": 1}, 
        #                 {"category": "Yong Du", "value": 1}, 
        #                 {"category": "Anthony Nguyen", "value": 1}], 
        #                 "title": "Author Publication Count for GUI Agent Papers", "axisXTitle": "Authors", 
        #                 "axisYTitle": "Number of Publications", "width": 800, "height": 600, "theme": "default", 
        #                 "style": {"palette": ["#FF5733", "#33FF57", "#3357FF", "#F033FF", "#FF33F0", "#33FFF0", "#F0FF33", "#FF8C33", "#8C33FF", "#33FF8C"], 
        #                 "texture": "default"}}
        # result = registry.call_tool("mcp-server-chart", 'generate_bar_chart', basic_params)
        # print("call result keys:", result.keys())
        # print("call result:", result)
        test_playwright_mcp()
    except Exception as exc:
        print("Tool invocation failed:", exc)


def test_playwright_mcp(url: str = "https://example.com") -> None:
    """
    Simple helper to exercise the core Playwright MCP server.

    It will:
      1) Use the MCP registry to find the 'playwright' server from registry.json
      2) Call browser_navigate to open the given URL
      3) Call browser_snapshot to capture an accessibility snapshot

    Prints basic information about the returned data.
    """
    print("=== Testing Playwright MCP ===")
    registry = MCPRegistry()

    # Check that playwright server is registered
    servers = registry.list_servers()
    server_names = [s["name"] for s in servers]
    if "playwright" not in server_names:
        print("playwright MCP server is not registered in registry.json")
        print("known servers:", server_names)
        return

    print("Found playwright MCP server. Available tools:")
    for srv in servers:
        if srv["name"] == "playwright":
            print([t.get("name") for t in srv.get("tools", [])])
            break

    # 1) Navigate to URL
    try:
        nav_result = registry.call_tool(
            "playwright",
            "browser_navigate",
            {"url": url},
        )
        print("browser_navigate result:", json.dumps(nav_result, ensure_ascii=False)[:500])
    except Exception as exc:
        print("browser_navigate failed:", exc)
        return

    # 2) Take a snapshot (core introspection capability)
    try:
        snap_result = registry.call_tool(
            "playwright",
            "browser_snapshot",
            {},  # no filename → snapshot comes back in the response
        )
        text = snap_result.get("text") or ""
        print(f"browser_snapshot text length: {len(text)}")
        print("browser_snapshot text preview:")
        print(text[:1000])
    except Exception as exc:
        print("browser_snapshot failed:", exc)


def test_paddleocr_mcp(image_path: str = None) -> None:
    """
    Simple helper to exercise the PaddleOCR MCP server.
    
    It will:
      1) Use the MCP registry to find the 'paddleocr-ocr' server from registry.json
      2) List available tools
      3) Call OCR tool with a test image (if provided)
    
    Args:
        image_path: Optional path to an image file to test OCR on.
                   If not provided, will just list available tools.
    
    Prints basic information about the returned data.
    """
    print("=== Testing PaddleOCR MCP ===")
    registry = MCPRegistry()
    
    # Check that paddleocr-ocr server is registered
    servers = registry.list_servers()
    server_names = [s["name"] for s in servers]
    if "paddleocr-ocr" not in server_names:
        print("paddleocr-ocr MCP server is not registered in registry.json")
        print("known servers:", server_names)
        return
    
    print("Found paddleocr-ocr MCP server. Available tools:")
    for srv in servers:
        if srv["name"] == "paddleocr-ocr":
            tools = srv.get("tools", [])
            tool_names = [t.get("name") for t in tools]
            print(f"  Tools: {tool_names}")
            # Print tool details
            for tool in tools:
                print(f"    - {tool.get('name')}: {tool.get('description', 'No description')}")
            break
    
    # If image path provided, test OCR
    if image_path:
        import os
        if not os.path.exists(image_path):
            print(f"Image file not found: {image_path}")
            return
        
        print(f"\nTesting OCR on image: {image_path}")
        try:
            # Try common OCR tool names
            ocr_tool_names = ["ocr", "ocr_image", "extract_text", "recognize_text"]
            ocr_result = None
            
            for tool_name in ocr_tool_names:
                try:
                    # Try with input_data parameter (as per error log)
                    ocr_result = registry.call_tool(
                        "paddleocr-ocr",
                        tool_name,
                        {"input_data": image_path},
                    )
                    print(f"Successfully called tool '{tool_name}'")
                    break
                except Exception as e:
                    # Try alternative parameter names
                    try:
                        ocr_result = registry.call_tool(
                            "paddleocr-ocr",
                            tool_name,
                            {"file": image_path},
                        )
                        print(f"Successfully called tool '{tool_name}' with 'file' parameter")
                        break
                    except:
                        continue
            
            if ocr_result is None:
                # Try to call with first available tool
                if tools:
                    first_tool = tools[0].get("name")
                    print(f"Trying first available tool: {first_tool}")
                    # Get tool schema to understand parameters
                    tool_schema = tools[0].get("inputSchema", {})
                    print(f"Tool schema: {json.dumps(tool_schema, indent=2)}")
                    
                    # Try common parameter names (input_data is the correct one based on error log)
                    params = {}
                    if "input_data" in str(tool_schema):
                        params["input_data"] = image_path
                    elif "image_path" in str(tool_schema) or "image" in str(tool_schema):
                        params["image_path"] = image_path
                    elif "file" in str(tool_schema) or "file_path" in str(tool_schema):
                        params["file"] = image_path
                    elif "path" in str(tool_schema):
                        params["path"] = image_path
                    else:
                        params["input_data"] = image_path  # Default to input_data
                    
                    ocr_result = registry.call_tool(
                        "paddleocr-ocr",
                        first_tool,
                        params,
                    )
            
            if ocr_result:
                print("OCR result keys:", list(ocr_result.keys()) if isinstance(ocr_result, dict) else "Not a dict")
                print("OCR result preview:")
                result_str = json.dumps(ocr_result, ensure_ascii=False, indent=2)
                print(result_str[:1000])
                if len(result_str) > 1000:
                    print("... (truncated)")
            else:
                print("No OCR result returned")
                
        except Exception as exc:
            print(f"OCR call failed: {exc}")
            import traceback
            traceback.print_exc()
    else:
        print("\nNo image path provided. To test OCR, call with:")
        print("  test_paddleocr_mcp('path/to/image.png')")


def list_all_mcp_tools() -> None:
    """
    List all MCP servers and their available tools.
    
    Prints a formatted list showing:
    - Server name
    - Available tools for each server
    - Tool descriptions (if available)
    """
    print("=" * 80)
    print("MCP Servers and Tools")
    print("=" * 80)
    
    registry = MCPRegistry()
    servers = registry.list_servers()
    
    if not servers:
        print("No MCP servers found in registry.")
        return
    
    for server in servers:
        server_name = server.get("name", "Unknown")
        tools = server.get("tools", [])
        
        print(f"\n[{server_name}]")
        print("-" * 80)
        
        if not tools:
            print("  No tools available")
        else:
            print(f"  Total tools: {len(tools)}")
            for i, tool in enumerate(tools, 1):
                tool_name = tool.get("name", "Unknown")
                tool_desc = tool.get("description", "No description")
                
                # Get input schema to show parameters
                input_schema = tool.get("inputSchema", {})
                properties = input_schema.get("properties", {})
                required = input_schema.get("required", [])
                
                print(f"\n  {i}. {tool_name}")
                print(f"     Description: {tool_desc}")
                
                if properties:
                    print(f"     Parameters:")
                    for param_name, param_info in properties.items():
                        param_type = param_info.get("type", "unknown")
                        param_desc = param_info.get("description", "")
                        is_required = param_name in required
                        req_marker = " (required)" if is_required else " (optional)"
                        print(f"       - {param_name}: {param_type}{req_marker}")
                        if param_desc:
                            print(f"         {param_desc}")
                else:
                    print(f"     Parameters: None")
    
    print("\n" + "=" * 80)
    print(f"Total servers: {len(servers)}")
    total_tools = sum(len(s.get("tools", [])) for s in servers)
    print(f"Total tools: {total_tools}")
    print("=" * 80)


def test_aktools_crypto() -> None:
    """
    Test aktools MCP server to fetch crypto historical prices.
    """
    print("\n=== Testing aktools MCP ===")
    registry = MCPRegistry()
    servers = registry.list_servers()
    
    aktools_server = next((s for s in servers if s["name"] == "aktools"), None)
    if not aktools_server:
        print("aktools MCP server is not registered in registry.json")
        return

    print("Found aktools MCP server. Available tools:")
    tools = aktools_server.get("tools", [])
    for t in tools:
        print(f"  - {t.get('name')}: {t.get('description')}")

    # Based on akshare/aktools common tools, looking for crypto history
    # We'll try to find a tool that matches 'okx_prices'.
    target_tool = next((t.get("name") for t in tools if t.get("name") == "okx_prices"), None)
    
    if not target_tool:
        # Fallback search if 'okx_prices' is not found
        for t in tools:
            name = t.get("name", "").lower()
            if "crypto" in name or "price" in name or "coin" in name:
                target_tool = t.get("name")
                break
    
    if not target_tool:
        print("No specific crypto history tool found. Please check the list above.")
        return

    # Print Schema for the target tool
    tool_info = next(t for t in tools if t["name"] == target_tool)
    print(f"\nTool Schema for {target_tool}:")
    print(json.dumps(tool_info.get("inputSchema", {}), indent=2, ensure_ascii=False))

    print(f"\nCalling tool: {target_tool}")
    try:
        # Typical arguments for okx_prices: symbol (like BTC-USDT), bar (interval)
        # We'll try BTC-USDT as a standard symbol
        result = registry.call_tool(
            "aktools",
            target_tool,
            {"instId": "BTC-USDT", "bar": "1D"} # Adjusted based on common OKX API naming
        )
        print("Result preview:")
        print(json.dumps(result, indent=2, ensure_ascii=False)[:1000])
    except Exception as exc:
        print(f"Call failed: {exc}")


if __name__ == "__main__":
    # Uncomment to test different functions:
    # _demo()
    test_aktools_crypto()
    # test_paddleocr_mcp(image_path="assets/task_dependency/mcp_finance/data_0001/invoice_00000001.png")
    # list_all_mcp_tools()
