"""Deterministic rules for Sardi Sathi.

Core safety classifications and advice live here, not in the AI agent.
The AI agent may explain these results, but it must not change them.

These rules give general comfort guidance only. They do not diagnose illness.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from typing import Any, Sequence

# ---------------------------------------------------------------------------
# AQI categories (US AQI breakpoints)
# ---------------------------------------------------------------------------

AQI_BREAKPOINTS: tuple[tuple[int, str, str], ...] = (
    (50, "good", "Good"),
    (100, "moderate", "Moderate"),
    (150, "unhealthy_sensitive", "Unhealthy for sensitive groups"),
    (200, "unhealthy", "Unhealthy"),
    (300, "very_unhealthy", "Very unhealthy"),
)


@dataclass(frozen=True)
class AqiCategory:
    key: str
    label: str


UNKNOWN_AQI = AqiCategory("unknown", "Unknown")
HAZARDOUS_AQI = AqiCategory("hazardous", "Hazardous")


# ---------------------------------------------------------------------------
# Advice levels
# ---------------------------------------------------------------------------

LEVEL_UNKNOWN = "unknown"
LEVEL_ORDER: dict[str, int] = {"ok": 0, "caution": 1, "limit": 2, "avoid": 3}

LEVEL_LABELS: dict[str, str] = {
    "ok": "Comfortable to go out",
    "caution": "Take care outdoors",
    "limit": "Limit outdoor time",
    "avoid": "Avoid outdoor time",
    "unknown": "Check conditions before going out",
}

SUMMARY_HEADLINES: dict[str, str] = {
    "ok": "Good conditions for normal outdoor time. Keep warm.",
    "caution": "Outdoor time is fine for some. Take extra care with children and older family members.",
    "limit": "Keep outdoor time short today.",
    "avoid": "Stay indoors as much as you can today.",
    "unknown": "Conditions are not fully known. Check before you go outside.",
}

PROFILE_TYPES: tuple[str, ...] = ("adult", "child", "elderly", "sensitive")

PROFILE_LABELS: dict[str, str] = {
    "adult": "Adults",
    "child": "Children",
    "elderly": "Older family members",
    "sensitive": "People with breathing sensitivity",
}

# AQI category -> advice level for each profile type.
AQI_LEVEL_BY_PROFILE: dict[str, dict[str, str]] = {
    "adult": {
        "good": "ok",
        "moderate": "ok",
        "unhealthy_sensitive": "caution",
        "unhealthy": "limit",
        "very_unhealthy": "avoid",
        "hazardous": "avoid",
    },
    "child": {
        "good": "ok",
        "moderate": "ok",
        "unhealthy_sensitive": "limit",
        "unhealthy": "limit",
        "very_unhealthy": "avoid",
        "hazardous": "avoid",
    },
    "elderly": {
        "good": "ok",
        "moderate": "caution",
        "unhealthy_sensitive": "limit",
        "unhealthy": "limit",
        "very_unhealthy": "avoid",
        "hazardous": "avoid",
    },
    "sensitive": {
        "good": "ok",
        "moderate": "caution",
        "unhealthy_sensitive": "limit",
        "unhealthy": "limit",
        "very_unhealthy": "avoid",
        "hazardous": "avoid",
    },
}

# Apparent temperature thresholds in degrees Celsius.
COLD_COMFORT_C = 15.0
COLD_VERY_C = 5.0
WIND_STRONG_KMH = 25.0


@dataclass(frozen=True)
class ColdLevel:
    key: str
    label: str


COLD_LEVEL_BY_PROFILE: dict[str, dict[str, str]] = {
    "adult": {"mild": "ok", "cold": "ok", "very_cold": "caution"},
    "child": {"mild": "ok", "cold": "caution", "very_cold": "limit"},
    "elderly": {"mild": "ok", "cold": "caution", "very_cold": "limit"},
    "sensitive": {"mild": "ok", "cold": "caution", "very_cold": "limit"},
}

ADVICE_HEADLINES: dict[str, dict[str, str]] = {
    "adult": {
        "ok": "A good time for normal outdoor activity. Dress for the cold.",
        "caution": "Short outdoor time is fine. Skip heavy outdoor exercise.",
        "limit": "Limit outdoor time and keep outdoor tasks short.",
        "avoid": "Stay indoors and avoid outdoor activity today.",
        "unknown": "Conditions are not fully known. Check before you go out.",
    },
    "child": {
        "ok": "Children can play outdoors. Keep them dressed warmly.",
        "caution": "Keep outdoor play short and warm.",
        "limit": "Keep children indoors for play today.",
        "avoid": "Keep children indoors today.",
        "unknown": "Conditions are not fully known. Keep outdoor play short.",
    },
    "elderly": {
        "ok": "Older family members can go out. Wear warm clothes.",
        "caution": "Keep outdoor time short and go out with someone if you can.",
        "limit": "Older family members should stay indoors and keep warm.",
        "avoid": "Keep older family members indoors today.",
        "unknown": "Conditions are not fully known. Older family members should stay warm and check first.",
    },
    "sensitive": {
        "ok": "Normal outdoor time is fine. Follow your usual care routine.",
        "caution": "Keep outdoor time short and avoid dusty or smoky roads.",
        "limit": "Stay indoors if you can. Keep windows closed when the air is poor.",
        "avoid": "Avoid going outdoors today and keep indoor air clean.",
        "unknown": "Conditions are not fully known. Avoid dusty roads and check first.",
    },
}


@dataclass(frozen=True)
class ProfileAdvice:
    profile_type: str
    label: str
    level_key: str
    level_label: str
    recommendation: str
    reasons: tuple[str, ...]
    uncertainty: str


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------


def _number(value: Any) -> float | None:
    """Return a finite float, or None for missing or invalid values."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def classify_aqi(aqi: Any) -> AqiCategory:
    """Classify a US AQI value into a category.

    Missing, negative or non-numeric values return "Unknown".
    """
    value = _number(aqi)
    if value is None or value < 0:
        return UNKNOWN_AQI
    for upper, key, label in AQI_BREAKPOINTS:
        if value <= upper:
            return AqiCategory(key, label)
    return HAZARDOUS_AQI


