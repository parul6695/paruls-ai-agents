# Changelog

## 0.2.1 — model refresh

**Changed (defaults, chosen by measurement; see ARCHITECTURE.md "How the defaults were chosen")**
- `AEGIS_CHEAP_MODEL`: `gpt-4o-mini` → **`gpt-6-luna`** (99% vs 93% on the categorization
  bake-off, all JSON paths verified).
- `AEGIS_SMART_MODEL`: `gpt-4o` → **`gpt-6.1-terra`** (passes the grounded tool-calling
  check; cheaper than `gpt-4o`).
- `AEGIS_JUDGE_MODEL`: now **`gpt-6.2-sol`** by default, a different model from SMART, so evals no
  longer grade their own model.
- `AEGIS_CREW_MODEL`: pinned to `openai/gpt-4o-mini` (CrewAI can't disable reasoning, which
  GPT-6 tool calls require).
- Prices added for the GPT-6 tiers.

**New**
- `aegis/llm.py` handles a second incompatibility: models that reject tool calls while
  reasoning is on get `reasoning_effort="none"` for tool turns only. Models that need the
  Responses API raise `ModelNeedsResponsesAPI` with a clear message.
- Bake-off: routes through the gateway when `AEGIS_GATEWAY_API_KEY` is set (one key, any
  provider), accepts either golden-set format, runs in parallel, saves
  `artifacts/frontier_bakeoff.json`.

**Fixed**
- A blank `AEGIS_*_MODEL=` in `.env` produced an empty model name; blank now means "default".

## 0.2.0 — local-first release

**New**
- **Your own statements, locally:** drop exported CSV/PDF statements into
  `~/.aegis/statements/` (or `AEGIS_STATEMENTS_DIR`). Overlapping exports are de-duplicated;
  real double charges inside one statement are kept for the leak detector.
- **Privacy modes:** `AEGIS_OFFLINE=1` (never call an LLM) and `AEGIS_LLM_BASE_URL` (any
  OpenAI-compatible endpoint, e.g. a local Ollama model).
- **Prompt-injection hardening** (`aegis.safety`): merchant text in every tool result
  (MCP, chat, CrewAI) has invisible/bidi characters stripped, is length-capped, and has
  instruction-like text replaced with a visible flag. The MCP server's instructions mark tool
  data as untrusted.
- Every result reports **`data_source`** (`aggregator` / `statements` / `sample`) so an
  assistant never presents demo data as yours.
- **Agent Skill** at `skills/aegis-finance/SKILL.md`.
- **Config-only model swaps:** every chat call goes through `aegis/llm.py`, which retries
  without `temperature` for models that reject it. New settings: `AEGIS_CREW_MODEL` (CrewAI
  no longer hardcodes a model in YAML), `AEGIS_JUDGE_MODEL` (eval records `self_judged`),
  `AEGIS_MODEL_PRICES` (unknown models are logged `priced: false` instead of a silent $0),
  `AEGIS_NO_TEMPERATURE_MODELS`.
- **Test suite + CI:** 59 offline tests (categorizer, leak detectors, analysis layer, MCP
  tools end-to-end, injection defenses, model plumbing) and an offline accuracy gate.

**Fixed**
- `uvx aegis-finance-mcp` crashed without aggregator credentials: the 0.1.x wheel did not
  include the sample statement. It now ships inside the package (`aegis/sample_data/`).
- An installed package tried to write logs into `site-packages`. All writes now go to
  `AEGIS_HOME` (default `~/.aegis`; the project folder in a source checkout).
- Short categorizer rules matched inside other words ("WINN-DIXIE" and "DINNER" became
  Travel, "SHELLFISH" became Transport). Short keys now match whole words only.

**Changed**
- `get_transactions` now returns `{"data_source", "transactions"}` instead of a bare list.

## 0.1.1
- Unified demo UI, Hugging Face Space, docs diagrams.

## 0.1.0
- First release of the MCP server (`list_accounts`, `spending_summary`, `scan_for_leaks`,
  `get_transactions`).
