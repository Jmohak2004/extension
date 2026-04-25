"""Tool for lightweight browser automation with Playwright."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aria.tools.base import BaseTool, ToolContext


class BrowserTool(BaseTool):
    name = "browser"
    description = "Navigate pages, extract text, and take screenshots using Playwright."
    input_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["navigate", "extract_text", "screenshot"]},
            "url": {"type": "string"},
            "selector": {"type": "string", "default": "body"},
            "screenshot_path": {"type": "string"},
            "timeout_seconds": {"type": "integer", "minimum": 1, "default": 30},
        },
        "required": ["action", "url"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        action = str(args.get("action", "")).strip().lower()
        url = str(args.get("url", "")).strip()
        timeout_seconds = int(args.get("timeout_seconds", 30))

        if not url:
            return {"ok": False, "error": "Missing required field: url", "data": None, "metadata": {}}

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return {
                "ok": False,
                "error": "playwright package not installed",
                "data": None,
                "metadata": {},
            }

        timeout_ms = timeout_seconds * 1000

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)

                if action == "navigate":
                    title = page.title()
                    body_text = page.locator("body").inner_text(timeout=timeout_ms)
                    return {
                        "ok": True,
                        "error": "",
                        "data": {
                            "url": page.url,
                            "title": title,
                            "excerpt": body_text[:500],
                        },
                        "metadata": {"action": action},
                    }

                if action == "extract_text":
                    selector = str(args.get("selector", "body"))
                    text = page.locator(selector).inner_text(timeout=timeout_ms)
                    return {
                        "ok": True,
                        "error": "",
                        "data": {"url": page.url, "selector": selector, "text": text},
                        "metadata": {"action": action, "length": len(text)},
                    }

                if action == "screenshot":
                    screenshot_path = args.get("screenshot_path")
                    if screenshot_path is None:
                        safe_name = "aria_screenshot.png"
                        output = context.workspace_root / safe_name
                    else:
                        output = self._resolve_workspace_path(str(screenshot_path), context.workspace_root)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(output), full_page=True)
                    return {
                        "ok": True,
                        "error": "",
                        "data": {"url": page.url, "screenshot_path": str(output)},
                        "metadata": {"action": action},
                    }

                return {
                    "ok": False,
                    "error": f"Unsupported browser action: {action}",
                    "data": None,
                    "metadata": {},
                }
            except Exception as exc:  # pragma: no cover - browser/network-dependent
                return {
                    "ok": False,
                    "error": f"Browser operation failed: {exc}",
                    "data": None,
                    "metadata": {"action": action, "url": url},
                }
            finally:
                browser.close()

    @staticmethod
    def _resolve_workspace_path(raw_path: str, workspace_root: Path) -> Path:
        candidate = Path(raw_path)
        if not candidate.is_absolute():
            candidate = workspace_root / candidate
        resolved = candidate.resolve()
        workspace_resolved = workspace_root.resolve()
        if not str(resolved).startswith(str(workspace_resolved)):
            raise ValueError("Path escapes workspace root")
        return resolved