def classify_cold(apparent_temperature_c: Any) -> ColdLevel:
    """Classify how cold it feels. Uses the 'feels like' temperature."""
    value = _number(apparent_temperature_c)
    if value is None:
        return ColdLevel("unknown", "Unknown")
    if value >= COLD_COMFORT_C:
        return ColdLevel("mild", "Mild")
    if value >= COLD_VERY_C:
        return ColdLevel("cold", "Cold")
    return ColdLevel("very_cold", "Very cold")


def combine_levels(*levels: str) -> str:
    """Return the strongest known level. Unknown levels are ignored."""
    known = [level for level in levels if level in LEVEL_ORDER]
    if not known:
        return LEVEL_UNKNOWN
    return max(known, key=lambda level: LEVEL_ORDER[level])


def _wind_level(wind_speed_kmh: Any) -> str:
    wind = _number(wind_speed_kmh)
    if wind is not None and wind >= WIND_STRONG_KMH:
        return "caution"
    return "ok"


def profile_level(
    profile_type: str,
    *,
    aqi: Any = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> str:
    """Return the advice level for one profile type."""
    if profile_type not in PROFILE_LABELS:
        raise ValueError(f"Unknown profile type: {profile_type}")
    aqi_level = AQI_LEVEL_BY_PROFILE[profile_type].get(classify_aqi(aqi).key, LEVEL_UNKNOWN)
    cold_level = COLD_LEVEL_BY_PROFILE[profile_type].get(
        classify_cold(apparent_temperature_c).key, LEVEL_UNKNOWN
    )
    if aqi_level == LEVEL_UNKNOWN and cold_level == LEVEL_UNKNOWN:
        return LEVEL_UNKNOWN
    return combine_levels(aqi_level, cold_level, _wind_level(wind_speed_kmh))


# ---------------------------------------------------------------------------
# Hourly comfort (for the timeline)
# ---------------------------------------------------------------------------

COMFORT_LABELS: dict[str, str] = {
    "more_comfortable": "More comfortable",
    "moderate": "Moderate",
    "less_comfortable": "Less comfortable",
    "unknown": "Unknown",
}

_LEVEL_TO_COMFORT: dict[str, str] = {
    "ok": "more_comfortable",
    "caution": "moderate",
    "limit": "less_comfortable",
    "avoid": "less_comfortable",
    "unknown": "unknown",
}


def hourly_comfort(
    *,
    aqi: Any = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> tuple[str, str]:
    """Return (key, label) for how comfortable an hour is for a general adult.

    Forecast comfort is a relative guide. It is not a safety guarantee.
    """
    level = profile_level(
        "adult",
        aqi=aqi,
        apparent_temperature_c=apparent_temperature_c,
        wind_speed_kmh=wind_speed_kmh,
    )
    key = _LEVEL_TO_COMFORT[level]
    # Green hours need good air quality and no cold or wind risk.
    if key == "more_comfortable" and classify_aqi(aqi).key != "good":
        key = "moderate"
    return key, COMFORT_LABELS[key]


def find_best_window(hours: Sequence[dict[str, Any]]) -> dict[str, str] | None:
    """Find the longest run of the most comfortable upcoming hours."""
    for wanted in ("more_comfortable", "moderate"):
        runs: list[list[dict[str, Any]]] = []
        current: list[dict[str, Any]] = []
        for hour in hours:
            if (
                isinstance(hour, dict)
                and hour.get("comfort_key") == wanted
                and isinstance(hour.get("time"), str)
            ):
                current.append(hour)
            else:
                if current:
                    runs.append(current)
                current = []
        if current:
            runs.append(current)
        if runs:
            best = max(runs, key=len)
            return {
                "start": best[0]["time"],
                "end": best[-1]["time"],
                "comfort_key": wanted,
                "comfort_label": COMFORT_LABELS[wanted],
            }
    return None


# ---------------------------------------------------------------------------
# Explanations ("Why this advice?")
# ---------------------------------------------------------------------------


def describe_factors(
    *,
    aqi: Any = None,
    temperature_c: Any = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> list[tuple[str, str]]:
    """Return (key, text) pairs that explain which data shaped the advice."""
    factors: list[tuple[str, str]] = []

    aqi_category = classify_aqi(aqi)
    if aqi_category.key == "unknown":
        factors.append(("aqi", "Air quality data is not available right now."))
    else:
        aqi_value = _number(aqi)
        factors.append(
            ("aqi", f"Air quality is {aqi_category.label} (US AQI {aqi_value:g}).")
        )

    cold = classify_cold(apparent_temperature_c)
    apparent = _number(apparent_temperature_c)
    temperature = _number(temperature_c)
    if cold.key == "mild":
        factors.append(("cold", f"It feels mild outside (feels like {apparent:g}°C)."))
    elif cold.key == "cold":
        factors.append(("cold", f"It feels cold outside (feels like {apparent:g}°C)."))
    elif cold.key == "very_cold":
        factors.append(
            ("cold", f"It feels very cold outside (feels like {apparent:g}°C).")
        )
    elif temperature is not None:
        factors.append(("cold", f"Temperature is {temperature:g}°C."))
    else:
        factors.append(("cold", "Temperature data is not available right now."))

    wind = _number(wind_speed_kmh)
    if wind is not None:
        if wind >= WIND_STRONG_KMH:
            factors.append(("wind", f"Wind is strong ({wind:g} km/h), so it feels colder."))
        else:
            factors.append(("wind", f"Wind is {wind:g} km/h."))
    return factors


def factor_levels(
    profile_types: Sequence[str],
    *,
    aqi: Any = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> dict[str, str]:
    """Return the strongest effect each factor has across the given profiles."""
    types = [profile for profile in profile_types if profile in PROFILE_LABELS] or ["adult"]
    aqi_key = classify_aqi(aqi).key
    cold_key = classify_cold(apparent_temperature_c).key

    if aqi_key == "unknown":
        aqi_level = LEVEL_UNKNOWN
    else:
        aqi_level = combine_levels(
            *[AQI_LEVEL_BY_PROFILE[profile].get(aqi_key, LEVEL_UNKNOWN) for profile in types]
        )
    if cold_key == "unknown":
        cold_level = LEVEL_UNKNOWN
    else:
        cold_level = combine_levels(
            *[COLD_LEVEL_BY_PROFILE[profile].get(cold_key, LEVEL_UNKNOWN) for profile in types]
        )
    return {"aqi": aqi_level, "cold": cold_level, "wind": _wind_level(wind_speed_kmh)}


def build_profile_advice(
    profile_type: str,
    *,
    aqi: Any = None,
    temperature_c: Any = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> ProfileAdvice:
    """Build one deterministic advice item for one profile type."""
    if profile_type not in PROFILE_LABELS:
        raise ValueError(f"Unknown profile type: {profile_type}")

    aqi_category = classify_aqi(aqi)
    cold = classify_cold(apparent_temperature_c)
    aqi_level = AQI_LEVEL_BY_PROFILE[profile_type].get(aqi_category.key, LEVEL_UNKNOWN)
    cold_level = COLD_LEVEL_BY_PROFILE[profile_type].get(cold.key, LEVEL_UNKNOWN)
    wind_level = _wind_level(wind_speed_kmh)
    level = profile_level(
        profile_type,
        aqi=aqi,
        apparent_temperature_c=apparent_temperature_c,
        wind_speed_kmh=wind_speed_kmh,
    )

    raw_factors = describe_factors(
        aqi=aqi,
        temperature_c=temperature_c,
        apparent_temperature_c=apparent_temperature_c,
        wind_speed_kmh=wind_speed_kmh,
    )
    levels = {"aqi": aqi_level, "cold": cold_level, "wind": wind_level}
    drivers = [
        text
        for key, text in raw_factors
        if level != LEVEL_UNKNOWN and levels.get(key) == level
    ]
    others = [
        text
        for key, text in raw_factors
        if not (level != LEVEL_UNKNOWN and levels.get(key) == level)
    ]

    reasons: list[str] = []
    if drivers:
        reasons.append("Main reason: " + " ".join(drivers))
    reasons.extend(others)

    if level == LEVEL_UNKNOWN:
        uncertainty = (
            "Some live data is missing. Muffy cannot rate the conditions fully yet."
        )
    elif aqi_category.key == "unknown":
        uncertainty = (
            "Air quality data is missing. This advice uses temperature and wind only."
        )
    else:
        uncertainty = (
            "This advice uses Open-Meteo model data and fixed rules. "
            "It is a guide, not a guarantee of safety."
        )

    return ProfileAdvice(
        profile_type=profile_type,
        label=PROFILE_LABELS[profile_type],
        level_key=level,
        level_label=LEVEL_LABELS[level],
        recommendation=ADVICE_HEADLINES[profile_type][level],
        reasons=tuple(reasons),
        uncertainty=uncertainty,
    )


# ---------------------------------------------------------------------------
# Data freshness and confidence
# ---------------------------------------------------------------------------

FRESH_MINUTES = 30
STALE_MINUTES = 120


def minutes_since(iso_string: str | None, *, now_utc: datetime | None = None) -> int | None:
    """Return whole minutes since an ISO timestamp, or None if not parseable."""
    if not iso_string:
        return None
    try:
        parsed = datetime.fromisoformat(str(iso_string).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    now = now_utc or datetime.now(dt_timezone.utc)
    seconds = (now - parsed).total_seconds()
    return max(0, int(round(seconds / 60.0)))


def _age_text(label: str, age: int | None) -> str:
    if age is None:
        return f"{label} time is unknown."
    if age == 1:
        return f"{label} is 1 minute old."
    return f"{label} is {age} minutes old."


def assess_freshness(
    weather_fetched_at: str | None,
    air_quality_fetched_at: str | None,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Describe how old the data is."""
    weather_age = minutes_since(weather_fetched_at, now_utc=now_utc)
    air_age = minutes_since(air_quality_fetched_at, now_utc=now_utc)
    ages = [age for age in (weather_age, air_age) if age is not None]
    stale = any(age > STALE_MINUTES for age in ages)
    aging = any(age >= FRESH_MINUTES for age in ages)

    parts = [
        _age_text("Weather data", weather_age),
        _age_text("Air quality data", air_age),
    ]
    if stale:
        parts.append("Some data is old. Refresh before you rely on it.")
    elif aging:
        parts.append("Some data is a little old. It will refresh soon.")
    else:
        parts.append("All data is fresh.")
    return {
        "weather_age_minutes": weather_age,
        "air_quality_age_minutes": air_age,
        "stale": stale,
        "note": " ".join(parts),
    }


def assess_confidence(
    *,
    aqi: Any = None,
    weather_fetched_at: str | None = None,
    air_quality_fetched_at: str | None = None,
    now_utc: datetime | None = None,
    has_station_data: bool = True,
) -> dict[str, str]:
    """Explain how much to trust the advice right now.

    has_station_data: whether verified monitoring station data is available.
    When False (modelled forecast only), confidence is capped at medium.
    """
    freshness = assess_freshness(
        weather_fetched_at, air_quality_fetched_at, now_utc=now_utc
    )
    aqi_known = classify_aqi(aqi).key != "unknown"

    if freshness["stale"]:
        return {
            "key": "low",
            "label": "Low confidence",
            "note": "The data is old, so this advice may not match current conditions.",
        }
    if not aqi_known:
        return {
            "key": "medium",
            "label": "Medium confidence",
            "note": "Air quality data is missing. This advice uses weather only.",
        }
    weather_age = freshness["weather_age_minutes"]
    air_age = freshness["air_quality_age_minutes"]
    if weather_age is None or air_age is None:
        return {
            "key": "medium",
            "label": "Medium confidence",
            "note": "Some data times are unknown. This advice may be slightly behind.",
        }
    if weather_age >= FRESH_MINUTES or air_age >= FRESH_MINUTES:
        return {
            "key": "medium",
            "label": "Medium confidence",
            "note": "Some data is a little old. Advice may be slightly behind current conditions.",
        }
    # Even with fresh data, cap at medium when no verified station data exists.
    if not has_station_data:
        return {
            "key": "medium",
            "label": "Medium confidence",
            "note": "Data is fresh but comes from modelled forecast, not verified station observations. Confidence is limited without verified monitoring station data.",
        }
    return {
        "key": "high",
        "label": "High confidence",
        "note": "Weather and air quality data are fresh and complete.",
    }


# ---------------------------------------------------------------------------
# Daily quest (game feature: Muffy's Daily Quest + Comfort Streak)
# ---------------------------------------------------------------------------

QUEST_TITLES: dict[str, str] = {
    "indoor": "Stay safe indoors today",
    "outdoor_window": "Take a short walk in the comfortable window",
    "indoor_gentle": "Drink warm water and stretch indoors",
}

QUEST_REWARDS: dict[str, int] = {
    "indoor": 2,
    "outdoor_window": 3,
    "indoor_gentle": 1,
}


def build_daily_quest(
    *,
    overall_level: str = "unknown",
    aqi_category_key: str = "unknown",
    aqi_category_label: str = "Unknown",
    best_window_start: str | None = None,
    best_window_end: str | None = None,
    apparent_temperature_c: Any = None,
    wind_speed_kmh: Any = None,
) -> dict[str, Any]:
    """Build one deterministic daily quest from today's advice data.

    The quest is general comfort guidance only. It never claims safety.
    Returns a dict with keys: quest_type, title, instruction, reward_stars, tone.
    """
    avoid_levels = {"avoid", "limit"}
    bad_air = aqi_category_key in {"unhealthy_sensitive", "unhealthy", "very_unhealthy", "hazardous"}

    if overall_level in avoid_levels or bad_air:
        quest_type = "indoor"
        if aqi_category_key != "unknown":
            instruction = (
                f"Keep outdoor time short today. Do a 5-minute warm-up indoors. "
                f"Air quality is {aqi_category_label}."
            )
        else:
            instruction = (
                "Keep outdoor time short today. Do a 5-minute warm-up indoors. "
                "Air quality data is missing, so check before going out."
            )
        tone = "caution"
    elif best_window_start and best_window_end:
        quest_type = "outdoor_window"
        instruction = (
            f"Walk for about 15 minutes between {best_window_start} and {best_window_end} "
            f"when the air is most comfortable. Dress warmly and stay on quieter roads."
        )
        tone = "ok"
    else:
        quest_type = "indoor_gentle"
        instruction = (
            "No clearly comfortable outdoor window today. Drink warm water, "
            "do light indoor stretching, and keep warm."
        )
        tone = "moderate"

    # Wind note
    wind = _number(wind_speed_kmh)
    if wind is not None and wind >= WIND_STRONG_KMH and quest_type != "indoor":
        instruction += f" Wind is strong ({wind:g} km/h), so take extra care."

    apparent = _number(apparent_temperature_c)
    if apparent is not None and apparent < COLD_VERY_C and quest_type == "outdoor_window":
        instruction += " It feels very cold, so keep the walk short."

    return {
        "quest_type": quest_type,
        "title": QUEST_TITLES[quest_type],
        "instruction": instruction,
        "reward_stars": QUEST_REWARDS[quest_type],
        "tone": tone,
    }
