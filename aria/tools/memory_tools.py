"""Tools for interacting with working and long-term memory."""

from __future__ import annotations

from typing import Any

from aria.tools.base import BaseTool, ToolContext


class MemorySetTool(BaseTool):
    name = "memory_set"
    description = "Persist a key-value pair in working or long-term memory."
    input_schema = {
        "type": "object",
        "properties": {
            "key": {"type": "string"},
            "value": {},
            "scope": {"type": "string", "enum": ["working", "longterm"], "default": "longterm"},
        },
        "required": ["key", "value"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        key = str(args.get("key", "")).strip()
        value = args.get("value")
        scope = str(args.get("scope", "longterm")).strip().lower()

        if not key:
            return {"ok": False, "error": "Missing required field: key", "data": None, "metadata": {}}

        if scope == "working":
            context.working_memory.set(key, value)
        else:
            context.longterm_memory.set(key, value)

        return {
            "ok": True,
            "error": "",
            "data": {"key": key, "scope": scope},
            "metadata": {},
        }


class MemoryGetTool(BaseTool):
    name = "memory_get"
    description = "Retrieve a key from working or long-term memory."
    input_schema = {
        "type": "object",
        "properties": {
            "key": {"type": "string"},
            "default": {},
            "scope": {"type": "string", "enum": ["working", "longterm"], "default": "longterm"},
        },
        "required": ["key"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        key = str(args.get("key", "")).strip()
        default = args.get("default")
        scope = str(args.get("scope", "longterm")).strip().lower()

        if not key:
            return {"ok": False, "error": "Missing required field: key", "data": None, "metadata": {}}

        if scope == "working":
            value = context.working_memory.get(key, default)
        else:
            value = context.longterm_memory.get(key, default)

        return {
            "ok": True,
            "error": "",
            "data": {"key": key, "value": value, "scope": scope},
            "metadata": {"found": value is not None},
        }
