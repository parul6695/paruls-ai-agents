# aegis-finance-mcp

**Your private finance analyst, for the AI assistant you already use.**

Aegis is a local-first [MCP](https://modelcontextprotocol.io) server that reads your bank
and card statements **on your own machine**, finds money leaks (duplicate charges,
subscription price hikes), summarizes spending, and tracks balances and due dates. Plug it
into Claude, Cursor, or any MCP host and ask questions in plain English. Every number comes
from a tool reading your real data, so nothing is made up.

- **Local-first:** your statements are parsed on your computer. Aegis uploads nothing.
- **Works offline:** the core tools need no API key at all (`AEGIS_OFFLINE=1` guarantees it).
- **Grounded:** the assistant answers through tools, and every figure traces back to a transaction.
- **Injection-hardened:** merchant text is treated as untrusted data and sanitized before it
  reaches your assistant.

## Quick start (2 minutes)

**1. Add Aegis to your MCP host** (Claude Desktop, Cursor, Claude Code, …):

```json
{
  "mcpServers": {
    "aegis": { "command": "uvx", "args": ["aegis-finance-mcp"] }
  }
}
```

**2. Try it on demo data.** Ask: *"Scan my transactions for money leaks."*
With nothing configured, Aegis uses a bundled synthetic sample and labels results
`data_source: "sample"`.

**3. Use your real data.** Export CSV or PDF statements from your bank or card issuer and
drop them in:

```
~/.aegis/statements/
```

Then ask: *"Should I pay my statement now, or dispute anything first?"* Overlapping exports
are de-duplicated automatically. Card and account numbers are redacted on ingest.

## Tools

| Tool | What it does |
|---|---|
| `spending_summary` | Total spend and a full by-category breakdown |
| `scan_for_leaks` | Duplicate charges and subscription price increases, with monthly $ impact |
| `get_transactions` | Categorized transactions, filterable by category |
| `list_accounts` | Balances, amount owed, due dates (aggregator only) |

An **Agent Skill** (`skills/aegis-finance/SKILL.md` in the repo) teaches skills-compatible
assistants how to use these tools well.

## Configuration (all optional)

| Variable | Purpose |
|---|---|
| `AEGIS_STATEMENTS_DIR` | Where your exported statements live (default `~/.aegis/statements`) |
| `AEGIS_HOME` | Where Aegis keeps logs, models, and private data (default `~/.aegis`) |
| `AEGIS_OFFLINE=1` | Never call any LLM: rules + classical ML only |
| `AEGIS_LLM_BASE_URL` | Use a local model for the optional LLM fallback, e.g. Ollama at `http://localhost:11434/v1` |
| `OPENAI_API_KEY` | Optional cloud LLM fallback for categorizing unknown merchants and reading messy PDFs (PII is redacted first) |
| `SOPHTRON_USER_ID`, `SOPHTRON_ACCESS_KEY` | Optional live account aggregation instead of statement files |

**Privacy note:** Aegis itself sends nothing anywhere unless you configure a cloud LLM or
aggregator. Your MCP host's model does see the tool results you ask for. For a fully
on-device setup, pair Aegis with a local model and `AEGIS_OFFLINE=1`.

Aegis describes your spending. It does not provide financial, tax, or investment advice.

## Learn more

Architecture, evaluation stack, and roadmap:
<https://github.com/parul6695/paruls-ai-agents/tree/main/7_aegis>

MIT licensed.
