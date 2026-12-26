from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.weather import Coordinates, Place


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


def coordinate_values(coordinates: Coordinates) -> dict[str, Decimal]:
    """Through str, because Decimal(53.3498) would copy the tiny error that a float carries."""
    return {
        "latitude": Decimal(str(coordinates.latitude)),
        "longitude": Decimal(str(coordinates.longitude)),
    }


def place_values(place: Place) -> dict[str, str | Decimal | None]:
    """A place as the values of PlaceColumns."""
    return {
        "name": place.name,
        "state": place.state,
        "country_code": place.country_code,
        **coordinate_values(place.coordinates),
    }


def place_checks() -> tuple[CheckConstraint, ...]:
    """The rules for PlaceColumns. Each table needs its own copies, hence a function."""
    return (
        CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="country_code_format"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
    )
