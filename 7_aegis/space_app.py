"""Hugging Face Space entry point — public, sample-data demo of Aegis.

This is what the Space runs (`app_file: space_app.py`). It hard-strips any live
aggregator credentials so a PUBLIC deployment can NEVER touch real financial data,
then serves the unified tabbed app on the bundled synthetic sample statement.

Locally you'd run `scripts/run_app.py` instead (which uses live cards when creds
are present). Set `OPENAI_API_KEY` as a Space secret for LLM-quality answers; without
it, the app still runs in rule-based/offline mode.
"""
from __future__ import annotations

import os

# Safety first: a public Space must never authenticate to a real bank aggregator.
for _cred in ("SOPHTRON_USER_ID", "SOPHTRON_ACCESS_KEY"):
    os.environ.pop(_cred, None)

# Disable Gradio 6 SSR (the Node proxy in front of Python). On HF Spaces the Node
# server tears down right after boot ("Stopping Node.js server...") and takes the
# app down with it. Set via env too, so SSR is off no matter how HF starts the app.
os.environ["GRADIO_SSR_MODE"] = "False"

from aegis.app import CSS, THEME, build_app  # noqa: E402

demo = build_app()

if __name__ == "__main__":
    # No server_port: let the Space's GRADIO_SERVER_* env decide (0.0.0.0:7860).
    demo.launch(theme=THEME, css=CSS, ssr_mode=False)
