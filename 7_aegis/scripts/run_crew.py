"""Phase 4 entry point: run the CrewAI finance crew.

Run from inside 7_aegis (its own uv project):
    cd 7_aegis && uv run python scripts/run_crew.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aegis.crew.finance_crew import FinanceCrew  # noqa: E402


def main() -> None:
    result = FinanceCrew().crew().kickoff(inputs={})
    print("\n" + "=" * 60)
    print("FINAL CREW OUTPUT")
    print("=" * 60)
    print(result.raw)


if __name__ == "__main__":
    main()
