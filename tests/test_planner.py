from typing import Any

from aria.agent.llm import LLMError
from aria.agent.planner import Planner


class FakeLLM:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def call_json(self, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 1200) -> Any:
        return self.payload


class FailingLLM:
    def call_json(self, messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 1200) -> Any:
        raise LLMError("boom")


def test_planner_creates_normalized_plan() -> None:
    llm = FakeLLM(
        [
            {"id": "1", "description": "Gather requirements", "depends_on": [], "tool_hint": "web_search"},
            {"id": "2", "description": "Write report", "depends_on": ["1"], "tool_hint": "file_rw"},
        ]
    )
    planner = Planner(llm=llm)  # type: ignore[arg-type]
    plan = planner.create_plan("Do a thing")

    assert len(plan) == 2
    assert plan[0].id == "1"
    assert plan[1].depends_on == ["1"]


def test_planner_falls_back_on_llm_error() -> None:
    planner = Planner(llm=FailingLLM())  # type: ignore[arg-type]
    plan = planner.create_plan("Fallback task")

    assert len(plan) == 1
    assert plan[0].description == "Fallback task"
