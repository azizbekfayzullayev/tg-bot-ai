"""HTTP client for a local Ollama server."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from config import Settings, get_settings

logger = logging.getLogger(__name__)


class OllamaError(Exception):
    """Raised when Ollama cannot produce a usable reply."""


def _extract_reply(payload: dict[str, Any]) -> str:
    message = payload.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()

    response = payload.get("response")
    if isinstance(response, str) and response.strip():
        return response.strip()

    raise OllamaError("Ollama returned an empty response")


async def generate_reply(prompt: str, settings: Settings | None = None) -> str:
    """Send a user prompt to Ollama and return the model reply.

    Failures are logged and re-raised as ``OllamaError`` so callers can
    degrade gracefully instead of crashing the bot process.
    """
    cfg = settings or get_settings()
    url = f"{cfg.ollama_base_url}/api/chat"
    body = {
        "model": cfg.ollama_model,
        "messages": [
            {"role": "system", "content": cfg.ollama_system_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=cfg.ollama_timeout) as client:
            response = await client.post(url, json=body)
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException as exc:
        logger.error("Ollama request timed out after %s seconds", cfg.ollama_timeout)
        raise OllamaError("The local model timed out. Please try again.") from exc
    except httpx.HTTPStatusError as exc:
        logger.error(
            "Ollama returned HTTP %s for model %s",
            exc.response.status_code,
            cfg.ollama_model,
        )
        raise OllamaError("The local model returned an error. Please try again.") from exc
    except httpx.HTTPError as exc:
        logger.error("Could not reach Ollama at %s: %s", cfg.ollama_base_url, exc)
        raise OllamaError("The local model is unavailable. Please try again later.") from exc
    except ValueError as exc:
        logger.error("Ollama returned a non-JSON response: %s", exc)
        raise OllamaError("The local model returned an invalid response.") from exc

    if not isinstance(payload, dict):
        logger.error("Unexpected Ollama payload type: %s", type(payload).__name__)
        raise OllamaError("The local model returned an invalid response.")

    try:
        return _extract_reply(payload)
    except OllamaError:
        logger.error("Ollama payload missing reply text: %s", payload)
        raise
