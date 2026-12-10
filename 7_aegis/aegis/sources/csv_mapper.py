"""Map arbitrary CSV headers -> Aegis Transaction fields.

Every bank exports different column names ("Trans. Date", "Posting Date",
"Merchant", "Debit"...). Instead of hand-coding one parser per bank, we:

1. Try a deterministic alias table (fast, free, offline).
2. Fall back to an LLM for anything unresolved — the model reads the headers +
   a couple sample rows and returns the mapping as JSON.

This is the "AI-assisted schema mapping" pattern: cheap for the common case,
LLM-powered for the long tail.
"""
from __future__ import annotations

import json

from aegis.llm import chat_completion
from aegis.observability.cost import log_llm_call

# our_field -> candidate source headers (lowercased, matched by substring)
_ALIASES: dict[str, list[str]] = {
    "date": ["trans. date", "transaction date", "posted date", "post date", "date"],
    "description": ["description", "merchant", "payee", "name", "details", "memo"],
    "amount": ["amount", "debit", "charge", "value", "transaction amount"],
    "source_category": ["category", "type"],
}

_REQUIRED = ("date", "description", "amount")


def _alias_map(headers: list[str]) -> dict[str, str | None]:
    lowered = {h.lower().strip(): h for h in headers}
    mapping: dict[str, str | None] = {}
    for field, candidates in _ALIASES.items():
        match = None
        for cand in candidates:
            for low, original in lowered.items():
                if cand == low or cand in low:
                    match = original
                    break
            if match:
                break
        mapping[field] = match
    return mapping


def map_columns(headers: list[str], sample_rows: list[dict] | None = None) -> dict[str, str | None]:
    """Return {our_field: source_header_or_None}."""
    mapping = _alias_map(headers)
    if all(mapping.get(f) for f in _REQUIRED):
        return mapping

    client = get_client_safe()
    if client is None:
        return mapping  # best-effort; caller validates required fields

    llm = _llm_map(client, headers, sample_rows or [])
    # LLM only fills the gaps the alias table missed.
    for field in _ALIASES:
        if not mapping.get(field) and llm.get(field) in headers:
            mapping[field] = llm[field]
    return mapping


def get_client_safe():
    from aegis.config import get_client

    return get_client()


def _llm_map(client, headers: list[str], sample_rows: list[dict]) -> dict[str, str]:
    from aegis.config import CHEAP_MODEL

    preview = json.dumps(sample_rows[:3], default=str)
    resp = chat_completion(client, 
        model=CHEAP_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "Map a bank CSV's columns to a canonical schema. "
                    "Return JSON with keys date, description, amount, source_category. "
                    "Each value must be one of the given headers, or null if absent. "
                    "amount = the signed transaction amount column."
                ),
            },
            {
                "role": "user",
                "content": f"Headers: {headers}\nSample rows: {preview}",
            },
        ],
    )
    log_llm_call("sources.map_columns", CHEAP_MODEL, resp.usage)
    try:
        return json.loads(resp.choices[0].message.content)
    except json.JSONDecodeError:
        return {}
