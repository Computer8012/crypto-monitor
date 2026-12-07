"""Data classes shared by all layers (ТП 3.1). They depend on nothing else."""
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime
from typing import Any


@dataclass
class Coin:
    id: str
    symbol: str
    name: str
    image: str | None
    price: float | None
    change_24h: float | None


@dataclass
class PricePoint:
    timestamp: int  # milliseconds since epoch
    price: float


@dataclass
class DataResult:
    data: Any
    updated_at: datetime  # when the data was received from the API (UTC)
    is_stale: bool  # True = API unavailable, these are the last saved data

    def to_json(self) -> dict:
        return {
            "data": _plain(self.data),
            "updated_at": self.updated_at.isoformat().replace("+00:00", "Z"),
            "is_stale": self.is_stale,
        }


@dataclass
class User:
    telegram_id: int
    language: str


@dataclass
class Favorite:
    telegram_id: int
    coin_id: str
    added_at: datetime


def _plain(value: Any) -> Any:
    if is_dataclass(value):
        return {k: _plain(v) for k, v in asdict(value).items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, datetime):
        return value.isoformat()
    return value
