# Aegis — Project Plan & Skills Roadmap

> Autonomous Personal Finance Analyst & Guardian.
> A single portfolio project designed to exercise **every major skill** from Ed Donner's
> two courses:
> - *Become an LLM Engineer in 8 weeks* (RAG, fine-tuning, multi-modal, agentic workflows)
> - *Master AI Agents in 30 days* (OpenAI Agents SDK, CrewAI, LangGraph, AutoGen, MCP)
>
> The differentiator is a **trust layer** — evaluation, observability, and a feedback
> loop — that wraps everything from day one.

---

## Current status

- **Phase 1: ✅ complete and runnable** (ingestion → RAG → monitor → notify + eval + tracing)
- **Phase 4: ✅ complete and runnable** (CrewAI crew: analyst → critic → notifier + guardrail)
- **Phase 4.5: ✅ complete and runnable** (Trust layer: metrics engine + Gradio observability dashboard)
- **Phase 4.6: ✅ complete and runnable** (Drift monitor: baseline-vs-latest regression gate + alert job)
- **Phase 9: ✅ complete** (Fine-tuning: dataset + classical-ML bake-off runnable; OpenAI FT deprecated → graceful; QLoRA Colab-ready)
- **Phase 2a: ✅ complete and runnable** (Real-data ingestion: `sources/` layer — issuer-agnostic CSV + PDF + automated aggregator-API pull, PII redaction, merchant normalization, LLM header-mapping, LLM PDF-structuring, auto sign-detection, statement-labels-as-eval; **live Sophtron aggregator** adapter with HMAC signing pulling real cards + a **human-verified golden set** for true accuracy)
- **Phase 6: ✅ complete and runnable** (MCP layer: Aegis MCP server exposing live data + detectors as tools; MCP client agent that answers "should I pay now?" grounded in tool output)
- **Phase 3: ✅ complete and runnable** (Chat UI + Chroma RAG: streaming Gradio chat, function-calling over shared analysis tools + semantic transaction search, grounded answers)
- **Phase 10: ✅ complete and runnable** (Feedback loop: human-in-the-loop review/correct UI → corrections stored (private) → promoted into golden set → classical-ML categorizer retrained with **measured before/after accuracy** (54% → 75% on real golden set from 8 corrections in testing); `AEGIS_USE_SKLEARN=1` routes the live categorizer through the retrained model — a fully closed learning loop)
- **Current AI frameworks:** raw **OpenAI Python SDK** (`openai`) for Phase 1 + **CrewAI**
  (`crewai[tools]==1.14.4`) for Phase 4. `7_aegis` is now its own isolated `uv` project
  (mirroring `3_crew/stock_picker`). Remaining frameworks (OpenAI Agents SDK, LangGraph,
  AutoGen, MCP) arrive in Phases 5–8.

### Run commands

```bash
# Phase 1 (from inside 7_aegis)
cd 7_aegis
uv run python scripts/run_ingest.py    # parse -> categorize -> RAG store
uv run python scripts/run_monitor.py   # deterministic monitor -> notify
uv run python aegis/eval/run_eval.py   # eval gate

# Phase 4 (CrewAI multi-agent crew)
uv run python scripts/run_crew.py      # analyst -> critic -> notifier

# Phase 4.5 (trust layer)
uv run python aegis/eval/run_metrics.py  # accuracy + groundedness + LLM-judge + cost
uv run python scripts/run_dashboard.py   # Gradio dashboard @ http://127.0.0.1:7860

# Phase 2a (real-data ingestion — issuer-agnostic CSV or PDF, auto-detected)
uv run python scripts/run_import.py                              # sample CSV -> redact/normalize/eval
uv run python scripts/run_import.py data/sample_card_statement.pdf   # sample PDF -> extract/redact/categorize
uv run python scripts/run_import.py private/statement.pdf       # your real export (git-ignored)

# Phase 2a (live Sophtron aggregator pull — no files) + real golden-set eval
uv run python scripts/run_sophtron.py                          # pull real cards -> analyze
uv run python -m aegis.eval.run_eval private/golden_real.jsonl 0.75   # true accuracy on real data

# Phase 6 (MCP: server + client agent)
uv run python -m aegis.mcp.server                              # run the MCP server (stdio) standalone
uv run python scripts/run_mcp_agent.py "Should I pay my statement now?"   # agent uses the MCP tools

# Phase 3 (chat UI — ask anything about your money)
uv run python scripts/run_chat.py                             # Gradio chat @ http://127.0.0.1:7860

# Phase 3 (frontier model bake-off: cost vs accuracy across OpenAI models)
uv run python scripts/run_frontier_bakeoff.py                 # uses OPENAI_API_KEY; live OpenRouter prices
uv run python scripts/run_frontier_bakeoff.py private/golden_real.jsonl   # score on real data

# Phase 10 (feedback loop: correct -> golden set -> retrain)
uv run python scripts/run_feedback.py                         # review/correct UI @ http://127.0.0.1:7861
uv run python aegis/feedback/retrain.py                       # retrain from corrections, before/after acc
AEGIS_USE_SKLEARN=1 uv run python scripts/run_import.py       # route categorizer through retrained model
```

