"""One wrapper for every chat-completion call, so swapping models is config-only.

Why it exists: several newer (reasoning) models reject a custom `temperature` with a 400
error. Instead of hardcoding which model names support it — a list that goes stale every
release — we send `temperature`, and if the provider rejects that parameter we retry
without it and remember the model for the rest of the process.

Also honors AEGIS_NO_TEMPERATURE_MODELS (comma-separated) to skip the failed first call
for models you already know about.
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)

_NO_TEMPERATURE: set[str] = {
    m.strip() for m in os.getenv("AEGIS_NO_TEMPERATURE_MODELS", "").split(",") if m.strip()
}


def _rejects_temperature(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "temperature" in msg and any(w in msg for w in ("unsupported", "not support", "only the default", "invalid"))


def chat_completion(client, *, model: str, temperature: float | None = None, **kwargs):
    """`client.chat.completions.create(...)`, tolerant of models that reject temperature.

    Returns exactly what the SDK returns (a response, or a stream when stream=True).
    """
    if temperature is None or model in _NO_TEMPERATURE:
        return client.chat.completions.create(model=model, **kwargs)
    try:
        return client.chat.completions.create(model=model, temperature=temperature, **kwargs)
    except Exception as exc:  # noqa: BLE001 - SDK raises openai.BadRequestError; stay provider-agnostic
        if not _rejects_temperature(exc):
            raise
        log.info("model %s rejects temperature; retrying without it", model)
        _NO_TEMPERATURE.add(model)
        return client.chat.completions.create(model=model, **kwargs)
