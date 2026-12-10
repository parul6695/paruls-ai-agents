# Aegis — Architecture & Code Reading Guide

A guide to understanding the codebase, in the order that makes it click. The
principle: **follow execution order, and understand Phase 1 before Phase 4** —
the CrewAI crew is just a team wrapped around the deterministic Phase-1 functions.

For the product vision and phase roadmap, see `PLAN.md`. For run commands, see `README.md`.

---

## Current state (v0.2.0, updated 2026-12-09)

**Read this section first.** It is the single snapshot of what Aegis does today, how it fits
together, which models it uses, and what's next. The reading guide further down explains the
code layer by layer.

### What Aegis is

A **local-first personal-finance analyst for the AI assistant you already use.** It ships as
an MCP server (`aegis-finance-mcp` on PyPI) plus an Agent Skill. It reads your bank and card
statements on your own machine, categorizes transactions, finds money leaks (duplicate
charges, subscription price increases), summarizes spending, and reports balances and due
dates. Assistants answer **only through its tools**, so every number traces back to a real
transaction.

### What it does in v0.2

| Capability | How | Where |
|---|---|---|
| **Ingest your data locally** | CSV/PDF statements dropped in a folder, or a live aggregator pull. Card and account numbers are redacted on ingest. Overlapping exports are de-duplicated; a real double charge inside one statement is kept. | `sources/`, `analysis.py` |
| **Pick a data source automatically** | Aggregator (Sophtron) → your statements folder → bundled sample. Every result reports `data_source`, so demo data is never presented as yours. | `analysis.data_source()` |
| **Categorize** | Keyword rules → classical ML (TF-IDF + logistic regression, retrained from your corrections) → optional LLM fallback. | `ingestion/categorizer.py`, `finetune/sklearn_model.py` |
| **Find money leaks** | Deterministic detectors: duplicate charges, subscription price hikes, with monthly $ impact. | `monitor/leaks.py` |
| **Expose tools to any assistant** | MCP over stdio: `spending_summary`, `scan_for_leaks`, `get_transactions`, `list_accounts`. | `mcp/server.py`, `skills/aegis-finance/SKILL.md` |
| **Defend against prompt injection** | Merchant text is untrusted: invisible/bidi characters stripped, length-capped, instruction-like text replaced with a visible flag. Applied to MCP, chat, and CrewAI tool output. | `safety.py` |
| **Privacy modes** | `AEGIS_OFFLINE=1` never calls an LLM. `AEGIS_LLM_BASE_URL` sends the optional fallback to a local model (e.g. Ollama). | `config.py` |
| **Other interfaces** | Gradio chat with RAG, CrewAI crew (analyst → critic → notifier), observability dashboard, feedback-review UI, public demo Space (sample data only). | `chat/`, `crew/`, `dashboard/`, `feedback/`, `space_app.py` |
| **Trust layer** | Cost/latency/trace logging, groundedness + LLM-judge metrics, drift gate, feedback → retrain loop. | `observability/`, `eval/`, `feedback/` |
| **Quality gate** | 59 offline tests (categorizer, detectors, analysis, MCP end-to-end, injection, model plumbing) plus an accuracy gate, run in CI on every change. CI also blocks private package mirrors in `uv.lock`. | `tests/`, `.github/workflows/aegis-ci.yml` |

Where data lives: everything Aegis writes goes to `AEGIS_HOME`. Installed: `~/.aegis`
(statements in `~/.aegis/statements/`). Source checkout: this folder, with statements in the
git-ignored `private/statements/`.

### Architecture (v0.2)

```mermaid
flowchart LR
    subgraph SRC["Data sources (priority order)"]
        AGG["1 · Aggregator API<br/>(Sophtron, optional)"]
        ST["2 · Your statements<br/>~/.aegis/statements/*.csv|pdf"]
        SM["3 · Bundled sample<br/>(aegis/sample_data)"]
    end
    AGG --> ING
    ST --> ING
    SM --> ING
    ING["Ingestion<br/>redact PII → normalize → de-dupe"] --> CAT
    CAT["Categorize<br/>rules → classical ML → LLM (optional)"]
    LLM{{"LLM fallback<br/>cloud · local (Ollama) · off"}} -.-> CAT
    CAT --> A["analysis.py<br/>spending_summary · scan_leaks · get_transactions<br/>+ data_source label"]
    A --> SAFE["safety.py<br/>sanitize untrusted text"]
    SAFE --> MCP["MCP server<br/>aegis-finance-mcp (stdio)"]
    SAFE --> CHAT["Gradio chat + RAG"]
    SAFE --> CREW["CrewAI crew"]
    SKILL["Agent Skill<br/>SKILL.md"] -.guides.-> HOST
    MCP --> HOST["Your assistant<br/>Claude · Cursor · any MCP host"]
    subgraph TRUST["Trust layer"]
        EV["evals + CI gate"]
        OB["cost · latency · traces"]
        FB["feedback → retrain"]
    end
    A -.-> TRUST
    FB -.-> CAT
```

