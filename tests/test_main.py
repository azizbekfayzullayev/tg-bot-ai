from dataclasses import replace

from fastapi.testclient import TestClient

import main
from main import app, parse_args, split_telegram_message


def test_split_telegram_message_keeps_short_text():
    assert split_telegram_message("hello") == ["hello"]


def test_split_telegram_message_chunks_long_text():
    text = "a" * 5000
    chunks = split_telegram_message(text)
    assert len(chunks) == 2
    assert "".join(chunks) == text
    assert all(len(chunk) <= 4096 for chunk in chunks)


def test_parse_args_defaults_to_none():
    args = parse_args([])
    assert args.mode is None


def test_parse_args_webhook():
    args = parse_args(["webhook"])
    assert args.mode == "webhook"


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "llama3"


def test_webhook_rejects_invalid_secret(monkeypatch):
    monkeypatch.setattr(main, "settings", replace(main.settings, webhook_secret="expected-secret"))

    with TestClient(app) as client:
        response = client.post("/webhook", json={"update_id": 1})

    assert response.status_code == 403


def test_webhook_accepts_update(monkeypatch):
    async def fake_feed_update(bot, update):
        return None

    monkeypatch.setattr(main.dp, "feed_update", fake_feed_update)

    with TestClient(app) as client:
        response = client.post(
            "/webhook",
            json={
                "update_id": 1,
                "message": {
                    "message_id": 1,
                    "date": 1,
                    "chat": {"id": 1, "type": "private"},
                    "text": "hello",
                },
            },
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True}
