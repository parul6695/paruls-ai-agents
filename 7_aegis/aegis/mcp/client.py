"""Aegis MCP client — an LLM agent that consumes the Aegis MCP server's tools.

Spawns `aegis.mcp.server` over stdio, discovers its tools, hands their schemas to
the model, and runs a tool-calling loop so the agent can autonomously pull live
balances, scan for leaks, and answer questions like "should I pay my statement now?".
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from aegis.llm import chat_completion
from aegis.config import SMART_MODEL, get_client
from aegis.observability.cost import log_llm_call

for _n in ("httpx", "openai"):
    logging.getLogger(_n).setLevel(logging.WARNING)

_SYSTEM = (
    "You are Aegis, an autonomous personal-finance guardian. Answer the user's question "
    "using ONLY the MCP tools provided — never invent balances, dates, or dollar amounts. "
    "Typical flow for 'should I pay?': call list_accounts (balance + days_until_due), "
    "scan_for_leaks (disputes to resolve before paying), and spending_summary for context. "
    "Then give a clear recommendation: pay now / pay after disputing X / etc., with the key "
    "numbers and any due-date urgency. Be concise and concrete."
)


def _tools_to_openai(mcp_tools) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.inputSchema or {"type": "object", "properties": {}},
            },
        }
        for t in mcp_tools
    ]


def _server_params() -> StdioServerParameters:
    # Reuse the current interpreter (uv venv) and pass env so the server sees API keys.
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "aegis.mcp.server"],
        env=dict(os.environ),
    )


async def _run(question: str, max_steps: int = 8, verbose: bool = True) -> str:
    client = get_client()
    if client is None:
        return "No OpenAI client configured (set OPENAI_API_KEY)."

    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            tools = _tools_to_openai(listed.tools)
            if verbose:
                print(f"[mcp] connected — tools: {', '.join(t.name for t in listed.tools)}\n")

            messages: list[dict] = [
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": question},
            ]

            for _ in range(max_steps):
                resp = chat_completion(client, 
                    model=SMART_MODEL, temperature=0.2, messages=messages, tools=tools,
                )
                log_llm_call("mcp.agent", SMART_MODEL, resp.usage)
                msg = resp.choices[0].message

                if not msg.tool_calls:
                    return (msg.content or "").strip()

                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )
                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments or "{}")
                    if verbose:
                        print(f"[mcp] -> {tc.function.name}({args})")
                    result = await session.call_tool(
                        tc.function.name, args, read_timeout_seconds=timedelta(seconds=180)
                    )
                    text = "\n".join(c.text for c in result.content if getattr(c, "text", None))
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": text or "(no output)"})

            return "Stopped after max steps without a final answer."


def ask(question: str, verbose: bool = True) -> str:
    return asyncio.run(_run(question, verbose=verbose))
