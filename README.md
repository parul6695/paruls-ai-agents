# Parul's AI Agents

**Agentic AI engineering portfolio** — design, build, and deploy autonomous multi-agent systems end to end.

> Production-oriented stack: orchestration, tool use, memory, and real-world integrations — not just prompt demos.

---

## Tech stack

| Layer | Tools |
|-------|--------|
| **Orchestration** | OpenAI Agents SDK · CrewAI · LangGraph · AutoGen |
| **Models** | OpenAI · Anthropic · Google Gemini |
| **Interfaces** | Gradio · Jupyter |
| **Integrations** | MCP (Model Context Protocol) · HTTP APIs · PDF/RAG |
| **Runtime** | Python 3.12 · [uv](https://docs.astral.sh/uv/) |

---

## Featured projects

| Project | Stack | Description |
|---------|-------|-------------|
| **[Aegis](7_aegis/README.md)** — autonomous personal finance analyst & guardian | CrewAI · MCP · Chroma RAG · OpenAI · Gradio · scikit-learn | Ingests real bank/card statements, grounds answers in your own data (RAG), monitors for money leaks, and ships with **evaluation, observability, drift monitoring, and a feedback loop**. Packaged as an installable MCP server (`aegis-finance-mcp`). |

---

## Repository layout

| Directory | Purpose |
|-----------|---------|
| `1_digital_resume/` | Digital resume / personal site (deployed to a Hugging Face Space) |
| `2_openai/` | OpenAI Agents SDK — tools, handoffs, guardrails |
| `3_crew/` | CrewAI multi-agent crews |
| `4_langgraph/` | Stateful graphs, checkpoints, human-in-the-loop |
| `5_autogen/` | AutoGen agent teams |
| `6_mcp/` | Custom MCP servers and tool wiring |
| `7_aegis/` | **Aegis** — flagship autonomous personal-finance analyst (its own `uv` project; see its [README](7_aegis/README.md)) |
| `contributions/` | Standalone showcase projects |
| `me/` | Profile context for personal / career agents |

---

## Quick start

```bash
cd paruls-ai-agents
uv sync
cp .env.example .env   # add API keys
```

Most folders run against the shared root virtualenv. The flagship **Aegis** project
(`7_aegis/`) is its own isolated `uv` project because it depends on CrewAI — see
[`7_aegis/README.md`](7_aegis/README.md) for its quickstart:

```bash
cd 7_aegis && uv sync && uv run python scripts/run_chat.py   # grounded finance chat
```

---

## Publish to GitHub

```bash
git add .
git commit -m "Initial commit: Parul's AI Agents portfolio"
gh repo create paruls-ai-agents --public --description "Agentic AI portfolio — multi-agent systems with OpenAI SDK, CrewAI, LangGraph, AutoGen, MCP" --source=. --push
```

Pin the repo on your GitHub profile and link it from your resume and LinkedIn.

---

## About

**Parul** — builder of autonomous AI agents.  
_Update this section with your headline, LinkedIn, and email._
