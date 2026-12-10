"""Quality gate: categorization accuracy on the committed golden set must not regress.

Runs offline (rules only), so it is free and deterministic in CI. LLM-path evals that
need API keys stay in `aegis.eval.run_metrics` and run on demand.
"""
from aegis.eval import run_eval


def test_offline_categorization_meets_threshold():
    acc = run_eval.run(run_eval.GOLDEN, run_eval.THRESHOLD)
    assert acc >= run_eval.THRESHOLD, f"accuracy {acc:.1%} below gate {run_eval.THRESHOLD:.0%}"
