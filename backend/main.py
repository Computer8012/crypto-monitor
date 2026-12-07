"""Entry point: one Python process runs the Telegram bot and the WebApi (ТП 4.7).

Run from the project root:  python -m backend.main
"""
import asyncio
import logging
import socket

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from backend.api import app
from backend.bot_handlers import UserMiddleware, router
from backend.config import BOT_TOKEN, CACHE_TTL, COINGECKO_API_KEY, DB_PATH, PORT, WEBAPP_URL
from backend.data.cache import Cache
from backend.data.coingecko_client import CoinGeckoClient
from backend.data.repository import Repository
from backend.services.coin_service import CoinService
from backend.services.favorites_service import FavoritesService
from backend.services.i18n import I18n

COMMANDS = ["start", "help", "price", "top", "fav", "lang"]


async def setup_bot_menu(bot: Bot, i18n: I18n) -> None:
    """Command list in both languages and the Mini App button next to the input field."""
    for lang, code in (("uk", None), ("en", "en")):
        commands = [BotCommand(command=c, description=i18n.t(f"cmd_{c}", lang)) for c in COMMANDS]
        await bot.set_my_commands(commands, language_code=code)
    if WEBAPP_URL:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text=i18n.t("menu_button", "uk"), web_app=WebAppInfo(url=WEBAPP_URL))
        )


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    # Layers from ТП 2.1: data access -> services -> interfaces
    repo = Repository(DB_PATH)
    coins = CoinService(CoinGeckoClient(COINGECKO_API_KEY), Cache(CACHE_TTL))
    favorites = FavoritesService(repo, coins)
    i18n = I18n()

    # WebApi gets the same services as the bot
    app.state.repo = repo
    app.state.coins = coins
    app.state.favorites = favorites

    # Connect to Telegram over IPv4 only: on some home networks IPv6 is announced but
    # does not work, and the bot hangs while connecting
    session = AiohttpSession()
    session._connector_init["family"] = socket.AF_INET
    bot = Bot(BOT_TOKEN, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(coins=coins, favorites=favorites, repo=repo, i18n=i18n)
    dp.message.outer_middleware(UserMiddleware(repo))
    dp.callback_query.outer_middleware(UserMiddleware(repo))
    dp.include_router(router)

    # Menu setup is a nice-to-have: never let a slow network block the bot from starting
    try:
        await asyncio.wait_for(setup_bot_menu(bot, i18n), timeout=15)
    except Exception as e:
        logging.warning("Could not set bot commands/menu button: %r", e)

    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=PORT, log_level="info"))
    try:
        await asyncio.gather(dp.start_polling(bot), server.serve())
    finally:
        await bot.session.close()
        repo.close()


if __name__ == "__main__":
    asyncio.run(main())
