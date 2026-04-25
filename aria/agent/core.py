"""Main ARIA execution loop (Reason -> Act -> Observe)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aria.agent.llm import InferXClient, LLMError
from aria.agent.planner import PlanTask, Planner
from aria.agent.prompts import build_execution_prompt, build_system_prompt
from aria.config import Settings, get_settings
from aria.memory.longterm import LongTermMemory
from aria.memory.working import WorkingMemory
from aria.tools import ToolRegistry
from aria.tools.base import ToolContext


@dataclass
class StepRecord:
    step: int
    subtask_id: str
    action_type: str
    content: dict[str, Any]


@dataclass
class AgentRunResult:
    task: str
    summary: str
    plan: list[dict[str, Any]]
    steps: list[StepRecord]
    completed: bool
    dry_run: bool
    artifacts: list[str]


class ARIAAgent:
    """Coordinates planning, tool execution, and adaptive retries."""

    def __init__(
        self,
        *,
        settings: Settings,
        workspace_root: Path,
        llm: InferXClient,
        planner: Planner,
        tools: ToolRegistry,
        working_memory: WorkingMemory,
        longterm_memory: LongTermMemory,
    ) -> None:
        self.settings = settings
        self.workspace_root = workspace_root.resolve()
        self.llm = llm
        self.planner = planner
        self.tools = tools
        self.working_memory = working_memory
        self.longterm_memory = longterm_memory

    @classmethod
    def build(cls, workspace_root: Path, settings: Settings | None = None) -> "ARIAAgent":
        resolved_settings = settings or get_settings()
        resolved_workspace = workspace_root.resolve()

        working_memory = WorkingMemory()
        longterm_memory = LongTermMemory(resolved_settings.memory_path)
        tool_context = ToolContext(
            workspace_root=resolved_workspace,
            settings=resolved_settings,
            working_memory=working_memory,
            longterm_memory=longterm_memory,
        )

        llm = InferXClient(resolved_settings)
        planner = Planner(llm)
        tools = ToolRegistry.default(tool_context)

        return cls(
            settings=resolved_settings,
            workspace_root=resolved_workspace,
            llm=llm,
            planner=planner,
            tools=tools,
            working_memory=working_memory,
            longterm_memory=longterm_memory,
        )

    def run(self, task: str, *, dry_run: bool = False, max_steps: int | None = None) -> AgentRunResult:
        task = task.strip()
        if not task:
            raise ValueError("Task must not be empty")

        step_limit = max_steps or self.settings.aria_max_steps
        plan = self.planner.create_plan(task)

        if dry_run:
            return AgentRunResult(
                task=task,
                summary="Dry run complete. Plan generated without execution.",
                plan=self.planner.serialize(plan),
                steps=[],
                completed=False,
                dry_run=True,
                artifacts=[],
            )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": build_system_prompt(self.tools.schemas())},
            {"role": "user", "content": f"Original task: {task}"},
        ]

        steps: list[StepRecord] = []
        summary = ""

        for step_number in range(1, step_limit + 1):
            if self.planner.all_done(plan):
                summary = "All planned subtasks were completed."
                break

            current_subtask = self.planner.next_ready(plan)
            if current_subtask is None:
                summary = "Execution stopped: no pending subtask is ready to run."
                break

            step_prompt = build_execution_prompt(
                task=task,
                current_subtask=current_subtask.to_dict(),
                plan_snapshot=self.planner.serialize(plan),
                working_memory=self.working_memory.snapshot(),
            )
            messages.append({"role": "user", "content": step_prompt})

            try:
                model_response = self.llm.call(messages)
            except LLMError as exc:
                error_msg = f"LLM call failed: {exc}"
                self.planner.mark_failed(plan, current_subtask.id, error_msg)
                steps.append(
                    StepRecord(
                        step=step_number,
                        subtask_id=current_subtask.id,
                        action_type="llm_error",
                        content={"error": error_msg},
                    )
                )
                summary = error_msg
                break

            messages.append({"role": "assistant", "content": model_response})
            action = self._parse_action(model_response)

            if action["type"] == "done":
                summary = str(action.get("summary", "Task completed.")).strip() or "Task completed."
                break

            if action["type"] == "subtask_done":
                target_id = str(action.get("id", current_subtask.id))
                marked = self.planner.mark_done(plan, target_id)
                steps.append(
                    StepRecord(
                        step=step_number,
                        subtask_id=target_id if marked else current_subtask.id,
                        action_type="subtask_done",
                        content={
                            "summary": str(action.get("summary", "")),
                            "explicit_id": target_id,
                            "marked": marked,
                        },
                    )
                )
                continue

            if action["type"] != "tool_call":
                error_msg = "Model action was not a valid tool call or completion signal"
                self._handle_subtask_failure(task, plan, current_subtask, error_msg, messages)
                steps.append(
                    StepRecord(
                        step=step_number,
                        subtask_id=current_subtask.id,
                        action_type="invalid_action",
                        content={"raw_response": model_response, "error": error_msg},
                    )
                )
                continue

            tool_name = str(action.get("tool", "")).strip()
            tool_args = action.get("args", {})
            if not isinstance(tool_args, dict):
                tool_args = {}

            tool_result = self.tools.execute(tool_name, tool_args)
            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps(tool_result, ensure_ascii=True),
                    "name": tool_name or "unknown",
                }
            )
            self.working_memory.set(
                "last_tool_result",
                {
                    "tool": tool_name,
                    "ok": tool_result.get("ok", False),
                    "result": tool_result.get("data"),
                },
            )

            steps.append(
                StepRecord(
                    step=step_number,
                    subtask_id=current_subtask.id,
                    action_type="tool_call",
                    content={
                        "tool": tool_name,
                        "args": tool_args,
                        "result": tool_result,
                    },
                )
            )

            if tool_result.get("ok", False):
                if bool(action.get("mark_subtask_done", False)):
                    self.planner.mark_done(plan, current_subtask.id)
            else:
                error_msg = str(tool_result.get("error", "Tool failed"))
                self._handle_subtask_failure(task, plan, current_subtask, error_msg, messages)

        if not summary:
            if self.planner.all_done(plan):
                summary = "All planned subtasks were completed."
            else:
                summary = f"Stopped after reaching max steps ({step_limit})."

        result = AgentRunResult(
            task=task,
            summary=summary,
            plan=self.planner.serialize(plan),
            steps=steps,
            completed=self.planner.all_done(plan),
            dry_run=False,
            artifacts=self._collect_artifacts(steps),
        )
        self._store_history(result)
        return result

    def _handle_subtask_failure(
        self,
        task: str,
        plan: list[PlanTask],
        current_subtask: PlanTask,
        error: str,
        messages: list[dict[str, str]],
    ) -> list[PlanTask]:
        self.planner.mark_failed(plan, current_subtask.id, error)
        failed_task = self.planner.get_task(plan, current_subtask.id)
        if failed_task is None or failed_task.fail_count < 2:
            return plan

        failure_context = (
            f"Subtask {current_subtask.id} failed twice. "
            f"Description: {current_subtask.description}. "
            f"Last error: {error}"
        )
        replanned = self.planner.replan(task, plan, failure_context)
        messages.append(
            {
                "role": "system",
                "content": (
                    "Planner updated due to repeated failure. New plan state: "
                    + json.dumps(self.planner.serialize(replanned), ensure_ascii=True)
                ),
            }
        )
        plan.clear()
        plan.extend(replanned)
        return plan

    @staticmethod
    def _parse_action(raw_response: str) -> dict[str, Any]:
        normalized = raw_response.strip()

        if normalized.upper() == "DONE":
            return {"type": "done", "summary": "Task completed."}

        try:
            payload = InferXClient.extract_first_json(normalized)
        except LLMError:
            if "DONE" in normalized.upper():
                return {"type": "done", "summary": normalized}
            return {"type": "invalid", "raw": normalized}

        if not isinstance(payload, dict):
            return {"type": "invalid", "raw": payload}

        if "type" in payload:
            return payload

        if "tool" in payload:
            return {
                "type": "tool_call",
                "tool": payload.get("tool"),
                "args": payload.get("args", {}),
            }

        return {"type": "invalid", "raw": payload}

    @staticmethod
    def _collect_artifacts(steps: list[StepRecord]) -> list[str]:
        artifacts: list[str] = []
        for record in steps:
            content = record.content
            if record.action_type != "tool_call":
                continue
            result = content.get("result", {})
            data = result.get("data") if isinstance(result, dict) else None
            if not isinstance(data, dict):
                continue

            for key in ("path", "file_path", "screenshot_path"):
                value = data.get(key)
                if isinstance(value, str) and value not in artifacts:
                    artifacts.append(value)
        return artifacts

    def _store_history(self, result: AgentRunResult) -> None:
        history_item = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task": result.task,
            "summary": result.summary,
            "completed": result.completed,
            "dry_run": result.dry_run,
            "step_count": len(result.steps),
            "artifacts": result.artifacts,
            "plan": result.plan,
        }
        self.longterm_memory.append_history(history_item)
