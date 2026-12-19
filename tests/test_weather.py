import dataclasses
from datetime import datetime, timezone as dt_timezone

import httpx
import pytest

from backend import weather
from backend.config import get_settings
from backend.errors import UpstreamError

SAMPLE_PAYLOAD = {
    "latitude": 28.6,
    "longitude": 77.2,
    "utc_offset_seconds": 19800,
    "timezone": "Asia/Kolkata",
    "current": {
        "time": "2026-12-19T10:15",
        "temperature_2m": 14.2,
        "relative_humidity_2m": 68,
        "apparent_temperature": 12.9,
        "weather_code": 45,
        "wind_speed_10m": 7.5,
    },
    "hourly": {
        "time": ["2026-12-19T09:00", "2026-12-19T10:00", "2026-12-19T11:00"],
        "temperature_2m": [13.5, 14.2, 15.8],
        "relative_humidity_2m": [72, 68, 63],
        "apparent_temperature": [12.0, 12.9, 14.5],
        "precipitation_probability": [0, 5, 10],
        "weather_code": [45, 45, 2],
        "wind_speed_10m": [6.0, 7.5, 8.0],
    },
}


def settings_for_tests(**overrides):
    return dataclasses.replace(get_settings(), **overrides)


@pytest.fixture(autouse=True)
def clear_weather_cache():
    weather.clear_cache()
    yield
    weather.clear_cache()


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_describe_weather_code_known():
    assert weather.describe_weather_code(0) == "Clear sky"
    assert weather.describe_weather_code(45) == "Fog"


def test_describe_weather_code_unknown():
    assert weather.describe_weather_code(None) == "Unknown"
    assert weather.describe_weather_code(1234) == "Unknown"
    assert weather.describe_weather_code("abc") == "Unknown"


def test_parse_current_reads_values():
    current = weather.parse_current(SAMPLE_PAYLOAD)
    assert current["temperature_c"] == 14.2
    assert current["humidity_percent"] == 68
    assert current["wind_speed_kmh"] == 7.5
    assert current["condition"] == "Fog"


def test_parse_current_missing_section_raises():
    with pytest.raises(UpstreamError):
        weather.parse_current({"hourly": {"time": []}})


def test_parse_hourly_reads_rows():
    rows = weather.parse_hourly(SAMPLE_PAYLOAD)
    assert len(rows) == 3
    assert rows[1]["temperature_c"] == 14.2
    assert rows[2]["condition"] == "Partly cloudy"
    assert rows[0]["precipitation_probability"] == 0


def test_parse_hourly_handles_missing_values():
    payload = {"hourly": {"time": ["2026-12-19T10:00"]}}
    rows = weather.parse_hourly(payload)
    assert rows == [
        {
            "time": "2026-12-19T10:00",
            "temperature_c": None,
            "apparent_temperature_c": None,
            "humidity_percent": None,
            "wind_speed_kmh": None,
            "precipitation_probability": None,
            "weather_code": None,
            "condition": "Unknown",
        }
    ]


def test_parse_hourly_missing_section_raises():
    with pytest.raises(UpstreamError):
        weather.parse_hourly({"current": {}})


def test_upcoming_hours_filters_past_rows():
    rows = weather.parse_hourly(SAMPLE_PAYLOAD)
    # 04:30 UTC is 10:00 in Asia/Kolkata (offset 19800 seconds).
    now_utc = datetime(2026, 12, 19, 4, 30, tzinfo=dt_timezone.utc)
    upcoming = weather.upcoming_hours(
        rows, utc_offset_seconds=19800, hours=10, now_utc=now_utc
    )
    assert [row["time"] for row in upcoming] == ["2026-12-19T10:00", "2026-12-19T11:00"]


def test_upcoming_hours_respects_limit():
    rows = weather.parse_hourly(SAMPLE_PAYLOAD)
    now_utc = datetime(2026, 12, 19, 3, 0, tzinfo=dt_timezone.utc)
    upcoming = weather.upcoming_hours(
        rows, utc_offset_seconds=19800, hours=2, now_utc=now_utc
    )
    assert len(upcoming) == 2


@pytest.mark.anyio
async def test_get_weather_success_and_uses_cache():
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        assert request.url.params["latitude"] == "28.6"
        return httpx.Response(200, json=SAMPLE_PAYLOAD)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        first = await weather.get_weather(
            client, latitude=28.6, longitude=77.2, settings=settings_for_tests()
        )
        second = await weather.get_weather(
            client, latitude=28.6, longitude=77.2, settings=settings_for_tests()
        )

    assert calls["count"] == 1
    assert first["current"]["temperature_c"] == 14.2
    assert second["timezone"] == "Asia/Kolkata"
    assert first["fetched_at"].endswith("Z")


@pytest.mark.anyio
async def test_get_weather_timeout_raises_upstream_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(UpstreamError) as error:
            await weather.get_weather(
                client,
                latitude=28.6,
                longitude=77.2,
                settings=settings_for_tests(cache_ttl_seconds=0),
            )

    assert error.value.service == "weather"
    assert "too long" in error.value.message


@pytest.mark.anyio
async def test_get_weather_http_error_raises_upstream_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(UpstreamError) as error:
            await weather.get_weather(
                client,
                latitude=28.6,
                longitude=77.2,
                settings=settings_for_tests(cache_ttl_seconds=0),
            )

    assert "status 500" in error.value.message


@pytest.mark.anyio
async def test_get_weather_unreadable_response_raises_upstream_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(UpstreamError):
            await weather.get_weather(
                client,
                latitude=28.6,
                longitude=77.2,
                settings=settings_for_tests(cache_ttl_seconds=0),
            )


@pytest.mark.anyio
async def test_get_weather_missing_data_is_not_cached():
    responses = [
        httpx.Response(200, json={}),
        httpx.Response(200, json=SAMPLE_PAYLOAD),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return responses.pop(0)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        settings = settings_for_tests()
        with pytest.raises(UpstreamError):
            await weather.get_weather(client, latitude=28.6, longitude=77.2, settings=settings)
        result = await weather.get_weather(
            client, latitude=28.6, longitude=77.2, settings=settings
        )

    assert result["current"]["temperature_c"] == 14.2
