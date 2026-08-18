# Aegis — live demo runbook

A tight, "show don't tell" script for presenting Aegis to a technical audience.
Target length: **8–12 minutes**. Everything below is copy-paste runnable.

---

## 0. The 30-second framing (say this first)

- **What it is:** "Aegis is an autonomous personal-finance analyst. It connects to my
  real credit cards, categorizes every transaction, hunts for money leaks (duplicate
  charges, subscription hikes), and answers plain-English questions — and it ships with
  evaluation, observability, and a feedback loop, not just a demo."
- **How it's built:** "Python + OpenAI (`gpt-4o-mini` for categorization, `gpt-4o` for
  reasoning), CrewAI for a multi-agent analyst→critic→notifier crew, Chroma for RAG,
  scikit-learn for a classical categorizer, an MCP server so any agent host can call it,
  and Gradio for the UI. A shared `analysis.py` service layer grounds every interface on
  the same live data."
- **Builder takeaway:** "For a narrow, high-volume task, don't reach for an LLM by default
  — a TF-IDF classifier was more accurate, ~40× faster, and free. And wrap the LLM in a
  deterministic guardrail so it can't invent numbers. Those two calls are the whole
  trust story."

---

## Pre-flight (do this BEFORE you're on stage)

```bash
cd 7_aegis

# 1. Confirm creds (real demo runs on live cards; public link runs on sample).
#    .env should have OPENAI_API_KEY and, for live data, SOPHTRON_USER_ID/ACCESS_KEY.

# 2. Pre-warm metrics + traces so the dashboard isn't empty on stage.
uv run python aegis/eval/run_metrics.py

# 3. Launch the unified app (pre-warms the vector index; first question is instant).
uv run python scripts/run_app.py     # → http://127.0.0.1:7870
```

Open `http://127.0.0.1:7870` and leave it on the **💸 Ask Aegis** tab. The blue header
shows badges (`Data: 🟢 Live cards`, `LLM: 🟢 OpenAI · gpt-4o`) — point at them so the
audience knows this is real.

> **Fallback:** if stage wifi is flaky, unset the Sophtron vars so it runs on the bundled
> sample data offline: `SOPHTRON_USER_ID= SOPHTRON_ACCESS_KEY= uv run python scripts/run_app.py`.
> Keep a screen-recording of the 5 beats as a last resort.

---

## A live URL to share with the audience

**Primary (works anywhere, no hosting): a temporary public link from your machine.**
Gradio can expose the running app on a `*.gradio.live` URL (~72h) — zero cost, no PRO,
no deploy:

```bash
cd 7_aegis && uv run python scripts/run_app.py --share      # prints https://xxxx.gradio.live
```

- Runs on **your real data locally**, but reachable by anyone with the link.
- Stop the process to take the link down. Only use `--share` while you want it public.
- Equivalent: `AEGIS_SHARE=1 uv run python scripts/run_app.py`.

**Permanent (optional): the Hugging Face Space (sample data, safe to be public).**
Deployed via `.github/workflows/deploy-aegis-hf.yml` from `space_app.py` (which strips
aggregator creds and forces the bundled sample). Requires a **CPU basic (free)** Space —
if HF shows a PRO/ZeroGPU wall, that's an account/hardware state, not the code (hardware
is chosen at Space-creation time before HF reads the repo). Add `OPENAI_API_KEY` as a
Space secret for LLM answers.

**Installable server (for the MCP beat): live on PyPI.**

```bash
uvx aegis-finance-mcp        # any machine, pulls from https://pypi.org/project/aegis-finance-mcp/
```

---

## The 5-beat demo (show, don't tell)

### Beat 1 — Grounded chat (the wow) · ~2 min · tab "💸 Ask Aegis"
Type, one at a time:
1. `Where is most of my money going?`
2. `How much did I spend on restaurants?`
3. `Any duplicate charges or price hikes I should worry about?`

**Point out:** the UI shows *which tools were called* before the answer streams. Say:
"Every dollar figure traces to a tool call — the model is not allowed to do arithmetic
or invent numbers."

