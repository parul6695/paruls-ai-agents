"""Categorize transactions.

Strategy: fast rule-based first pass, LLM fallback for the unknowns. This is the
exact seam where a *fine-tuned small model* slots in later (Phase 5) to beat the
frontier model on this narrow task — a great eval story.
"""
from __future__ import annotations

import json
import os
import re

from aegis.llm import chat_completion
from aegis.config import CHEAP_MODEL, get_client
from aegis.models import CATEGORIES, Transaction
from aegis.observability.cost import log_llm_call
from aegis.observability.tracing import trace

# Keyword -> category. Cheap, deterministic, and easy to unit-test.
_RULES: dict[str, str] = {
    "whole foods": "Groceries",
    "trader joe": "Groceries",
    "uber eats": "Dining",
    "netflix": "Subscription",
    "hulu": "Subscription",
    "spotify": "Subscription",
    "amazon prime": "Subscription",
    "cloudstore": "Subscription",
    "shell": "Transport",
    "amc": "Entertainment",
    "planet fitness": "Fitness",
    # Travel: lodging, flights, and booking platforms (distinct from local Transport).
    "expedia": "Travel",
    "booking.com": "Travel",
    "airbnb": "Travel",
    "marriott": "Travel",
    "hilton": "Travel",
    "hotel": "Travel",
    "inn": "Travel",
    "airlines": "Travel",
    "air lines": "Travel",
    "delta air": "Travel",
    "united air": "Travel",
}


# Short keys are matched as whole words: a bare substring check let "inn" hit
# "WINN-DIXIE"/"DINNER" (-> Travel) and "shell" hit "SHELLFISH SHACK" (-> Transport).
# Longer keys only need a word boundary at the start, so "trader joe" still matches
# "TRADER JOES" and "cloudstore" matches "CLOUDSTORE.COM".
_WHOLE_WORD = {"inn", "amc", "shell", "hotel", "hulu"}
_RULE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(rf"\b{re.escape(k)}\b" if k in _WHOLE_WORD else rf"\b{re.escape(k)}"), cat)
    for k, cat in _RULES.items()
]


def _rule_category(description: str) -> str | None:
    d = description.lower()
    for pattern, cat in _RULE_PATTERNS:
        if pattern.search(d):
            return cat
    return None


def _load_sklearn():
    """Optional: the feedback-retrained classical model, if enabled + available.

    Set AEGIS_USE_SKLEARN=1 to route the non-rule path through it (closing the
    feedback loop: corrections -> retrain -> used here) instead of the LLM.
    """
    if not os.getenv("AEGIS_USE_SKLEARN"):
        return None
    from aegis.finetune import sklearn_model

    return sklearn_model.load() if sklearn_model.is_available() else None


@trace("ingestion.categorize")
def categorize(transactions: list[Transaction]) -> list[Transaction]:
    client = get_client()
    sk = _load_sklearn()
    for t in transactions:
        cat = _rule_category(t.description)
        if cat is None:
            if sk is not None:
                cat = str(sk.predict([t.description])[0])
            elif client is not None:
                cat = _llm_category(client, t.description)
        t.category = cat or "Other"
    return transactions


def _llm_category(client, description: str) -> str:
    from aegis.config import FT_MODEL

    # If a fine-tuned model is configured, it was trained to emit the bare category.
    if FT_MODEL:
        resp = chat_completion(client, 
            model=FT_MODEL,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a bank transaction classifier. Respond with exactly "
                        "one category and nothing else. Categories: "
                        + ", ".join(CATEGORIES)
                    ),
                },
                {"role": "user", "content": description},
            ],
        )
        log_llm_call("ingestion.categorize", FT_MODEL, resp.usage)
        cat = resp.choices[0].message.content.strip()
        return cat if cat in CATEGORIES else "Other"

    resp = chat_completion(client, 
        model=CHEAP_MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "Classify the bank transaction into exactly one category. "
                    f"Respond as JSON {{\"category\": ...}}. Categories: {CATEGORIES}"
                ),
            },
            {"role": "user", "content": description},
        ],
        response_format={"type": "json_object"},
    )
    log_llm_call("ingestion.categorize", CHEAP_MODEL, resp.usage)
    try:
        cat = json.loads(resp.choices[0].message.content)["category"]
        return cat if cat in CATEGORIES else "Other"
    except (json.JSONDecodeError, KeyError):
        return "Other"
