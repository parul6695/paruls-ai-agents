"""Central config: env loading and cheap-vs-frontier model routing."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

_HERE = Path(__file__).resolve()
_PROJECT_DIR = _HERE.parents[1]
# A source checkout has pyproject.toml next to the package; an installed wheel does not
# (it lives in site-packages, which must never be written to).
_IS_CHECKOUT = (_PROJECT_DIR / "pyproject.toml").exists()

# AEGIS_HOME holds everything Aegis writes: logs, traces, models, and your private data.
# Checkout: the project folder (keeps artifacts/ + private/ where they always were).
# Installed: ~/.aegis — local to this machine, never inside site-packages.
AEGIS_HOME = Path(os.getenv("AEGIS_HOME") or (_PROJECT_DIR if _IS_CHECKOUT else Path.home() / ".aegis")).expanduser()

# .env lookup: AEGIS_HOME first, then (checkout only) the repo-root .env.
load_dotenv(AEGIS_HOME / ".env")
if _IS_CHECKOUT:
    load_dotenv(_PROJECT_DIR.parent / ".env")

# Bundled synthetic sample — ships inside the wheel so the server always has data.
SAMPLE_DIR = _HERE.parent / "sample_data"
SAMPLE_STATEMENT = SAMPLE_DIR / "sample_card_statement.csv"
# Repo-only data (fine-tuning splits etc.); not shipped in the wheel.
DATA_DIR = _PROJECT_DIR / "data"

ARTIFACTS_DIR = AEGIS_HOME / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
PRIVATE_DIR = AEGIS_HOME / "private"

# Local-first ingestion: drop your exported CSV/PDF statements here. They are parsed on
# this machine; nothing is uploaded. Takes priority over the bundled sample.
# In a checkout this defaults inside private/ (git-ignored) so real statements can never
# be committed — or auto-deployed with the public demo Space.
_DEFAULT_STATEMENTS = (PRIVATE_DIR / "statements") if _IS_CHECKOUT else (AEGIS_HOME / "statements")
STATEMENTS_DIR = Path(os.getenv("AEGIS_STATEMENTS_DIR") or _DEFAULT_STATEMENTS).expanduser()

# Privacy modes for the optional LLM fallback (the MCP tools themselves never need one):
#   AEGIS_OFFLINE=1        -> never call any LLM; rules + classical ML only.
#   AEGIS_LLM_BASE_URL=... -> any OpenAI-compatible endpoint, e.g. a local model via
#                             Ollama (http://localhost:11434/v1) so data stays on-device.
OFFLINE = os.getenv("AEGIS_OFFLINE", "").lower() in ("1", "true", "yes")
LLM_BASE_URL = os.getenv("AEGIS_LLM_BASE_URL") or None
LLM_API_KEY = os.getenv("AEGIS_LLM_API_KEY") or None

# Keep CrewAI's SQLite storage (memory, task outputs) inside the workspace so it
# works regardless of sandboxing and stays gitignored under artifacts/.
_CREW_STORAGE = ARTIFACTS_DIR / "crewai_storage"
_CREW_STORAGE.mkdir(exist_ok=True)
os.environ.setdefault("CREWAI_STORAGE_DIR", str(_CREW_STORAGE))

# Defaults chosen by measurement (bake-off 2026-12-10, see ARCHITECTURE.md "Current state"):
# - CHEAP (categorize, PDF structuring, CSV headers; no tool calls): gpt-6-luna scored 99%
#   vs 93% for the old gpt-4o-mini on the 75-row synthetic test split, at ~$0.00002/txn.
# - SMART (tool-calling chat + MCP client): gpt-6.1-terra answered every grounded-chat check
#   correctly and is cheaper than gpt-4o ($1/$5 vs $2.50/$10 per 1M), ~6s vs ~4s per answer.
#   aegis/llm.py turns reasoning off for its tool turns (required on Chat Completions).
#   gpt-4o and gpt-6-luna also pass; gpt-6.2-sol cannot call tools without the Responses API.
# Use bare names here; the gateway path adds the provider prefix.
CHEAP_MODEL = os.getenv("AEGIS_CHEAP_MODEL") or "gpt-6-luna"
SMART_MODEL = os.getenv("AEGIS_SMART_MODEL") or "gpt-6.1-terra"
EMBED_MODEL = os.getenv("AEGIS_EMBED_MODEL") or "text-embedding-3-small"
# LLM-as-judge model. Must differ from SMART_MODEL: a model grading its own output inflates
# scores. Eval results record `self_judged: true` if you set them equal.
# Default gpt-6.2-sol: a different (stronger) model than SMART, and the judge makes no tool
# calls so the Responses-API limitation doesn't apply. Verified: faithful summary 5/5,
# invented numbers 1/5. Prefer a different provider when you have a gateway key.
JUDGE_MODEL = os.getenv("AEGIS_JUDGE_MODEL") or "gpt-6.2-sol"
# CrewAI agents (LiteLLM-style "provider/model"); uses AEGIS_LLM_BASE_URL when set.
# Pinned (not derived from CHEAP_MODEL): CrewAI's LLM can't turn reasoning off, and gpt-6
# models reject tool calls with reasoning on via Chat Completions (verified 2026-12-10).
CREW_MODEL = os.getenv("AEGIS_CREW_MODEL") or "openai/gpt-4o-mini"
# Phase 9: if set (e.g. ft:gpt-4o-mini:...:abc), the categorizer uses the
# fine-tuned model instead of CHEAP_MODEL for the LLM-fallback path.
FT_MODEL = os.getenv("AEGIS_FT_MODEL")


# Sophtron REST API (Model-2 automated ingestion). Signed with HMAC-SHA256.
SOPHTRON_USER_ID = os.getenv("SOPHTRON_USER_ID")
SOPHTRON_ACCESS_KEY = os.getenv("SOPHTRON_ACCESS_KEY")
SOPHTRON_API_BASE = os.getenv("SOPHTRON_API_BASE", "https://api.sophtron.com/api")


# Frontier bake-off: an OpenAI-compatible gateway (OpenRouter by default; set the base
# URL to a Vercel AI Gateway etc.) gives GPT + Claude + Gemini through ONE key.
GATEWAY_BASE_URL = os.getenv("AEGIS_GATEWAY_BASE_URL", "https://openrouter.ai/api/v1")
GATEWAY_API_KEY = os.getenv("AEGIS_GATEWAY_API_KEY") or os.getenv("OPENROUTER_API_KEY")


def has_openai() -> bool:
    """True when an LLM is configured and allowed (cloud key or local endpoint)."""
    if OFFLINE:
        return False
    return bool(LLM_BASE_URL or os.getenv("OPENAI_API_KEY"))


def has_gateway() -> bool:
    return bool(GATEWAY_API_KEY)


def has_sophtron() -> bool:
    return bool(SOPHTRON_USER_ID and SOPHTRON_ACCESS_KEY)


@lru_cache(maxsize=1)
def get_client():
    """Return an OpenAI-compatible client, or None when offline / unconfigured."""
    if not has_openai():
        return None
    from openai import OpenAI

    if LLM_BASE_URL:
        # Local servers (Ollama, LM Studio, vLLM) accept any key; the SDK requires one.
        return OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY or os.getenv("OPENAI_API_KEY") or "local")
    return OpenAI()


@lru_cache(maxsize=1)
def get_gateway_client():
    """OpenAI-compatible client pointed at the gateway (one key → many providers)."""
    if not has_gateway():
        return None
    from openai import OpenAI

    return OpenAI(base_url=GATEWAY_BASE_URL, api_key=GATEWAY_API_KEY)
