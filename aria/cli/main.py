"""Typer-based CLI entrypoint for ARIA."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.panel import Panel

from aria.agent.core import ARIAAgent
from aria.cli.renderer import console, render_history, render_plan, render_result
from aria.config import get_settings
from aria.memory.longterm import LongTermMemory

app = typer.Typer(
    add_completion=False,
    help="ARIA - Autonomous Reasoning and Instruction Agent",
)


@app.command("run")
def run_command(
    task: str | None = typer.Argument(None, help="Natural language task to execute."),
    file: Path | None = typer.Option(None, "--file", help="Read task from a text file."),
    interactive: bool = typer.Option(False, "--interactive", help="Start interactive REPL mode."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Generate plan only without executing tools."),
    max_steps: int | None = typer.Option(None, "--max-steps", min=1, help="Override max agent steps."),
    workspace: Path = typer.Option(Path("."), "--workspace", help="Workspace root for tool operations."),
) -> None:
    """Run ARIA once, or enter interactive mode if requested."""

    settings = get_settings()
    workspace_root = workspace.resolve()
    agent = ARIAAgent.build(workspace_root=workspace_root, settings=settings)

    if interactive:
        _run_interactive(agent=agent, dry_run=dry_run, max_steps=max_steps)
        return

    resolved_task = _resolve_task_text(task=task, file=file)
    if not resolved_task:
        raise typer.BadParameter("Provide a task argument, --file, or use --interactive")

    with console.status("ARIA is reasoning and executing..."):
        result = agent.run(resolved_task, dry_run=dry_run, max_steps=max_steps)

    if dry_run:
        console.print(Panel.fit("Dry run complete", title="ARIA", border_style="cyan"))
        render_plan(result.plan)
        return

    render_result(result)


@app.command("history")
def history(
    limit: int = typer.Option(20, "--limit", min=1, max=200, help="Number of recent tasks to show."),
) -> None:
    """Show historical ARIA task runs from long-term memory."""

    settings = get_settings()
    memory = LongTermMemory(settings.memory_path)
    entries = memory.list_history(limit=limit)
    render_history(entries)


def _resolve_task_text(task: str | None, file: Path | None) -> str:
    if task and task.strip():
        return task.strip()

    if file is not None:
        if not file.exists() or not file.is_file():
            raise typer.BadParameter(f"Task file not found: {file}")
        return file.read_text(encoding="utf-8").strip()

    return ""


def _run_interactive(agent: ARIAAgent, dry_run: bool, max_steps: int | None) -> None:
    console.print(Panel.fit("ARIA interactive mode. Type 'exit' to quit.", border_style="cyan"))

    while True:
        try:
            user_input = typer.prompt("aria")
        except (KeyboardInterrupt, EOFError):
            console.print("\nExiting interactive mode.")
            break

        normalized = user_input.strip()
        if normalized.lower() in {"exit", "quit"}:
            console.print("Exiting interactive mode.")
            break
        if not normalized:
            continue

        with console.status("ARIA is reasoning and executing..."):
            result = agent.run(normalized, dry_run=dry_run, max_steps=max_steps)

        if dry_run:
            render_plan(result.plan)
        else:
            render_result(result)
