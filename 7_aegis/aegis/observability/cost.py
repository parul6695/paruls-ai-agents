"""Cost & token accounting for LLM calls -> artifacts/llm_calls.jsonl.

Every LLM/embedding call logs its model, token usage, and computed USD cost. This
is the raw material for the ROI and cost-per-run metrics on the dashboard, and for
the "how do you measure ROI on an AI initiative?" interview answer.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from aegis.config import ARTIFACTS_DIR

_LLM_CALLS_FILE = ARTIFACTS_DIR / "llm_calls.jsonl"

# USD per 1,000,000 tokens (input, output). Update as provider pricing changes.
PRICING: dict[str, dict[str, float]] = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "text-embedding-3-small": {"input": 0.02, "output": 0.0},
}


def price(model: str, prompt_tokens: int, completion_tokens: int = 0) -> float:
    rates = PRICING.get(model, {"input": 0.0, "output": 0.0})
    return round(
        (prompt_tokens * rates["input"] + completion_tokens * rates["output"]) / 1_000_000,
        6,
    )


def log_llm_call(name: str, model: str, usage) -> float:
    """Record one LLM call's tokens + cost. `usage` is an OpenAI `response.usage`."""
    prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion = int(getattr(usage, "completion_tokens", 0) or 0)
    cost = price(model, prompt, completion)
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "model": model,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cost_usd": cost,
    }
    with _LLM_CALLS_FILE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return cost


def read_llm_calls() -> list[dict]:
    if not _LLM_CALLS_FILE.exists():
        return []
    return [json.loads(line) for line in _LLM_CALLS_FILE.read_text().splitlines() if line.strip()]


def total_spend() -> float:
    return round(sum(c["cost_usd"] for c in read_llm_calls()), 6)
