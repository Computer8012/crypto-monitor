"""Business logic for rates, search and charts (ТП 2.1, 4.4, 4.5).

Every public method returns DataResult. The "cache or network" algorithm
(ТП fig. 4.5) lives in one place — `_fetch` — so it works the same for all features.
"""
from datetime import datetime, timezone
from typing import Awaitable, Callable

from backend.data.cache import Cache
from backend.data.coingecko_client import ApiError, CoinGeckoClient
from backend.models import Coin, DataResult, PricePoint

CHART_PERIODS = {"1d": 1, "7d": 7, "30d": 30, "1y": 365}
SEARCH_MIN_LENGTH = 2
SEARCH_LIMIT = 5


class ServiceUnavailable(Exception):
    """API is unavailable and there is no saved data to fall back on."""


class CoinNotFound(Exception):
    pass


class QueryTooShort(Exception):
    pass


class InvalidPeriod(Exception):
    pass


def _ts(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, tz=timezone.utc)


def _to_coin(raw: dict) -> Coin:
    return Coin(
        id=raw["id"],
        symbol=(raw.get("symbol") or "").upper(),
        name=raw.get("name") or raw["id"],
        image=raw.get("image"),
        price=raw.get("current_price"),
        change_24h=raw.get("price_change_percentage_24h"),
    )


def normalize_query(query: str) -> str:
    return " ".join(query.split()).lower()


class CoinService:
    def __init__(self, client: CoinGeckoClient, cache: Cache):
        self.client = client
        self.cache = cache

    async def _fetch(self, key: str, loader: Callable[[], Awaitable[object]]) -> DataResult:
        fresh = self.cache.get(key)
        if fresh:
            return DataResult(fresh[1], _ts(fresh[0]), False)
        try:
            value = await loader()
        except ApiError:
            stale = self.cache.get_stale(key)
            if stale:
                return DataResult(stale[1], _ts(stale[0]), True)
            raise ServiceUnavailable()
        ts = self.cache.set(key, value)
        return DataResult(value, _ts(ts), False)

    async def get_top(self, limit: int = 10) -> DataResult:
        async def load():
            return [_to_coin(c) for c in await self.client.get_markets(limit=limit)]

        return await self._fetch(f"top:{limit}", load)

    async def search(self, query: str) -> DataResult:
        """Up to 5 coins matching the query, best match (by market cap rank) first."""
        q = normalize_query(query)
        if len(q) < SEARCH_MIN_LENGTH:
            raise QueryTooShort()

        async def load():
            found = await self.client.search(q)
            found.sort(key=lambda c: c.get("market_cap_rank") or 10**9)
            ids = [c["id"] for c in found[:SEARCH_LIMIT]]
            if not ids:
                return []
            by_id = {c["id"]: _to_coin(c) for c in await self.client.get_markets(ids=ids)}
            coins = [by_id[i] for i in ids if i in by_id]
            # The rates are already here: save them so get_coin() is served from the cache
            for coin in coins:
                self.cache.set(f"coin:{coin.id}", coin)
            return coins

        return await self._fetch(f"search:{q}", load)

    async def get_coin(self, coin_id: str) -> DataResult:
        async def load():
            raw = await self.client.get_markets(ids=[coin_id])
            if not raw:
                raise CoinNotFound(coin_id)
            return _to_coin(raw[0])

        return await self._fetch(f"coin:{coin_id}", load)

    async def get_coins(self, ids: list[str]) -> DataResult:
        """Rates of several coins with one group request (used for favorites)."""
        if not ids:
            return DataResult([], datetime.now(timezone.utc), False)

        async def load():
            by_id = {c["id"]: _to_coin(c) for c in await self.client.get_markets(ids=ids)}
            return [by_id[i] for i in ids if i in by_id]

        return await self._fetch("coins:" + ",".join(sorted(ids)), load)

    async def get_chart(self, coin_id: str, period: str) -> DataResult:
        if period not in CHART_PERIODS:
            raise InvalidPeriod(period)
        days = CHART_PERIODS[period]

        async def load():
            prices = await self.client.get_history(coin_id, days)
            if not prices:
                raise CoinNotFound(coin_id)
            return [PricePoint(int(t), float(p)) for t, p in prices]

        return await self._fetch(f"chart:{coin_id}:{days}", load)
