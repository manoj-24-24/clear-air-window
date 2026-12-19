"""Open-Meteo weather client and response parsing."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any

import httpx

from .config import Settings, get_settings, utc_now_iso
from .errors import UpstreamError

WEATHER_SOURCE = "Open-Meteo Weather API (model forecast)"
UNKNOWN_CONDITION = "Unknown"

# WMO weather interpretation codes used by Open-Meteo.
WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

CURRENT_FIELDS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
)
HOURLY_FIELDS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation_probability,weather_code,wind_speed_10m"
)

# Short in-memory cache: key -> (expires_at_monotonic, data).
# This reduces calls to Open-Meteo and keeps the free tier safe.
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def describe_weather_code(code: Any) -> str:
    """Turn a WMO weather code into a short description."""
    if code is None or isinstance(code, bool):
        return UNKNOWN_CONDITION
    try:
        return WEATHER_CODES.get(int(code), UNKNOWN_CONDITION)
    except (TypeError, ValueError):
        return UNKNOWN_CONDITION


def parse_current(payload: dict[str, Any]) -> dict[str, Any]:
    """Read current conditions from a weather API payload."""
    current = payload.get("current") if isinstance(payload, dict) else None
    if not isinstance(current, dict):
        raise UpstreamError("weather", "Weather response has no current conditions.")
    code = current.get("weather_code")
    return {
        "time": current.get("time"),
        "temperature_c": current.get("temperature_2m"),
        "apparent_temperature_c": current.get("apparent_temperature"),
        "humidity_percent": current.get("relative_humidity_2m"),
        "wind_speed_kmh": current.get("wind_speed_10m"),
        "weather_code": code,
        "condition": describe_weather_code(code),
    }


def parse_hourly(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Read hourly forecast rows from a weather API payload."""
    hourly = payload.get("hourly") if isinstance(payload, dict) else None
    if not isinstance(hourly, dict):
        raise UpstreamError("weather", "Weather response has no hourly forecast.")
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise UpstreamError("weather", "Weather response has no hourly timestamps.")

    def value(name: str, index: int) -> Any:
        series = hourly.get(name)
        if isinstance(series, list) and index < len(series):
            return series[index]
        return None

    rows: list[dict[str, Any]] = []
    for index, timestamp in enumerate(times):
        code = value("weather_code", index)
        rows.append(
            {
                "time": timestamp,
                "temperature_c": value("temperature_2m", index),
                "apparent_temperature_c": value("apparent_temperature", index),
                "humidity_percent": value("relative_humidity_2m", index),
                "wind_speed_kmh": value("wind_speed_10m", index),
                "precipitation_probability": value("precipitation_probability", index),
                "weather_code": code,
                "condition": describe_weather_code(code),
            }
        )
    return rows


def offset_seconds(payload: dict[str, Any]) -> int:
    """Return the location UTC offset in seconds from an Open-Meteo payload."""
    value = payload.get("utc_offset_seconds") if isinstance(payload, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return int(value)


def upcoming_hours(
    rows: list[dict[str, Any]],
    *,
    utc_offset_seconds: int,
    hours: int,
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Keep forecast rows from the current local hour onward, up to `hours` rows."""
    now = now_utc or datetime.now(dt_timezone.utc)
    local_now = now + timedelta(seconds=utc_offset_seconds)
    current_hour = local_now.strftime("%Y-%m-%dT%H:00")
    upcoming = [
        row
        for row in rows
        if isinstance(row.get("time"), str) and row["time"] >= current_hour
    ]
    return upcoming[:hours]


async def get_weather(
    client: httpx.AsyncClient,
    *,
    latitude: float,
    longitude: float,
    timezone: str = "auto",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Fetch current weather and hourly forecast from Open-Meteo."""
    settings = settings or get_settings()
    key = f"weather:{latitude:.3f}:{longitude:.3f}:{timezone}"
    now = time.monotonic()
    cached = _cache.get(key)
    if cached and cached[0] > now:
        return cached[1]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": CURRENT_FIELDS,
        "hourly": HOURLY_FIELDS,
        "timezone": timezone,
        "forecast_days": 2,
    }
    try:
        response = await client.get(
            settings.weather_api_url,
            params=params,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise UpstreamError("weather", "The weather service took too long to answer.") from exc
    except httpx.HTTPStatusError as exc:
        raise UpstreamError(
            "weather",
            f"The weather service returned an error (status {exc.response.status_code}).",
        ) from exc
    except httpx.HTTPError as exc:
        raise UpstreamError("weather", "Could not reach the weather service.") from exc
    except ValueError as exc:
        raise UpstreamError("weather", "The weather service sent an unreadable response.") from exc

    parsed = {
        "current": parse_current(payload),
        "hourly": parse_hourly(payload),
        "timezone": (payload.get("timezone") if isinstance(payload, dict) else None) or "auto",
        "utc_offset_seconds": offset_seconds(payload),
        "fetched_at": utc_now_iso(),
    }
    if settings.cache_ttl_seconds > 0:
        _cache[key] = (now + settings.cache_ttl_seconds, parsed)
    return parsed


def clear_cache() -> None:
    """Remove all cached weather responses. Used by tests."""
    _cache.clear()
