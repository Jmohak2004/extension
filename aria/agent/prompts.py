"""Prompt templates used by ARIA."""

from __future__ import annotations

import json
from typing import Any


def build_system_prompt(tool_schemas: list[dict[str, Any]]) -> str:
    """Build the main ReAct system prompt with tool schemas."""

    tool_names = ", ".join(sorted(schema.get("name", "") for schema in tool_schemas))
    schema_blob = json.dumps(tool_schemas, indent=2)

    return (
        "You are ARIA (Autonomous Reasoning and Instruction Agent).\n"
        f"You can use these tools: [{tool_names}].\n"
        "Think step-by-step and write reasoning in <think>...</think>.\n"
        "After reasoning, emit exactly one JSON object describing your next action.\n"
        "If one approach fails, reason about why and choose an alternative.\n\n"
        "Allowed JSON action objects:\n"
        "1) Tool call\n"
        "{\"type\": \"tool_call\", \"tool\": \"tool_name\", \"args\": { ... }}\n"
        "2) Mark a subtask complete\n"
        "{\"type\": \"subtask_done\", \"id\": \"subtask_id\", \"summary\": \"what was achieved\"}\n"
        "3) Finish task\n"
        "{\"type\": \"done\", \"summary\": \"final outcome\"}\n\n"
        "Rules:\n"
        "- Do not invent tool names.\n"
        "- Do not include markdown code fences around the final JSON object.\n"
        "- Keep args strictly aligned with the tool schema.\n"
        "- Prefer small verifiable steps.\n\n"
        "Tool schemas:\n"
        f"{schema_blob}"
    )


def build_planner_prompt(task: str, failure_context: str | None = None) -> str:
    """Build prompt for high-level dependency-aware task planning."""

    failure_suffix = ""
    if failure_context:
        failure_suffix = f"\nPrevious plan failed because: {failure_context}\nCreate an improved plan."

    return (
        "Break the task into ordered subtasks with dependencies.\n"
        "Return JSON only.\n"
        "Output format:\n"
        "[\n"
        "  {\"id\": \"1\", \"description\": \"...\", \"depends_on\": [], \"tool_hint\": \"...\"}\n"
        "]\n"
        "Use short actionable descriptions and realistic dependencies.\n"
        f"Task: {task}{failure_suffix}"
    )


def build_execution_prompt(
    task: str,
    current_subtask: dict[str, Any],
    plan_snapshot: list[dict[str, Any]],
    working_memory: dict[str, Any],
) -> str:
    """Build per-turn execution context prompt."""

    return (
        f"Original task: {task}\n\n"
        f"Current subtask: {json.dumps(current_subtask, ensure_ascii=True)}\n"
        f"Plan status: {json.dumps(plan_snapshot, ensure_ascii=True)}\n"
        f"Working memory: {json.dumps(working_memory, ensure_ascii=True)}\n\n"
        "Decide the best next step. If more work is needed, call one tool.\n"
        "If this subtask is complete, emit subtask_done.\n"
        "If everything is complete, emit done."
    )