Everything left of the MCP server runs on your machine. Aegis sends data out only when you
configure a cloud LLM or the aggregator. The assistant's model does see the tool results it
asks for, so for a fully on-device setup, pair Aegis with a local host model and
`AEGIS_OFFLINE=1`.

### Models in use, and whether they are current

| Purpose | Model (setting) | Used by | Current? |
|---|---|---|---|
| Main categorization | Keyword rules + TF-IDF/logistic regression | `categorizer.py` | ✅ Not an LLM, so it doesn't age. It was the most accurate option in our own benchmark (100% vs 94% for `gpt-4o-mini`). |
| Unknown merchants, messy PDFs, CSV header mapping | `gpt-4o-mini` (`AEGIS_CHEAP_MODEL`) | `categorizer.py`, `pdf_source.py`, `csv_mapper.py` | ❌ Released mid-2024; superseded |
| Chat answers, leak summaries, MCP demo client | `gpt-4o` (`AEGIS_SMART_MODEL`) | `chat/agent.py`, `monitor/leaks.py`, `mcp/client.py` | ❌ Released 2024; superseded |
| LLM judge (eval) | `AEGIS_JUDGE_MODEL`, defaults to `gpt-4o` | `eval/metrics.py` | ❌ Superseded, and self-judging by default |
| CrewAI agents | `openai/gpt-4o-mini` (`AEGIS_CREW_MODEL`) | `crew/finance_crew.py` | ❌ Superseded (now configurable) |
| Embeddings for semantic search | `text-embedding-3-small` (`AEGIS_EMBED_MODEL`) | `rag/` | ⚠️ Still works and is cheap, but it's a 2024 model and needs the cloud |
| OpenAI fine-tuning base | `gpt-4o-mini-2024-07-18` | `finetune/openai_finetune.py` | ❌ OpenAI disabled self-serve fine-tuning (403) |
| QLoRA fine-tuning | `meta-llama/Llama-3.2-1B-Instruct` | `finetune/qlora_colab.py` | ❌ 2024; newer small open models exist |
| Model comparison list | `gpt-4o-mini`, `claude-haiku-4.5`, `gemini-2.5-flash`, `llama-3.3-70b` (`AEGIS_FRONTIER_MODELS`) | `eval/frontier_bakeoff.py` | ❌ Each is one or more generations old |

**Impact:** low for the product, high for credibility. The MCP tools need no LLM at all,
because rules and classical ML do the work. The LLMs only cover edge cases, the chat UI, and
the demos, but outdated model names are the first thing a technical reviewer notices.

### Recommended model changes

Principle: **let the benchmark pick, not the brand.** The bake-off harness already exists, so
each change below means "add the candidate, rerun, adopt the winner". Note that this document
was written with Claude, and Claude models appear below as candidates; the bake-off, not this
document, should decide.

**1. Make every model configurable ✅ done in v0.2**
- CrewAI agents read `AEGIS_CREW_MODEL` (no model in YAML) and use `AEGIS_LLM_BASE_URL` when set.
- The LLM judge reads `AEGIS_JUDGE_MODEL`. Every eval record stores `judge_model` and
  `self_judged`, so a run where a model graded itself is visible. **Set a judge from a
  different provider before trusting judge scores.**
- All 11 chat calls go through `aegis/llm.py`. If a model rejects `temperature`, it retries
  without it and remembers that, so no hardcoded list of model names is needed.
- Prices for new models come from `AEGIS_MODEL_PRICES` (JSON). Calls to unpriced models are
  marked `priced: false`, and the dashboard shows the count instead of silently reporting $0.
- Tests guard all of this, including one that fails if any code calls the SDK directly.

So **changing a model is now a settings change**: edit `.env`, rerun the bake-off, compare.

