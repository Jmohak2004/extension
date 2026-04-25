"""Tool for targeted text edits inside files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aria.tools.base import BaseTool, ToolContext


class CodeEditTool(BaseTool):
    name = "code_edit"
    description = "Apply targeted text replacements and insertions in existing files."
    input_schema = {
        "type": "object",
        "properties": {
            "file_path": {"type": "string"},
            "action": {"type": "string", "enum": ["replace_text", "insert_after", "insert_before"]},
            "old_text": {"type": "string"},
            "new_text": {"type": "string"},
            "anchor": {"type": "string"},
            "count": {"type": "integer", "minimum": 1, "default": 1},
        },
        "required": ["file_path", "action"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        file_path = str(args.get("file_path", "")).strip()
        action = str(args.get("action", "")).strip().lower()

        if not file_path:
            return {"ok": False, "error": "Missing required field: file_path", "data": None, "metadata": {}}

        try:
            target = self._resolve_workspace_path(file_path, context.workspace_root)
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "data": None, "metadata": {"file_path": file_path}}

        if not target.exists() or not target.is_file():
            return {
                "ok": False,
                "error": "Target file does not exist",
                "data": None,
                "metadata": {"file_path": str(target)},
            }

        content = target.read_text(encoding="utf-8")

        if action == "replace_text":
            old_text = str(args.get("old_text", ""))
            new_text = str(args.get("new_text", ""))
            count = int(args.get("count", 1))
            if old_text not in content:
                return {
                    "ok": False,
                    "error": "old_text not found in file",
                    "data": None,
                    "metadata": {"file_path": str(target)},
                }
            updated = content.replace(old_text, new_text, count)
            replacements = content.count(old_text) - updated.count(old_text)
            target.write_text(updated, encoding="utf-8")
            return {
                "ok": True,
                "error": "",
                "data": {"file_path": str(target), "replacements": replacements},
                "metadata": {"action": action},
            }

        if action in {"insert_after", "insert_before"}:
            anchor = str(args.get("anchor", ""))
            new_text = str(args.get("new_text", ""))
            if anchor not in content:
                return {
                    "ok": False,
                    "error": "anchor not found in file",
                    "data": None,
                    "metadata": {"file_path": str(target)},
                }
            if action == "insert_after":
                updated = content.replace(anchor, anchor + new_text, 1)
            else:
                updated = content.replace(anchor, new_text + anchor, 1)
            target.write_text(updated, encoding="utf-8")
            return {
                "ok": True,
                "error": "",
                "data": {"file_path": str(target), "inserted": len(new_text)},
                "metadata": {"action": action},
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
