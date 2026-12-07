"""WebApi for the Mini App (ТП 3.5) + serving the webapp/ folder.

Every response has the same format:
    {"data": ..., "updated_at": "2026-12-07T14:35:00Z", "is_stale": false}

Personal requests (favorites, language) identify the user by the signed
Telegram launch data sent in the X-Telegram-Init-Data header (ТП 2.4).
"""
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import BOT_TOKEN, DEV_TELEGRAM_ID, SUPPORTED_LANGUAGES
from backend.data.repository import Repository
from backend.models import DataResult, User
from backend.services.coin_service import (
    CoinNotFound,
    CoinService,
    InvalidPeriod,
    QueryTooShort,
    ServiceUnavailable,
)
from backend.services.favorites_service import FavoritesService
from backend.services.i18n import language_from_telegram

INIT_DATA_MAX_AGE = 24 * 3600  # seconds

app = FastAPI(title="Крипто-бурмалда API")

# Lets the Mini App be developed with Live Server on another port
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --- services are put into app.state by main.py ---------------------------------
def coin_service(request: Request) -> CoinService:
    return request.app.state.coins


def favorites_service(request: Request) -> FavoritesService:
    return request.app.state.favorites


def repository(request: Request) -> Repository:
    return request.app.state.repo


# --- Telegram user check ----------------------------------------------------------
def check_init_data(init_data: str, bot_token: str) -> dict | None:
    """Validates Telegram Mini App launch data; returns the user dict or None.
    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        return None
    if time.time() - int(pairs.get("auth_date", 0)) > INIT_DATA_MAX_AGE:
        return None
    try:
        return json.loads(pairs.get("user", ""))
    except ValueError:
        return None


def current_user(
    repo: Repository = Depends(repository),
    init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
) -> User:
    if init_data:
        tg_user = check_init_data(init_data, BOT_TOKEN)
        if not tg_user or "id" not in tg_user:
            raise HTTPException(401, "Invalid Telegram init data")
        return repo.get_or_create_user(tg_user["id"], language_from_telegram(tg_user.get("language_code")))
    if DEV_TELEGRAM_ID:
        return repo.get_or_create_user(DEV_TELEGRAM_ID)
    raise HTTPException(401, "Open the app from Telegram")


def ok(data) -> dict:
    return DataResult(data, datetime.now(timezone.utc), False).to_json()


async def run(coro) -> dict:
    """Maps service errors to HTTP errors."""
    try:
        result = await coro
    except QueryTooShort:
        raise HTTPException(400, "Query must be at least 2 characters")
    except InvalidPeriod:
        raise HTTPException(400, "Period must be one of: 1d, 7d, 30d, 1y")
    except CoinNotFound:
        raise HTTPException(404, "Coin not found")
    except ServiceUnavailable:
        raise HTTPException(503, "Rate service is unavailable and there is no saved data")
    return result.to_json()


# --- coins ----------------------------------------------------------------------
@app.get("/api/coins/top")
async def top(limit: int = Query(20, ge=1, le=100), coins: CoinService = Depends(coin_service)):
    return await run(coins.get_top(limit))


@app.get("/api/search")
async def search(q: str, coins: CoinService = Depends(coin_service)):
    return await run(coins.search(q))


@app.get("/api/coins/{coin_id}")
async def coin(coin_id: str, coins: CoinService = Depends(coin_service)):
    return await run(coins.get_coin(coin_id))


@app.get("/api/coins/{coin_id}/chart")
async def chart(coin_id: str, period: str = "7d", coins: CoinService = Depends(coin_service)):
    return await run(coins.get_chart(coin_id, period))


# --- favorites --------------------------------------------------------------------
@app.get("/api/favorites")
async def get_favorites(user: User = Depends(current_user), favorites: FavoritesService = Depends(favorites_service)):
    return await run(favorites.list_with_prices(user.telegram_id))


@app.post("/api/favorites")
async def add_favorite(
    coin_id: str = Body(..., embed=True),
    user: User = Depends(current_user),
    favorites: FavoritesService = Depends(favorites_service),
):
    async def add_and_list():
        await favorites.add(user.telegram_id, coin_id)
        return await favorites.list_with_prices(user.telegram_id)

    return await run(add_and_list())


@app.delete("/api/favorites")
async def remove_favorite(
    coin_id: str = Body(..., embed=True),
    user: User = Depends(current_user),
    favorites: FavoritesService = Depends(favorites_service),
):
    favorites.remove(user.telegram_id, coin_id)
    return await run(favorites.list_with_prices(user.telegram_id))


# --- settings -----------------------------------------------------------------------
@app.get("/api/settings/language")
async def get_language(user: User = Depends(current_user)):
    return ok({"language": user.language})


@app.put("/api/settings/language")
async def set_language(
    language: str = Body(..., embed=True),
    user: User = Depends(current_user),
    repo: Repository = Depends(repository),
):
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(400, "Language must be 'uk' or 'en'")
    repo.set_language(user.telegram_id, language)
    return ok({"language": language})


# Must be mounted last: everything that is not /api/... is the Mini App
WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"
app.mount("/", StaticFiles(directory=WEBAPP_DIR, html=True), name="webapp")
