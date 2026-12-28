import pytest

from config import get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_defaults(monkeypatch):
    monkeypatch.delenv("BOT_MODE", raising=False)
    monkeypatch.delenv("WEBHOOK_PATH", raising=False)
    monkeypatch.delenv("HOST", raising=False)
    monkeypatch.delenv("PORT", raising=False)
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_TIMEOUT", raising=False)
    monkeypatch.setenv("BOT_TOKEN", "token")

    settings = get_settings()

    assert settings.bot_token == "token"
    assert settings.bot_mode == "polling"
    assert settings.webhook_path == "/webhook"
    assert settings.host == "0.0.0.0"
    assert settings.port == 8000
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_model == "llama3"
    assert settings.ollama_timeout == 60.0


def test_full_webhook_url_appends_path(monkeypatch):
    monkeypatch.setenv("WEBHOOK_URL", "https://example.ngrok-free.app/")
    monkeypatch.setenv("WEBHOOK_PATH", "/webhook")

    settings = get_settings()

    assert settings.full_webhook_url == "https://example.ngrok-free.app/webhook"


def test_full_webhook_url_keeps_existing_path(monkeypatch):
    monkeypatch.setenv("WEBHOOK_URL", "https://example.ngrok-free.app/webhook")
    monkeypatch.setenv("WEBHOOK_PATH", "/webhook")

    settings = get_settings()

    assert settings.full_webhook_url == "https://example.ngrok-free.app/webhook"


def test_invalid_bot_mode(monkeypatch):
    monkeypatch.setenv("BOT_MODE", "smtp")

    with pytest.raises(ValueError, match="BOT_MODE"):
        get_settings()


def test_require_bot_token(monkeypatch):
    monkeypatch.delenv("BOT_TOKEN", raising=False)

    settings = get_settings()

    with pytest.raises(RuntimeError, match="BOT_TOKEN"):
        settings.require_bot_token()
