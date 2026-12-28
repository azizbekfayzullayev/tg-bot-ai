import httpx
import pytest

from config import Settings
from ollama_client import OllamaError, generate_reply


def make_settings(**overrides) -> Settings:
    values = dict(
        bot_token="token",
        bot_mode="polling",
        webhook_url=None,
        webhook_path="/webhook",
        webhook_secret=None,
        host="0.0.0.0",
        port=8000,
        ollama_base_url="http://localhost:11434",
        ollama_model="llama3",
        ollama_timeout=5.0,
        ollama_system_prompt="You are helpful.",
        log_level="INFO",
    )
    values.update(overrides)
    return Settings(**values)


class DummyResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("POST", "http://localhost:11434/api/chat")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("error", request=request, response=response)

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class DummyClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.posted = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json):
        self.posted = {"url": url, "json": json}
        if self.error:
            raise self.error
        return self.response


@pytest.mark.asyncio
async def test_generate_reply_success(monkeypatch):
    client = DummyClient(
        DummyResponse({"message": {"role": "assistant", "content": "  Hello from Llama  "}})
    )
    monkeypatch.setattr("ollama_client.httpx.AsyncClient", lambda timeout: client)

    reply = await generate_reply("Hi", make_settings())

    assert reply == "Hello from Llama"
    assert client.posted["url"] == "http://localhost:11434/api/chat"
    assert client.posted["json"]["model"] == "llama3"
    assert client.posted["json"]["messages"][1]["content"] == "Hi"


@pytest.mark.asyncio
async def test_generate_reply_timeout(monkeypatch):
    client = DummyClient(error=httpx.TimeoutException("slow"))
    monkeypatch.setattr("ollama_client.httpx.AsyncClient", lambda timeout: client)

    with pytest.raises(OllamaError, match="timed out"):
        await generate_reply("Hi", make_settings())


@pytest.mark.asyncio
async def test_generate_reply_connection_error(monkeypatch):
    client = DummyClient(error=httpx.ConnectError("down"))
    monkeypatch.setattr("ollama_client.httpx.AsyncClient", lambda timeout: client)

    with pytest.raises(OllamaError, match="unavailable"):
        await generate_reply("Hi", make_settings())


@pytest.mark.asyncio
async def test_generate_reply_empty_payload(monkeypatch):
    client = DummyClient(DummyResponse({"message": {"content": "   "}}))
    monkeypatch.setattr("ollama_client.httpx.AsyncClient", lambda timeout: client)

    with pytest.raises(OllamaError, match="empty"):
        await generate_reply("Hi", make_settings())
