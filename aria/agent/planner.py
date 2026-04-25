"""Task planning and plan state tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aria.agent.llm import InferXClient, LLMError
from aria.agent.prompts import build_planner_prompt


@dataclass
class PlanTask:
    id: str
    description: str
    depends_on: list[str] = field(default_factory=list)
    tool_hint: str = ""
    status: str = "pending"
    fail_count: int = 0
    last_error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "depends_on": self.depends_on,
            "tool_hint": self.tool_hint,
            "status": self.status,
            "fail_count": self.fail_count,
            "last_error": self.last_error,
        }


class Planner:
    """Creates and tracks dependency-aware subtasks."""

    def __init__(self, llm: InferXClient) -> None:
        self.llm = llm

    def create_plan(self, task: str, failure_context: str | None = None) -> list[PlanTask]:
        messages = [
            {"role": "system", "content": "You are an expert planning assistant."},
            {"role": "user", "content": build_planner_prompt(task, failure_context)},
        ]

        try:
            parsed = self.llm.call_json(messages, temperature=0.1, max_tokens=1400)
            plan = self._normalize_plan(parsed)
            if plan:
                return plan
        except (LLMError, ValueError, TypeError):
            pass

        return [
            PlanTask(
                id="1",
                description=task,
                depends_on=[],
                tool_hint="file_rw",
            )
        ]

    def replan(
        self,
        task: str,
        current_plan: list[PlanTask],
        failure_context: str,
    ) -> list[PlanTask]:
        completed_descriptions = {
            item.description for item in current_plan if item.status == "done"
        }

        new_plan = self.create_plan(task, failure_context=failure_context)
        for item in new_plan:
            if item.description in completed_descriptions:
                item.status = "done"
        return new_plan

    @staticmethod
    def _normalize_plan(raw: Any) -> list[PlanTask]:
        if not isinstance(raw, list):
            raise ValueError("Planner output must be a JSON array")

        normalized: list[PlanTask] = []
        for index, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue

            task_id = str(item.get("id", index)).strip() or str(index)
            description = str(item.get("description", "")).strip()
            if not description:
                continue

            depends_on_raw = item.get("depends_on", [])
            if isinstance(depends_on_raw, list):
                depends_on = [str(dep).strip() for dep in depends_on_raw if str(dep).strip()]
            else:
                depends_on = []

            tool_hint = str(item.get("tool_hint", "")).strip()
            normalized.append(
                PlanTask(
                    id=task_id,
                    description=description,
                    depends_on=depends_on,
                    tool_hint=tool_hint,
                )
            )

        return normalized

    @staticmethod
    def serialize(plan: list[PlanTask]) -> list[dict[str, Any]]:
        return [item.to_dict() for item in plan]

    @staticmethod
    def get_task(plan: list[PlanTask], task_id: str) -> PlanTask | None:
        for item in plan:
            if item.id == task_id:
                return item
        return None

    @staticmethod
    def all_done(plan: list[PlanTask]) -> bool:
        return bool(plan) and all(item.status == "done" for item in plan)

    @staticmethod
    def next_ready(plan: list[PlanTask]) -> PlanTask | None:
        done_ids = {item.id for item in plan if item.status == "done"}
        for item in plan:
            if item.status != "pending":
                continue
            if all(dep in done_ids for dep in item.depends_on):
                return item
        return None

    @staticmethod
    def mark_done(plan: list[PlanTask], task_id: str) -> bool:
        task = Planner.get_task(plan, task_id)
        if task is None:
            return False
        task.status = "done"
        task.last_error = ""
        return True

    @staticmethod
    def mark_failed(plan: list[PlanTask], task_id: str, error: str) -> bool:
        task = Planner.get_task(plan, task_id)
        if task is None:
            return False
        task.fail_count += 1
        task.last_error = error
        task.status = "pending"
        return True
