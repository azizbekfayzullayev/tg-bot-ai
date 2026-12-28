"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None:
        return default
    stripped = value.strip()
    return stripped if stripped else default


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number, got {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    bot_token: str | None
    bot_mode: str
    webhook_url: str | None
    webhook_path: str
    webhook_secret: str | None
    host: str
    port: int
    ollama_base_url: str
    ollama_model: str
    ollama_timeout: float
    ollama_system_prompt: str
    log_level: str

    @property
    def full_webhook_url(self) -> str | None:
        """Public HTTPS URL Telegram should POST updates to."""
        if not self.webhook_url:
            return None
        base = self.webhook_url.rstrip("/")
        path = self.webhook_path if self.webhook_path.startswith("/") else f"/{self.webhook_path}"
        if base.endswith(path):
            return base
        return f"{base}{path}"

    def require_bot_token(self) -> str:
        if not self.bot_token:
            raise RuntimeError(
                "BOT_TOKEN is not set. Copy .env.example to .env and add the token from @BotFather."
            )
        return self.bot_token


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    mode = (_env("BOT_MODE", "polling") or "polling").lower()
    if mode not in {"polling", "webhook"}:
        raise ValueError("BOT_MODE must be 'polling' or 'webhook'")

    webhook_path = _env("WEBHOOK_PATH", "/webhook") or "/webhook"
    if not webhook_path.startswith("/"):
        webhook_path = f"/{webhook_path}"

    return Settings(
        bot_token=_env("BOT_TOKEN"),
        bot_mode=mode,
        webhook_url=_env("WEBHOOK_URL"),
        webhook_path=webhook_path,
        webhook_secret=_env("WEBHOOK_SECRET"),
        host=_env("HOST", "0.0.0.0") or "0.0.0.0",
        port=_env_int("PORT", 8000),
        ollama_base_url=(_env("OLLAMA_BASE_URL", "http://localhost:11434") or "http://localhost:11434").rstrip("/"),
        ollama_model=_env("OLLAMA_MODEL", "llama3") or "llama3",
        ollama_timeout=_env_float("OLLAMA_TIMEOUT", 60.0),
        ollama_system_prompt=_env(
            "OLLAMA_SYSTEM_PROMPT",
            "You are a helpful assistant chatting on Telegram. Keep replies clear and concise.",
        )
        or "You are a helpful assistant chatting on Telegram. Keep replies clear and concise.",
        log_level=(_env("LOG_LEVEL", "INFO") or "INFO").upper(),
    )
