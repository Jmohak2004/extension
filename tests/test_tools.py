from pathlib import Path

from aria.config import Settings
from aria.memory.longterm import LongTermMemory
from aria.memory.working import WorkingMemory
from aria.tools import ToolRegistry
from aria.tools.base import ToolContext


def _build_registry(workspace_root: Path) -> ToolRegistry:
    settings = Settings()
    context = ToolContext(
        workspace_root=workspace_root,
        settings=settings,
        working_memory=WorkingMemory(),
        longterm_memory=LongTermMemory(workspace_root / "memory.db"),
    )
    return ToolRegistry.default(context)


def test_file_rw_tool_write_and_read(tmp_path: Path) -> None:
    registry = _build_registry(tmp_path)

    write_result = registry.execute(
        "file_rw",
        {"action": "write", "path": "notes.txt", "content": "hello"},
    )
    read_result = registry.execute(
        "file_rw",
        {"action": "read", "path": "notes.txt"},
    )

    assert write_result["ok"] is True
    assert read_result["ok"] is True
    assert read_result["data"]["content"] == "hello"


def test_unknown_tool_returns_error(tmp_path: Path) -> None:
    registry = _build_registry(tmp_path)
    result = registry.execute("missing_tool", {})

    assert result["ok"] is False
    assert "Unknown tool" in result["error"]
