"""Frontier model bake-off — compare LLMs on the transaction-categorizer task.

For each model we run the SAME golden set and report accuracy, average latency,
total tokens, and an estimated cost. This is the "weigh up the leading models and
pick the best one for a task" skill — a concrete cost-vs-accuracy comparison.

Uses your OPENAI_API_KEY and OpenAI models. To compare more, just add model names
to MODELS below (or set AEGIS_FRONTIER_MODELS="gpt-4o-mini,gpt-4o").

Per-token prices are pulled live from OpenRouter's public price list (no key needed);
if that can't be reached we fall back to the small built-in table.

    uv run python -m aegis.eval.frontier_bakeoff
    uv run python -m aegis.eval.frontier_bakeoff private/golden_real.jsonl
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from aegis.llm import chat_completion
from aegis.config import get_client  # noqa: E402
from aegis.models import CATEGORIES  # noqa: E402

GOLDEN = Path(__file__).with_name("golden_dataset.jsonl")

# The models to compare. Add any OpenAI model your key can access.
MODELS = ["gpt-4o-mini", "gpt-4o"]

# USD per 1M tokens (input, output). Only used when live pricing can't be fetched.
# Update from https://openai.com/api/pricing if needed.
FALLBACK_PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.0),
}

_SYSTEM = (
    "You are a bank-transaction classifier. Respond with EXACTLY one category word "
    "and nothing else. Categories: " + ", ".join(CATEGORIES)
)


def _models() -> list[str]:
    env = os.getenv("AEGIS_FRONTIER_MODELS")
    return [m.strip() for m in env.split(",") if m.strip()] if env else MODELS


def _live_prices() -> dict[str, tuple[float, float]]:
    """Per-token (input, output) USD prices from OpenRouter's public model list.

    Keyed by plain OpenAI model name (e.g. 'gpt-4o'). Returns {} on any error, so the
    caller quietly falls back to FALLBACK_PRICES.
    """
    url = "https://openrouter.ai/api/v1/models"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "aegis-bakeoff"})
        with urllib.request.urlopen(req, timeout=15) as r:
            models = json.loads(r.read().decode())["data"]
    except Exception:
        return {}

    prices: dict[str, tuple[float, float]] = {}
    for m in models:
        slug = m.get("id", "")  # e.g. "openai/gpt-4o"
        if not slug.startswith("openai/"):
            continue
        name = slug.split("/", 1)[1]  # -> "gpt-4o"
        pricing = m.get("pricing") or {}
        try:
            prices[name] = (float(pricing["prompt"]), float(pricing["completion"]))
        except (KeyError, TypeError, ValueError):
            continue
    return prices


def _cost(model: str, in_tokens: int, out_tokens: int, live: dict) -> float | None:
    """Estimated USD cost for one model's run. Prefers live per-token pricing."""
    if model in live:
        price_in, price_out = live[model]  # already per-token
        return in_tokens * price_in + out_tokens * price_out
    if model in FALLBACK_PRICES:
        price_in, price_out = FALLBACK_PRICES[model]  # per 1M tokens
        return in_tokens / 1e6 * price_in + out_tokens / 1e6 * price_out
    return None


def _parse_category(text: str) -> str:
    """Coerce the model's reply to one of our categories."""
    t = (text or "").strip()
    for c in CATEGORIES:  # exact match first
        if t.lower() == c.lower():
            return c
    for c in CATEGORIES:  # then a substring match
        if c.lower() in t.lower():
            return c
    return "Other"


def _classify(client, model: str, description: str) -> tuple[str, int, int]:
    """Ask the model for one category. Returns (category, input_tokens, output_tokens)."""
    resp = chat_completion(client, 
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": description},
        ],
    )
    category = _parse_category(resp.choices[0].message.content)
    usage = resp.usage
    return category, usage.prompt_tokens, usage.completion_tokens


def _score_model(client, model: str, golden: list[dict], live: dict) -> dict | None:
    """Run one model over the whole golden set. Returns metrics, or None if unavailable."""
    correct = in_tokens = out_tokens = 0
    start = time.perf_counter()
    for row in golden:
        try:
            category, pt, ct = _classify(client, model, row["description"])
        except Exception as e:  # e.g. the account can't access this model — skip it
            print(f"  skipped {model} ({type(e).__name__}: {str(e)[:80]})")
            return None
        correct += category == row["expected_category"]
        in_tokens += pt
        out_tokens += ct

    elapsed = time.perf_counter() - start
    return {
        "model": model,
        "accuracy": correct / len(golden),
        "avg_latency_ms": elapsed / len(golden) * 1000,
        "tokens": in_tokens + out_tokens,
        "est_cost_usd": _cost(model, in_tokens, out_tokens, live),
    }


def _print_table(results: list[dict]) -> None:
    results.sort(key=lambda r: r["accuracy"], reverse=True)
    print(f"\n{'model':<20}{'acc':>7}{'avg ms':>9}{'tokens':>9}{'~cost':>12}")
    print("-" * 57)
    for r in results:
        cost = f"${r['est_cost_usd']:.5f}" if r["est_cost_usd"] is not None else "n/a"
        print(f"{r['model']:<20}{r['accuracy']:>6.0%}{r['avg_latency_ms']:>8.0f}ms"
              f"{r['tokens']:>9}{cost:>12}")
    print("-" * 57)
    best = results[0]
    print(f"\nBest accuracy: {best['model']} ({best['accuracy']:.0%}). "
          f"The cost-vs-accuracy tradeoff is the selection story.")


def run(golden_path: Path = GOLDEN) -> list[dict]:
    client = get_client()
    if client is None:
        print("No OpenAI client — set OPENAI_API_KEY in your .env.")
        return []

    golden = [json.loads(line) for line in golden_path.read_text().splitlines() if line.strip()]
    models = _models()
    live = _live_prices()
    price_source = "live (OpenRouter)" if live else "built-in fallback table"
    print(f"Bake-off on {len(golden)} examples | models: {', '.join(models)} "
          f"| prices: {price_source}\n")

    results = []
    for model in models:
        result = _score_model(client, model, golden, live)
        if result is not None:
            results.append(result)

    if results:
        _print_table(results)
    return results


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else GOLDEN
    run(path)
