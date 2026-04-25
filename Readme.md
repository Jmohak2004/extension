# ARIA - Autonomous Reasoning & Instruction Agent

ARIA is a CLI-first autonomous agent that takes natural language instructions, decomposes them into a dependency-aware plan, executes tasks through integrated tools, and adapts when steps fail.

The reasoning engine is powered by the InferX endpoint running Gemma 4 31B.

## 1) Big Picture

Goal: Build an end-to-end hackathon MVP where one command can trigger multi-step, multi-tool execution with adaptive retries and a generated artifact.

Core promise:
- Input: plain English objective
- Planning: DAG-like subtask decomposition
- Execution: ReAct loop with tool use
- Adaptation: retry and re-plan on failure
- Output: concrete deliverables (files, reports, runnable code)

## 2) Product Behavior

### ReAct Execution Loop

Every turn uses the pattern: Reason -> Act -> Observe -> Repeat.

System prompt contract:

```text
You are ARIA. You have tools: [code_exec, file_rw, shell, browser, web_fetch, memory_get, memory_set].
Think step-by-step. Use <think>...</think> for reasoning. Emit tool calls as JSON.
If a step fails, reason about why and try an alternative approach.
```

Turn shape:
- user: original task
- assistant: <think>...</think> + tool_call(JSON)
- tool_result: structured tool output
- assistant: <think>observe + next action</think>
- stop when model emits DONE or max steps is reached

Runtime safeguards:
- max-step limit
- per-tool timeout
- structured error objects
- retry cap and fallback strategy

## 3) Architecture Plan

## 3.1 Core Agent
- File: agent/core.py
- Responsibilities:
  - own loop state (step count, plan state, context)
  - call LLM with prompt + tool schemas + memory state
  - parse tool-call JSON safely
  - dispatch tools and append observations
  - terminate on DONE, max steps, or unrecoverable error

Pseudo-flow:

```python
while step < max_steps:
    response = llm.react(messages, tool_schemas, memory_snapshot)
    if response.type == "done":
        return response.summary
    if response.type == "tool_call":
        result = tools.execute(response.tool, response.args)
        messages.append(result)
        update_plan_state(result)
        continue
return "Stopped: max steps reached"
```

## 3.2 Planner
- File: agent/planner.py
- Responsibilities:
  - build initial subtask graph before execution
  - track subtask status: pending, done, failed
  - trigger re-plan after repeated failures

Planning call:

```python
plan = llm.call(
    prompt=f"Break this into ordered subtasks with dependencies: {task}",
    output_format="JSON: [{id, description, depends_on, tool_hint}]"
)
```

Re-plan rule:
- if a subtask fails twice, call planner again with failure summary
- merge replacement subtasks into active graph

## 3.3 LLM Client
- File: agent/llm.py
- Responsibilities:
  - InferX endpoint integration via httpx
  - request/response schema validation
  - optional streaming token support
  - retry with exponential backoff for transient HTTP failures

## 3.4 Prompt Layer
- File: agent/prompts.py
- Responsibilities:
  - centralized system prompt
  - consistent tool instruction format
  - failure recovery prompt templates

## 4) Tool Registry Plan

All tools expose:
- JSON schema metadata for argument validation
- execute(args) -> structured result

Directory: tools/

| Tool | Purpose | Suggested implementation |
|---|---|---|
| code_exec | Run Python/JS/Bash snippets with timeout | subprocess in sandboxed process |
| code_edit | Apply patch-like edits | difflib + optional AST checks |
| file_rw | Read/write/list/delete files | pathlib |
| shell | Run shell commands and stream logs | subprocess.Popen |
| browser_navigate | Navigate/fill/click/extract | playwright async wrapper |
| browser_screenshot | Capture screenshots | playwright |
| web_fetch | Fetch page/API content | httpx async |
| web_search | Search web for candidate sources | duckduckgo-search |
| memory_get | Retrieve saved facts/history | shelve/JSON |
| memory_set | Persist facts/history | shelve/JSON |

Implementation notes:
- Keep outputs machine-readable with fields: ok, data, error, metadata
- Normalize error format across tools for easier model recovery
- Add tool-level timeout defaults (overridable)

## 5) Memory System Plan

Directory: memory/

Two-tier memory:

1. Working memory (memory/working.py)
- session-local dictionary
- stores extracted variables, intermediate findings, temporary decisions
- serialized into each LLM turn context

2. Long-term memory (memory/longterm.py)
- shelve-backed key-value store on disk
- persists across runs
- stores:
  - reusable facts (for example API keys aliases, preferred output formats)
  - task history records for CLI history and README brownie-point automation

Data model suggestion:

```python
{
  "task_id": "uuid",
  "input": "user objective",
  "plan": [...],
  "steps": [...],
  "status": "success|failed|partial",
  "artifacts": ["comparison.md"],
  "timestamp": "ISO-8601"
}
```

## 6) CLI Plan

Frameworks:
- Typer for command parsing
- Rich for rendering (panels, progress, syntax, spinners)

