"""Deterministic guardrails for the finance crew.

LLMs are unreliable at arithmetic (the notifier once reported a $4.99 total when
the real figure was $14.99). The trusted source of truth is the deterministic
Phase-1 detectors run over the shared `analysis` layer (the same live Sophtron
data the agents' tools use) — so we compute the canonical savings total from them
and require the agent's message to state exactly that number, retrying with
feedback until it does.

INVARIANT (see crew/config/tasks.yaml `review_findings`): the deterministic detector
output is the single authority for the savings total. The risk_critic may only remove
invented/unsupported claims — it must never drop or alter an evidence-backed finding.
Because findings originate from the deterministic detectors (not LLM invention), the
vetted set the notifier summarizes equals the full detector set, so this canonical
total (a full 90-day scan) matches what the notifier is asked to report. If you ever
let the critic legitimately change the finding set, switch this to sum the *vetted*
findings instead (Option B), or this guardrail will override that vetting.
"""
from typing import Any, Tuple

from aegis import analysis


def canonical_savings_total() -> float:
    """Ground-truth monthly savings = sum of the detectors' monthly_impact (live data)."""
    return analysis.scan_leaks(90)["total_monthly_impact"]


def savings_total_guardrail(output) -> Tuple[bool, Any]:
    """Validate that the notifier's message states the correct total.

    Returns (True, text) on success, or (False, feedback) to trigger a retry.
    CrewAI feeds the failure message back to the agent for the next attempt.
    """
    text = getattr(output, "raw", None) or str(output)
    expected = f"{canonical_savings_total():.2f}"

    if expected in text:
        return (True, text)

    return (
        False,
        (
            f"The total potential monthly savings is WRONG. It must be stated "
            f"exactly as ${expected} (the sum of the monthly impact of the vetted "
            f"findings). Rewrite the summary so it ends with the correct total of "
            f"${expected}, and do not include any other total figure."
        ),
    )
