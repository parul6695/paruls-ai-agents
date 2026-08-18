"""Deliver notifications. Console always; Pushover if configured."""
from __future__ import annotations

import os

from aegis.observability.tracing import trace


@trace("notify.send")
def notify(title: str, message: str) -> None:
    print("\n" + "=" * 60)
    print(f"🔔 {title}")
    print("=" * 60)
    print(message)
    print("=" * 60 + "\n")

    user = os.getenv("PUSHOVER_USER")
    token = os.getenv("PUSHOVER_TOKEN")
    if user and token:
        _send_pushover(user, token, title, message)


def _send_pushover(user: str, token: str, title: str, message: str) -> None:
    import urllib.parse
    import urllib.request

    data = urllib.parse.urlencode(
        {"token": token, "user": user, "title": title, "message": message}
    ).encode()
    try:
        urllib.request.urlopen(
            urllib.request.Request("https://api.pushover.net/1/messages.json", data=data),
            timeout=10,
        )
    except Exception as exc:  # noqa: BLE001 - notification is best-effort
        print(f"[notify] Pushover failed (non-fatal): {exc}")
