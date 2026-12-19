"""Recommendation engine for Clear Air Window.

Compares air quality, weather, data freshness and reliability
to recommend relatively better times and locations for outdoor practice.

Uses US AQI scale consistently throughout.
Does not claim outdoor activity is medically safe.
"""

from __future__ import annotations

import math
from typing import Any

from .models import RecommendationItem
from .rules import classify_aqi


# Recommendation types
RELATIVELY_BETTER = "relatively_better"
CAUTION = "caution"
LIMITED_INFO = "limited_info"
POSTPONE = "postpone"

RECOMMENDATION_LABELS = {
    RELATIVELY_BETTER: "Relatively better conditions",
    CAUTION: "Conditions requiring caution",
    LIMITED_INFO: "Limited or unreliable information",
    POSTPONE: "Consider another time or location",
}

# AQI thresholds for practice recommendations (US AQI)
AQI_GOOD = 50
AQI_MODERATE = 100
AQI_UNHEALTHY_SENSITIVE = 150
AQI_UNHEALTHY = 200


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def score_ground_conditions(
    *,
    aqi: Any = None,
    pm2_5: Any = None,
    temperature_c: Any = None,
    wind_speed_kmh: Any = None,
    data_fresh: bool = True,
    has_air_quality: bool = True,
) -> float:
    """Score ground conditions for outdoor practice (higher = better).

    Uses US AQI scale. Returns a score from 0 to 100.
    """
    score = 50.0  # Start at neutral

    aqi_val = _number(aqi)
    if aqi_val is not None:
        if aqi_val <= AQI_GOOD:
            score += 30
        elif aqi_val <= AQI_MODERATE:
            score += 15
        elif aqi_val <= AQI_UNHEALTHY_SENSITIVE:
            score -= 10
        elif aqi_val <= AQI_UNHEALTHY:
            score -= 25
        else:
            score -= 40
    else:
        score -= 5  # Missing air quality slightly lowers score

    pm25_val = _number(pm2_5)
    if pm25_val is not None:
        if pm25_val <= 12:
            score += 10
        elif pm25_val <= 35:
            score += 5
        elif pm25_val <= 55:
            score -= 5
        else:
            score -= 15

    temp_val = _number(temperature_c)
    if temp_val is not None:
        if 15 <= temp_val <= 30:
            score += 5
        elif temp_val < 5 or temp_val > 38:
            score -= 10

    wind_val = _number(wind_speed_kmh)
    if wind_val is not None:
        if wind_val <= 15:
            score += 5
        elif wind_val > 30:
            score -= 10

    if not data_fresh:
        score -= 10

    if not has_air_quality:
        score -= 15

    return max(0, min(100, score))


def recommend_for_ground(
    ground_id: str,
    ground_name: str,
    *,
    aqi: Any = None,
    pm2_5: Any = None,
    temperature_c: Any = None,
    wind_speed_kmh: Any = None,
    data_fresh: bool = True,
    has_air_quality: bool = True,
    has_reliable_data: bool = True,
) -> RecommendationItem:
    """Generate a recommendation for a single ground."""
    reasons: list[str] = []
    aqi_val = _number(aqi)
    aqi_category = classify_aqi(aqi)

    score = score_ground_conditions(
        aqi=aqi,
        pm2_5=pm2_5,
        temperature_c=temperature_c,
        wind_speed_kmh=wind_speed_kmh,
        data_fresh=data_fresh,
        has_air_quality=has_air_quality,
    )

    # Determine recommendation type
    if not has_reliable_data or not has_air_quality:
        rec_type = LIMITED_INFO
        reasons.append("Air quality data is not available or unreliable.")
        reasons.append("Recommendations use weather data only.")
    elif aqi_val is not None and aqi_val > AQI_UNHEALTHY:
        rec_type = POSTPONE
        reasons.append(f"Air quality is {aqi_category.label} (US AQI {aqi_val:g}).")
        reasons.append("Consider postponing outdoor practice or moving indoors.")
    elif aqi_val is not None and aqi_val > AQI_UNHEALTHY_SENSITIVE:
        rec_type = CAUTION
        reasons.append(f"Air quality is {aqi_category.label} (US AQI {aqi_val:g}).")
        reasons.append("Outdoor practice requires caution. Limit duration.")
    elif aqi_val is not None and aqi_val <= AQI_MODERATE:
        rec_type = RELATIVELY_BETTER
        reasons.append(f"Air quality is {aqi_category.label} (US AQI {aqi_val:g}).")
        if aqi_val <= AQI_GOOD:
            reasons.append("Air quality is relatively good for outdoor activity.")
        else:
            reasons.append("Air quality is moderate. Take normal precautions.")
    else:
        rec_type = CAUTION
        reasons.append("Conditions are mixed. Use caution for outdoor practice.")

    # Add weather factors
    temp_val = _number(temperature_c)
    if temp_val is not None:
        if temp_val < 5:
            reasons.append(f"Temperature is low ({temp_val:g}°C). Dress warmly.")
        elif temp_val > 35:
            reasons.append(f"Temperature is high ({temp_val:g}°C). Stay hydrated.")

    wind_val = _number(wind_speed_kmh)
    if wind_val is not None and wind_val > 30:
        reasons.append(f"Wind is strong ({wind_val:g} km/h).")

    if not data_fresh:
        reasons.append("Data may be stale. Refresh for current conditions.")

    # Build explanation
    explanation = (
        f"{RECOMMENDATION_LABELS[rec_type]}. "
        f"Score: {score:.0f}/100. "
        "This is a relative comparison, not a guarantee of safe conditions."
    )

    return RecommendationItem(
        ground_id=ground_id,
        ground_name=ground_name,
        recommendation_type=rec_type,
        recommendation_label=RECOMMENDATION_LABELS[rec_type],
        score=score,
        reasons=reasons,
        explanation=explanation,
    )


def compare_grounds(ground_data: list[dict[str, Any]]) -> list[RecommendationItem]:
    """Compare multiple grounds and return recommendations sorted by score."""
    recommendations = []
    for gd in ground_data:
        rec = recommend_for_ground(
            ground_id=gd.get("ground_id", ""),
            ground_name=gd.get("ground_name", "Unknown"),
            aqi=gd.get("aqi"),
            pm2_5=gd.get("pm2_5"),
            temperature_c=gd.get("temperature_c"),
            wind_speed_kmh=gd.get("wind_speed_kmh"),
            data_fresh=gd.get("data_fresh", True),
            has_air_quality=gd.get("has_air_quality", True),
            has_reliable_data=gd.get("has_reliable_data", True),
        )
        recommendations.append(rec)

    # Sort by score descending
    recommendations.sort(key=lambda r: r.score, reverse=True)
    return recommendations