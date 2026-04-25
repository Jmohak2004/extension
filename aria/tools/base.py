"""Base abstractions for ARIA tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aria.config import Settings
from aria.memory.longterm import LongTermMemory
from aria.memory.working import WorkingMemory


@dataclass(slots=True)
class ToolContext:
    """Context shared by all tool executions."""

    workspace_root: Path
    settings: Settings
    working_memory: WorkingMemory
    longterm_memory: LongTermMemory


class BaseTool(ABC):
    """Interface all tools must implement."""

    name: str
    description: str
    input_schema: dict[str, Any]

    def schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    @abstractmethod
    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        """Execute the tool and return a structured result."""
