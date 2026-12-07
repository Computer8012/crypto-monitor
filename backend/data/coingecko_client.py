"""Requests to CoinGecko API v3 (ТП 3.4). Docs: https://docs.coingecko.com"""
import logging

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://api.coingecko.com/api/v3"


class ApiError(Exception):
    """CoinGecko is unreachable, returned an error or hit the rate limit."""


class CoinGeckoClient:
    def __init__(self, api_key: str = "", timeout: float = 10):
        self.api_key = api_key
        self.timeout = timeout

    async def _get(self, path: str, params: dict) -> object:
        headers = {"accept": "application/json"}
        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key
        log.info("CoinGecko request: %s %s", path, params)
        try:
            # local_address="0.0.0.0" = IPv4 only (IPv6 hangs on some home networks)
            transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
            async with httpx.AsyncClient(timeout=self.timeout, transport=transport) as client:
                resp = await client.get(BASE_URL + path, params=params, headers=headers)
                resp.raise_for_status()
                return resp.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("CoinGecko request failed: %s", e)
            raise ApiError(str(e)) from e

    async def search(self, query: str) -> list[dict]:
        """Coins whose name or symbol match the query (partial match)."""
        data = await self._get("/search", {"query": query})
        return data.get("coins", [])

    async def get_markets(self, ids: list[str] | None = None, limit: int = 10) -> list[dict]:
        """Price and 24h change: top coins by market cap, or the given ids (one request)."""
        params = {"vs_currency": "usd", "order": "market_cap_desc"}
        if ids:
            params["ids"] = ",".join(ids)
            params["per_page"] = len(ids)
        else:
            params["per_page"] = limit
            params["page"] = 1
        return await self._get("/coins/markets", params)

    async def get_history(self, coin_id: str, days: int) -> list[list[float]]:
        """[[timestamp_ms, price], ...] for the last `days` days."""
        data = await self._get(f"/coins/{coin_id}/market_chart", {"vs_currency": "usd", "days": days})
        return data.get("prices", [])
