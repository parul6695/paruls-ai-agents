"""Central config: env loading and cheap-vs-frontier model routing."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load 7_aegis/.env first, then fall back to the repo-root .env.
_HERE = Path(__file__).resolve()
_PKG_ENV = _HERE.parents[1] / ".env"
_ROOT_ENV = _HERE.parents[2] / ".env"
load_dotenv(_PKG_ENV)
load_dotenv(_ROOT_ENV)

DATA_DIR = _HERE.parents[1] / "data"
ARTIFACTS_DIR = _HERE.parents[1] / "artifacts"
ARTIFACTS_DIR.mkdir(exist_ok=True)

# Keep CrewAI's SQLite storage (memory, task outputs) inside the workspace so it
# works regardless of sandboxing and stays gitignored under artifacts/.
_CREW_STORAGE = ARTIFACTS_DIR / "crewai_storage"
_CREW_STORAGE.mkdir(exist_ok=True)
os.environ.setdefault("CREWAI_STORAGE_DIR", str(_CREW_STORAGE))

CHEAP_MODEL = os.getenv("AEGIS_CHEAP_MODEL", "gpt-4o-mini")
SMART_MODEL = os.getenv("AEGIS_SMART_MODEL", "gpt-4o")
EMBED_MODEL = os.getenv("AEGIS_EMBED_MODEL", "text-embedding-3-small")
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
    return bool(os.getenv("OPENAI_API_KEY"))


def has_gateway() -> bool:
    return bool(GATEWAY_API_KEY)


def has_sophtron() -> bool:
    return bool(SOPHTRON_USER_ID and SOPHTRON_ACCESS_KEY)


@lru_cache(maxsize=1)
def get_client():
    """Return an OpenAI client, or None if no key is configured (offline mode)."""
    if not has_openai():
        return None
    from openai import OpenAI

    return OpenAI()


@lru_cache(maxsize=1)
def get_gateway_client():
    """OpenAI-compatible client pointed at the gateway (one key → many providers)."""
    if not has_gateway():
        return None
    from openai import OpenAI

    return OpenAI(base_url=GATEWAY_BASE_URL, api_key=GATEWAY_API_KEY)
