"""Thin CoinGecko client with a simple in-memory cache.

Docs: https://docs.coingecko.com
"""
import time

import httpx

from backend.config import CACHE_TTL, COINGECKO_API_KEY

BASE_URL = "https://api.coingecko.com/api/v3"

# Popular tickers -> CoinGecko ids. Anything else is treated as an id directly.
SYMBOL_TO_ID = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "usdt": "tether",
    "bnb": "binancecoin",
    "sol": "solana",
    "xrp": "ripple",
    "ton": "the-open-network",
    "doge": "dogecoin",
    "ada": "cardano",
    "trx": "tron",
}

_cache: dict[str, tuple[float, object]] = {}


class CoinNotFound(Exception):
    pass


async def _get(path: str, params: dict) -> object:
    key = path + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < CACHE_TTL:
        return cached[1]

    headers = {"accept": "application/json"}
    if COINGECKO_API_KEY:
        headers["x-cg-demo-api-key"] = COINGECKO_API_KEY

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(BASE_URL + path, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError:
        # API down or rate limit hit: fall back to the last saved data if we have it
        if cached:
            return cached[1]
        raise

    _cache[key] = (time.time(), data)
    return data


def to_id(symbol_or_id: str) -> str:
    s = symbol_or_id.strip().lower()
    return SYMBOL_TO_ID.get(s, s)


async def get_price(symbol_or_id: str, currency: str = "usd") -> dict:
    coin_id = to_id(symbol_or_id)
    data = await _get(
        "/simple/price",
        {"ids": coin_id, "vs_currencies": currency, "include_24hr_change": "true"},
    )
    if coin_id not in data:
        raise CoinNotFound(symbol_or_id)
    info = data[coin_id]
    return {
        "id": coin_id,
        "price": info[currency],
        "change_24h": info.get(f"{currency}_24h_change"),
    }


async def get_top(limit: int = 10, currency: str = "usd") -> list[dict]:
    data = await _get(
        "/coins/markets",
        {"vs_currency": currency, "order": "market_cap_desc", "per_page": limit, "page": 1},
    )
    return [
        {
            "id": c["id"],
            "symbol": c["symbol"].upper(),
            "name": c["name"],
            "image": c["image"],
            "price": c["current_price"],
            "change_24h": c["price_change_percentage_24h"],
        }
        for c in data
    ]
