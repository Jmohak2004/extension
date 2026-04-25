"""Tool for file system read and write operations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aria.tools.base import BaseTool, ToolContext


class FileRWTool(BaseTool):
    name = "file_rw"
    description = "Read, write, append, list, and delete files in the workspace."
    input_schema = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["read", "write", "append", "list", "delete", "mkdir", "exists"],
            },
            "path": {"type": "string"},
            "content": {"type": "string"},
            "recursive": {"type": "boolean", "default": False},
            "pattern": {"type": "string", "default": "*"},
            "max_chars": {"type": "integer", "minimum": 1, "default": 20000},
        },
        "required": ["action", "path"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        action = str(args.get("action", "")).strip().lower()
        raw_path = str(args.get("path", "")).strip()

        if not raw_path:
            return {"ok": False, "error": "Missing required field: path", "data": None, "metadata": {}}

        try:
            target = self._resolve_workspace_path(raw_path, context.workspace_root)
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "data": None, "metadata": {"path": raw_path}}

        if action == "read":
            return self._read(target, int(args.get("max_chars", 20000)))
        if action == "write":
            return self._write(target, str(args.get("content", "")), append=False)
        if action == "append":
            return self._write(target, str(args.get("content", "")), append=True)
        if action == "list":
            recursive = bool(args.get("recursive", False))
            pattern = str(args.get("pattern", "*"))
            return self._list(target, recursive, pattern)
        if action == "delete":
            return self._delete(target)
        if action == "mkdir":
            target.mkdir(parents=True, exist_ok=True)
            return {
                "ok": True,
                "error": "",
                "data": {"path": str(target)},
                "metadata": {"created": True},
            }
        if action == "exists":
            return {
                "ok": True,
                "error": "",
                "data": {"path": str(target), "exists": target.exists()},
                "metadata": {},
            }

        return {
            "ok": False,
            "error": f"Unsupported action: {action}",
            "data": None,
            "metadata": {},
        }

    @staticmethod
    def _resolve_workspace_path(raw_path: str, workspace_root: Path) -> Path:
        candidate = Path(raw_path)
        if not candidate.is_absolute():
            candidate = workspace_root / candidate
        resolved = candidate.resolve()
        workspace_resolved = workspace_root.resolve()
        if not str(resolved).startswith(str(workspace_resolved)):
            raise ValueError("Path escapes workspace root")
        return resolved

    @staticmethod
    def _read(target: Path, max_chars: int) -> dict[str, Any]:
        if not target.exists() or not target.is_file():
            return {
                "ok": False,
                "error": "File not found",
                "data": None,
                "metadata": {"path": str(target)},
            }
        content = target.read_text(encoding="utf-8")
        truncated = len(content) > max_chars
        if truncated:
            content = content[:max_chars]
        return {
            "ok": True,
            "error": "",
            "data": {"path": str(target), "content": content},
            "metadata": {"truncated": truncated, "max_chars": max_chars},
        }

    @staticmethod
    def _write(target: Path, content: str, append: bool) -> dict[str, Any]:
        target.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with target.open(mode, encoding="utf-8") as file_obj:
            file_obj.write(content)
        return {
            "ok": True,
            "error": "",
            "data": {"path": str(target), "bytes_written": len(content.encode("utf-8"))},
            "metadata": {"append": append},
        }

    @staticmethod
    def _list(target: Path, recursive: bool, pattern: str) -> dict[str, Any]:
        if not target.exists() or not target.is_dir():
            return {
                "ok": False,
                "error": "Directory not found",
                "data": None,
                "metadata": {"path": str(target)},
            }
        iterator = target.rglob(pattern) if recursive else target.glob(pattern)
        entries = sorted(str(path) for path in iterator)
        return {
            "ok": True,
            "error": "",
            "data": {"path": str(target), "entries": entries},
            "metadata": {"recursive": recursive, "pattern": pattern, "count": len(entries)},
        }

    @staticmethod
    def _delete(target: Path) -> dict[str, Any]:
        if not target.exists():
            return {
                "ok": False,
                "error": "Path not found",
                "data": None,
                "metadata": {"path": str(target)},
            }
        if target.is_dir():
            target.rmdir()
        else:
            target.unlink()
        return {
            "ok": True,
            "error": "",
            "data": {"path": str(target)},
            "metadata": {"deleted": True},
        }
