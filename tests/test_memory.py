from pathlib import Path

from aria.memory.longterm import LongTermMemory
from aria.memory.working import WorkingMemory


def test_working_memory_round_trip() -> None:
    memory = WorkingMemory()
    memory.set("foo", "bar")

    assert memory.get("foo") == "bar"
    assert memory.snapshot()["foo"] == "bar"


def test_longterm_memory_set_get_and_history(tmp_path: Path) -> None:
    db_path = tmp_path / "memory.db"
    memory = LongTermMemory(db_path)

    memory.set("alpha", {"value": 1})
    assert memory.get("alpha") == {"value": 1}

    memory.append_history({"task": "test", "completed": True})
    history = memory.list_history(limit=5)

    assert len(history) == 1
    assert history[0]["task"] == "test"
