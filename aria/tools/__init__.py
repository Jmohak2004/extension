"""ARIA tool registry and default tool composition."""

from __future__ import annotations

from typing import Any

from aria.tools.base import BaseTool, ToolContext
from aria.tools.browser import BrowserTool
from aria.tools.code_edit import CodeEditTool
from aria.tools.code_exec import CodeExecTool
from aria.tools.file_rw import FileRWTool
from aria.tools.memory_tools import MemoryGetTool, MemorySetTool
from aria.tools.shell import ShellTool
from aria.tools.web import WebFetchTool, WebSearchTool


class ToolRegistry:
    """In-memory registry for available tools."""

    def __init__(self, context: ToolContext, tools: list[BaseTool]) -> None:
        self.context = context
        self._tools = {tool.name: tool for tool in tools}

    @classmethod
    def default(cls, context: ToolContext) -> "ToolRegistry":
        return cls(
            context=context,
            tools=[
                CodeExecTool(),
                CodeEditTool(),
                FileRWTool(),
                ShellTool(),
                BrowserTool(),
                WebFetchTool(),
                WebSearchTool(),
                MemoryGetTool(),
                MemorySetTool(),
            ],
        )

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.schema() for tool in self._tools.values()]

    def names(self) -> list[str]:
        return sorted(self._tools.keys())

    def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {
                "ok": False,
                "error": f"Unknown tool: {name}",
                "data": None,
                "metadata": {"available_tools": self.names()},
            }

        try:
            result = tool.execute(args=args, context=self.context)
        except Exception as exc:  # pragma: no cover - defensive path
            return {
                "ok": False,
                "error": f"Tool execution failed: {exc}",
                "data": None,
                "metadata": {"tool": name},
            }

        normalized = {
            "ok": bool(result.get("ok", False)),
            "error": str(result.get("error", "")),
            "data": result.get("data"),
            "metadata": result.get("metadata", {}),
        }
        normalized["metadata"]["tool"] = name
        return normalized
