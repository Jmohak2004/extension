"""In-memory working state for a single ARIA run."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class WorkingMemory:
    """Session-scoped memory container."""

    _state: dict[str, Any] = field(default_factory=dict)

    def set(self, key: str, value: Any) -> None:
        self._state[key] = value

    def get(self, key: str, default: Any | None = None) -> Any:
        return self._state.get(key, default)

    def update(self, values: dict[str, Any]) -> None:
        self._state.update(values)

    def snapshot(self) -> dict[str, Any]:
        return dict(self._state)

    def clear(self) -> None:
        self._state.clear()
