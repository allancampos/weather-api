from typing import Protocol

from app.domain.weather import Coordinates, CurrentWeather, Forecast, Place, Units


class WeatherProvider(Protocol):
    """What the application needs from any source of weather.

    A class qualifies by having these methods. It does not have to inherit from this one.
    Failures are raised as the Provider... errors in app/domain/errors.py.
    """

    async def search_places(self, text: str) -> list[Place]:
        """Up to five matches, the best one first."""
        ...

    async def find_place(self, coordinates: Coordinates) -> Place | None:
        """The named place nearest to these coordinates."""
        ...

    async def get_current(self, coordinates: Coordinates, units: Units) -> CurrentWeather: ...

    async def get_forecast(self, coordinates: Coordinates, units: Units) -> Forecast: ...
