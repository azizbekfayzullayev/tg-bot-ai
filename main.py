"""Telegram AI bot powered by aiogram 3, FastAPI, and a local Ollama model."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from html import escape
from typing import AsyncIterator

from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction, ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramUnauthorizedError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request

from config import Settings, get_settings
from ollama_client import OllamaError, generate_reply

logger = logging.getLogger(__name__)

TELEGRAM_MESSAGE_LIMIT = 4096
UNAVAILABLE_REPLY = (
    "Sorry, I could not reach the local language model just now. Please try again in a moment."
)
TEXT_ONLY_REPLY = "Please send a text message and I will reply with the local Llama model."

settings = get_settings()
dp = Dispatcher(storage=MemoryStorage())
bot: Bot | None = None


def setup_logging(level: str | None = None) -> None:
    logging.basicConfig(
        level=getattr(logging, (level or settings.log_level), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
    )


def get_bot() -> Bot:
    global bot
    if bot is None:
        token = settings.require_bot_token()
        bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    return bot


def split_telegram_message(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    return [text[i : i + limit] for i in range(0, len(text), limit)]


@dp.message(CommandStart())
async def handle_start(message: types.Message) -> None:
    name = escape(message.from_user.full_name) if message.from_user else "there"
    model = escape(settings.ollama_model)
    await message.answer(
        f"Hi {name}! I am a Telegram bot that answers with a local "
        f"<b>{model}</b> model via Ollama.\n\n"
        "Send me any text message to chat. Use /help for a short overview."
    )


@dp.message(Command("help"))
async def handle_help(message: types.Message) -> None:
    await message.answer(
        "Send a text message and I will generate a reply with the local Ollama model.\n"
        "Commands:\n"
        "/start — welcome message\n"
        "/help — this help text"
    )


@dp.message(F.text)
async def handle_text(message: types.Message) -> None:
    prompt = (message.text or "").strip()
    if not prompt:
        await message.answer(TEXT_ONLY_REPLY, parse_mode=None)
        return

    try:
        await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)
    except Exception:
        logger.debug("Could not send typing action", exc_info=True)

    try:
        reply = await generate_reply(prompt, settings)
    except OllamaError as exc:
        logger.warning("Ollama call failed for chat %s: %s", message.chat.id, exc)
        await message.answer(UNAVAILABLE_REPLY, parse_mode=None)
        return
    except Exception:
        logger.exception("Unexpected error while generating a reply")
        await message.answer(UNAVAILABLE_REPLY, parse_mode=None)
        return

    for chunk in split_telegram_message(reply):
        await message.answer(chunk, parse_mode=None)


@dp.message()
async def handle_non_text(message: types.Message) -> None:
    await message.answer(TEXT_ONLY_REPLY, parse_mode=None)


async def register_webhook(active_bot: Bot, cfg: Settings) -> None:
    webhook_url = cfg.full_webhook_url
    if not webhook_url:
        logger.warning(
            "WEBHOOK_URL is not set. The FastAPI server will start, but Telegram "
            "will not send updates until you register a public HTTPS webhook URL."
        )
        return

    try:
        await active_bot.set_webhook(
            url=webhook_url,
            secret_token=cfg.webhook_secret,
            drop_pending_updates=True,
        )
    except TelegramUnauthorizedError as exc:
        raise RuntimeError(
            "Telegram rejected BOT_TOKEN. Check the token from @BotFather."
        ) from exc
    except TelegramAPIError as exc:
        raise RuntimeError(f"Could not register the Telegram webhook: {exc}") from exc
    logger.info("Registered Telegram webhook at %s", webhook_url)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    active_bot = get_bot()
    await register_webhook(active_bot, settings)
    try:
        yield
    finally:
        global bot
        await active_bot.session.close()
        bot = None


app = FastAPI(
    title="Telegram AI Bot",
    description="FastAPI webhook endpoint for the aiogram 3 + Ollama Telegram bot.",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "mode": "webhook", "model": settings.ollama_model}


@app.post(settings.webhook_path)
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    if settings.webhook_secret and x_telegram_bot_api_secret_token != settings.webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")

    active_bot = get_bot()
    payload = await request.json()
    update = Update.model_validate(payload, context={"bot": active_bot})
    await dp.feed_update(active_bot, update)
    return {"ok": True}


async def run_polling() -> None:
    setup_logging()
    active_bot = get_bot()
    try:
        await active_bot.delete_webhook(drop_pending_updates=True)
        logger.info("Starting bot in polling mode with model %s", settings.ollama_model)
        await dp.start_polling(active_bot)
    except TelegramUnauthorizedError as exc:
        raise RuntimeError(
            "Telegram rejected BOT_TOKEN. Check the token from @BotFather."
        ) from exc
    except TelegramAPIError as exc:
        raise RuntimeError(f"Telegram API error while polling: {exc}") from exc
    finally:
        await active_bot.session.close()


def run_webhook() -> None:
    import uvicorn

    setup_logging()
    settings.require_bot_token()
    logger.info(
        "Starting webhook server on %s:%s (path %s)",
        settings.host,
        settings.port,
        settings.webhook_path,
    )
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=False)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Telegram AI bot.")
    parser.add_argument(
        "mode",
        nargs="?",
        choices=("polling", "webhook"),
        default=None,
        help="polling (default, easiest locally) or webhook (FastAPI/uvicorn)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    mode = args.mode or settings.bot_mode
    try:
        if mode == "webhook":
            run_webhook()
            return
        asyncio.run(run_polling())
    except RuntimeError as exc:
        setup_logging()
        logger.error("%s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
