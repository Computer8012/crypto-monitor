"""Telegram bot commands (ТП 5.1).

Handlers only take the user's action and show the result; all logic is in the
services (ТП 2.2). Services are injected by aiogram by parameter name
(see Dispatcher(...) in main.py); `user` and `lang` come from UserMiddleware.
"""
import html
from datetime import datetime
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from backend.config import SUPPORTED_LANGUAGES, WEBAPP_URL
from backend.data.repository import Repository
from backend.models import Coin, DataResult, User
from backend.services.coin_service import CoinNotFound, CoinService, QueryTooShort, ServiceUnavailable
from backend.services.favorites_service import FavoritesService
from backend.services.i18n import I18n, language_from_telegram

router = Router()

CALLBACK_LIMIT = 64  # Telegram limit for callback_data, bytes


# --- middleware: registers the user and passes their language to handlers ---
class UserMiddleware(BaseMiddleware):
    def __init__(self, repo: Repository):
        self.repo = repo

    async def __call__(
        self,
        handler: Callable[[Any, dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")
        if tg_user:
            user = self.repo.get_or_create_user(tg_user.id, language_from_telegram(tg_user.language_code))
            data["user"] = user
            data["lang"] = user.language
        return await handler(event, data)


# --- formatting ---------------------------------------------------------------
def fmt_price(price: float | None) -> str | None:
    if price is None:
        return None
    if price >= 1:
        return f"{price:,.2f}"
    if price >= 0.01:
        return f"{price:.4f}"
    return f"{price:.8f}".rstrip("0").rstrip(".")


def fmt_change(change: float | None) -> str | None:
    if change is None:
        return None
    arrow = "🟢" if change >= 0 else "🔴"
    return f"{arrow} {change:+.2f}%"


def fmt_time(dt: datetime) -> str:
    local = dt.astimezone()
    if local.date() == datetime.now().astimezone().date():
        return local.strftime("%H:%M")
    return local.strftime("%d.%m %H:%M")


def stale_line(i18n: I18n, lang: str, *results: DataResult) -> str:
    """'Data as of HH:MM' when backup data is shown (ТЗ 3.1.1)."""
    stale = [r for r in results if r.is_stale]
    if not stale:
        return ""
    oldest = min(r.updated_at for r in stale)
    return "\n\n" + i18n.t("stale", lang, time=fmt_time(oldest))


def coin_card(coin: Coin, i18n: I18n, lang: str) -> str:
    dash = i18n.t("no_data", lang)
    return i18n.t(
        "coin_card",
        lang,
        name=html.escape(coin.name),
        symbol=html.escape(coin.symbol),
        price=fmt_price(coin.price) or dash,
        change=fmt_change(coin.change_24h) or dash,
    )


def cb(data: str) -> str | None:
    return data if len(data.encode()) <= CALLBACK_LIMIT else None


def fav_button(coin_id: str, is_fav: bool, i18n: I18n, lang: str) -> InlineKeyboardButton:
    key = "fav_remove_button" if is_fav else "fav_add_button"
    return InlineKeyboardButton(text=i18n.t(key, lang), callback_data=cb(f"fav:toggle:{coin_id}"))


def coin_keyboard(coin: Coin, others: list[Coin], is_fav: bool, i18n: I18n, lang: str) -> InlineKeyboardMarkup:
    rows = []
    if cb(f"fav:toggle:{coin.id}"):
        rows.append([fav_button(coin.id, is_fav, i18n, lang)])
    for other in others:
        data = cb(f"coin:{other.id}")
        if data:
            rows.append([InlineKeyboardButton(text=f"{other.name} ({other.symbol})", callback_data=data)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def app_keyboard(i18n: I18n, lang: str) -> InlineKeyboardMarkup | None:
    if not WEBAPP_URL:
        return None
    button = InlineKeyboardButton(text=i18n.t("open_app_button", lang), web_app=WebAppInfo(url=WEBAPP_URL))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def safe_edit(message: Message, text: str, markup: InlineKeyboardMarkup | None) -> None:
    try:
        await message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        pass  # "message is not modified"


# --- commands -----------------------------------------------------------------
@router.message(Command("start"))
async def cmd_start(message: Message, i18n: I18n, lang: str):
    await message.answer(i18n.t("start", lang), reply_markup=app_keyboard(i18n, lang))


@router.message(Command("help"))
async def cmd_help(message: Message, i18n: I18n, lang: str):
    await message.answer(i18n.t("help", lang), reply_markup=app_keyboard(i18n, lang))


@router.message(Command("price"))
async def cmd_price(
    message: Message,
    command: CommandObject,
    coins: CoinService,
    favorites: FavoritesService,
    i18n: I18n,
    lang: str,
    user: User,
):
    if not command.args:
        await message.answer(i18n.t("price_usage", lang))
        return
    try:
        found = await coins.search(command.args)
    except QueryTooShort:
        await message.answer(i18n.t("query_too_short", lang))
        return
    except ServiceUnavailable:
        await message.answer(i18n.t("unavailable", lang))
        return

    if not found.data:
        await message.answer(i18n.t("not_found", lang, query=html.escape(command.args.strip())))
        return

    best, others = found.data[0], found.data[1:]
    try:
        result = await coins.get_coin(best.id)  # served from cache, filled by search()
        coin = result.data
    except (ServiceUnavailable, CoinNotFound):
        result, coin = found, best

    is_fav = coin.id in favorites.ids(user.telegram_id)
    text = coin_card(coin, i18n, lang) + stale_line(i18n, lang, found, result)
    await message.answer(text, reply_markup=coin_keyboard(coin, others, is_fav, i18n, lang))


@router.message(Command("top"))
async def cmd_top(message: Message, coins: CoinService, i18n: I18n, lang: str):
    try:
        result = await coins.get_top(10)
    except ServiceUnavailable:
        await message.answer(i18n.t("unavailable", lang))
        return
    dash = i18n.t("no_data", lang)
    lines = [i18n.t("top_title", lang), ""]
    for i, c in enumerate(result.data, 1):
        lines.append(
            f"{i}. <b>{html.escape(c.symbol)}</b> — ${fmt_price(c.price) or dash} {fmt_change(c.change_24h) or ''}"
        )
    await message.answer("\n".join(lines) + stale_line(i18n, lang, result), reply_markup=app_keyboard(i18n, lang))


async def render_favorites(
    user: User, favorites: FavoritesService, i18n: I18n, lang: str
) -> tuple[str, InlineKeyboardMarkup | None]:
    result = await favorites.list_with_prices(user.telegram_id)
    if not result.data:
        return i18n.t("fav_empty", lang), None
    dash = i18n.t("no_data", lang)
    lines = [i18n.t("fav_title", lang), ""]
    buttons = []
    for c in result.data:
        lines.append(
            f"• <b>{html.escape(c.symbol)}</b> {html.escape(c.name)} — "
            f"${fmt_price(c.price) or dash} {fmt_change(c.change_24h) or ''}"
        )
        data = cb(f"fav:rm:{c.id}")
        if data:
            buttons.append(InlineKeyboardButton(text=f"✕ {c.symbol}", callback_data=data))
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    markup = InlineKeyboardMarkup(inline_keyboard=rows) if rows else None
    return "\n".join(lines) + stale_line(i18n, lang, result), markup


@router.message(Command("fav"))
async def cmd_fav(message: Message, favorites: FavoritesService, i18n: I18n, lang: str, user: User):
    try:
        text, markup = await render_favorites(user, favorites, i18n, lang)
    except ServiceUnavailable:
        await message.answer(i18n.t("unavailable", lang))
        return
    await message.answer(text, reply_markup=markup)


@router.message(Command("lang"))
async def cmd_lang(message: Message, i18n: I18n, lang: str):
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇦 Українська", callback_data="lang:uk"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
            ]
        ]
    )
    await message.answer(i18n.t("lang_choose", lang), reply_markup=markup)


# --- buttons ------------------------------------------------------------------
@router.callback_query(F.data.startswith("coin:"))
async def on_coin(callback: CallbackQuery, coins: CoinService, favorites: FavoritesService, i18n: I18n, lang: str, user: User):
    coin_id = callback.data.split(":", 1)[1]
    try:
        result = await coins.get_coin(coin_id)
    except (ServiceUnavailable, CoinNotFound):
        await callback.answer(i18n.t("unavailable", lang), show_alert=True)
        return
    coin = result.data
    is_fav = coin.id in favorites.ids(user.telegram_id)
    text = coin_card(coin, i18n, lang) + stale_line(i18n, lang, result)
    await safe_edit(callback.message, text, coin_keyboard(coin, [], is_fav, i18n, lang))
    await callback.answer()


@router.callback_query(F.data.startswith("fav:toggle:"))
async def on_fav_toggle(callback: CallbackQuery, favorites: FavoritesService, i18n: I18n, lang: str, user: User):
    coin_id = callback.data.split(":", 2)[2]
    if coin_id in favorites.ids(user.telegram_id):
        favorites.remove(user.telegram_id, coin_id)
        is_fav, note = False, i18n.t("fav_removed", lang)
    else:
        try:
            added = await favorites.add(user.telegram_id, coin_id)
        except (ServiceUnavailable, CoinNotFound):
            await callback.answer(i18n.t("unavailable", lang), show_alert=True)
            return
        is_fav, note = True, i18n.t("fav_added" if added else "fav_already", lang)

    # Swap only the favorites button, keep the other-matches buttons
    markup = callback.message.reply_markup
    if markup and markup.inline_keyboard:
        rows = [list(r) for r in markup.inline_keyboard]
        rows[0] = [fav_button(coin_id, is_fav, i18n, lang)]
        try:
            await callback.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        except TelegramBadRequest:
            pass
    await callback.answer(note)


@router.callback_query(F.data.startswith("fav:rm:"))
async def on_fav_remove(callback: CallbackQuery, favorites: FavoritesService, i18n: I18n, lang: str, user: User):
    coin_id = callback.data.split(":", 2)[2]
    favorites.remove(user.telegram_id, coin_id)
    try:
        text, markup = await render_favorites(user, favorites, i18n, lang)
    except ServiceUnavailable:
        text, markup = i18n.t("unavailable", lang), None
    await safe_edit(callback.message, text, markup)
    await callback.answer(i18n.t("fav_removed", lang))


@router.callback_query(F.data.startswith("lang:"))
async def on_lang(callback: CallbackQuery, repo: Repository, i18n: I18n, user: User):
    new_lang = callback.data.split(":", 1)[1]
    if new_lang not in SUPPORTED_LANGUAGES:
        await callback.answer()
        return
    repo.set_language(user.telegram_id, new_lang)
    await safe_edit(callback.message, i18n.t("lang_set", new_lang), None)
    await callback.answer()


@router.message(F.text)
async def fallback(message: Message, i18n: I18n, lang: str):
    await message.answer(i18n.t("unknown", lang))
