"""Tools for HTTP fetch and web search."""

from __future__ import annotations

from typing import Any

import httpx

from aria.tools.base import BaseTool, ToolContext


class WebFetchTool(BaseTool):
    name = "web_fetch"
    description = "Fetch text or JSON content from a URL."
    input_schema = {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "method": {"type": "string", "enum": ["GET", "POST"], "default": "GET"},
            "headers": {"type": "object"},
            "params": {"type": "object"},
            "json": {"type": "object"},
            "parse_as": {"type": "string", "enum": ["text", "json"], "default": "text"},
            "timeout_seconds": {"type": "integer", "minimum": 1, "default": 30},
        },
        "required": ["url"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        url = str(args.get("url", "")).strip()
        method = str(args.get("method", "GET")).upper()
        parse_as = str(args.get("parse_as", "text")).lower()
        timeout = int(args.get("timeout_seconds", context.settings.aria_timeout_seconds))

        if not url:
            return {"ok": False, "error": "Missing required field: url", "data": None, "metadata": {}}

        try:
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                response = client.request(
                    method,
                    url,
                    headers=args.get("headers"),
                    params=args.get("params"),
                    json=args.get("json"),
                )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return {
                "ok": False,
                "error": f"Request failed: {exc}",
                "data": None,
                "metadata": {"url": url, "method": method},
            }

        if parse_as == "json":
            try:
                payload = response.json()
            except ValueError as exc:
                return {
                    "ok": False,
                    "error": f"JSON decode error: {exc}",
                    "data": None,
                    "metadata": {"url": url, "status_code": response.status_code},
                }
        else:
            payload = response.text

        return {
            "ok": True,
            "error": "",
            "data": {
                "url": str(response.url),
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "body": payload,
            },
            "metadata": {"method": method, "parse_as": parse_as},
        }


class WebSearchTool(BaseTool):
    name = "web_search"
    description = "Search the web using DuckDuckGo and return top matches."
    input_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
        },
        "required": ["query"],
    }

    def execute(self, args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        query = str(args.get("query", "")).strip()
        max_results = int(args.get("max_results", 5))

        if not query:
            return {"ok": False, "error": "Missing required field: query", "data": None, "metadata": {}}

        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return {
                "ok": False,
                "error": "duckduckgo-search package not installed",
                "data": None,
                "metadata": {},
            }

        try:
            with DDGS() as ddgs:
                raw_results = list(ddgs.text(query, max_results=max_results))
        except Exception as exc:  # pragma: no cover - network-dependent
            return {
                "ok": False,
                "error": f"Search failed: {exc}",
                "data": None,
                "metadata": {"query": query},
            }

        results = [
            {
                "title": item.get("title", ""),
                "url": item.get("href", ""),
                "snippet": item.get("body", ""),
            }
            for item in raw_results
        ]

        return {
            "ok": True,
            "error": "",
            "data": {"query": query, "results": results},
            "metadata": {"count": len(results)},
        }
