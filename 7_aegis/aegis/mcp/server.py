"""Aegis MCP server — exposes live finance data + detectors as MCP tools.

Run standalone (stdio):
    uv run python -m aegis.mcp.server

Tools:
    list_accounts        -> live balances, due dates, days-until-due
    spending_summary     -> total spend + by-category breakdown for a window
    scan_for_leaks       -> deterministic findings (duplicates, price hikes)
    get_transactions     -> recent categorized transactions (for grounding)

All logic lives in `aegis.analysis` (shared with the chat agent); this module is a
thin MCP wrapper. Data comes from Sophtron when credentials are present, else the
bundled sample so the server always runs.
"""
from __future__ import annotations

import json
import logging

from mcp.server.fastmcp import FastMCP

from aegis import analysis
from aegis.analysis import DEFAULT_DAYS

# Keep stdio clean: silence per-call HTTP + framework chatter (it's not the agent's output).
for _n in ("httpx", "openai", "mcp", "mcp.server.lowlevel.server"):
    logging.getLogger(_n).setLevel(logging.WARNING)

mcp = FastMCP("aegis-finance")


@mcp.tool()
def list_accounts() -> str:
    """List the user's linked accounts with balance, amount owed, due date, and days until due.
    Note: for credit cards a NEGATIVE balance is a credit (nothing is owed). Use `amount_owed`
    (never below 0) to decide what to pay; a negative `days_until_due` means the date has passed."""
    view = analysis.accounts_view()
    if not view:
        return json.dumps({"note": "No linked accounts (aggregator creds absent); other tools use sample data."})
    return json.dumps(view, indent=2, default=str)


@mcp.tool()
def spending_summary(days: int = DEFAULT_DAYS) -> str:
    """Total spend and a by-category breakdown over the last `days` days.
    Credits/refunds (negative amounts) are excluded from spend."""
    return json.dumps(analysis.spending_summary(days), indent=2)


@mcp.tool()
def scan_for_leaks(days: int = DEFAULT_DAYS) -> str:
    """Run deterministic detectors (duplicate charges, subscription price hikes) over
    the last `days` days. Returns findings with title, detail, and monthly_impact.
    These are grounded facts — prefer them over guessing."""
    return json.dumps(analysis.scan_leaks(days), indent=2)


@mcp.tool()
def get_transactions(days: int = DEFAULT_DAYS, category: str = "", limit: int = 20) -> str:
    """Recent categorized transactions, optionally filtered by category (e.g. 'Dining').
    Use to verify or ground a claim before stating it. Returns up to `limit` rows."""
    txns = analysis.get_transactions(days)
    if category:
        txns = [t for t in txns if (t.category or "").lower() == category.lower()]
    rows = [{"date": t.date, "description": t.description, "amount": t.amount, "category": t.category} for t in txns[:limit]]
    return json.dumps(rows, indent=2)


def main() -> None:
    """Console-script entry point (see [project.scripts] in pyproject.toml).

    Lets anyone launch the server with `uvx aegis-finance-mcp` after installing, in
    addition to `python -m aegis.mcp.server`.
    """
    mcp.run()


if __name__ == "__main__":
    main()