> ✅ Resolved: the notifier used to miscompute the savings total (LLM arithmetic —
> once reported $4.99 instead of $14.99). A deterministic guardrail
> (`aegis/crew/guardrails.py`) now computes the true total from the Phase-1
> detectors and forces the agent to state it, retrying with feedback if wrong.

---

## Skill-coverage scorecard

| Skill | Course | Phase |
|---|---|---|
| Web scraping + smart navigation (brochure gen) | LLM-Eng P1 | 2 |
| Multi-modal / vision (PDF & receipt parsing) | LLM-Eng P2 | 2 |
| Audio transcription / Whisper (voice expense notes) | LLM-Eng P3 | 2 |
| Function calling / tools | LLM-Eng P2 | 3 |
| Gradio UI + streaming | LLM-Eng (all) | 3 |
| Production RAG (Chroma, LangChain, chunking) | LLM-Eng P5 | 3 |
| Frontier LLM comparison (GPT/Claude/Gemini) | LLM-Eng | 3 & 9 |
| CrewAI (agents/tasks/crew, hierarchical, memory) | Agents P4/P5 | 4 |
| Guardrails | Agents P2 | 4 & 5 |
| OpenAI Agents SDK (agents, handoffs, tracing) | Agents P1–P3 | 5 |
| Deep Research multi-agent pattern | Agents P3 | 5 |
| Email sending / SDR pattern (SendGrid) | Agents P2 | 5 |
| MCP servers + clients + tools | Agents P8 | 6 |
| LangGraph (state graph, checkpointing) | Agents P6 | 7 |
| Browser automation / Operator (Playwright) | Agents P6 | 7 |
| Human-in-the-loop approval | Agents P6 | 7 |
| AutoGen (agent-creator) | Agents P7 | 8 |
| Code generation + execution in Docker (engineering team) | LLM-Eng P4 / Agents P5 | 8 |
| Fine-tuning frontier (OpenAI) | LLM-Eng P6 | 9 |
| LoRA/QLoRA open-source fine-tune + quantization + HuggingFace | LLM-Eng P7 | 9 |
| Open vs frontier model bake-off + selection | LLM-Eng P7 | 9 |
| Full observability dashboard (Langfuse/Phoenix) | Agents (tracing) | 10 |
| Feedback loop → golden set → retrain | (portfolio ask) | 10 |
| Deployment (Docker / HF Spaces) | both | 10 |

A few skills (Python→C++ 60,000x optimization, AutoGen) are slightly "demonstrate the
skill" rather than an obvious fit — they are remapped to the nearest natural analog and
flagged in their phase below.

---

## Phased plan

### Phase 1 — Foundation ✅ done
**Goal:** runnable ingestion → RAG → monitor → notify, plus eval + tracing.
**Skills:** RAG basics (embeddings, cosine search), structured outputs (Pydantic),
model routing (cheap vs frontier), evaluation harness with CI gate, observability seed,
autonomous notification.
**Key files:** `aegis/ingestion/*`, `aegis/rag/store.py`, `aegis/monitor/leaks.py`,
`aegis/notify/notifier.py`, `aegis/eval/run_eval.py`, `aegis/observability/tracing.py`.

