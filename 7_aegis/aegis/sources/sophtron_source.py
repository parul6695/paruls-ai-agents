"""Sophtron REST ingestion — automated, multi-user-ready (Model 2).

Pulls transactions directly from the Sophtron aggregator API using your
developer credentials (`SOPHTRON_USER_ID` / `SOPHTRON_ACCESS_KEY`), so there's no
manual statement download and no files on disk. Requests are signed with
HMAC-SHA256, mirroring Sophtron's official client.

Data model: User -> UserInstitution (a linked login) -> Account -> Transactions.

This reuses the same redact + normalize pipeline as the file sources via
`ApiStatementSource`, so everything downstream (categorize, monitor, crew,
dashboard) is unchanged.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.request
from datetime import UTC, datetime, timedelta

from aegis.config import SOPHTRON_ACCESS_KEY, SOPHTRON_API_BASE, SOPHTRON_USER_ID
from aegis.models import Transaction
from aegis.observability.tracing import trace
from aegis.sources.api_source import ApiStatementSource


def _auth_code(user_id: str, access_key: str, url: str, method: str) -> str:
    """Port of Sophtron's HMAC-SHA256 signing (signs METHOD + last path segment)."""
    auth_path = url[url.rfind("/"):].lower()
    plain = f"{method.upper()}\n{auth_path}"
    key = base64.b64decode(access_key)
    sig = hmac.new(key, plain.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.b64encode(sig).decode("ascii")
    return f"FIApiAUTH:{user_id}:{sig_b64}:{auth_path}"


class SophtronClient:
    def __init__(self, base_url: str | None = None, user_id: str | None = None, access_key: str | None = None):
        self.base = (base_url or SOPHTRON_API_BASE).rstrip("/") + "/"
        self.user_id = user_id or SOPHTRON_USER_ID
        self.access_key = access_key or SOPHTRON_ACCESS_KEY
        if not (self.user_id and self.access_key):
            raise RuntimeError("Sophtron credentials missing: set SOPHTRON_USER_ID / SOPHTRON_ACCESS_KEY.")

    def _post(self, path: str, payload: dict):
        url = self.base + path
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Authorization": _auth_code(self.user_id, self.access_key, url, "POST"),
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = resp.read().decode()
        return json.loads(body) if body else None

    def get_user_institutions(self) -> list[dict]:
        return self._post("UserInstitution/GetUserInstitutionsByUser", {"UserID": self.user_id}) or []

    def get_accounts(self, user_institution_id: str) -> list[dict]:
        return self._post(
            "UserInstitution/GetUserInstitutionAccounts",
            {"UserInstitutionID": user_institution_id},
        ) or []

    def get_transactions(self, account_id: str, start: str, end: str) -> list[dict]:
        return self._post(
            "Transaction/GetTransactionsByTransactionDate",
            {"AccountID": account_id, "StartDate": start, "EndDate": end},
        ) or []


def _first(d: dict, *keys, default=None):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return default


def make_sophtron_fetch(client: SophtronClient, account_ids: list[str] | None = None, days: int = 90):
    """Return a fetch() for ApiStatementSource: transactions across the user's accounts."""
    end = datetime.now(UTC).date()
    start = end - timedelta(days=days)
    start_s, end_s = start.isoformat(), end.isoformat()

    def fetch() -> list[dict]:
        rows: list[dict] = []
        for inst in client.get_user_institutions():
            uiid = _first(inst, "UserInstitutionID", "userInstitutionID")
            if not uiid:
                continue
            for acct in client.get_accounts(uiid):
                aid = _first(acct, "AccountID", "accountID")
                if not aid or (account_ids and aid not in account_ids):
                    continue
                for t in client.get_transactions(aid, start_s, end_s):
                    amount = float(_first(t, "Amount", default=0) or 0)
                    # Purchases are DEBIT (spend, positive); payments/refunds are
                    # CREDIT — force them negative so they don't count as spend.
                    ttype = str(_first(t, "Type", default="")).upper()
                    amount = -abs(amount) if ttype == "CREDIT" else abs(amount)
                    rows.append(
                        {
                            "date": str(_first(t, "TransactionDate", "Date", "PostDate", default=""))[:10],
                            "name": _first(t, "Merchant", "Description", "Memo", default=""),
                            "amount": amount,
                            "category": _first(t, "Category"),
                        }
                    )
        return rows

    return fetch


class SophtronSource:
    """TransactionSource backed by the Sophtron API.

    `spend_is_positive` normalizes the sign convention so spending is positive.
    Verify against live data once and set accordingly (credit-card feeds vary).
    """

    def __init__(self, account_ids: list[str] | None = None, days: int = 90, spend_is_positive: bool = True):
        self.account_ids = account_ids
        self.days = days
        self.spend_is_positive = spend_is_positive

    @trace("sources.sophtron.load")
    def load(self) -> list[Transaction]:
        client = SophtronClient()
        fetch = make_sophtron_fetch(client, self.account_ids, self.days)
        return ApiStatementSource(fetch, spend_is_positive=self.spend_is_positive).load()


def list_accounts() -> list[dict]:
    """Flat list of the user's accounts with balances/due dates (for summaries/UX)."""
    client = SophtronClient()
    out: list[dict] = []
    for inst in client.get_user_institutions():
        uiid = _first(inst, "UserInstitutionID", "userInstitutionID")
        if not uiid:
            continue
        for a in client.get_accounts(uiid):
            out.append(
                {
                    "account_id": _first(a, "AccountID", "accountID"),
                    "name": _first(a, "AccountName", default="(account)"),
                    "type": _first(a, "AccountType", default=""),
                    "balance": _first(a, "Balance"),
                    "available_balance": _first(a, "AvailableBalance"),
                    "due_date": _first(a, "DueDate"),
                    "last_updated": _first(a, "LastUpdated"),
                }
            )
    return out
