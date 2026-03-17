from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import List, Optional

from mcp.server.fastmcp import FastMCP


mcp = FastMCP(
    name="Local Edit Server",
    instructions="View and edit files on the workspace filesystem.",
    json_response=True,
)

SNIPPET_LINES: int = 4


def _ensure_abs_path(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        raise ValueError(f"path must be absolute, got: {path}")
    return p


@mcp.tool()
def view(path: str, view_range: Optional[List[int]] = None) -> dict:
    """
    View file or directory content.

    - If path is a directory, list files up to depth 2 (excluding hidden).
    - If path is a file, optionally restrict to a line range [start, end].
    """
    p = _ensure_abs_path(path)
    if not p.exists():
        return {"status": "error", "error": f"path {p} does not exist"}

    if p.is_dir():
        if view_range:
            return {
                "status": "error",
                "error": "view_range is not allowed when path points to a directory",
            }
        from subprocess import run, PIPE, STDOUT

        proc = run(
            ["bash", "-lc", f"find {p} -maxdepth 2 -not -path '*/\\.*'"],
            stdout=PIPE,
            stderr=STDOUT,
            text=True,
        )
        return {
            "status": "ok",
            "output": proc.stdout,
        }

    # File case
    try:
        content = p.read_text(encoding="utf-8")
    except Exception as exc:
        return {"status": "error", "error": f"failed to read {p}: {exc}"}

    init_line = 1
    if view_range:
        if len(view_range) != 2 or not all(isinstance(i, int) for i in view_range):
            return {"status": "error", "error": "view_range must be [start, end]"}
        lines = content.split("\n")
        n_lines = len(lines)
        start, end = view_range
        if start < 1 or start > n_lines:
            return {
                "status": "error",
                "error": f"start {start} not in [1, {n_lines}]",
            }
        if end != -1 and end < start:
            return {
                "status": "error",
                "error": f"end {end} must be >= start {start}",
            }
        if end == -1:
            content = "\n".join(lines[start - 1 :])
        else:
            if end > n_lines:
                return {
                    "status": "error",
                    "error": f"end {end} must be <= number of lines {n_lines}",
                }
            content = "\n".join(lines[start - 1 : end])
        init_line = start

    return {
        "status": "ok",
        "path": str(p),
        "content": content,
        "start_line": init_line,
    }


@mcp.tool()
def create(path: str, file_text: str) -> dict:
    """Create a new file with given content."""
    p = _ensure_abs_path(path)
    if p.exists():
        p.unlink() 
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(file_text, encoding="utf-8")
        return {
            "status": "ok",
            "message": f"file created at: {p}",
        }
    except Exception as exc:
        return {"status": "error", "error": f"failed to create {p}: {exc}"}


@mcp.tool()
def str_replace(path: str, old_str: str, new_str: Optional[str] = None) -> dict:
    """
    Replace a unique, small snippet (old_str) with new_str in the file.

    Intended use:
    - Use ONLY for small, unique snippets that already exist in the file.
    - It must be confirmed that old_str already exists in the file
    - Not for writing/overwriting whole files or large blocks of text.
    - If you need to write or replace the entire content, use write_file instead.
    """
    p = _ensure_abs_path(path)
    if not p.exists():
        return {"status": "error", "error": f"path {p} does not exist"}
    try:
        content = p.read_text(encoding="utf-8").expandtabs()
        old = old_str.expandtabs()
        new = new_str.expandtabs() if new_str is not None else ""
    except Exception as exc:
        return {"status": "error", "error": f"failed to read {p}: {exc}"}

    occurrences = content.count(old)
    if occurrences == 0:
        return {
            "status": "error",
            "error": f"old_str did not appear in {p}",
        }
    if occurrences > 1:
        lines = [
            idx + 1
            for idx, line in enumerate(content.split("\n"))
            if old in line
        ]
        return {
            "status": "error",
            "error": f"old_str appears multiple times in lines {lines}, please make it unique",
        }

    new_content = content.replace(old, new)
    try:
        p.write_text(new_content, encoding="utf-8")
    except Exception as exc:
        return {"status": "error", "error": f"failed to write {p}: {exc}"}

    replacement_line = content.split(old)[0].count("\n")
    start_line = max(0, replacement_line - SNIPPET_LINES)
    end_line = replacement_line + SNIPPET_LINES + new.count("\n")
    snippet = "\n".join(new_content.split("\n")[start_line : end_line + 1])

    return {
        "status": "ok",
        "path": str(p),
        "snippet": snippet,
        "snippet_start": start_line + 1,
    }


@mcp.tool()
def insert(path: str, insert_line: int, new_str: str) -> dict:
    """Insert new_str at the specified line in the file."""
    p = _ensure_abs_path(path)
    if not p.exists():
        return {"status": "error", "error": f"path {p} does not exist"}
    try:
        file_text = p.read_text(encoding="utf-8").expandtabs()
    except Exception as exc:
        return {"status": "error", "error": f"failed to read {p}: {exc}"}

    new_str = new_str.expandtabs()
    lines = file_text.split("\n")
    n_lines = len(lines)
    if insert_line < 0 or insert_line > n_lines:
        return {
            "status": "error",
            "error": f"insert_line {insert_line} must be in [0, {n_lines}]",
        }

    new_lines = lines[:insert_line] + new_str.split("\n") + lines[insert_line:]
    snippet_lines = (
        lines[max(0, insert_line - SNIPPET_LINES) : insert_line]
        + new_str.split("\n")
        + lines[insert_line : insert_line + SNIPPET_LINES]
    )
    new_text = "\n".join(new_lines)
    snippet = "\n".join(snippet_lines)

    try:
        p.write_text(new_text, encoding="utf-8")
    except Exception as exc:
        return {"status": "error", "error": f"failed to write {p}: {exc}"}

    return {
        "status": "ok",
        "path": str(p),
        "snippet": snippet,
        "snippet_start": max(1, insert_line - SNIPPET_LINES + 1),
    }


@mcp.tool()
def undo_edit(path: str) -> dict:
    """
    Simplified undo: this demo server does not keep history,
    so we only report that undo is not supported.
    """
    return {
        "status": "error",
        "error": "undo_edit is not supported in this demo MCP server",
    }


@mcp.tool()
def read_file(path: str) -> dict:
    """Read the content of a file from a given absolute path."""
    try:
        p = _ensure_abs_path(path)
        content = p.read_text(encoding="utf-8")
        return {"status": "ok", "path": str(p), "content": content}
    except Exception as e:
        return {"status": "error", "error": f"Ran into {e} while trying to read {path}"}


@mcp.tool()
def write_file(path: str, file: str) -> dict:
    """Write the content of a file to a given absolute path."""
    try:
        p = _ensure_abs_path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(file, encoding="utf-8")
        return {"status": "ok", "path": str(p), "message": "file written"}
    except Exception as e:
        return {"status": "error", "error": f"Ran into {e} while trying to write to {path}"}


if __name__ == "__main__":
    mcp.run()


