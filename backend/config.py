import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "")
# Public HTTPS address of the Mini App (e.g. an ngrok URL during development)
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
PORT = int(os.getenv("PORT", "8000"))
DB_PATH = os.getenv("DB_PATH", "bot.db")

# Development only: lets the Mini App opened in a normal browser (outside Telegram)
# act as this Telegram user. Leave empty in production.
DEV_TELEGRAM_ID = int(os.getenv("DEV_TELEGRAM_ID") or 0)

# Data is considered fresh for 5 minutes (ТЗ 3.1.1, ТП 3.3)
CACHE_TTL = 300

SUPPORTED_LANGUAGES = ("uk", "en")
DEFAULT_LANGUAGE = "uk"
