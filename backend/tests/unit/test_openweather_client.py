"""How the client behaves when OpenWeather, or the network, does not."""

import json
import logging
import time
from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
from pydantic import SecretStr
from structlog.testing import capture_logs

from app.core.logging import configure_logging
from app.domain.errors import (
    DomainError,
    ProviderBadResponse,
    ProviderMisconfigured,
    ProviderQuotaExceeded,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.domain.weather import Coordinates
from app.providers.openweather import client as client_module
from app.providers.openweather.client import OpenWeatherClient, create_http_client
from tests.openweather import (
    API_KEY,
    CURRENT,
    DUBLIN,
    DUBLIN_OHIO,
    FORECAST,
    REVERSE,
    SEARCH,
    FakeOpenWeather,
    current_payload,
    forecast_payload,
)

DUBLIN_AT = Coordinates(53.3498, -6.2603)


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_module, "RETRY_DELAY_SECONDS", (0.0, 0.0))


@pytest.fixture
def openweather() -> FakeOpenWeather:
    return FakeOpenWeather()


class Budget:
    """How many seconds to wait before the next call. Zero means go ahead."""

    wait = 0.0
    asked = 0

    async def __call__(self) -> float:
        self.asked += 1
        return self.wait


@pytest.fixture
def budget() -> Budget:
    return Budget()


@pytest.fixture
async def client(openweather: FakeOpenWeather, budget: Budget) -> AsyncIterator[OpenWeatherClient]:
    async with create_http_client(SecretStr(API_KEY), transport=openweather.transport) as http:
        yield OpenWeatherClient(http, take_from_budget=budget)


