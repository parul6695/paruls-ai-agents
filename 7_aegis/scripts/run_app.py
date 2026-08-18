"""Launch the unified Aegis app — Chat + Observability + Review in one UI.

Pre-warms the data + vector index (so the first chat question is fast), then serves
all three interfaces as tabs at http://127.0.0.1:7870. Use this for demos; the
per-UI launchers (run_chat / run_dashboard / run_feedback) still work standalone.

    cd 7_aegis && uv run python scripts/run_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aegis.app import CSS, THEME, build_app  # noqa: E402
from aegis.chat.agent import prewarm  # noqa: E402

if __name__ == "__main__":
    print("Warming up: pulling transactions, categorizing, building the vector index ...")
    try:
        prewarm()
        print("Ready.")
    except Exception as e:  # keep the UI up even if warmup hiccups (e.g. no network)
        print(f"Warmup skipped ({type(e).__name__}: {e}); tools will load on first use.")
    build_app().launch(server_port=7870, theme=THEME, css=CSS)