### Phase 2 — Multi-modal & web ingestion

#### Phase 2a — Real card/bank ingestion: CSV + PDF + API ✅ done
**Goal:** make Aegis useful on *real* data from **any** institution — CSV or PDF export, or an
automated API pull — with **no card/bank names in the code**.
**Skills:** LLM-assisted schema mapping (headers → schema, alias-first then LLM fallback),
**LLM document structuring** (PDF text → structured transactions — the meeting-minutes
pattern), data cleaning/normalization, auto sign-detection, PII redaction (regulated-env
story), and **using the statement's own category column as a free eval set** (rules-vs-LLM +
zero-cost ground-truth stories).
**Delivered:**
- `aegis/sources/__init__.py` — `load_source()` factory (picks CSV vs PDF by extension)
- `aegis/sources/base.py` — `TransactionSource` protocol (source-agnostic downstream)
- `aegis/sources/redact.py` — card/account numbers → `****1234` before storage/LLM
- `aegis/sources/normalize.py` — strip `SQ *`, store #, city/state, phone from descriptors
- `aegis/sources/csv_mapper.py` — alias table first, LLM fallback for unmapped headers
- `aegis/sources/csv_source.py` — `CsvStatementSource` (auto-detects sign convention)
- `aegis/sources/pdf_source.py` — `PdfStatementSource` (pdfplumber text → redact → LLM JSON; regex fallback offline)
- `aegis/sources/api_source.py` — `ApiStatementSource` (provider-agnostic aggregator pull; removes the manual download/upload step; no files on disk)
- `scripts/run_import.py` — auto-detect CSV/PDF → redact → normalize → categorize → **real-data eval** → monitor
- `data/sample_card_statement.csv`, `data/sample_card_statement.pdf` (+ `scripts/make_sample_pdf.py`), `private/` (git-ignored)
**Result:** CSV → 100% categorizer accuracy vs statement labels on mappable rows;
PDF → all purchase lines extracted, summary rows ignored; API seam runs credential-free via
`demo_fetch`; 0 PII leaks across all paths.

#### Phase 2b — Multi-modal receipts, audio & web (remaining)
**Goal:** ingest photographed receipts (vision), voice notes, and enrich merchants from the web.
**Skills:** multi-modal vision (receipt image → transaction), Whisper audio
("I spent $40 cash on groceries" → transaction), web scraping + navigation (confirm a
subscription price hike from a vendor's pricing page — reuse of the brochure-generator skill).
**Deliverables:** `sources/receipt_image.py`, `ingestion/audio.py`, `tools/web_enrich.py`.

### Phase 3 — Production RAG + Chat UI ✅ done
**Goal:** turn the JSON store into a real vector DB and add a chat interface.
**Skills:** Chroma vector store (cosine, OpenAI embeddings), retrieval, **function calling**
(chat calls detectors + summaries + RAG), Gradio **streaming** chat.
**Delivered:**
- `aegis/analysis.py` — shared service layer (accounts, transactions, spending summary, leak
  scan; cached) reused by BOTH the chat and the MCP server, so behavior is identical.
- `aegis/rag/chroma_store.py` — Chroma-backed vector store (same `build_store`/`query` interface
  as the Phase-1 JSON store) with our EMBED_MODEL embeddings.
- `aegis/chat/agent.py` — streaming, tool-calling agent: resolves tools (shown as status), then
  streams a grounded answer; never invents numbers.
- `aegis/chat/app.py` + `scripts/run_chat.py` — Gradio chat at http://127.0.0.1:7860, pre-warms
  data + index on launch.
**Result:** grounded answers on live data — "restaurants" → Dining $399.29 (full category total,
via spending_summary), duplicate charge found via scan_for_leaks, semantic search matches coffee
shops without keyword overlap. Refactor also DRY'd the MCP server onto the same `analysis.py`.
**Frontier model bake-off (delivered):** `aegis/eval/frontier_bakeoff.py` + `scripts/run_frontier_bakeoff.py`
compare several OpenAI models on the categorizer task (accuracy / latency / tokens / ~cost), scored
against the golden set. Uses `OPENAI_API_KEY`; models to compare live in `MODELS` (or set
`AEGIS_FRONTIER_MODELS`). Per-token prices are fetched live from OpenRouter's public price list (no
key), with a built-in fallback. On the committed set, gpt-4o-mini matched gpt-4o at **100%** for
**~16x less cost** ($0.00013 vs $0.00214) — the "pick the cheapest model that clears the bar"
selection story.

