"""Talks to OpenWeather. Every failure leaves here as one of our own errors."""

import asyncio
import random
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from http import HTTPStatus

import httpx
import structlog
from pydantic import SecretStr, ValidationError

from app.domain.errors import (
    ProviderBadResponse,
    ProviderMisconfigured,
    ProviderQuotaExceeded,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.domain.weather import Coordinates, CurrentWeather, Forecast, Place, Units
from app.providers.openweather.mapper import to_current, to_forecast, to_place
from app.providers.openweather.payloads import PLACES, CurrentPayload, ForecastPayload

BASE_URL = "https://api.openweathermap.org"
TIMEOUT = httpx.Timeout(5.0, connect=2.0)
MAX_PLACES = 5  # The most that OpenWeather returns.

RETRIED_STATUSES = {502, 503, 504}
# A random pause, so that many failed requests do not all come back at the same moment.
RETRY_DELAY_SECONDS = (0.1, 0.3)

logger = structlog.get_logger(__name__)


def create_http_client(
    api_key: SecretStr, *, transport: httpx.AsyncBaseTransport | None = None
) -> httpx.AsyncClient:
    """One client for the whole application, so connections are reused. Tests pass a transport.

    OpenWeather accepts the key only in the URL. app/core/logging.py keeps those URLs out of the
    logs.
    """
    return httpx.AsyncClient(
        base_url=BASE_URL,
        params={"appid": api_key.get_secret_value()},
        timeout=TIMEOUT,
        transport=transport,
    )


class OpenWeatherClient:
    """A WeatherProvider.

    take_from_budget is asked before every call. It returns 0, or the seconds to wait first.
    """

    def __init__(
        self, http: httpx.AsyncClient, *, take_from_budget: Callable[[], Awaitable[float]]
    ) -> None:
        self._http = http
        self._take_from_budget = take_from_budget

    async def search_places(self, text: str) -> list[Place]:
        response = await self._get("/geo/1.0/direct", {"q": text, "limit": MAX_PLACES})
        # The text is the only part of this request that varies, so a 400 is about the text.
        if response.status_code == HTTPStatus.BAD_REQUEST:
            return []
        return read(response, parse_places)

    async def find_place(self, coordinates: Coordinates) -> Place | None:
        response = await self._get("/geo/1.0/reverse", {**position(coordinates), "limit": 1})
        places = read(response, parse_places)
        return places[0] if places else None

    async def get_current(self, coordinates: Coordinates, units: Units) -> CurrentWeather:
        response = await self._get("/data/2.5/weather", {**position(coordinates), "units": units})
        return read(response, parse_current)

    async def get_forecast(self, coordinates: Coordinates, units: Units) -> Forecast:
        response = await self._get("/data/2.5/forecast", {**position(coordinates), "units": units})
        return read(response, parse_forecast)

    async def _get(self, path: str, params: dict[str, str | float]) -> httpx.Response:
        try:
            return await self._attempt(path, params)
        except ProviderUnavailable:  # Often over in a moment, so try once more.
            await asyncio.sleep(random.uniform(*RETRY_DELAY_SECONDS))  # noqa: S311
            return await self._attempt(path, params)

    async def _attempt(self, path: str, params: dict[str, str | float]) -> httpx.Response:
        if wait := await self._take_from_budget():
            logger.warning("openweather_budget_spent", path=path)
            raise ProviderQuotaExceeded(wait)
        try:
            response = await self._http.get(path, params=params)
        except httpx.TimeoutException as error:
            logger.warning("openweather_timeout", path=path, error=type(error).__name__)
            raise ProviderTimeout from error
        except httpx.TransportError as error:
            logger.warning("openweather_unreachable", path=path, error=type(error).__name__)
            raise ProviderUnavailable from error
        except httpx.DecodingError as error:
            logger.warning("openweather_bad_response", path=path, error=type(error).__name__)
            raise ProviderBadResponse from error
        if response.status_code in RETRIED_STATUSES:
            logger.warning("openweather_failed", path=path, status=response.status_code)
            raise ProviderUnavailable
        return response


def position(coordinates: Coordinates) -> dict[str, str | float]:
    return {"lat": coordinates.latitude, "lon": coordinates.longitude}


def read[T](response: httpx.Response, parse: Callable[[bytes], T]) -> T:
    """Check the status, then turn the body into one of our own types."""
    log = logger.bind(path=response.request.url.path, status=response.status_code)
    match response.status_code:
        case HTTPStatus.OK:
            pass
        case HTTPStatus.UNAUTHORIZED:
            # Nothing works until someone fixes this, so it is an error and not a warning.
            log.error("openweather_key_rejected")
            raise ProviderMisconfigured
        case HTTPStatus.TOO_MANY_REQUESTS:
            log.warning("openweather_quota_exceeded")
            raise ProviderQuotaExceeded
        case status if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            log.warning("openweather_failed")
            raise ProviderUnavailable
        case _:
            log.warning("openweather_bad_response")
            raise ProviderBadResponse
    try:
        return parse(response.content)
    except ValidationError as error:
        # Only where the problem is. The values would reveal which place someone looked up.
        problems = [(item["loc"], item["type"]) for item in error.errors()]
        log.warning("openweather_bad_response", problems=problems)
        raise ProviderBadResponse from error
    except ValueError as error:
        log.warning("openweather_bad_response", problems=str(error))
        raise ProviderBadResponse from error


def parse_places(body: bytes) -> list[Place]:
    return [to_place(payload) for payload in PLACES.validate_json(body)]


def parse_current(body: bytes) -> CurrentWeather:
    return to_current(CurrentPayload.model_validate_json(body), fetched_at=datetime.now(UTC))


def parse_forecast(body: bytes) -> Forecast:
    return to_forecast(ForecastPayload.model_validate_json(body), fetched_at=datetime.now(UTC))
