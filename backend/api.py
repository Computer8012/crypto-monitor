"""HTTP API for the Mini App + serving the webapp/ folder."""
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from backend import coingecko

app = FastAPI(title="Crypto Monitor API")


@app.get("/api/coins")
async def coins(limit: int = 10):
    try:
        return await coingecko.get_top(limit)
    except httpx.HTTPError:
        raise HTTPException(503, "CoinGecko is unavailable")


@app.get("/api/price/{coin}")
async def price(coin: str):
    try:
        return await coingecko.get_price(coin)
    except coingecko.CoinNotFound:
        raise HTTPException(404, "Coin not found")
    except httpx.HTTPError:
        raise HTTPException(503, "CoinGecko is unavailable")


# Must be mounted last: everything that is not /api/... is the Mini App
WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"
app.mount("/", StaticFiles(directory=WEBAPP_DIR, html=True), name="webapp")
