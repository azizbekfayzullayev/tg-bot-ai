# Telegram AI Bot

A Telegram chatbot that answers messages with a **local Llama 3 model** served by [Ollama](https://ollama.com/). The bot is built with **aiogram 3** and can run in long-polling mode for local development or behind a **FastAPI** webhook in production-style setups.

## Features

- Chat with a local `llama3` model from Telegram
- `/start` and `/help` commands
- Long polling for a simple local run
- FastAPI webhook endpoint with optional Telegram secret-token checks
- Configuration via environment variables (`.env`)
- Graceful replies when Ollama is unreachable, slow, or returns an error

## Architecture

```mermaid
flowchart LR
    User[Telegram user] --> Telegram[Telegram Bot API]
    Telegram -->|polling or webhook| Dispatcher[aiogram 3 Dispatcher]
    Dispatcher --> Handlers[Message handlers]
    Handlers --> Ollama[Ollama llama3]
    Ollama --> Handlers
    Handlers --> Telegram
    FastAPI[FastAPI /webhook] --> Dispatcher
    Telegram -.->|webhook mode| FastAPI
```

In **polling** mode the bot asks Telegram for updates. In **webhook** mode Telegram POSTs updates to FastAPI, which forwards them to the same aiogram dispatcher. Both modes send the user text to Ollama and return the model reply to the chat.

## Prerequisites

- Python 3.11 or newer
- [Ollama](https://ollama.com/) installed and running locally
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- Optional: [ngrok](https://ngrok.com/) or another HTTPS tunnel if you want to try webhook mode locally

## Configuration

Copy the example file and edit the values:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `BOT_TOKEN` | _(required)_ | Token from BotFather |
| `BOT_MODE` | `polling` | `polling` or `webhook` |
| `WEBHOOK_URL` | unset | Public HTTPS base URL for webhook mode |
| `WEBHOOK_PATH` | `/webhook` | Path FastAPI listens on for Telegram updates |
| `WEBHOOK_SECRET` | unset | Optional secret Telegram sends with each webhook request |
| `HOST` | `0.0.0.0` | Bind address for the webhook server |
| `PORT` | `8000` | Bind port for the webhook server |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama HTTP API |
| `OLLAMA_MODEL` | `llama3` | Model name passed to Ollama |
| `OLLAMA_TIMEOUT` | `60` | Seconds to wait for a model reply |
| `OLLAMA_SYSTEM_PROMPT` | short helpful-assistant prompt | System message sent with each chat |
| `LOG_LEVEL` | `INFO` | Python logging level |

`WEBHOOK_URL` can be the public origin (`https://example.ngrok-free.app`) or the full webhook URL. The bot appends `WEBHOOK_PATH` when needed.

## Local setup

1. Clone the repository and create a virtual environment:

```bash
git clone https://github.com/azizbekfayzullayev/tg-bot-ai.git
cd tg-bot-ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Pull and start the model:

```bash
ollama pull llama3
ollama serve
```

`ollama serve` is needed only if the Ollama app or service is not already running.

3. Create `.env` from `.env.example` and set `BOT_TOKEN`.

## Run the bot

### Polling (recommended locally)

Polling is the simplest local option and talks to Telegram directly:

```bash
python main.py
# or
python main.py polling
```

Open Telegram, find your bot, send `/start`, then send a normal text message.

### Webhook (FastAPI + uvicorn)

1. Expose the local server, for example with ngrok:

```bash
ngrok http 8000
```

2. Set `WEBHOOK_URL` in `.env` to the HTTPS URL ngrok prints, and set `BOT_MODE=webhook` if you want `python main.py` to start the server.

3. Start the webhook server with either command:

```bash
python main.py webhook
# or
uvicorn main:app --host 0.0.0.0 --port 8000
```

On startup the app registers `WEBHOOK_URL` + `WEBHOOK_PATH` with Telegram. Check that the process is up:

```bash
curl http://127.0.0.1:8000/health
```

## Example usage

In Telegram:

```text
/start
Hello! What can you help me with?

/help
Explain what a webhook is in two sentences.
```

The bot shows a typing indicator, sends your text to Ollama, and replies with the model output. If Ollama is down, the bot stays online and asks you to try again.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests cover configuration parsing, Ollama success and failure paths, and the FastAPI health/webhook routes. They mock HTTP calls and run without a local Ollama server.

## Project layout

```text
.
├── main.py              # Bot entrypoint, handlers, polling, and FastAPI app
├── config.py            # Environment-based settings
├── ollama_client.py     # Ollama HTTP client and error handling
├── requirements.txt     # Runtime dependencies
├── requirements-dev.txt # Test dependencies
├── .env.example         # Documented configuration template
├── pytest.ini           # Test runner configuration
├── LICENSE
├── README.md
└── tests/               # Unit and API tests
```

## License

This project is licensed under the [MIT License](LICENSE). Copyright (c) 2025-2026 Azizbek Fayzullayev.
