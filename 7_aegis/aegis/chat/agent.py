"""Streaming, function-calling chat agent for Aegis.

The model answers money questions using tools only — semantic transaction search
(Chroma RAG), spending summaries, the leak detectors, and account balances/due dates.
Tool calls are resolved first (shown as status), then the final answer is streamed.
"""
from __future__ import annotations

import json
import logging

from aegis.llm import chat_completion
from aegis import analysis
from aegis.config import SMART_MODEL, get_client
from aegis.observability.cost import log_llm_call
from aegis.rag import chroma_store
from aegis.safety import UNTRUSTED_NOTE, sanitize

for _n in ("httpx", "openai"):
    logging.getLogger(_n).setLevel(logging.WARNING)

INDEX_DAYS = 90

SYSTEM = (
    "You are Aegis, a personal-finance guardian. Answer ONLY from the tools — never invent "
    "balances, dates, merchants, or dollar amounts. Pick tools by intent:\n"
    "- category TOTALS ('how much on restaurants/groceries', 'where does my money go') -> "
    "spending_summary, then read the matching category from by_category. Our categories are: "
    "Groceries, Dining (restaurants/cafes/coffee), Transport, Travel, Subscription, "
    "Entertainment, Fitness, Shopping, Utilities, Other.\n"
    "- a SPECIFIC merchant or 'did I get charged by X?' -> search_transactions\n"
    "- duplicates, price hikes, wasted money -> scan_for_leaks\n"
    "- balances, what's owed, due dates, 'should I pay?' -> list_accounts\n"
    "Default every window to 90 days unless the user gives a different period. Remember a "
    "NEGATIVE credit-card balance is a credit (nothing owed). Be concise and concrete, cite the "
    "numbers you got from tools, and end with a short actionable takeaway. "
    "If a result's data_source is 'sample', say the figures are demo data. " + UNTRUSTED_NOTE
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_transactions",
            "description": "Semantic search over the user's transactions. Best for a specific merchant, "
                           "theme, or 'did I get charged by X?'. Returns matching transactions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to look for, e.g. 'coffee shops' or 'Netflix'"},
                    "k": {"type": "integer", "description": "How many results (default 6)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "spending_summary",
            "description": "Total spend and a COMPLETE by-category breakdown over the last N days "
                           "(default 90). Use this for any 'how much did I spend on <category>' or "
                           "'where does my money go' question — it's the full total, not a sample.",
            "parameters": {"type": "object", "properties": {"days": {"type": "integer", "description": "Window in days (default 90)"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_for_leaks",
            "description": "Deterministic detectors: duplicate charges and subscription price hikes, with $ "
                           "impact, over the last N days (default 90 — use 90 unless the user asks otherwise).",
            "parameters": {"type": "object", "properties": {"days": {"type": "integer", "description": "Window in days (default 90)"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_accounts",
            "description": "Linked accounts with balance, amount_owed, due date, and days until due.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def ensure_index() -> int:
    """Build the Chroma index from the current window if it isn't there yet."""
    if chroma_store.is_built():
        return -1
    return chroma_store.build_store(analysis.get_transactions(INDEX_DAYS))


def prewarm() -> None:
    """Pull + categorize + index once, so the first chat question is fast."""
    analysis.get_transactions(INDEX_DAYS)
    ensure_index()


def _search_transactions(args: dict) -> str:
    """Semantic search over transactions, returned as readable JSON rows.

    Each Chroma hit is {"text", "meta", "distance"}. We keep the meta fields
    (date, description, amount, category) and attach a 'similarity' score, which
    is friendlier than a raw distance (higher = closer; ~1.0 is a great match).
    """
    ensure_index()

    query_text = str(args.get("query", ""))
    # Default to 6 results; the `or 6` also guards against the model sending k=0/None.
    k = int(args.get("k", 6) or 6)
    hits = chroma_store.query(query_text, k)

    rows: list[dict] = []
    for hit in hits:
        row = dict(hit["meta"])  # date, description, amount, category
        row["similarity"] = round(1 - hit["distance"], 3)  # distance -> similarity
        rows.append(row)

    return json.dumps(rows, indent=2)


def _dispatch(name: str, args: dict) -> str:
    """Run a tool; its output is sanitized before it enters the model's context."""
    return json.dumps(sanitize(json.loads(_dispatch_raw(name, args))), indent=2)


def _dispatch_raw(name: str, args: dict) -> str:
    if name == "search_transactions":
        return _search_transactions(args)

    if name == "spending_summary":
        days = int(args.get("days", 90) or 90)
        summary = analysis.spending_summary(days)
        return json.dumps(summary, indent=2)

    if name == "scan_for_leaks":
        days = int(args.get("days", 90) or 90)
        leaks = analysis.scan_leaks(days)
        return json.dumps(leaks, indent=2)

    if name == "list_accounts":
        view = analysis.accounts_view()
        if not view:
            view = {"note": "no linked accounts; using sample data"}
        return json.dumps(view, indent=2, default=str)

    return json.dumps({"error": f"unknown tool {name}"})


def _short(args: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in args.items()) if args else ""


def respond(message: str, history: list[dict]):
    """Gradio ChatInterface generator (type='messages'). Yields progressive text."""
    client = get_client()
    if client is None:
        yield "No OpenAI client configured — set OPENAI_API_KEY in your .env."
        return

    messages: list[dict] = [{"role": "system", "content": SYSTEM}]
    for h in history or []:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": message})

    status: list[str] = []
    for _ in range(6):
        resp = chat_completion(client, 
            model=SMART_MODEL, temperature=0.2, messages=messages, tools=TOOLS,
        )
        log_llm_call("chat.route", SMART_MODEL, resp.usage)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            break
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls
                ],
            }
        )
        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            status.append(f"🔧 {tc.function.name}({_short(args)})")
            yield "\n".join(status)
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": _dispatch(tc.function.name, args)})

    prefix = ("\n".join(status) + "\n\n") if status else ""
    stream = chat_completion(client, 
        model=SMART_MODEL, temperature=0.3, messages=messages, stream=True,
    )
    acc = ""
    for chunk in stream:
        delta = chunk.choices[0].delta.content or "" if chunk.choices else ""
        if delta:
            acc += delta
            yield prefix + acc
