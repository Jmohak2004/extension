"""Rich rendering helpers for ARIA CLI output."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from aria.agent.core import AgentRunResult, StepRecord

console = Console()


def render_plan(plan: list[dict[str, Any]]) -> None:
    table = Table(title="Execution Plan", show_lines=False)
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Description", style="white")
    table.add_column("Depends On", style="magenta")
    table.add_column("Tool Hint", style="green")
    table.add_column("Status", style="yellow")

    for item in plan:
        depends_on = ", ".join(item.get("depends_on", [])) if item.get("depends_on") else "-"
        table.add_row(
            str(item.get("id", "")),
            str(item.get("description", "")),
            depends_on,
            str(item.get("tool_hint", "")) or "-",
            str(item.get("status", "pending")),
        )

    console.print(table)


def render_steps(steps: list[StepRecord]) -> None:
    if not steps:
        console.print("[yellow]No execution steps were recorded.[/yellow]")
        return

    table = Table(title="Execution Steps", show_lines=False)
    table.add_column("Step", style="cyan", no_wrap=True)
    table.add_column("Subtask", style="white", no_wrap=True)
    table.add_column("Action", style="green", no_wrap=True)
    table.add_column("Outcome", style="magenta")

    for item in steps:
        outcome = _compact_outcome(item)
        table.add_row(str(item.step), item.subtask_id, item.action_type, outcome)

    console.print(table)


def render_result(result: AgentRunResult) -> None:
    status = "success" if result.completed else "partial"
    panel = Panel.fit(
        f"Task: {result.task}\nStatus: {status}\nSummary: {result.summary}",
        title="ARIA Result",
        border_style="green" if result.completed else "yellow",
    )
    console.print(panel)

    render_plan(result.plan)
    render_steps(result.steps)

    if result.artifacts:
        artifact_table = Table(title="Artifacts")
        artifact_table.add_column("Path", style="cyan")
        for artifact in result.artifacts:
            artifact_table.add_row(artifact)
        console.print(artifact_table)


def render_history(entries: list[dict[str, Any]]) -> None:
    if not entries:
        console.print("[yellow]No task history found.[/yellow]")
        return

    table = Table(title="ARIA Task History", show_lines=False)
    table.add_column("Timestamp", style="cyan")
    table.add_column("Task", style="white")
    table.add_column("Completed", style="green")
    table.add_column("Steps", style="magenta")
    table.add_column("Summary", style="yellow")

    for entry in entries:
        table.add_row(
            str(entry.get("timestamp", "")),
            str(entry.get("task", "")),
            str(entry.get("completed", "")),
            str(entry.get("step_count", "")),
            str(entry.get("summary", "")),
        )

    console.print(table)


def _compact_outcome(record: StepRecord) -> str:
    if record.action_type == "tool_call":
        result = record.content.get("result", {})
        ok = result.get("ok", False)
        tool_name = record.content.get("tool", "")
        if ok:
            return f"{tool_name}: ok"
        return f"{tool_name}: {result.get('error', 'failed')}"

    if record.action_type == "subtask_done":
        return str(record.content.get("summary", "subtask completed"))

    return str(record.content.get("error", ""))
