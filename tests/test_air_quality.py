import dataclasses

import httpx
import pytest

from backend import air_quality
from backend.config import get_settings
from backend.errors import UpstreamError

SAMPLE_PAYLOAD = {
    "latitude": 28.6,
    "longitude": 77.2,
    "utc_offset_seconds": 19800,
    "timezone": "Asia/Kolkata",
    "current": {
        "time": "2026-12-19T10:15",
        "us_aqi": 168.0,
        "pm2_5": 82.5,
        "pm10": 140.0,
    },
    "hourly": {
        "time": ["2026-12-19T10:00", "2026-12-19T11:00"],
        "us_aqi": [168.0, 172.0],
        "pm2_5": [82.5, 85.0],
        "pm10": [140.0, 146.0],
    },
}


def settings_for_tests(**overrides):
    return dataclasses.replace(get_settings(), **overrides)


@pytest.fixture(autouse=True)
def clear_air_cache():
    air_quality.clear_cache()
    yield
    air_quality.clear_cache()


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_parse_current_reads_values():
    current = air_quality.parse_current(SAMPLE_PAYLOAD)
    assert current["us_aqi"] == 168.0
    assert current["pm2_5"] == 82.5
    assert current["pm10"] == 140.0


def test_parse_current_missing_section_raises():
    with pytest.raises(UpstreamError):
        air_quality.parse_current({"hourly": {"time": []}})


def test_parse_hourly_reads_rows():
    rows = air_quality.parse_hourly(SAMPLE_PAYLOAD)
    assert len(rows) == 2
    assert rows[1]["us_aqi"] == 172.0


def test_parse_hourly_missing_aqi_values_become_none():
    payload = {"hourly": {"time": ["2026-12-19T10:00"], "us_aqi": [None]}}
    rows = air_quality.parse_hourly(payload)
    assert rows == [
        {"time": "2026-12-19T10:00", "us_aqi": None, "pm2_5": None, "pm10": None}
    ]


def test_parse_hourly_missing_section_raises():
    with pytest.raises(UpstreamError):
        air_quality.parse_hourly({"current": {}})


@pytest.mark.anyio
async def test_get_air_quality_success_and_uses_cache():
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(200, json=SAMPLE_PAYLOAD)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        first = await air_quality.get_air_quality(
            client, latitude=28.6, longitude=77.2, settings=settings_for_tests()
        )
        second = await air_quality.get_air_quality(
            client, latitude=28.6, longitude=77.2, settings=settings_for_tests()
        )

    assert calls["count"] == 1
    assert first["current"]["us_aqi"] == 168.0
    assert second["timezone"] == "Asia/Kolkata"


@pytest.mark.anyio
async def test_get_air_quality_timeout_raises_upstream_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(UpstreamError) as error:
            await air_quality.get_air_quality(
                client,
                latitude=28.6,
                longitude=77.2,
                settings=settings_for_tests(cache_ttl_seconds=0),
            )

    assert error.value.service == "air_quality"
    assert "too long" in error.value.message


@pytest.mark.anyio
async def test_get_air_quality_http_error_raises_upstream_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        with pytest.raises(UpstreamError) as error:
            await air_quality.get_air_quality(
                client,
                latitude=28.6,
                longitude=77.2,
                settings=settings_for_tests(cache_ttl_seconds=0),
            )

    assert "status 429" in error.value.message
