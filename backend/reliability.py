"""Data reliability and trust indicator for Clear Air Window.

Explains how reliable the data is, including:
- Data source type (modelled forecast, station observation, etc.)
- Data freshness
- Spatial relevance
- Confidence level
- Limitations
"""

from __future__ import annotations

import math
from datetime import datetime, timezone as dt_timezone
from typing import Any

from .models import Confidence, Freshness, ReliabilityInfo
from .rules import assess_confidence, assess_freshness, minutes_since

# Open-Meteo air quality data is modelled, not from a physical station
AIR_QUALITY_SOURCE_TYPE = "modelled_forecast"
AIR_QUALITY_SOURCE_LABEL = "Open-Meteo Air Quality API (modelled forecast)"

WEATHER_SOURCE_TYPE = "modelled_forecast"
WEATHER_SOURCE_LABEL = "Open-Meteo Weather API (modelled forecast)"


def build_reliability_info(
    *,
    weather_fetched_at: str | None = None,
    air_quality_fetched_at: str | None = None,
    aqi: Any = None,
    latitude: float = 0.0,
    longitude: float = 0.0,
    now_utc: datetime | None = None,
) -> ReliabilityInfo:
    """Build a reliability info object for a location.

    Open-Meteo data is modelled forecast data, not direct station observations.
    We never fabricate station distances or names.
    """
    freshness_data = assess_freshness(
        weather_fetched_at, air_quality_fetched_at, now_utc=now_utc
    )
    confidence_data = assess_confidence(
        aqi=aqi,
        weather_fetched_at=weather_fetched_at,
        air_quality_fetched_at=air_quality_fetched_at,
        now_utc=now_utc,
        has_station_data=False,
    )

    freshness = Freshness(**freshness_data)
    confidence = Confidence(**confidence_data)

    limitations: list[str] = []

    # Air quality is modelled, not station-measured
    limitations.append(
        "Air quality values are modelled forecasts from Open-Meteo, "
        "not direct readings from a nearby physical monitoring station."
    )

    # No verified station distance available
    limitations.append(
        "Distance to the nearest monitoring station is not available. "
        "Station distance cannot be verified from the current data source."
    )

    # Stale data warning
    if freshness.stale:
        limitations.append(
            "Some data is older than 2 hours. Conditions may have changed."
        )

    # Missing air quality
    aqi_val = aqi
    try:
        aqi_val = float(aqi) if aqi is not None else None
    except (TypeError, ValueError):
        aqi_val = None

    if aqi_val is None:
        limitations.append(
            "Air quality data is not available for this location. "
            "Recommendations use weather data only."
        )

    spatial_relevance = (
        "Modelled estimate for the requested coordinates. "
        "No verified monitoring station distance is available."
    )

    return ReliabilityInfo(
        data_source_type=AIR_QUALITY_SOURCE_TYPE,
        data_source_label=AIR_QUALITY_SOURCE_LABEL,
        is_modelled=True,
        freshness=freshness,
        confidence=confidence,
        spatial_relevance=spatial_relevance,
        limitations=limitations,
        station_distance_km=None,
        station_name=None,
    )


def classify_data_source(source: str) -> str:
    """Classify a data source string into a type."""
    source_lower = (source or "").lower()
    if "station" in source_lower or "observation" in source_lower:
        return "station_observation"
    if "model" in source_lower or "forecast" in source_lower:
        return "modelled_forecast"
    if "community" in source_lower:
        return "community_report"
    return "forecast"