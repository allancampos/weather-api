from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import MetaDep, WeatherServiceDep, limit_weather_requests
from app.domain.weather import CurrentWeather, DailyForecast, Units, WeatherReport
from app.schemas.common import Envelope, Meta, Problem
from app.schemas.weather import (
    CurrentWeatherResponse,
    ForecastResponse,
    PlaceResponse,
    SearchQuery,
    WeatherEnvelope,
    WeatherMeta,
    WeatherQuery,
)

type Responses = dict[int | str, dict[str, Any]]

COMMON_ERRORS: Responses = {
    422: {"model": Problem, "description": "A value is missing or invalid"},
    429: {"model": Problem, "description": "Too many requests from this address"},
    502: {"model": Problem, "description": "The weather service failed"},
    503: {"model": Problem, "description": "The weather service refuses our requests for now"},
    504: {"model": Problem, "description": "The weather service took too long"},
}
UNKNOWN_CITY: Responses = {404: {"model": Problem, "description": "No such place"}}

router = APIRouter(
    prefix="/weather",
    tags=["weather"],
    responses=COMMON_ERRORS,
    dependencies=[Depends(limit_weather_requests)],
)


def weather_meta(
    meta: Meta, units: Units, report: WeatherReport[CurrentWeather] | WeatherReport[DailyForecast]
) -> WeatherMeta:
    return WeatherMeta(
        request_id=meta.request_id,
        units=units,
        fetched_at=report.weather.fetched_at,
        stale=report.is_stale,
    )


@router.get("/search", summary="Find places by name")
async def search(
    query: Annotated[SearchQuery, Query()], service: WeatherServiceDep, meta: MetaDep
) -> Envelope[list[PlaceResponse]]:
    """Up to five places, the best match first. No match is an empty list, not an error."""
    places = await service.search(query.city)
    return Envelope(data=[PlaceResponse.from_domain(place) for place in places], meta=meta)


@router.get("/current", summary="Get the weather now", responses=UNKNOWN_CITY)
async def get_current(
    query: Annotated[WeatherQuery, Query()], service: WeatherServiceDep, meta: MetaDep
) -> WeatherEnvelope[CurrentWeatherResponse]:
    """Send either `city`, or both `lat` and `lon`. Many cities share a name, so prefer the
    coordinates of a search result."""
    report = await service.get_current(query.where, query.units)
    return WeatherEnvelope(
        data=CurrentWeatherResponse.from_domain(report.place, report.weather),
        meta=weather_meta(meta, query.units, report),
    )


@router.get("/forecast", summary="Get the weather for five days", responses=UNKNOWN_CITY)
async def get_forecast(
    query: Annotated[WeatherQuery, Query()], service: WeatherServiceDep, meta: MetaDep
) -> WeatherEnvelope[ForecastResponse]:
    """Each day has a summary and its three-hour steps. Takes the same parameters as `current`."""
    report = await service.get_forecast(query.where, query.units)
    return WeatherEnvelope(
        data=ForecastResponse.from_domain(report.place, report.weather),
        meta=weather_meta(meta, query.units, report),
    )
