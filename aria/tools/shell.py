"""Tool for shell command execution."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from aria.tools.base import BaseTool, ToolContext


class ShellTool(BaseTool):
    name = "shell"
    description = "Execute shell commands in the local workspace."
    input_schema = {
        "type": "object",
        "properties": {
            "command": {"type": "string"},
            "cwd": {"type": "string"},
            "timeout_seconds": {"type": "integer", "minimum": 1, "default": 60},
        },
        "required": ["command"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        command = str(args.get("command", "")).strip()
        timeout = int(args.get("timeout_seconds", max(60, context.settings.aria_timeout_seconds)))

        if not command:
            return {"ok": False, "error": "Missing required field: command", "data": None, "metadata": {}}

        cwd = self._resolve_cwd(args.get("cwd"), context.workspace_root)

        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "error": f"Command timed out after {timeout} seconds",
                "data": None,
                "metadata": {"command": command, "cwd": str(cwd)},
            }

        return {
            "ok": completed.returncode == 0,
            "error": "" if completed.returncode == 0 else f"Command exited with code {completed.returncode}",
            "data": {
                "stdout": completed.stdout,
                "stderr": completed.stderr,
                "returncode": completed.returncode,
            },
            "metadata": {
                "command": command,
                "cwd": str(cwd),
                "timeout_seconds": timeout,
            },
        }

    @staticmethod
    def _resolve_cwd(raw_cwd: Any, workspace_root: Path) -> Path:
        if raw_cwd is None:
            return workspace_root
        candidate = Path(str(raw_cwd))
        if not candidate.is_absolute():
            candidate = workspace_root / candidate
        return candidate.resolve()
