"""Launch (and poll) the OpenAI fine-tuning job.

    cd 7_aegis && uv run python scripts/run_finetune_openai.py           # launch + poll
    cd 7_aegis && uv run python scripts/run_finetune_openai.py --nowait  # launch only
    cd 7_aegis && uv run python scripts/run_finetune_openai.py --check   # refresh status
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aegis.finetune.openai_finetune import check_job, launch  # noqa: E402


def main() -> None:
    if "--check" in sys.argv:
        info = check_job()
        print(f"status={info.get('status')}  model={info.get('model')}")
        return
    info = launch(poll="--nowait" not in sys.argv)
    print("\nDone.")
    print(f"  status: {info.get('status')}")
    print(f"  model : {info.get('model')}")
    if info.get("model"):
        print("\nTo use it, set in .env:  AEGIS_FT_MODEL=" + info["model"])


if __name__ == "__main__":
    main()