### Phase 4 — CrewAI multi-agent core ✅ done
**Goal:** replace the single `find_leaks()` with a real crew (reuse `stock_picker` patterns).
**Skills:** CrewAI agents/tasks/crew (sequential process), memory, structured outputs
(`output_pydantic`), **task guardrails**. Phase-1 detectors are exposed as **agent tools**.
**Delivered:** analyst → risk_critic → notifier crew, with a deterministic
savings-total guardrail on the final task.
**Key files:** `aegis/crew/finance_crew.py`, `aegis/crew/tools.py`,
`aegis/crew/guardrails.py`, `aegis/crew/config/{agents,tasks}.yaml`, `scripts/run_crew.py`.
**Optional later:** a hierarchical manager variant to show CrewAI delegation.

### Phase 4.5 — Trust, Metrics & Observability ✅ done
**Goal:** measure and visualize how the LLM/agent system performs — the trust layer
that answers most production/interview questions.
**Skills:** LLM/agent evaluation (groundedness, LLM-as-judge), cost & token accounting,
latency tracking, a user-friendly performance dashboard (Gradio). Course source:
*LLM Engineering* model-evaluation + Gradio; *AI Agents* tracing.
**Delivered:**
- `aegis/observability/cost.py` — per-call token + USD accounting → `artifacts/llm_calls.jsonl`
- `aegis/eval/metrics.py` — deterministic groundedness + LLM-as-judge faithfulness
- `aegis/eval/run_metrics.py` — full scorecard → `artifacts/eval_history.jsonl`
- `aegis/dashboard/app.py` — Gradio dashboard (KPIs, quality/cost trends, calls & traces)
**Interview value:** ROI (savings ÷ cost), "explain without AUC" (the dashboard),
"measure success" (the scorecard).

### Phase 4.6 — Drift monitor (D3) ✅ done
**Goal:** detect silent quality/cost degradation in a live system — the answer to
"how did you handle drift or degradation?".
**Skills:** baseline vs latest comparison, regression thresholds, warn/fail
severity, CI/scheduler gating, alerting.
**Delivered:**
- `aegis/eval/drift_monitor.py` — rolling-baseline comparison (accuracy drop,
  groundedness/judge floors, cost/latency increase); exits 1 on hard regression.
- `scripts/run_drift_check.py` — scheduled job: measure → compare → notify on drift.
**Interview value:** "degradation trips an automated gate before users see it; I
kept a deterministic groundedness signal that can't drift with the provider's model."

### Phase 5 — OpenAI Agents SDK + Deep Research + SDR email
**Goal:** on-demand deep research ("should I refinance?") + proactive email digests.
**Skills:** OpenAI Agents SDK, handoffs, guardrails, OpenAI tracing, deep-research pattern,
SendGrid email (a monthly "money report" — the SDR skill applied to yourself).
**Deliverable:** research agent + weekly email digest.

### Phase 6 — MCP tool layer ✅ done
**Goal:** expose Aegis's live finance data + detectors as MCP tools an agent calls — the
Capstone "agents + MCP tools" pattern applied to real money.
**Skills:** MCP **server** (FastMCP), MCP **client**, tool schemas, autonomous tool-calling loop.
**Delivered:**
- `aegis/mcp/server.py` — FastMCP server exposing `list_accounts`, `spending_summary`,
  `scan_for_leaks`, `get_transactions` over stdio; pulls **live Sophtron** data (falls back to
  the bundled sample when no creds), categorizes + caches per window, and encodes credit-card
  balance semantics (negative balance = credit, `amount_owed` never < 0).
- `aegis/mcp/client.py` — MCP client that spawns the server, discovers tools, converts their
  schemas to OpenAI function-calling format, and runs a grounded tool-calling loop.
- `scripts/run_mcp_agent.py` — CLI: ask "should I pay my statement now?" and get a
  recommendation grounded entirely in tool output (balances, due dates, disputes, top category).
