"""
OpenAI-compatible LLM client with .env configuration, exponential backoff retries,
and strict token/latency accounting for reproducible experiments.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from dotenv import load_dotenv
from openai import OpenAI


@dataclass
class LLMCallStats:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0
    latency_seconds: float = 0.0
    model: str = ""


@dataclass
class TokenBudgetTracker:
    calls: List[LLMCallStats] = field(default_factory=list)

    @property
    def total_calls(self) -> int:
        return len(self.calls)

    @property
    def total_prompt_tokens(self) -> int:
        return sum(c.prompt_tokens for c in self.calls)

    @property
    def total_completion_tokens(self) -> int:
        return sum(c.completion_tokens for c in self.calls)

    @property
    def total_reasoning_tokens(self) -> int:
        return sum(c.reasoning_tokens for c in self.calls)

    @property
    def total_tokens(self) -> int:
        return sum(c.total_tokens for c in self.calls)

    @property
    def total_latency_seconds(self) -> float:
        return round(sum(c.latency_seconds for c in self.calls), 3)

    def to_dict(self) -> Dict:
        return {
            "total_calls": self.total_calls,
            "prompt_tokens": self.total_prompt_tokens,
            "completion_tokens": self.total_completion_tokens,
            "reasoning_tokens": self.total_reasoning_tokens,
            "total_tokens": self.total_tokens,
            "total_latency_seconds": self.total_latency_seconds,
        }


class LLMClient:
    """Thin, reproducible wrapper around OpenAI-compatible Chat Completions APIs."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        env_path: Optional[Path] = None,
    ) -> None:
        if env_path is not None:
            load_dotenv(dotenv_path=env_path, override=True)
        else:
            load_dotenv(override=False)

        self.api_key = api_key or os.getenv("LLM_API_KEY", "").strip()
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")).strip()
        self.model = (model or os.getenv("LLM_MODEL", "deepseek-flash")).strip()
        self.temperature = float(temperature if temperature is not None else os.getenv("LLM_TEMPERATURE", "0.2"))
        # Ensure reasoning models retain ample token budget for full pytest modules after reasoning
        self.max_tokens = max(int(max_tokens if max_tokens is not None else os.getenv("LLM_MAX_TOKENS", "32768")), 32768)

        if not self.api_key:
            raise ValueError(
                "LLM_API_KEY is not configured. Please copy .env.example to .env and set LLM_API_KEY, LLM_BASE_URL, and LLM_MODEL."
            )

        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            http_client=httpx.Client(trust_env=False, timeout=180.0),
        )
        self.tracker = TokenBudgetTracker()

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: Optional[float] = None,
        max_retries: int = 3,
    ) -> TupleResult:
        temp = self.temperature if temperature is None else temperature
        last_err: Optional[Exception] = None
        for attempt in range(1, max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temp,
                    max_tokens=self.max_tokens,
                )
                dt = time.perf_counter() - t0
                usage = getattr(resp, "usage", None)
                pt = int(getattr(usage, "prompt_tokens", 0) or 0)
                ct = int(getattr(usage, "completion_tokens", 0) or 0)
                details = getattr(usage, "completion_tokens_details", None)
                rt = int(getattr(details, "reasoning_tokens", 0) or 0)
                tt = int(getattr(usage, "total_tokens", pt + ct) or (pt + ct))
                stats = LLMCallStats(
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    reasoning_tokens=rt,
                    total_tokens=tt,
                    latency_seconds=round(dt, 3),
                    model=self.model,
                )
                self.tracker.calls.append(stats)
                content = resp.choices[0].message.content or ""
                return TupleResult(content=content, stats=stats)
            except Exception as exc:
                last_err = exc
                if attempt < max_retries:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"LLM API call failed after {max_retries} attempts: {last_err}")


@dataclass
class TupleResult:
    content: str
    stats: LLMCallStats
