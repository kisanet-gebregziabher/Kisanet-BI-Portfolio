"""Thin LLM client. Works with Anthropic (Claude) or OpenAI; set one API key.

    ANTHROPIC_API_KEY=...   (default model: claude-sonnet-4-5, override with LLM_MODEL)
    OPENAI_API_KEY=...      (default model: gpt-4o-mini,     override with LLM_MODEL)

Tests use FakeLLM so they run offline and deterministically.
"""
from __future__ import annotations

import os
from typing import Callable, Protocol


class LLM(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class AnthropicLLM:
    def __init__(self, model: str | None = None):
        import anthropic                                    # pip install anthropic
        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("LLM_MODEL", "claude-sonnet-4-5")

    def complete(self, system: str, user: str) -> str:
        msg = self.client.messages.create(
            model=self.model, max_tokens=1200, temperature=0,
            system=system, messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class OpenAILLM:
    def __init__(self, model: str | None = None):
        from openai import OpenAI                           # pip install openai
        self.client = OpenAI()
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")

    def complete(self, system: str, user: str) -> str:
        r = self.client.chat.completions.create(
            model=self.model, temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return r.choices[0].message.content or ""


class FakeLLM:
    """Returns scripted replies; records prompts. For tests and offline demos."""

    def __init__(self, replies: list[str] | Callable[[str, str], str]):
        self.replies = replies
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if callable(self.replies):
            return self.replies(system, user)
        return self.replies.pop(0)


def default_llm() -> LLM:
    if os.getenv("ANTHROPIC_API_KEY"):
        return AnthropicLLM()
    if os.getenv("OPENAI_API_KEY"):
        return OpenAILLM()
    raise RuntimeError("Set ANTHROPIC_API_KEY or OPENAI_API_KEY to use a live model.")
