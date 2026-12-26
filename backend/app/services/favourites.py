from collections.abc import Sequence
from uuid import UUID

from app.domain.errors import AlreadyFavourite, FavouriteLimitReached, FavouriteNotFound
from app.domain.weather import Place
from app.models import FavouriteCity
from app.repositories.favourites import FavouriteRepository
from app.repositories.users import UserRepository

# The dashboard fetches the weather of every favourite.
MAX_FAVOURITES = 10


class FavouriteService:
    def __init__(self, favourites: FavouriteRepository, users: UserRepository) -> None:
        self._favourites = favourites
        self._users = users

    async def list(self, user_id: UUID) -> Sequence[FavouriteCity]:
        return await self._favourites.list(user_id)

    async def add(self, user_id: UUID, place: Place) -> FavouriteCity:
        # The database refuses duplicates by itself, but it cannot count. Without the lock, two
        # requests could both find nine favourites and both add one.
        await self._users.lock(user_id)
        count = await self._favourites.count(user_id)
        favourite = await self._favourites.add(user_id, place)
        if favourite is None:
            raise AlreadyFavourite
        if count >= MAX_FAVOURITES:
            raise FavouriteLimitReached  # This also undoes the insert, as every error does.
        return favourite

    async def remove(self, user_id: UUID, favourite_id: UUID) -> None:
        if not await self._favourites.remove(user_id, favourite_id):
            raise FavouriteNotFound
