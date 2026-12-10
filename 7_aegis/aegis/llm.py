"""One wrapper for every chat-completion call, so swapping models is config-only.

Newer models reject parameters older ones accepted, and the rules change every release.
Instead of hardcoding which model names support what (a list that goes stale), each
known incompatibility is detected from the provider's error, retried once with the fix,
and remembered for that model for the rest of the process:

1. `temperature` rejected (reasoning models, e.g. gpt-6-luna) -> resend without it.
2. Tool calls rejected while reasoning is on ("Function tools with reasoning_effort are
   not supported ... set reasoning_effort to 'none'", e.g. gpt-6 series on Chat
   Completions) -> resend tool-calling turns with reasoning_effort="none".

Models that can't do tool calls on Chat Completions at all (e.g. gpt-6.2-sol, which
needs the Responses API) still raise, with a clear message.

Known models can skip the failed first attempt via AEGIS_NO_TEMPERATURE_MODELS and
AEGIS_NO_REASONING_TOOL_MODELS (comma-separated).
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)


def _env_set(name: str) -> set[str]:
    return {m.strip() for m in os.getenv(name, "").split(",") if m.strip()}


_NO_TEMPERATURE: set[str] = _env_set("AEGIS_NO_TEMPERATURE_MODELS")
_NO_REASONING_WITH_TOOLS: set[str] = _env_set("AEGIS_NO_REASONING_TOOL_MODELS")


def _rejects_temperature(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "temperature" in msg and any(w in msg for w in ("unsupported", "not support", "only the default", "invalid"))


def _rejects_tools_with_reasoning(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "function tools" in msg and "reasoning_effort" in msg and "'none'" in msg


class ModelNeedsResponsesAPI(RuntimeError):
    """The model can't do tool calls on Chat Completions; Aegis doesn't use /v1/responses yet."""


def _prepare(model: str, kwargs: dict, temperature: float | None) -> dict:
    call = dict(kwargs, model=model)
    if temperature is not None and model not in _NO_TEMPERATURE:
        call["temperature"] = temperature
    if call.get("tools") and model in _NO_REASONING_WITH_TOOLS:
        call["reasoning_effort"] = "none"
    return call


def chat_completion(client, *, model: str, temperature: float | None = None, **kwargs):
    """`client.chat.completions.create(...)`, tolerant of known model incompatibilities.

    Returns exactly what the SDK returns (a response, or a stream when stream=True).
    """
    for _ in range(3):  # at most one retry per known incompatibility
        call = _prepare(model, kwargs, temperature)
        try:
            return client.chat.completions.create(**call)
        except Exception as exc:  # noqa: BLE001 - SDK raises openai.BadRequestError; stay provider-agnostic
            if "temperature" in call and _rejects_temperature(exc):
                log.info("model %s rejects temperature; retrying without it", model)
                _NO_TEMPERATURE.add(model)
                continue
            if call.get("tools") and "reasoning_effort" not in call and _rejects_tools_with_reasoning(exc):
                log.info("model %s needs reasoning_effort=none for tool calls; retrying", model)
                _NO_REASONING_WITH_TOOLS.add(model)
                continue
            # Already retried with reasoning off and the model refuses that too (gpt-6.2-sol:
            # "'reasoning_effort' does not support 'none'"): tool calls need /v1/responses.
            if call.get("tools") and "reasoning_effort" in call and "reasoning_effort" in str(exc).lower():
                raise ModelNeedsResponsesAPI(
                    f"{model} cannot use tool calls via Chat Completions (it needs the Responses "
                    "API, not yet supported by Aegis). Use it only for non-tool roles "
                    "(AEGIS_CHEAP_MODEL / AEGIS_JUDGE_MODEL), or pick another AEGIS_SMART_MODEL."
                ) from exc
            raise
    return client.chat.completions.create(**_prepare(model, kwargs, temperature))
