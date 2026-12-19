"""EventBridge scheduled Lambda: save hourly forecast snapshots for saved grounds.

EventBridge runs this function every hour (see aws/template.yaml).
For each saved ground it fetches Open-Meteo weather and air quality, finds the
best practice window, and writes one snapshot row to DynamoDB:

    pk = SNAPSHOT#<ground_id>
    sk = <fetched_at ISO time>

Snapshots expire after 7 days through the table TTL attribute ``ttl``.
The API exposes the latest snapshot per ground at GET /api/snapshots.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from . import air_quality, grounds, storage, weather
from .config import get_settings, utc_now_iso
from .errors import UpstreamError
from .models import ForecastHour
from .rules import classify_aqi, find_best_window, hourly_comfort

SNAPSHOT_TTL_SECONDS = 7 * 24 * 60 * 60


async def _collect_ground(client: httpx.AsyncClient, ground: Any, settings: Any) -> dict[str, Any]:
    """Build one snapshot dict for a saved ground."""
    lat, lon, tz = ground.latitude, ground.longitude, settings.default_timezone
    weather_result, air_result = await asyncio.gather(
        weather.get_weather(client, latitude=lat, longitude=lon, timezone=tz, settings=settings),
        air_quality.get_air_quality(client, latitude=lat, longitude=lon, timezone=tz, settings=settings),
        return_exceptions=True,
    )
    if isinstance(weather_result, BaseException):
        if isinstance(weather_result, UpstreamError):
            raise weather_result
        raise UpstreamError("weather", "The weather service is not available right now.")

    warnings: list[str] = []
    air_rows: dict[str, dict[str, Any]] = {}
    current_air: dict[str, Any] = {}
    if isinstance(air_result, BaseException):
        warnings.append("Air quality data is not available right now.")
    else:
        current_air = air_result["current"]
        air_rows = {
            row["time"]: row
            for row in air_result["hourly"]
            if isinstance(row.get("time"), str)
        }

    upcoming = weather.upcoming_hours(
        weather_result["hourly"],
        utc_offset_seconds=weather_result["utc_offset_seconds"],
        hours=settings.forecast_hours,
    )

    hourly: list[dict[str, Any]] = []
    for row in upcoming:
        aqi_value = air_rows.get(row["time"], {}).get("us_aqi")
        category = classify_aqi(aqi_value)
        comfort_key, comfort_label = hourly_comfort(
            aqi=aqi_value,
            apparent_temperature_c=row.get("apparent_temperature_c"),
            wind_speed_kmh=row.get("wind_speed_kmh"),
        )
        hourly.append(
            ForecastHour(
                **row,
                aqi=aqi_value,
                aqi_category=category.label,
                aqi_key=category.key,
                comfort_key=comfort_key,
                comfort_label=comfort_label,
            ).model_dump()
        )

    window = find_best_window(hourly)
    current = weather_result["current"]
    aqi_now = current_air.get("us_aqi")
    return {
        "ground_id": ground.id,
        "ground_name": ground.name,
        "city": ground.city,
        "latitude": lat,
        "longitude": lon,
        "fetched_at": utc_now_iso(),
        "temperature_c": current.get("temperature_c"),
        "apparent_temperature_c": current.get("apparent_temperature_c"),
        "wind_speed_kmh": current.get("wind_speed_kmh"),
        "condition": current.get("condition"),
        "aqi": aqi_now,
        "aqi_category": classify_aqi(aqi_now).label,
        "best_window_start": window["start"] if window else None,
        "best_window_end": window["end"] if window else None,
        "hourly": hourly,
        "warnings": warnings,
        "ttl": int(time.time()) + SNAPSHOT_TTL_SECONDS,
    }


async def _run() -> dict[str, Any]:
    settings = get_settings()
    saved = grounds.list_grounds()
    saved_count = 0
    errors: list[dict[str, str]] = []

    async with httpx.AsyncClient(
        headers={"User-Agent": "ClearAirWindow/1.0 (aws eventbridge snapshot)"}
    ) as client:
        for ground in saved:
            try:
                snapshot = await _collect_ground(client, ground, settings)
                storage.put_item(f"SNAPSHOT#{ground.id}", snapshot["fetched_at"], snapshot)
                saved_count += 1
            except Exception as exc:  # keep going for other grounds
                errors.append({"ground_id": ground.id, "error": str(exc)})

    return {
        "status": "ok",
        "grounds": len(saved),
        "snapshots_saved": saved_count,
        "errors": errors,
        "generated_at": utc_now_iso(),
    }


def handler(event: dict[str, Any] | None = None, context: Any = None) -> dict[str, Any]:
    """Lambda entry point called by Amazon EventBridge."""
    if not storage.use_dynamodb():
        raise RuntimeError("Snapshot job needs STORAGE_BACKEND=dynamodb and TABLE_NAME.")
    return asyncio.run(_run())
