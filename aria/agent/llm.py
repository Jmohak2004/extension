"""InferX/Gemma client utilities."""

from __future__ import annotations

import json
from json import JSONDecodeError
from typing import Any

import httpx

from aria.config import Settings


class LLMError(RuntimeError):
    """Raised when an LLM request or response is invalid."""


class InferXClient:
    """Thin client for InferX chat completion APIs."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.chat_url = self._build_chat_url(settings.inferx_base_url)

    @staticmethod
    def _build_chat_url(base_url: str) -> str:
        cleaned = base_url.rstrip("/")
        if cleaned.endswith("/chat/completions"):
            return cleaned
        if cleaned.endswith("/v1"):
            return f"{cleaned}/chat/completions"
        return f"{cleaned}/v1/chat/completions"

    def call(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        """Call the chat completion endpoint and return text content."""

        if not self.settings.inferx_api_key:
            raise LLMError("INFERX_API_KEY is missing. Set it in your environment or .env file.")

        payload = {
            "model": self.settings.inferx_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.inferx_api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self.settings.inferx_timeout_seconds) as client:
                response = client.post(self.chat_url, headers=headers, json=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"InferX request failed: {exc}") from exc

        try:
            body = response.json()
        except JSONDecodeError as exc:
            raise LLMError("InferX returned non-JSON response") from exc

        content = self._extract_content(body)
        if not content.strip():
            raise LLMError("InferX response did not contain assistant content")
        return content

    def call_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> Any:
        """Call LLM and parse the first valid JSON value from its response."""

        text = self.call(messages, temperature=temperature, max_tokens=max_tokens)
        return self.extract_first_json(text)

    @staticmethod
    def _extract_content(body: dict[str, Any]) -> str:
        choices = body.get("choices", [])
        if not choices:
            return ""

        message = choices[0].get("message", {})
        content = message.get("content", "")

        if isinstance(content, str):
            return content

        if isinstance(content, list):
            chunks: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text") or item.get("content")
                    if text:
                        chunks.append(str(text))
            return "\n".join(chunks)

        return str(content)

    @staticmethod
    def extract_first_json(text: str) -> Any:
        """Extract first valid JSON object or array from a mixed text response."""

        text = text.strip()

        try:
            return json.loads(text)
        except JSONDecodeError:
            pass

        decoder = json.JSONDecoder()
        for index, char in enumerate(text):
            if char not in "[{":
                continue
            try:
                parsed, _ = decoder.raw_decode(text[index:])
                return parsed
            except JSONDecodeError:
                continue

        raise LLMError("No valid JSON object or array found in model response")
