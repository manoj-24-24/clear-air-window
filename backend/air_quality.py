"""Open-Meteo air quality client and response parsing."""

from __future__ import annotations

import time
from typing import Any

import httpx

from .config import Settings, get_settings, utc_now_iso
from .errors import UpstreamError

AIR_QUALITY_SOURCE = "Open-Meteo Air Quality API (model forecast)"
CURRENT_FIELDS = "us_aqi,pm2_5,pm10"
HOURLY_FIELDS = "us_aqi,pm2_5,pm10"

# Short in-memory cache: key -> (expires_at_monotonic, data).
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _offset_seconds(payload: dict[str, Any]) -> int:
    value = payload.get("utc_offset_seconds") if isinstance(payload, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return int(value)


def parse_current(payload: dict[str, Any]) -> dict[str, Any]:
    """Read current air quality from an air quality API payload."""
    current = payload.get("current") if isinstance(payload, dict) else None
    if not isinstance(current, dict):
        raise UpstreamError("air_quality", "Air quality response has no current measurements.")
    return {
        "time": current.get("time"),
        "us_aqi": current.get("us_aqi"),
        "pm2_5": current.get("pm2_5"),
        "pm10": current.get("pm10"),
    }


def parse_hourly(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Read hourly air quality rows from an air quality API payload."""
    hourly = payload.get("hourly") if isinstance(payload, dict) else None
    if not isinstance(hourly, dict):
        raise UpstreamError("air_quality", "Air quality response has no hourly forecast.")
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise UpstreamError("air_quality", "Air quality response has no hourly timestamps.")

    def value(name: str, index: int) -> Any:
        series = hourly.get(name)
        if isinstance(series, list) and index < len(series):
            return series[index]
        return None

    rows: list[dict[str, Any]] = []
    for index, timestamp in enumerate(times):
        rows.append(
            {
                "time": timestamp,
                "us_aqi": value("us_aqi", index),
                "pm2_5": value("pm2_5", index),
                "pm10": value("pm10", index),
            }
        )
    return rows


async def get_air_quality(
    client: httpx.AsyncClient,
    *,
    latitude: float,
    longitude: float,
    timezone: str = "auto",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Fetch current air quality and hourly forecast from Open-Meteo."""
    settings = settings or get_settings()
    key = f"air:{latitude:.3f}:{longitude:.3f}:{timezone}"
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
            settings.air_quality_api_url,
            params=params,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise UpstreamError(
            "air_quality", "The air quality service took too long to answer."
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise UpstreamError(
            "air_quality",
            f"The air quality service returned an error (status {exc.response.status_code}).",
        ) from exc
    except httpx.HTTPError as exc:
        raise UpstreamError("air_quality", "Could not reach the air quality service.") from exc
    except ValueError as exc:
        raise UpstreamError(
            "air_quality", "The air quality service sent an unreadable response."
        ) from exc

    parsed = {
        "current": parse_current(payload),
        "hourly": parse_hourly(payload),
        "timezone": (payload.get("timezone") if isinstance(payload, dict) else None) or "auto",
        "utc_offset_seconds": _offset_seconds(payload),
        "fetched_at": utc_now_iso(),
    }
    if settings.cache_ttl_seconds > 0:
        _cache[key] = (now + settings.cache_ttl_seconds, parsed)
    return parsed


def clear_cache() -> None:
    """Remove all cached air quality responses. Used by tests."""
    _cache.clear()
