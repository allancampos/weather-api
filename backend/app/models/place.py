from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric
from sqlalchemy.orm import Mapped, mapped_column


class PlaceColumns:
    """The columns that describe a city, shared by favourites and history.

    Coordinates are NUMERIC, not floats, because the unique constraint on favourites needs exact
    equality. PostgreSQL rounds them to four decimals, about 11 metres.
    """

    name: Mapped[str]
    state: Mapped[str | None]
    country_code: Mapped[str]
    latitude: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    longitude: Mapped[Decimal] = mapped_column(Numeric(7, 4))


def place_checks() -> tuple[CheckConstraint, ...]:
    """The rules for PlaceColumns. Each table needs its own copies, hence a function."""
    return (
        CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="country_code_format"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
    )
