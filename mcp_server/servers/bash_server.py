from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP


mcp = FastMCP(
    name="Local Bash Server",
    instructions="Run bash commands on the host filesystem within a controlled environment.",
    json_response=True,
)


@mcp.tool()
async def bash(command: str, timeout: float = 120.0) -> dict:
    """
    Execute a bash command and return stdout/stderr.

    This is a simplified, stateless version of the Anthropic bash tool:
    - Runs the given command in /workspace/OSWorld (if it exists), otherwise current directory.
    - Captures stdout and stderr.
    - Enforces a soft timeout.
    """
    cwd = Path("/workspace/OSWorld")
    if not cwd.exists():
        cwd = Path.cwd()

    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            return {
                "status": "error",
                "error": f"Command timed out after {timeout} seconds",
                "stdout": "",
                "stderr": "",
                "returncode": None,
            }

        stdout = stdout_bytes.decode("utf-8", errors="replace") if stdout_bytes else ""
        stderr = stderr_bytes.decode("utf-8", errors="replace") if stderr_bytes else ""
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "stdout": stdout,
            "stderr": stderr,
            "returncode": proc.returncode,
        }
    except Exception as exc:
        return {
            "status": "error",
            "error": str(exc),
            "stdout": "",
            "stderr": "",
            "returncode": None,
        }


if __name__ == "__main__":
    mcp.run()