async def test_search_sends_the_text_and_returns_every_match(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(SEARCH, [DUBLIN, DUBLIN_OHIO])

    places = await client.search_places("Dublin & co")

    assert [place.country_code for place in places] == ["IE", "US"]
    assert openweather.calls(SEARCH) == [{"q": "Dublin & co", "limit": "5", "appid": API_KEY}]


async def test_search_without_a_match_is_empty(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(SEARCH, [])

    assert await client.search_places("Dublinn") == []


async def test_text_that_openweather_cannot_read_as_a_place_is_no_match(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply(
        SEARCH, httpx.Response(400, json={"cod": "400", "message": "Nothing to geocode"})
    )

    assert await client.search_places(",") == []


async def test_find_place_by_coordinates(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(REVERSE, [DUBLIN])

    place = await client.find_place(DUBLIN_AT)

    assert place is not None
    assert place.name == "Dublin"
    assert openweather.calls(REVERSE) == [
        {"lat": "53.3498", "lon": "-6.2603", "limit": "1", "appid": API_KEY}
    ]


async def test_find_place_in_the_middle_of_the_ocean(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(REVERSE, [])

    assert await client.find_place(Coordinates(0, -30)) is None


async def test_weather_is_requested_by_coordinates_and_units(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(CURRENT, current_payload())
    openweather.reply_json(FORECAST, forecast_payload([]))

    await client.get_current(DUBLIN_AT, "imperial")
    await client.get_forecast(DUBLIN_AT, "metric")

    where = {"lat": "53.3498", "lon": "-6.2603", "appid": API_KEY}
    assert openweather.calls(CURRENT) == [where | {"units": "imperial"}]
    assert openweather.calls(FORECAST) == [where | {"units": "metric"}]


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(502),
        httpx.Response(503),
        httpx.Response(504),
        httpx.ConnectError("refused"),
        httpx.RemoteProtocolError("server disconnected"),
    ],
    ids=str,
)
async def test_a_brief_failure_is_retried_once(
    client: OpenWeatherClient,
    openweather: FakeOpenWeather,
    failure: httpx.Response | Exception,
) -> None:
    openweather.reply(CURRENT, failure, httpx.Response(200, json=current_payload()))

    weather = await client.get_current(DUBLIN_AT, "metric")

    assert weather.temperature == 8.4


@pytest.mark.parametrize(
    ("failure", "error", "calls"),
    [
        (httpx.ConnectError("refused"), ProviderUnavailable, 2),
        (httpx.Response(503), ProviderUnavailable, 2),
        (httpx.Response(500), ProviderUnavailable, 1),
        (httpx.ConnectTimeout("slow"), ProviderTimeout, 1),
        (httpx.ReadTimeout("slow"), ProviderTimeout, 1),
        (httpx.Response(401), ProviderMisconfigured, 1),
        (httpx.Response(429), ProviderQuotaExceeded, 1),
        (httpx.Response(404), ProviderBadResponse, 1),
        # The status decides, even when the body looks right.
        (httpx.Response(403, json=current_payload()), ProviderBadResponse, 1),
        (httpx.Response(200, text="<html>Maintenance</html>"), ProviderBadResponse, 1),
        (httpx.DecodingError("bad gzip"), ProviderBadResponse, 1),
        (httpx.Response(200, json={"cod": 200}), ProviderBadResponse, 1),
        (httpx.Response(200, json=current_payload(weather=[])), ProviderBadResponse, 1),
        (
            httpx.Response(
                200, json=current_payload(weather=[{"id": 999, "description": "", "icon": "01d"}])
            ),
            ProviderBadResponse,
            1,
        ),
    ],
    ids=lambda value: value.__name__ if isinstance(value, type) else str(value),
)
async def test_each_failure_has_its_own_error(
    client: OpenWeatherClient,
    openweather: FakeOpenWeather,
    failure: httpx.Response | Exception,
    error: type[DomainError],
    calls: int,
) -> None:
    openweather.reply(CURRENT, failure)

    with pytest.raises(error):
        await client.get_current(DUBLIN_AT, "metric")

    assert len(openweather.requests) == calls


async def test_nothing_is_sent_when_the_budget_is_spent(
    client: OpenWeatherClient, openweather: FakeOpenWeather, budget: Budget
) -> None:
    budget.wait = 12.3

    with pytest.raises(ProviderQuotaExceeded) as error:
        await client.get_current(DUBLIN_AT, "metric")

    assert error.value.retry_after_seconds == 13
    assert openweather.requests == []


async def test_a_retry_waits_a_moment_first(
    client: OpenWeatherClient, openweather: FakeOpenWeather, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "RETRY_DELAY_SECONDS", (0.05, 0.05))
    times: list[float] = []
    openweather.on_request = lambda: times.append(time.monotonic())
    openweather.reply(CURRENT, httpx.Response(503), httpx.Response(200, json=current_payload()))

    await client.get_current(DUBLIN_AT, "metric")

    [first, second] = times
    assert second - first >= 0.05


async def test_a_retry_costs_budget_too(
    client: OpenWeatherClient, openweather: FakeOpenWeather, budget: Budget
) -> None:
    openweather.reply(CURRENT, httpx.Response(503))

    with pytest.raises(ProviderUnavailable):
        await client.get_current(DUBLIN_AT, "metric")

    assert budget.asked == 2


async def test_a_rejected_key_is_logged_as_an_error(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply(CURRENT, httpx.Response(401))

    with capture_logs() as logs, pytest.raises(ProviderMisconfigured):
        await client.get_current(DUBLIN_AT, "metric")

    assert [log["log_level"] for log in logs] == ["error"]


async def test_a_bad_reply_is_logged_by_field_without_its_values(
    client: OpenWeatherClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(CURRENT, current_payload(visibility="far away"))

    with capture_logs() as logs, pytest.raises(ProviderBadResponse):
        await client.get_current(DUBLIN_AT, "metric")

    [log] = logs
    assert "visibility" in str(log)
    assert "far away" not in str(log)


@pytest.fixture
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.mark.usefixtures("restore_logging")
@pytest.mark.parametrize("status", [200, 401, 503])
async def test_the_api_key_never_reaches_the_logs(
    client: OpenWeatherClient,
    openweather: FakeOpenWeather,
    capsys: pytest.CaptureFixture[str],
    status: int,
) -> None:
    openweather.reply(CURRENT, httpx.Response(status, text=json.dumps(current_payload())))
    configure_logging(level="DEBUG", json_output=True)
    logging.getLogger("tests").debug("logging works")

    try:
        await client.get_current(DUBLIN_AT, "metric")
    except DomainError:
        logging.getLogger("tests").exception("with a traceback")

    output = capsys.readouterr().out
    assert "logging works" in output
    assert API_KEY not in output
