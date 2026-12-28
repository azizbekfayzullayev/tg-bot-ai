import os

os.environ.setdefault("BOT_TOKEN", "123456789:AATestTokenForUnitTestsOnly")
os.environ.setdefault("BOT_MODE", "polling")
os.environ.setdefault("OLLAMA_BASE_URL", "http://localhost:11434")
os.environ.setdefault("OLLAMA_MODEL", "llama3")
os.environ.setdefault("WEBHOOK_PATH", "/webhook")
