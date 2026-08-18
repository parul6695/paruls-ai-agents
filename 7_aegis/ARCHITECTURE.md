# Aegis — Architecture & Code Reading Guide

A guide to understanding the codebase, in the order that makes it click. The
principle: **follow execution order, and understand Phase 1 before Phase 4** —
the CrewAI crew is just a team wrapped around the deterministic Phase-1 functions.

For the product vision and phase roadmap, see `PLAN.md`. For run commands, see `README.md`.

---

## The single most important insight

**Phase 4 didn't replace Phase 1 — it wrapped it.** `aegis/crew/tools.py` is the seam:
every agent tool is a thin wrapper over a Phase-1 function. So if you understand
`monitor/leaks.py` and `rag/store.py`, you already understand ~80% of what the agents
can actually *do*; the crew just adds orchestration, reasoning, and a guardrail on top.

```mermaid
flowchart TB
    subgraph L1["Layer 1: Foundations"]
        M[models.py] --- CFG[config.py]
    end
    subgraph L2["Layer 2: Phase 1 deterministic core"]
        P[ingestion/parser] --> C[ingestion/categorizer] --> R[rag/store]
        C --> LK[monitor/leaks] --> N[notify/notifier]
    end
    subgraph L3["Layer 3: Phase 4 CrewAI team"]
        T[crew/tools.py<br/>wraps Phase-1 fns] --> FC[crew/finance_crew.py]
        AY[config/agents.yaml] --> FC
        TY[config/tasks.yaml] --> FC
        G[crew/guardrails.py] --> FC
    end
    subgraph L4["Layer 4: Trust layer (cross-cutting)"]
        TR[observability/tracing.py]
        EV[eval/run_eval.py]
    end
    L1 --> L2 --> L3
    LK -. wrapped as tool .-> T
    R -. wrapped as tool .-> T
    N -. wrapped as tool .-> T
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
2. `aegis/ingestion/categorizer.py` — "rules first, LLM fallback" pattern
3. `aegis/rag/store.py` — embed + cosine search (its `query()` becomes an agent tool in Phase 4)

**Monitor pipeline** — via `scripts/run_monitor.py`:
4. `aegis/monitor/leaks.py` — `_duplicate_charges`, `_subscription_hikes`, `summarize`
5. `aegis/notify/notifier.py` — console + Pushover

> Checkpoint: run both scripts, then open `artifacts/rag_store.json` to see the output.

### Layer 3 — Phase 4: the CrewAI team (the new part)
Read in this order — it mirrors how the crew is assembled:
1. `aegis/crew/tools.py` — **start here.** The bridge: wraps Phase-1 functions as CrewAI `@tool`s.
2. `aegis/crew/config/agents.yaml` — *who* the agents are (analyst, risk_critic, notifier).
3. `aegis/crew/config/tasks.yaml` — *what* they do + the `context:` chaining (analyze → review → notify).
4. `aegis/crew/guardrails.py` — the deterministic savings-total check (guards `notify_user`).
5. `aegis/crew/finance_crew.py` — **read last:** binds agents ↔ tools ↔ tasks, attaches the guardrail, defines the `Crew`.
6. `scripts/run_crew.py` — the entry point that calls `kickoff()`.

> Checkpoint: run `uv run python scripts/run_crew.py` with verbose output — watch each
> agent pick a tool, the guardrail fire, and the corrected $14.99 total.

### Layer 4 — The trust layer (cross-cutting)
Read last; these wrap everything:
1. `aegis/observability/tracing.py` — the `@trace` decorator seen on Phase-1 functions
2. `aegis/observability/cost.py` — per-call token + USD accounting → `artifacts/llm_calls.jsonl`
3. `aegis/eval/run_eval.py` + `aegis/eval/golden_dataset.jsonl` — the categorization eval gate
4. `aegis/eval/metrics.py` — groundedness (deterministic) + LLM-as-judge (faithfulness)
5. `aegis/eval/run_metrics.py` — full scorecard → `artifacts/eval_history.jsonl`
6. `aegis/dashboard/app.py` — Gradio dashboard that visualizes all of the above
7. `aegis/eval/drift_monitor.py` — baseline-vs-latest regression gate (D3)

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
categorizer -> uses AEGIS_FT_MODEL when set, else CHEAP_MODEL, else rules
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
   financial_analyst  --uses--> scan_transactions / query_transactions   (Phase-1 fns as tools)
        |  (task context)
        v
   risk_critic        --uses--> query_transactions                       (verifies grounding)
        |  (task context)
        v
   notifier           --uses--> send_notification
        |
        v
   savings_total_guardrail  (recomputes true total from detectors; retries agent if wrong)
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
