"""Lightweight tracing: a @trace decorator that records spans to artifacts/traces.jsonl.

This is a deliberately tiny stand-in so the observability seam exists from day one.
Phase 4 swaps the body of `_emit` for Langfuse / Arize Phoenix without touching
any call sites.
"""
from __future__ import annotations

import functools
import json
import time
from datetime import datetime, timezone

from aegis.config import ARTIFACTS_DIR

_TRACE_FILE = ARTIFACTS_DIR / "traces.jsonl"


def _emit(span: dict) -> None:
    with _TRACE_FILE.open("a") as f:
        f.write(json.dumps(span) + "\n")


def trace(name: str):
    """Decorator recording name, latency, ok/error for each span."""

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            span = {
                "name": name,
                "ts": datetime.now(timezone.utc).isoformat(),
                "ok": True,
            }
            try:
                return fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - record then re-raise
                span["ok"] = False
                span["error"] = repr(exc)
                raise
            finally:
                span["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
                _emit(span)

        return wrapper

    return decorator
