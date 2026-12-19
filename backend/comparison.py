"""Ground comparison for Clear Air Window.

Compares multiple cricket grounds by air quality, weather,
and data reliability.
"""

from __future__ import annotations

import math
from typing import Any

from .models import Ground, GroundComparisonItem, GroundConditions
from .reliability import build_reliability_info
from .rules import classify_aqi


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance in km between two points."""
    R = 6371  # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def build_comparison_item(
    ground: Ground,
    weather_data: dict[str, Any] | None = None,
    air_data: dict[str, Any] | None = None,
    hourly: list[dict[str, Any]] | None = None,
    best_window_start: str | None = None,
    best_window_end: str | None = None,
) -> GroundComparisonItem:
    """Build a comparison item for one ground."""
    from .models import CurrentAirQuality, CurrentWeather

    weather = None
    if weather_data:
        weather = CurrentWeather(**weather_data)

    air_quality = None
    aqi_category = "Unknown"
    if air_data:
        aqi_val = air_data.get("us_aqi")
        category = classify_aqi(aqi_val)
        aqi_category = category.label
        air_quality = CurrentAirQuality(
            time=air_data.get("time"),
            us_aqi=air_data.get("us_aqi"),
            category=category.label,
            category_key=category.key,
            pm2_5=air_data.get("pm2_5"),
            pm10=air_data.get("pm10"),
        )

    source = ""
    fetched_at = ""
    if weather_data:
        fetched_at = weather_data.get("fetched_at", "")
    if air_data:
        fetched_at = air_data.get("fetched_at", fetched_at)

    reliability = build_reliability_info(
        weather_fetched_at=fetched_at if weather_data else None,
        air_quality_fetched_at=fetched_at if air_data else None,
        aqi=air_data.get("us_aqi") if air_data else None,
        latitude=ground.latitude,
        longitude=ground.longitude,
    )

    # Determine recommendation key
    aqi_val = air_data.get("us_aqi") if air_data else None
    if aqi_val is None:
        rec_key = "limited_info"
        rec_label = "Limited information"
    else:
        try:
            aqi_num = float(aqi_val)
            if aqi_num <= 100:
                rec_key = "relatively_better"
                rec_label = "Relatively better"
            elif aqi_num <= 150:
                rec_key = "caution"
                rec_label = "Caution"
            else:
                rec_key = "postpone"
                rec_label = "Consider postponing"
        except (TypeError, ValueError):
            rec_key = "limited_info"
            rec_label = "Limited information"

    return GroundComparisonItem(
        ground_id=ground.id,
        ground_name=ground.name,
        city=ground.city,
        latitude=ground.latitude,
        longitude=ground.longitude,
        image_url=ground.image_url,
        weather=weather,
        air_quality=air_quality,
        aqi_category=aqi_category,
        source=source,
        fetched_at=fetched_at,
        reliability=reliability,
        best_window_start=best_window_start,
        best_window_end=best_window_end,
        recommendation_key=rec_key,
        recommendation_label=rec_label,
    )


def find_best_ground(items: list[GroundComparisonItem]) -> str | None:
    """Find the ground with relatively better conditions."""
    if not items:
        return None

    best_id = None
    best_score = -1

    # Calculate distances between all grounds for proximity info
    for i, item1 in enumerate(items):
        for item2 in items[i+1:]:
            if item1.latitude is not None and item1.longitude is not None and item2.latitude is not None and item2.longitude is not None:
                dist = haversine_distance_km(item1.latitude, item1.longitude, item2.latitude, item2.longitude)
                # Store distance info - we'll add it to the item later
                # For now, calculate and remember
                pass

    for item in items:
        score = 0
        if item.air_quality and item.air_quality.us_aqi is not None:
            try:
                aqi = float(item.air_quality.us_aqi)
                if aqi <= 50:
                    score += 40
                elif aqi <= 100:
                    score += 25
                elif aqi <= 150:
                    score += 10
                else:
                    score -= 20
            except (TypeError, ValueError):
                pass

        if item.weather and item.weather.temperature_c is not None:
            temp = item.weather.temperature_c
            if 15 <= temp <= 30:
                score += 10

        if item.reliability and item.reliability.confidence.key == "high":
            score += 5

        if score > best_score:
            best_score = score
            best_id = item.ground_id

    return best_id