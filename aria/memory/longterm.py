"""Persistent memory backed by shelve."""

from __future__ import annotations

import shelve
from pathlib import Path
from typing import Any


class LongTermMemory:
    """Disk-backed key value memory for cross-session persistence."""

    HISTORY_KEY = "__history__"

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def set(self, key: str, value: Any) -> None:
        with shelve.open(str(self.db_path)) as db:
            db[key] = value

    def get(self, key: str, default: Any | None = None) -> Any:
        with shelve.open(str(self.db_path)) as db:
            return db.get(key, default)

    def delete(self, key: str) -> bool:
        with shelve.open(str(self.db_path), writeback=True) as db:
            if key not in db:
                return False
            del db[key]
            return True

    def keys(self) -> list[str]:
        with shelve.open(str(self.db_path)) as db:
            return sorted(db.keys())

    def append_history(self, item: dict[str, Any]) -> None:
        with shelve.open(str(self.db_path), writeback=True) as db:
            history = db.get(self.HISTORY_KEY, [])
            history.append(item)
            db[self.HISTORY_KEY] = history

    def list_history(self, limit: int = 20) -> list[dict[str, Any]]:
        with shelve.open(str(self.db_path)) as db:
            history = db.get(self.HISTORY_KEY, [])
            if limit <= 0:
                return list(reversed(history))
            return list(reversed(history[-limit:]))