**2. Default local path (fits the local-first positioning)**
- LLM fallback: a small open-weight model through Ollama via `AEGIS_LLM_BASE_URL`. Candidates
  to benchmark: a recent Qwen small model and a recent Llama/Gemma small model.
  Categorization and header mapping are narrow tasks, and a 1–8B model is usually enough.
- Embeddings: a local embedding model through the same endpoint. Better still, retire
  embeddings over transactions once the code-executing analyst (next steps, #4) replaces RAG.

**3. Default cloud path (optional, for users who opt in)**
- Cheap tier (categorization, PDF structuring): a current small, fast model. Candidates:
  Claude Haiku 5.5, plus the current small OpenAI and Gemini models.
- Smart tier (chat, summaries, agents): a current mid-tier model. Candidates: Claude Sonnet
  5.5, plus the current OpenAI and Gemini mid-tier models.
- Route them through the existing OpenAI-compatible gateway setting (`AEGIS_GATEWAY_BASE_URL`,
  e.g. OpenRouter), so one key reaches every provider. **Verify exact model slugs on the
  gateway before configuring.** The names here are model families, not checked slugs.

**4. Fine-tuning**
- Remove the OpenAI fine-tuning path from the default story; it is unavailable to new accounts.
- Re-run QLoRA on a current small open model and compare it against the classical model.
  Keep it only if it beats TF-IDF + logistic regression on accuracy per dollar.

**5. Keep it current without rewriting code**
- Model names live only in env/config, never in code or YAML (enforced by #1).
- Pin dated model snapshots where the provider offers them, so behavior doesn't drift silently.
- Run the bake-off on a schedule (e.g. a quarterly CI job with a small budgeted key) and
  record results in `artifacts/`. Adopt a new model only when it wins on the golden set.
- Keep a short "models last reviewed: <date>" line in this section and update it when you rerun.

_Models last reviewed: 2026-12-09._

### What's next

The full ordered list is in `PLAN.md` → "Product direction". In short:

1. **Ship v0.2:** merge, release to PyPI, list in MCP + skills directories, launch post.
2. **Validate demand:** landing page + waitlist, 15–20 user conversations.
3. **Model refresh:** pick current names (verify on the gateway), set them in `.env`, rerun the bake-off, adopt the winners.
4. **Code-executing analyst** (trimmed Phase 8): exact answers over the full transaction
   history in a sandbox, replacing semantic search over structured data.
5. **Approval-gated actions** (Phase 7, LangGraph): draft a cancellation or dispute and act
   only after the user approves.
6. **Weekly guardian report** (trimmed Phase 5).
7. **Later:** Plaid adapter, encrypted local store, the stateless MCP 2026-07-28 spec when a
   remote endpoint is needed (stdio is unaffected).

---

## The single most important insight

**Phase 4 didn't replace Phase 1 — it wrapped it, and every interface since routes through
one shared service layer.** `aegis/analysis.py` is the seam: it exposes `get_transactions()`,
`spending_summary()`, and `scan_leaks()` over **live data (Sophtron) with a sample fallback**.
The CrewAI tools (`crew/tools.py`), the Phase-3 chat agent, and the Phase-6 MCP server **all
call the same `analysis.py` functions** — so the deterministic grounding logic is written once
and reused across every interface. Understand `monitor/leaks.py`, `rag/chroma_store.py`, and
`analysis.py` and you understand ~80% of what the agents can actually *do*.

```mermaid
flowchart TB
    subgraph L1["Layer 1: Foundations"]
        M[models.py] --- CFG[config.py]
    end
    subgraph L2["Layer 2: Phase 1 deterministic core"]
        SRC["sources/*"] --> C[ingestion/categorizer]
        P[ingestion/parser] --> C
        C --> R[rag/chroma_store]
        C --> LK[monitor/leaks] --> N[notify/notifier]
    end
    subgraph L25["Layer 2.5: shared service layer"]
        A["analysis.py<br/>get_transactions · spending_summary · scan_leaks"]
    end
    subgraph L3["Layer 3: interfaces (all ground via analysis.py)"]
        T[crew/tools.py + finance_crew.py]
        CH[chat/agent.py + app.py]
        MC[mcp/server.py + client.py]
    end
    subgraph L4["Layer 4: Trust layer (cross-cutting)"]
        TR[observability/tracing + cost]
        EV["eval/* + drift_monitor"]
        FB["feedback/* loop"]
    end
    L1 --> L2 --> L25 --> L3
    LK --> A
    R --> A
    A --> T
    A --> CH
    A --> MC
```

---

## Reading path (by layer)

### Layer 0 — Orientation (5 min)
Read the docs first to get the map:
1. `README.md` — folder layout + quickstart
2. `PLAN.md` — phase status and what each phase adds

### Layer 1 — Foundations (shared vocabulary)
Everything depends on these:
1. `aegis/models.py` — the data shapes (`Transaction`, `Finding`) that flow through everything
2. `aegis/config.py` — env loading, cheap-vs-frontier model selection, `get_client()`,
   and the `CREWAI_STORAGE_DIR` setup (keeps CrewAI's SQLite inside `artifacts/`)

### Layer 2 — Phase 1: the deterministic core (understand fully first)
This is the engine; the crew later just calls into it.

**Ingestion pipeline** — start at `scripts/run_ingest.py`, then follow each call:
1. `aegis/ingestion/parser.py` — CSV → `Transaction[]` (simplest file; start here)
2. `aegis/ingestion/categorizer.py` — "rules first, classical-ML, then LLM fallback" pattern
3. `aegis/rag/store.py` — embed + cosine search (no heavy deps); `rag/chroma_store.py` is the
   Chroma-backed version used by the chat + MCP interfaces

**Monitor pipeline** — via `scripts/run_monitor.py`:
4. `aegis/monitor/leaks.py` — `_duplicate_charges`, `_subscription_hikes`, `summarize`
5. `aegis/notify/notifier.py` — console + Pushover

> Checkpoint: run both scripts, then open `artifacts/rag_store.json` to see the output.

### Layer 2.5 — the shared service layer (read before any interface)
`aegis/analysis.py` is the single source of truth every interface calls. It sits on top of the
Phase-1 core and adds **real-first data sourcing**: `get_transactions(days)` pulls live Sophtron
data when `SOPHTRON_*` creds exist, else falls back to the bundled sample; `spending_summary()`
and `scan_leaks()` build on it. `DEFAULT_DAYS` centralizes the analysis window. The crew tools,
the chat agent, and the MCP server are all thin adapters over these three functions — which is
why grounding logic never gets duplicated or drifts between interfaces.

### Layer 3 — Phase 4: the CrewAI team (the first agentic interface)
Read in this order — it mirrors how the crew is assembled:
1. `aegis/crew/tools.py` — **start here.** The bridge: exposes `analysis.scan_leaks()` and the
   Chroma search as CrewAI `@tool`s (so agents ground on the same live data as every other interface).
2. `aegis/crew/config/agents.yaml` — *who* the agents are (analyst, risk_critic, notifier).
3. `aegis/crew/config/tasks.yaml` — *what* they do + the `context:` chaining (analyze → review → notify).
4. `aegis/crew/guardrails.py` — the deterministic savings-total check (guards `notify_user`).
5. `aegis/crew/finance_crew.py` — **read last:** binds agents ↔ tools ↔ tasks, attaches the guardrail, defines the `Crew`.
6. `scripts/run_crew.py` — the entry point that calls `kickoff()`.

> Checkpoint: run `uv run python scripts/run_crew.py` with verbose output — watch each
> agent pick a tool, the guardrail fire, and the corrected $14.99 total.

### Layer 3.5 — more interfaces over the same service layer (Phases 3 & 6)
Once you've seen the crew, the other two interfaces are variations on the same idea: an LLM
that may **only** answer via tools that call `analysis.py`.

**Phase 3 — streaming chat** (`scripts/run_chat.py`):
1. `aegis/chat/agent.py` — a grounded tool-calling loop. Tools: semantic transaction search
   (`rag/chroma_store.py`), `spending_summary`, leak scan, account balances — all via `analysis.py`.
2. `aegis/chat/app.py` — the Gradio chat UI; shows which tools were called, then streams the answer.

**Phase 6 — MCP server + client** (`aegis/mcp/`):
3. `aegis/mcp/server.py` — a FastMCP (stdio) server exposing `list_accounts`, `spending_summary`,
   `scan_for_leaks`, `get_transactions` as MCP tools. Its `main()` is the `aegis-finance-mcp`
   console script, so any MCP host (Cursor, Claude Desktop) can run it locally.
4. `aegis/mcp/client.py` — spawns the server, discovers tools, runs a grounded tool-loop.

> Checkpoint: `uv run python scripts/run_chat.py` and ask "how much did I spend on restaurants?";
> then wire `uvx aegis-finance-mcp` into an MCP host and ask "should I pay my statement now?".

### Layer 4 — The trust layer (cross-cutting)
Read last; these wrap everything:
1. `aegis/observability/tracing.py` — the `@trace` decorator seen on Phase-1 functions
2. `aegis/observability/cost.py` — per-call token + USD accounting → `artifacts/llm_calls.jsonl`
3. `aegis/eval/run_eval.py` + `aegis/eval/golden_dataset.jsonl` — the categorization eval gate
4. `aegis/eval/metrics.py` — groundedness (deterministic) + LLM-as-judge (faithfulness)
5. `aegis/eval/run_metrics.py` — full scorecard → `artifacts/eval_history.jsonl`
6. `aegis/dashboard/app.py` — Gradio dashboard that visualizes all of the above
7. `aegis/eval/drift_monitor.py` — baseline-vs-latest regression gate (D3); also watches the
   label-free `other_rate` (share of "Other") as an early data-drift signal for new merchants
8. `aegis/eval/frontier_bakeoff.py` — scores several models (accuracy/latency/tokens/~cost) to
   pick the cheapest that clears the bar; per-token prices pulled live from OpenRouter's public list

**Phase 4.5 / 4.6 data flow:**
```
run_metrics   -> accuracy + groundedness + judge + cost + latency -> eval_history.jsonl
LLM calls     -> cost.log_llm_call -> llm_calls.jsonl
dashboard     -> reads eval_history.jsonl + llm_calls.jsonl + traces.jsonl -> KPIs & trends
drift_monitor -> reads eval_history.jsonl -> baseline vs latest -> pass/warn/fail (exit code)
run_drift_check -> run_metrics -> drift_monitor -> notify on regression (scheduled job)
```

### Layer 5 — Fine-tuning & the model spectrum (Phase 9)
The categorizer is the testbed for **rules → classical ML → LLM → fine-tuned LLM**.
1. `aegis/finetune/dataset.py` — labeled train/val/test from synthetic-but-noisy merchants
2. `aegis/finetune/sklearn_model.py` — classical ML (TF-IDF + LogReg); trains in-sandbox
3. `aegis/finetune/openai_finetune.py` — managed OpenAI fine-tune (deprecated for many orgs)
4. `aegis/finetune/qlora_colab.py` — open-model QLoRA (run in Colab; needs GPU)
5. `aegis/finetune/bakeoff.py` — scores every path on the same held-out test set

```
dataset.build -> data/finetune_{train,val,test}.jsonl
sklearn_model.train -> artifacts/sklearn_categorizer.joblib
bakeoff.run -> {classical ML, base LLM, [fine-tuned LLM]} x {accuracy, latency, cost}
categorizer -> rules first; AEGIS_USE_SKLEARN=1 routes the rest through the retrained
               sklearn model, else the LLM (AEGIS_FT_MODEL when set, else CHEAP_MODEL)
```

### Layer 5.5 — the feedback loop (Phase 10)
Closes the "correct → learn → deploy" cycle so the model can be *fixed* by its user.
1. `aegis/feedback/review.py` — Gradio UI (`scripts/run_feedback.py`) listing recent
   transactions with the predicted category in an editable column.
2. `aegis/feedback/store.py` — records corrections to `private/feedback.jsonl` and promotes
   them into the human-verified golden set (`private/golden_real.jsonl`, deduped by description).
3. `aegis/feedback/retrain.py` — folds corrections into the classical-ML training data,
   retrains, and reports a **measured before/after** on the golden set.

```
review UI -> corrections -> private/feedback.jsonl
store.promote_to_golden -> private/golden_real.jsonl (grows the eval truth from real usage)
retrain.run -> synthetic base + corrections -> new sklearn model + before/after accuracy
AEGIS_USE_SKLEARN=1 -> categorizer uses the retrained model (correct -> retrain -> in production)
```

### Layer 6 — Real-data ingestion (`sources/`)
Turns the toy `sample_statement.csv` into *your actual card/bank statement* — **issuer-agnostic**,
with no card/bank names in the code. A tiny factory picks the right source by file type; every
source implements the same `.load()`, so everything downstream is format-agnostic.
1. `aegis/sources/__init__.py` — `load_source(path)` factory: `.csv` → CSV source, `.pdf` → PDF source
2. `aegis/sources/base.py` — the `TransactionSource` protocol (`.load() -> Transaction[]`)
3. `aegis/sources/redact.py` — strips card/account numbers **before** storage or any LLM call
4. `aegis/sources/normalize.py` — cleans noisy descriptors (`SQ *`, store #, city/state, phone)
5. `aegis/sources/csv_mapper.py` — maps arbitrary headers → schema: alias table first, LLM fallback
6. `aegis/sources/csv_source.py` — `CsvStatementSource` (auto-detects the sign convention)
7. `aegis/sources/pdf_source.py` — `PdfStatementSource` (text extract → redact → LLM-structure)
8. `aegis/sources/api_source.py` — `ApiStatementSource`: automated aggregator pull (no files)
9. `scripts/run_import.py` — import → redact → normalize → categorize → **real-data eval** → monitor

```
load_source(path) -> CSV source  | PDF source        (by extension)

CSV:  headers -> csv_mapper (aliases -> LLM fallback) -> mapping
      each row -> redact_text -> normalize_merchant -> Transaction(source_category=statement label)
      second pass -> auto-orient signs so spending is positive

PDF:  pdfplumber text per page -> redact_text -> LLM structures -> {date,desc,amount}[]
      each row -> normalize_merchant -> Transaction(source_category=None)   (regex fallback offline)

API:  provider fetch() -> dict[] -> field_map -> redact + normalize -> Transaction[]   (no files on disk)

run_import -> categorize -> (if statement labels present) compare vs source_category -> find_leaks -> notify
private/   -> git-ignored home for real statements
```

Why it matters for interviews: **PII redaction + local-first (or token-based API)** is the "ship
AI in a regulated environment" story; **statement labels as ground-truth** is a zero-cost eval set;
**alias-first / regex-fallback with LLM in the middle** is the "rules vs LLM — use the cheap
path when it works, LLM for the messy long tail" story (CSV headers *and* PDF structuring);
**the API pull source** is the "remove the manual step / no PII on disk" scaling story.

---

## Data flow at runtime

### Deterministic path (Phase 1)
```
CSV -> parse_csv -> categorize -> [Transaction...] -> find_leaks -> [Finding...] -> summarize -> notify
                                          \-> build_store -> artifacts/rag_store.json
```

### Real-data path (sources/)
```
statement (CSV or PDF) -> load_source() -> .load()
   CSV: map headers + redact + normalize
   PDF: pdfplumber text + redact + LLM-structure + normalize
-> categorize -> (accuracy vs bank labels if present) -> find_leaks -> summarize -> notify
```

### Agentic path (Phase 4)
```
run_crew -> FinanceCrew.kickoff
   financial_analyst  --uses--> scan_transactions / query_transactions   (analysis.py + Chroma)
        |  (task context)
        v
   risk_critic        --uses--> query_transactions                       (verifies grounding)
        |  (task context)
        v
   notifier           --uses--> send_notification
        |
        v
   savings_total_guardrail  (recomputes true total via analysis.scan_leaks; retries agent if wrong)
```

### Grounded chat / MCP path (Phases 3 & 6)
```
chat (run_chat) / MCP host (uvx aegis-finance-mcp)
   -> LLM tool-loop, tools call analysis.py: get_transactions | spending_summary | scan_leaks
      + rag/chroma_store semantic search
   -> model may ONLY answer from tool output (every $ figure traces to a tool call)
```

---

## Key design decisions

- **Reuse over rewrite:** agent tools wrap Phase-1 functions, so grounding logic isn't duplicated.
- **Deterministic source of truth:** dollar amounts come from Python detectors, not the LLM.
  The guardrail enforces the LLM's stated total matches the detectors' computed total.
- **Cheap-vs-frontier routing:** `gpt-4o-mini` for categorization, `gpt-4o` for summaries.
- **Offline fallbacks:** no API key → rule-based categorization + hash embeddings, so the
  pipeline still runs.
- **Trust layer from day one:** eval gate + tracing exist before the system is "done".

---

## Suggested hands-on order (~45 min)
1. Layers 0–1 (10 min)
2. Layer 2 + run `run_ingest.py` and `run_monitor.py` (15 min)
3. Layer 3 + run `run_crew.py` with verbose output visible (15 min)
4. Layer 4 + run `run_eval.py` (5 min)

**Pro tip:** open `crew/tools.py` and `monitor/leaks.py` side-by-side — seeing the tool
wrapper next to the function it wraps is the fastest way to grasp how the agent layer
connects to the deterministic core.