**Result:** on live data the agent autonomously calls 3 tools and returns correct balances/due
dates, flags the duplicate charge to dispute, and names the top spend category.
**Optional later:** external MCP servers (interest rates, market data) + CrewAI `MCPServerAdapter`
wiring so the Phase-4 crew consumes these tools too.

### Phase 7 — LangGraph "Sidekick" (act, don't just advise)
**Goal:** an operator that navigates the browser to research refi offers or draft a
cancellation, with user approval.
**Skills:** LangGraph state graph + checkpointing, Playwright browser automation (Operator),
human-in-the-loop approval gate.
**Deliverable:** `sidekick/graph.py` with an approve/reject step before any action.

### Phase 8 — AutoGen agent-creator + Docker code execution
**Goal:** an agent that spins up new specialized finance sub-agents, plus a code-executing
analyst.
**Skills:** AutoGen (agent creator); code generation + execution in Docker (the
"engineering team" + Python→C++ skill, remapped to: an analyst agent that writes and runs
Python to compute custom analytics over full transaction history — natural for a Spark /
finance-engineering background).
**Deliverables:** `agent_factory/` + a sandboxed `analyst_agent`.
> The two "forced fit" skills live here; frame them in the README as deliberate skill demos.

### Phase 9 — Fine-tuning & the model spectrum ✅ done
**Goal:** replace the LLM-fallback categorizer with a trained model, and quantify the
rules → classical ML → LLM → fine-tuned LLM tradeoff.
**Skills:** dataset construction; classical ML (TF-IDF + LogReg); OpenAI managed
fine-tuning; LoRA/QLoRA + quantization + HuggingFace; open-vs-frontier bake-off; model
evaluation (accuracy + latency + cost) on a held-out set.
**Delivered:**
- `aegis/finetune/dataset.py` — labeled train/val/test (chat + raw formats).
- `aegis/finetune/sklearn_model.py` — classical-ML categorizer (runs in-sandbox, $0).
- `aegis/finetune/openai_finetune.py` + `scripts/run_finetune_openai.py` — managed FT
  pipeline (upload → job → poll → save id), degrades gracefully.
- `aegis/finetune/qlora_colab.py` — Colab-ready QLoRA training of an open model.
- `aegis/finetune/bakeoff.py` + `scripts/run_bakeoff.py` — accuracy/latency/cost table.
- Categorizer honors `AEGIS_FT_MODEL` to swap in a fine-tuned model.
**Real outcome:** classical ML **100% / ~12 ms / $0** vs base `gpt-4o-mini`
**94% / ~550 ms / ~$0.0006** on the held-out set.
**Real-world finding:** OpenAI **deprecated self-serve fine-tuning** (403
`training_not_available`) — a strong argument for the open-weights QLoRA path. The
code + upload still work for orgs with legacy access.
**Interview value:** "rules vs classical ML vs LLM vs fine-tuning", "RAG vs
fine-tuning", and ROI — all backed by numbers.

### Phase 10 — Trust layer, feedback loop & deployment
**Goal:** production-grade and shippable.
**Skills:** Langfuse/Phoenix dashboards (upgrade the `@trace` decorator), feedback loop
(👍/👎 → golden set → next fine-tune), Docker + HF Spaces deployment.
**Deliverable:** deployed app + public write-up with eval numbers and architecture diagram.

**Feedback loop ✅ done.** Human-in-the-loop review UI (`scripts/run_feedback.py`) shows
recent transactions with the predicted category in an editable column. Corrections are
stored privately (`private/feedback.jsonl`), promoted into the human-verified golden set
(`private/golden_real.jsonl`, dedup by description), then folded into the classical-ML
categorizer's training data. `aegis/feedback/retrain.py` retrains and reports a **measured
before/after** on the golden set (in testing: 8 corrections lifted accuracy **54% → 75%**).
Set `AEGIS_USE_SKLEARN=1` to route the live categorizer's non-rule path through the
retrained model — closing the loop end-to-end (correct → retrain → used in production).
**Interview value:** "how did you handle drift/degradation and get people to trust it?" —
a concrete, measurable learning loop where user feedback demonstrably improves the model.
**HF Spaces deployment ✅ done** (sample-data demo, auto-deployed by `deploy-aegis-hf.yml`).
_Remaining in Phase 10:_ OpenTelemetry GenAI tracing (Langfuse) in place of the `@trace` stub.

