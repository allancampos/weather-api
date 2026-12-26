from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.models.favourite_city import FavouriteCity
    from app.models.refresh_token import RefreshToken
    from app.models.weather_search_history import WeatherSearchHistory


class User(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]

    # lazy="raise": loading on first access would need an await, which an attribute cannot do.
    # Queries that want these rows say so with selectinload().
    # passive_deletes: PostgreSQL deletes the rows itself, through ON DELETE CASCADE.
    favourites: Mapped[list[FavouriteCity]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )
    searches: Mapped[list[WeatherSearchHistory]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )
    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )
