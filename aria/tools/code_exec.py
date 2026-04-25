"""Tool for executing short code snippets in subprocesses."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from aria.tools.base import BaseTool, ToolContext


class CodeExecTool(BaseTool):
    name = "code_exec"
    description = "Execute Python, JavaScript, or Bash snippets in a subprocess."
    input_schema = {
        "type": "object",
        "properties": {
            "language": {"type": "string", "enum": ["python", "javascript", "js", "bash", "sh"]},
            "code": {"type": "string"},
            "timeout_seconds": {"type": "integer", "minimum": 1, "default": 30},
            "cwd": {"type": "string"},
        },
        "required": ["language", "code"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        language = str(args.get("language", "")).lower().strip()
        code = str(args.get("code", ""))
        timeout = int(args.get("timeout_seconds", context.settings.aria_timeout_seconds))

        if not code:
            return {"ok": False, "error": "Missing required field: code", "data": None, "metadata": {}}

        cwd = self._resolve_cwd(args.get("cwd"), context.workspace_root)

        command: list[str]
        if language == "python":
            command = [sys.executable, "-c", code]
        elif language in {"javascript", "js"}:
            command = ["node", "-e", code]
        elif language in {"bash", "sh"}:
            command = ["bash", "-lc", code]
        else:
            return {
                "ok": False,
                "error": f"Unsupported language: {language}",
                "data": None,
                "metadata": {"supported_languages": ["python", "javascript", "js", "bash", "sh"]},
            }

        try:
            completed = subprocess.run(
                command,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "error": f"Execution timed out after {timeout} seconds",
                "data": None,
                "metadata": {"timeout_seconds": timeout},
            }
        except FileNotFoundError as exc:
            return {
                "ok": False,
                "error": f"Executable not found: {exc}",
                "data": None,
                "metadata": {"cwd": str(cwd)},
            }

        return {
            "ok": completed.returncode == 0,
            "error": "" if completed.returncode == 0 else f"Process exited with code {completed.returncode}",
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
