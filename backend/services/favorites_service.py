"""User's favorite coins (ТЗ 3.1.2, ТП 3.1, 3.2)."""
from backend.data.repository import Repository
from backend.models import DataResult
from backend.services.coin_service import CoinService


class FavoritesService:
    def __init__(self, repo: Repository, coins: CoinService):
        self.repo = repo
        self.coins = coins

    def ids(self, user_id: int) -> list[str]:
        return [f.coin_id for f in self.repo.get_favorites(user_id)]

    async def add(self, user_id: int, coin_id: str) -> bool:
        # Make sure the coin exists before saving it (raises CoinNotFound otherwise)
        await self.coins.get_coin(coin_id)
        return self.repo.add_favorite(user_id, coin_id)

    def remove(self, user_id: int, coin_id: str) -> bool:
        return self.repo.remove_favorite(user_id, coin_id)

    async def list_with_prices(self, user_id: int) -> DataResult:
        return await self.coins.get_coins(self.ids(user_id))
