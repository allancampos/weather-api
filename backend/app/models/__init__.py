"""The database tables.

Import models from here. Loading this package registers every table, which both SQLAlchemy's
relationships and Alembic's comparison depend on.
"""

from app.models.base import Base
from app.models.favourite_city import FavouriteCity
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.models.weather_search_history import WeatherSearchHistory

__all__ = ["Base", "FavouriteCity", "RefreshToken", "User", "WeatherSearchHistory"]
