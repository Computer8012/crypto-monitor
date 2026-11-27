import httpx
from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from backend import coingecko
from backend.config import WEBAPP_URL

router = Router()


def fmt_change(change: float | None) -> str:
    if change is None:
        return "—"
    arrow = "🟢" if change >= 0 else "🔴"
    return f"{arrow} {change:+.2f}%"


def webapp_keyboard() -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Відкрити Крипто-монітор", web_app=WebAppInfo(url=WEBAPP_URL))]
        ]
    )


@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привіт! Я Крипто-монітор 👋\n\n"
        "/price btc — ціна монети\n"
        "/top — топ-10 криптовалют\n"
        "/help — допомога",
        reply_markup=webapp_keyboard(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Команди:\n"
        "/price <монета> — наприклад, /price eth\n"
        "/top — топ-10 за капіталізацією"
    )


@router.message(Command("price"))
async def cmd_price(message: Message, command: CommandObject):
    if not command.args:
        await message.answer("Вкажіть монету, наприклад: /price btc")
        return
    try:
        p = await coingecko.get_price(command.args)
    except coingecko.CoinNotFound:
        await message.answer("Монету не знайдено 🤷")
        return
    except httpx.HTTPError:
        await message.answer("Сервіс курсів зараз недоступний, спробуйте пізніше.")
        return
    await message.answer(
        f"<b>{p['id']}</b>\n"
        f"Ціна: ${p['price']:,}\n"
        f"За 24 год: {fmt_change(p['change_24h'])}"
    )


@router.message(Command("top"))
async def cmd_top(message: Message):
    try:
        coins = await coingecko.get_top(10)
    except httpx.HTTPError:
        await message.answer("Сервіс курсів зараз недоступний, спробуйте пізніше.")
        return
    lines = [
        f"{i}. <b>{c['symbol']}</b> — ${c['price']:,} {fmt_change(c['change_24h'])}"
        for i, c in enumerate(coins, 1)
    ]
    await message.answer("\n".join(lines), reply_markup=webapp_keyboard())


@router.message(F.text)
async def fallback(message: Message):
    await message.answer("Не зрозумів 🙂 Спробуйте /help")
