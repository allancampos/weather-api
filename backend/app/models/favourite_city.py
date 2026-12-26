from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey
from app.models.place import PlaceColumns, place_checks

if TYPE_CHECKING:
    from app.models.user import User


class FavouriteCity(UUIDPrimaryKey, PlaceColumns, CreatedAt, Base):
    __tablename__ = "favourite_cities"
    __table_args__ = (
        *place_checks(),
        # user_id comes first, so this index also finds all favourites of one user.
        UniqueConstraint("user_id", "latitude", "longitude"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    user: Mapped[User] = relationship(back_populates="favourites", lazy="raise")
