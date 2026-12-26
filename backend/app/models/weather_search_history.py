from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKey
from app.models.place import PlaceColumns, place_checks

if TYPE_CHECKING:
    from app.models.user import User


class WeatherSearchHistory(UUIDPrimaryKey, PlaceColumns, Base):
    """A place that a logged-in user searched for and picked."""

    __tablename__ = "weather_search_history"
    __table_args__ = (
        *place_checks(),
        CheckConstraint(
            "(temperature_celsius IS NULL) = (condition_code IS NULL)", name="weather_complete"
        ),
        # The order of the history page. id breaks ties between equal times.
        Index(
            "ix_weather_search_history_user_id_searched_at_id",
            "user_id",
            text("searched_at DESC"),
            text("id DESC"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # What the user typed. The place columns hold what they picked.
    query: Mapped[str]
    # Both are empty when no weather was available at the time.
    temperature_celsius: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    condition_code: Mapped[str | None]
    # Not created_at, because repeating a search within 10 minutes moves it forward.
    searched_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped[User] = relationship(back_populates="searches", lazy="raise")
