"""Shared finance-analysis service layer.

One place that loads accounts + transactions (live Sophtron, or the bundled sample
when no creds), categorizes, and runs the detectors — with in-process caching so the
slow LLM categorizer runs once per window. Both the MCP server (`aegis.mcp.server`)
and the chat agent (`aegis.chat`) call these, so behavior is identical everywhere.
"""
from __future__ import annotations

from datetime import UTC, datetime

from aegis.config import SAMPLE_STATEMENT, STATEMENTS_DIR, has_sophtron
from aegis.ingestion.categorizer import categorize
from aegis.models import Transaction
from aegis.monitor.leaks import find_leaks

# Single source of truth for the analysis window, so every tool/caller agrees.
DEFAULT_DAYS = 90

_TXN_CACHE: dict[int, list[Transaction]] = {}
_ACCT_CACHE: list[dict] | None = None


def get_accounts() -> list[dict]:
    """Linked accounts (deduped), or [] when no aggregator creds are configured."""
    global _ACCT_CACHE
    if _ACCT_CACHE is not None:
        return _ACCT_CACHE
    if has_sophtron():
        from aegis.sources.sophtron_source import list_accounts

        # Dedup by the STABLE account number (a card linked under multiple logins
        # keeps the same number even if its display name differs between syncs),
        # falling back to name only when no number is available. Keep the freshest
        # link. This prevents the same physical card being pulled twice -> the
        # "every transaction shows up twice" bug.
        seen: dict[str, dict] = {}
        for a in list_accounts():
            ident = a.get("account_number") or a.get("name")
            key = f"{ident}|{a.get('type', '')}"
            if key not in seen or str(a.get("last_updated") or "") > str(seen[key].get("last_updated") or ""):
                seen[key] = a
        _ACCT_CACHE = list(seen.values())
    else:
        _ACCT_CACHE = []
    return _ACCT_CACHE


def statement_files() -> list:
    """The user's exported statements (CSV/PDF) in STATEMENTS_DIR, oldest name first."""
    if not STATEMENTS_DIR.is_dir():
        return []
    return sorted(p for p in STATEMENTS_DIR.iterdir() if p.suffix.lower() in (".csv", ".pdf"))


def data_source() -> str:
    """Where transactions come from: 'aggregator' > 'statements' > 'sample'.

    Surfaced in tool output so the assistant never presents sample data as yours.
    """
    if has_sophtron():
        return "aggregator"
    if statement_files():
        return "statements"
    return "sample"


def _dedupe(txns: list[tuple[int, Transaction]]) -> list[Transaction]:
    """Drop rows that appear in more than one statement file (overlapping exports).

    Same-file repeats are kept: a genuine double charge inside one statement is exactly
    what the duplicate-charge detector must still see.
    """
    first_file: dict[tuple, int] = {}
    out = []
    for fidx, t in txns:
        key = (t.date, t.description, t.amount)
        owner = first_file.setdefault(key, fidx)
        if owner == fidx:
            out.append(t)
    return out


def get_transactions(days: int = DEFAULT_DAYS) -> list[Transaction]:
    """Categorized transactions for the window (aggregator > your statements > sample). Cached.

    Note: `days` filters the aggregator pull; statement files and the sample are returned
    whole (exports already cover a fixed period).
    """
    if days in _TXN_CACHE:
        return _TXN_CACHE[days]
    src = data_source()
    if src == "aggregator":
        from aegis.sources.sophtron_source import SophtronSource

        ids = [a["account_id"] for a in get_accounts() if a.get("type") == "Credit_Card"]
        txns = SophtronSource(account_ids=ids or None, days=days).load()
    else:
        from aegis.sources import load_source

        if src == "statements":
            tagged = [(i, t) for i, f in enumerate(statement_files()) for t in load_source(f).load()]
            txns = _dedupe(tagged)
        else:
            txns = load_source(SAMPLE_STATEMENT).load()
    categorize(txns)
    _TXN_CACHE[days] = txns
    return txns


def days_until(due: str | None) -> int | None:
    if not due:
        return None
    try:
        d = datetime.fromisoformat(due.replace("Z", "+00:00")).date()
        return (d - datetime.now(UTC).date()).days
    except ValueError:
        return None


def balance_status(balance, acct_type: str) -> tuple[float, str]:
    """Credit card: positive balance = owed; negative = credit (issuer owes you)."""
    b = float(balance or 0)
    if "credit" in (acct_type or "").lower():
        if b < 0:
            return 0.0, f"credit balance of ${abs(b):.2f} (nothing owed; you're in credit)"
        return b, f"${b:.2f} owed"
    return b, f"${b:.2f} balance"


def accounts_view() -> list[dict]:
    """Accounts enriched with amount_owed, status, and days_until_due."""
    out = []
    for a in get_accounts():
        owed, status = balance_status(a.get("balance"), a.get("type", ""))
        out.append(
            {
                "name": a["name"],
                "type": a["type"],
                "balance": a.get("balance"),
                "amount_owed": round(owed, 2),
                "status": status,
                "due_date": (a["due_date"] or "")[:10] if a.get("due_date") else None,
                "days_until_due": days_until(a.get("due_date")),
            }
        )
    return out


def spending_summary(days: int = DEFAULT_DAYS) -> dict:
    txns = get_transactions(days)
    by_cat: dict[str, float] = {}
    total = 0.0
    for t in txns:
        if t.amount > 0:
            by_cat[t.category or "Other"] = by_cat.get(t.category or "Other", 0.0) + t.amount
            total += t.amount
    ranked = dict(sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True))
    return {
        "data_source": data_source(),
        "window_days": days,
        "transactions": len(txns),
        "total_spend": round(total, 2),
        "by_category": {k: round(v, 2) for k, v in ranked.items()},
    }


def scan_leaks(days: int = DEFAULT_DAYS) -> dict:
    findings = find_leaks(get_transactions(days))
    return {
        "data_source": data_source(),
        "findings": [f.model_dump() for f in findings],
        "total_monthly_impact": round(sum(f.monthly_impact for f in findings), 2),
    }


def reset_cache() -> None:
    """Force the next call to re-pull (e.g. after new data lands)."""
    global _ACCT_CACHE
    _ACCT_CACHE = None
    _TXN_CACHE.clear()