---

## How the phases map back to the courses

- **Phases 2–3** = the *LLM Engineering* half (ingestion, RAG, UI, multi-modal, audio, scraping).
- **Phases 4–8** = the *AI Agents* half (all 5 frameworks: CrewAI, OpenAI Agents SDK, MCP, LangGraph, AutoGen).
- **Phase 9** = fine-tuning / LoRA / quantization capstone.
- **Phases 1 & 10** = the trust layer (eval, observability, feedback loop) — the real differentiator.

## Recommended sequencing

For a **portfolio piece**, Phases 1 → 5 + 9 already demonstrate ~80% of both courses and
tell a complete story. Phases 6–8 are "show every framework" completeness — sequence for
impact and stop when the story is compelling.

---

## Product direction (decided 2026-12-09): local-first finance guardian

Consumer assistants (ChatGPT, Claude, Gemini, …) now ship personal-finance features, so a
standalone finance chatbot is a commodity. Aegis is positioned as **a private, local-first
finance tool layer for the assistant you already use**: MCP server + Agent Skill, data
parsed on-device, trust layer (grounding, evals, injection hygiene) as the differentiator.
Open core: the MCP server stays MIT; paid features come later.

**v0.2.0 ✅ done** — statements folder, offline / local-LLM modes, prompt-injection
hardening, `data_source` labels, Agent Skill, config-only model swaps, 59-test suite + CI gate, packaging fixes
(see `CHANGELOG.md`).

**Next, in order (keep scope tight):**
1. Ship: merge, release 0.2.0 to PyPI, submit to MCP + skills directories, short launch post.
2. Validate: landing page + waitlist; 15–20 user conversations before building more.
3. Models: ✅ OpenAI tier refreshed in 0.2.1 by measurement (luna / terra / sol judge).
   Remaining: fund the gateway and run the cross-provider comparison; migrate tool calls to
   the Responses API; benchmark qwen4-35b-a3b locally; grow the chat check into a real eval.
4. Phase 8, trimmed: sandboxed code-executing analyst (replaces Chroma search over
   structured transactions). Drop the AutoGen agent-factory (AutoGen is in maintenance).
5. Phase 7: LangGraph approval-gated actions (draft a cancellation / dispute).
6. Phase 5, trimmed: scheduled weekly guardian report only.
7. Later: Plaid adapter, encrypted local store, MCP 2026-07-28 stateless spec when a
   remote endpoint is needed (stdio is unaffected).

Dropped: rebuilding the app in every framework; Phase 2b multimodal (commodity now).

---

## Future improvements — packaging (`aegis-finance-mcp` on PyPI)

Not blockers for `0.1.0`; nice follow-ups once the package is live.

- **Slim, MCP-first install via optional extras.** Today the single distribution pulls in
  every heavy dependency (`crewai`, `chromadb`, `gradio`, `pandas`, `scikit-learn`) even for
  someone who only wants the MCP server. Split them so the base install is lean and features
  are opt-in:
  - base (always): what `aegis.mcp.server` actually needs to run.
  - `[ui]` → `gradio` (chat, dashboard, feedback review).
  - `[crew]` → `crewai[tools]` (Phase 4 multi-agent crew).
  - `[rag]` → `chromadb` (semantic search).
  - `[ml]` → `scikit-learn`, `joblib` (classical categorizer + retraining).
  - `[all]` → everything (current behavior).

  Then `uvx aegis-finance-mcp` stays minimal and `pip install "aegis-finance-mcp[all]"`
  restores the full experience. Requires auditing each module's imports so the base
  import chain (`mcp/server.py` → `analysis.py` → …) never touches an extras-only package.

- **Expose the UIs as console scripts.** Add entry points (e.g. `aegis-chat`,
  `aegis-dashboard`, `aegis-feedback`) so installed users can launch the Gradio apps with
  `uvx`, since the `scripts/run_*.py` launchers are intentionally not shipped in the package.