### Beat 2 — Multi-agent orchestration + guardrail · ~2 min · terminal
```bash
uv run python scripts/run_crew.py
```
Narrate the crew: **analyst → risk-critic → notifier**. Watch the **guardrail fire** and
correct the savings total. Say: "This is the deterministic seatbelt — the guardrail
recomputes the true total in Python and rejects the agent's answer if it doesn't match."

### Beat 3 — MCP: Aegis as a reusable product · ~2 min · Cursor/Claude Desktop
In an MCP host that has `aegis-finance-mcp` wired up, ask:
`Should I pay my credit-card statement now, or dispute anything first?`

**Point out:** the host is calling *your* MCP tools (`list_accounts`, `spending_summary`,
`scan_for_leaks`). Say: "It's not a script — it's an installable server any agent can consume:
`uvx aegis-finance-mcp`."

### Beat 4 — The trust layer · ~2 min · tab "📊 Observability"
Click **Run metrics now**, then walk the KPIs: categorization accuracy, groundedness,
LLM-judge, **cost per run and ROI (savings ÷ cost)**, latency, and the quality-over-time
trend. Say: "This is what separates a product from a prompt — I can prove quality, cost,
and catch drift before users do."

### Beat 5 — The feedback loop (closer) · ~2 min · tab "✍️ Review & correct"
1. Edit one wrong category in the **corrected** column → **Save corrections**.
2. Click **Promote to golden + retrain**.
3. Show the **measured before/after accuracy jump**.

Say: "The user can *fix* the model. Corrections become golden-set truth, the classical
model retrains, and the new model goes live — correct → learn → deploy, closed."

---

## Show the internals (if asked / for the deep-dive slot)

Open these side-by-side — this is the "expose the guts" moment:

| File | Why it's the interesting part |
|---|---|
| `aegis/analysis.py` | The seam — one service layer every interface (chat, crew, MCP) grounds on |
| `aegis/crew/guardrails.py` | The deterministic check that stops the LLM inventing totals |
| `aegis/sources/sophtron_source.py` | Real-world mess: HMAC auth + de-duping mirror DEBIT/CREDIT postings |
| `aegis/ingestion/categorizer.py` | The "rules → classical ML → LLM" cascade (cheap path first) |
| `aegis/mcp/server.py` | ~40 lines turning the whole thing into an installable MCP server |

Architecture + reading path: see [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## Tool comparisons (a high-signal slide)

| Decision | What I tried | Winner & why |
|---|---|---|
| Categorizer | rules → classical ML → LLM → fine-tuned | **Classical ML** for known merchants (accurate, ~ms, $0); LLM for the long tail |
| Model tier | `gpt-4o` vs `gpt-4o-mini` | **mini** — matched accuracy at a fraction of the cost (frontier bake-off) |
| Fine-tuning | OpenAI FT vs QLoRA | OpenAI self-serve **deprecated** → QLoRA (you own the weights) |
| Grounding | trust LLM math vs deterministic guardrail | **Guardrail** — LLMs are unreliable at arithmetic |
| Ingestion | manual CSV/PDF vs aggregator API | **API** — no PII on disk, revocable token, auto-sync |
| RAG store | numpy cosine vs Chroma | **Chroma** for chat; numpy fallback keeps it dependency-free offline |

---

## Reset between runs

```bash
# The feedback loop writes to private/ ; reset if you want a clean "before" for beat 5.
# (Only touch these if you deliberately want to re-demo the accuracy jump.)
#   private/feedback.jsonl        <- corrections captured in the UI
#   private/golden_real.jsonl     <- promoted golden set
```

---

## One-command cheat sheet

```bash
cd 7_aegis
uv run python aegis/eval/run_metrics.py     # populate the dashboard
uv run python scripts/run_app.py            # unified UI  → :7870
uv run python scripts/run_crew.py           # beat 2: multi-agent + guardrail
uvx aegis-finance-mcp                        # beat 3: MCP server for a host
```
