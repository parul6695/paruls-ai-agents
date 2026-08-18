"""Pull statements straight from Sophtron (no files) -> analyze before you pay.

Model-2 path: uses your SOPHTRON_USER_ID / SOPHTRON_ACCESS_KEY to pull linked
accounts and recent transactions, then runs the same Aegis pipeline
(redact -> normalize -> categorize -> real-data eval -> leak scan) and prints a
per-card "balance / due date / spend / leaks" summary.

Usage:
    python scripts/run_sophtron.py                 # credit cards, last 90 days
    python scripts/run_sophtron.py --days 60 --all # every account
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aegis.config import has_sophtron  # noqa: E402
from aegis.ingestion.categorizer import categorize  # noqa: E402
from aegis.models import CATEGORIES  # noqa: E402
from aegis.monitor.leaks import find_leaks, summarize  # noqa: E402
from aegis.notify.notifier import notify  # noqa: E402
from aegis.sources.redact import contains_pii  # noqa: E402
from aegis.sources.sophtron_source import SophtronSource, list_accounts  # noqa: E402

# Sophtron's (mixed) category vocabulary -> our taxonomy, for a *fair* eval.
# Only 1:1 mappings are scored; ambiguous buckets (and "Travel", which we have no
# equivalent for) are set to None so we don't force a guaranteed mismatch.
_MAP = {
    "food & drink": "Dining", "restaurants": "Dining", "dining": "Dining",
    "groceries": "Groceries", "supermarkets": "Groceries", "grocery": "Groceries",
    "gas": "Transport", "gasoline": "Transport", "automotive": "Transport",
    "shopping": "Shopping", "merchandise": "Shopping",
    "entertainment": "Entertainment",
    "bills & utilities": "Utilities", "utilities": "Utilities",
    "travel": "Travel",
    "services": None, "payments and credits": None,
    "payment": None, "health & wellness": None,
}


def _dedupe_cards(accts: list[dict], include_all: bool) -> list[dict]:
    """Two links of the same card show up twice; keep the freshest per name."""
    seen: dict[str, dict] = {}
    for a in accts:
        if not include_all and a.get("type") != "Credit_Card":
            continue
        key = f"{a.get('name')}|{a.get('type')}"
        cur = seen.get(key)
        if cur is None or str(a.get("last_updated") or "") > str(cur.get("last_updated") or ""):
            seen[key] = a
    return list(seen.values())


def main() -> None:
    ap = argparse.ArgumentParser(description="Pull + analyze statements from Sophtron.")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--all", action="store_true", help="Include all accounts, not just credit cards.")
    args = ap.parse_args()

    if not has_sophtron():
        print("Set SOPHTRON_USER_ID / SOPHTRON_ACCESS_KEY in .env first.")
        return

    accts = _dedupe_cards(list_accounts(), args.all)
    if not accts:
        print("No accounts found. Link an institution via Sophtron's widget first.")
        return
    print(f"Analyzing {len(accts)} account(s):")
    for a in accts:
        print(f"  - {a['name']} ({a['type']}) balance={a['balance']} due={a['due_date']}")

    ids = [a["account_id"] for a in accts]
    print(f"\nPulling last {args.days} days of transactions ...")
    txns = SophtronSource(account_ids=ids, days=args.days).load()
    print(f"  -> {len(txns)} transactions")
    print(f"  PII check: {sum(contains_pii(t.description) for t in txns)} descriptions with raw numbers (should be 0)")

    print("Categorizing ...")
    categorize(txns)

    scored = [(t, _MAP.get((t.source_category or '').strip().lower())) for t in txns]
    scored = [(t, gt) for t, gt in scored if gt in CATEGORIES]
    if scored:
        correct = sum(1 for t, gt in scored if t.category == gt)
        print(f"\nCategorizer accuracy vs Sophtron labels: {correct}/{len(scored)} = {correct/len(scored):.0%}")

    print("\nScanning for money leaks ...")
    findings = find_leaks(txns)

    total_spend = sum(t.amount for t in txns if t.amount > 0)
    print("\n" + "=" * 60)
    print("BEFORE YOU PAY — summary")
    print("=" * 60)
    for a in accts:
        print(f"  {a['name']:<20} balance={a['balance']}  due={a['due_date']}")
    print(f"  Spend analyzed: ${total_spend:,.2f} over {len(txns)} transactions")
    print("=" * 60)

    notify("Aegis — Sophtron analysis", summarize(findings))


if __name__ == "__main__":
    main()