Entry points:
- cli/main.py
- main.py for python -m aria

Commands:

```bash
aria "Create a Python web scraper for HackerNews top posts, save to CSV"
aria --file task.txt
aria --interactive
aria --dry-run "Build a todo API in FastAPI"
aria --max-steps 20 "..."
aria history
```

CLI behavior:
- dry-run prints planner JSON and exits
- normal mode runs planner + executor with live progress
- history command loads prior tasks from long-term memory

## 7) Demo Workflow (Judges MVP)

Demo command:

```bash
aria "Research the top 3 Python web frameworks in 2025, compare them, write a comparison report as a markdown file, then create a simple Hello World app in each one"
```

Expected autonomous behavior:
1. web_search to identify likely top frameworks (for example FastAPI, Django, Flask)
2. web_fetch to gather docs/stars/feature details
3. file_rw to generate comparison markdown report
4. code generation for hello-world app in each framework
5. code_exec and shell to run apps and capture outputs
6. adaptive recovery: install missing dependencies, retry failed runs
7. final artifact summary printed in CLI

Required proof points:
- at least 4 tools used in one task chain
- visible retry after failure
- concrete artifact file created

## 8) Tech Stack

- Python 3.11+
- LLM: InferX endpoint (Gemma 4 31B) via httpx
- CLI: Typer + Rich
- Browser automation: Playwright (async)
- HTTP: httpx (async)
- Search: duckduckgo-search
- Memory: shelve + in-process dict
- Config: pydantic + python-dotenv
- Tests: pytest + pytest-asyncio

## 9) Proposed File Structure

```text
aria/
├── cli/
│   ├── main.py
│   └── renderer.py
├── agent/
│   ├── core.py
│   ├── planner.py
│   ├── llm.py
│   └── prompts.py
├── tools/
│   ├── __init__.py
│   ├── code_exec.py
│   ├── code_edit.py
│   ├── file_rw.py
│   ├── shell.py
│   ├── browser.py
│   └── web.py
├── memory/
│   ├── working.py
│   └── longterm.py
├── config.py
├── main.py
├── pyproject.toml
└── README.md
```

## 10) Build Timeline (8-Hour Hackathon)

### Hour 1-2: Skeleton
- InferX client in agent/llm.py with streaming support
- minimal ReAct loop in agent/core.py
- Typer CLI shell with Rich spinner and status output

### Hour 3-4: High-value tools
- file_rw, shell, code_exec
- unified tool schema and dispatcher
- working + long-term memory base

### Hour 5-6: Web and browser
- web_fetch + web_search
- Playwright integration for browser_navigate and screenshot
- async execution path hardening

### Hour 7: Planning and adaptation
- pre-plan DAG generation
- failure counter per subtask
- re-plan flow after repeated failures

### Hour 8: Demo polish
- complete end-to-end demo run
- improve output formatting and progress visibility
- finalize README and dependency acknowledgements

## 11) Judging Criteria Mapping

| Criterion | What ARIA demonstrates |
|---|---|
| Functional prototype | One command triggers planning, tools, and artifact generation |
| Autonomous reasoning | Agent retries failed steps and re-plans automatically |
| Tool integration | Search + fetch + code + file + execution in one workflow |
| Innovation and usability | dry-run planning preview, rich CLI UX, memory across sessions |

## 12) Brownie-Point OSS Credits

Include these in final README acknowledgements:
- typer
- rich
- playwright-python
- httpx
- pydantic
- python-dotenv
- duckduckgo-search

## 13) Configuration Plan

Use environment variables with pydantic settings:

```env
INFERX_BASE_URL=https://<inferx-endpoint>
INFERX_API_KEY=<key>
INFERX_MODEL=gemma-4-31b
ARIA_MAX_STEPS=20
ARIA_TIMEOUT_SECONDS=30
ARIA_MEMORY_PATH=.aria_memory
```

Validation rules:
- fail fast if API key/base URL missing
- warn if Playwright is not installed when browser tools are requested

## 14) Testing Plan

Use pytest and pytest-asyncio.

Minimum tests:
- planner output parsing and dependency ordering
- tool schema validation and dispatcher routing
- retry and re-plan logic after simulated failures
- memory read/write persistence test
- CLI smoke tests for dry-run and history

## 15) MVP Completion Checklist

- [ ] Command executes full planner + ReAct loop
- [ ] At least 4 tools used in one successful run
- [ ] Failure recovery demonstrated in terminal output
- [ ] Artifact file generated automatically
- [ ] history command shows previous tasks
- [ ] dry-run prints structured plan without execution
- [ ] README includes architecture, demo, and OSS credits

## 16) Stretch Goals (If Time Allows)

- parallel tool execution for independent subtasks
- tool-call cost and latency tracking
- richer browser extraction actions (table capture, structured form state)
- auto-generated post-run report with timeline and decisions

---

This Readme.md is the complete implementation plan for shipping an ARIA MVP during a hackathon and demonstrating autonomous tool-using reasoning end to end.