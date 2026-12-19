from datetime import datetime, timezone as dt_timezone

import pytest

from backend import rules
from backend.rules import (
    assess_confidence,
    assess_freshness,
    build_profile_advice,
    classify_aqi,
    classify_cold,
    combine_levels,
    describe_factors,
    factor_levels,
    find_best_window,
    hourly_comfort,
    profile_level,
)


# ---------------------------------------------------------------------------
# AQI classification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("aqi", "key", "label"),
    [
        (0, "good", "Good"),
        (50, "good", "Good"),
        (51, "moderate", "Moderate"),
        (100, "moderate", "Moderate"),
        (101, "unhealthy_sensitive", "Unhealthy for sensitive groups"),
        (150, "unhealthy_sensitive", "Unhealthy for sensitive groups"),
        (151, "unhealthy", "Unhealthy"),
        (200, "unhealthy", "Unhealthy"),
        (201, "very_unhealthy", "Very unhealthy"),
        (300, "very_unhealthy", "Very unhealthy"),
        (301, "hazardous", "Hazardous"),
        (500, "hazardous", "Hazardous"),
    ],
)
def test_classify_aqi_breakpoints(aqi, key, label):
    category = classify_aqi(aqi)
    assert category.key == key
    assert category.label == label


@pytest.mark.parametrize("value", [None, -1, float("nan"), float("inf"), "abc", True])
def test_classify_aqi_unknown_values(value):
    category = classify_aqi(value)
    assert category.key == "unknown"
    assert category.label == "Unknown"


# ---------------------------------------------------------------------------
# Cold classification and level combination
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("apparent", "key"),
    [
        (None, "unknown"),
        (25, "mild"),
        (15, "mild"),
        (14.9, "cold"),
        (5, "cold"),
        (4.9, "very_cold"),
        (-2, "very_cold"),
        ("abc", "unknown"),
    ],
)
def test_classify_cold(apparent, key):
    assert classify_cold(apparent).key == key


def test_combine_levels_uses_the_strongest_known_level():
    assert combine_levels("ok", "caution") == "caution"
    assert combine_levels("caution", "limit", "ok") == "limit"
    assert combine_levels("limit", "avoid") == "avoid"
    assert combine_levels("ok", "ok") == "ok"


def test_combine_levels_ignores_unknown():
    assert combine_levels("unknown") == "unknown"
    assert combine_levels() == "unknown"
    assert combine_levels("unknown", "limit") == "limit"


# ---------------------------------------------------------------------------
# Profile levels
# ---------------------------------------------------------------------------


def test_profile_levels_bad_air_affect_everyone():
    # US AQI 160 = Unhealthy, feels like 12 C = cold, light wind.
    for profile in rules.PROFILE_TYPES:
        level = profile_level(profile, aqi=160, apparent_temperature_c=12, wind_speed_kmh=5)
        assert level == "limit"


def test_profile_levels_moderate_air_hurts_only_sensitive_groups_more():
    # US AQI 80 = Moderate, mild weather.
    assert profile_level("adult", aqi=80, apparent_temperature_c=20, wind_speed_kmh=5) == "ok"
    assert profile_level("child", aqi=80, apparent_temperature_c=20, wind_speed_kmh=5) == "ok"
    assert (
        profile_level("elderly", aqi=80, apparent_temperature_c=20, wind_speed_kmh=5)
        == "caution"
    )
    assert (
        profile_level("sensitive", aqi=80, apparent_temperature_c=20, wind_speed_kmh=5)
        == "caution"
    )


def test_profile_levels_very_cold_weather():
    # US AQI 40 = Good, feels like 3 C = very cold.
    assert profile_level("adult", aqi=40, apparent_temperature_c=3, wind_speed_kmh=5) == "caution"
    assert profile_level("child", aqi=40, apparent_temperature_c=3, wind_speed_kmh=5) == "limit"
    assert profile_level("elderly", aqi=40, apparent_temperature_c=3, wind_speed_kmh=5) == "limit"
    assert profile_level("sensitive", aqi=40, apparent_temperature_c=3, wind_speed_kmh=5) == "limit"


def test_profile_levels_strong_wind_adds_caution():
    assert profile_level("adult", aqi=40, apparent_temperature_c=20, wind_speed_kmh=30) == "caution"


def test_profile_levels_missing_data_is_unknown():
    assert profile_level("adult", aqi=None, apparent_temperature_c=None, wind_speed_kmh=None) == "unknown"


def test_profile_levels_reject_unknown_profile():
    with pytest.raises(ValueError):
        profile_level("visitor", aqi=40)


# ---------------------------------------------------------------------------
# Hourly comfort and best window
# ---------------------------------------------------------------------------


def test_hourly_comfort_levels():
    key, label = hourly_comfort(aqi=40, apparent_temperature_c=20, wind_speed_kmh=5)
    assert (key, label) == ("more_comfortable", "More comfortable")

    key, _ = hourly_comfort(aqi=160, apparent_temperature_c=20, wind_speed_kmh=5)
    assert key == "less_comfortable"

    key, _ = hourly_comfort(aqi=80, apparent_temperature_c=20, wind_speed_kmh=5)
    assert key == "moderate"


def test_hourly_comfort_missing_air_quality_never_says_more_comfortable():
    key, _ = hourly_comfort(aqi=None, apparent_temperature_c=20, wind_speed_kmh=5)
    assert key == "moderate"


def test_hourly_comfort_all_missing_is_unknown():
    key, label = hourly_comfort(aqi=None, apparent_temperature_c=None, wind_speed_kmh=None)
    assert key == "unknown"
    assert label == "Unknown"


def _hour(time, comfort):
    return {"time": time, "comfort_key": comfort}


def test_find_best_window_prefers_longest_comfortable_run():
    hours = [
        _hour("2026-12-19T08:00", "less_comfortable"),
        _hour("2026-12-19T09:00", "moderate"),
        _hour("2026-12-19T10:00", "more_comfortable"),
        _hour("2026-12-19T11:00", "more_comfortable"),
        _hour("2026-12-19T12:00", "moderate"),
        _hour("2026-12-19T13:00", "less_comfortable"),
    ]
    window = find_best_window(hours)
    assert window == {
        "start": "2026-12-19T10:00",
        "end": "2026-12-19T11:00",
        "comfort_key": "more_comfortable",
        "comfort_label": "More comfortable",
    }


def test_find_best_window_falls_back_to_moderate_hours():
    hours = [
        _hour("2026-12-19T08:00", "less_comfortable"),
        _hour("2026-12-19T09:00", "moderate"),
        _hour("2026-12-19T10:00", "less_comfortable"),
    ]
    window = find_best_window(hours)
    assert window is not None
    assert window["comfort_key"] == "moderate"
    assert window["start"] == "2026-12-19T09:00"
    assert window["end"] == "2026-12-19T09:00"


def test_find_best_window_returns_none_when_no_comfortable_hours():
    hours = [_hour("2026-12-19T08:00", "less_comfortable")]
    assert find_best_window(hours) is None
    assert find_best_window([]) is None


# ---------------------------------------------------------------------------
# Explanations
# ---------------------------------------------------------------------------


def test_describe_factors_lists_all_known_data():
    factors = dict(
        describe_factors(aqi=160, temperature_c=9, apparent_temperature_c=7.4, wind_speed_kmh=5)
    )
    assert factors["aqi"] == "Air quality is Unhealthy (US AQI 160)."
    assert factors["cold"] == "It feels cold outside (feels like 7.4°C)."
    assert factors["wind"] == "Wind is 5 km/h."


def test_describe_factors_handles_missing_data():
    factors = dict(describe_factors(aqi=None, temperature_c=None, apparent_temperature_c=None))
    assert factors["aqi"] == "Air quality data is not available right now."
    assert factors["cold"] == "Temperature data is not available right now."
    assert "wind" not in factors


def test_describe_factors_reports_strong_wind():
    factors = dict(describe_factors(aqi=40, apparent_temperature_c=20, wind_speed_kmh=32))
    assert "strong" in factors["wind"]


def test_factor_levels_uses_strongest_profile():
    levels = factor_levels(
        ["adult", "child"], aqi=45, apparent_temperature_c=3, wind_speed_kmh=5
    )
    assert levels["aqi"] == "ok"
    # Very cold: caution for adults, limit for children. Strongest wins.
    assert levels["cold"] == "limit"
    assert levels["wind"] == "ok"


def test_factor_levels_missing_data_is_unknown():
    levels = factor_levels(["adult"], aqi=None, apparent_temperature_c=None)
    assert levels["aqi"] == "unknown"
    assert levels["cold"] == "unknown"


# ---------------------------------------------------------------------------
# Profile advice
# ---------------------------------------------------------------------------


def test_build_profile_advice_bad_air_gives_limit_and_reason():
    advice = build_profile_advice(
        "adult", aqi=160, temperature_c=9, apparent_temperature_c=7.4, wind_speed_kmh=5
    )
    assert advice.level_key == "limit"
    assert advice.level_label == "Limit outdoor time"
    assert advice.recommendation == "Limit outdoor time and keep outdoor tasks short."
    assert advice.reasons[0].startswith("Main reason:")
    assert "Air quality is Unhealthy (US AQI 160)." in advice.reasons[0]
    assert "not a guarantee" in advice.uncertainty


def test_build_profile_advice_different_text_for_children():
    advice = build_profile_advice(
        "child", aqi=160, apparent_temperature_c=7.4, wind_speed_kmh=5
    )
    assert advice.label == "Children"
    assert advice.recommendation == "Keep children indoors for play today."


def test_build_profile_advice_missing_air_quality_explains_uncertainty():
    advice = build_profile_advice(
        "adult", aqi=None, temperature_c=9, apparent_temperature_c=7.4, wind_speed_kmh=5
    )
    assert advice.level_key == "ok"
    assert any("Air quality data is not available" in reason for reason in advice.reasons)
    assert "Air quality data is missing" in advice.uncertainty


def test_build_profile_advice_all_missing_is_unknown():
    advice = build_profile_advice("elderly")
    assert advice.level_key == "unknown"
    assert advice.level_label == "Check conditions before going out"
    assert "missing" in advice.uncertainty


def test_build_profile_advice_rejects_unknown_profile():
    with pytest.raises(ValueError):
        build_profile_advice("visitor", aqi=40)


# ---------------------------------------------------------------------------
# Freshness and confidence
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 19, 5, 0, tzinfo=dt_timezone.utc)


def test_minutes_since():
    assert rules.minutes_since("2026-12-19T04:45:00Z", now_utc=NOW) == 15
    assert rules.minutes_since(None) is None
    assert rules.minutes_since("not-a-date") is None


def test_freshness_fresh_data():
    freshness = assess_freshness(
        "2026-12-19T04:50:00Z", "2026-12-19T04:55:00Z", now_utc=NOW
    )
    assert freshness["weather_age_minutes"] == 10
    assert freshness["air_quality_age_minutes"] == 5
    assert freshness["stale"] is False
    assert "All data is fresh." in freshness["note"]


def test_freshness_stale_data():
    freshness = assess_freshness(
        "2026-12-19T02:00:00Z", "2026-12-19T04:55:00Z", now_utc=NOW
    )
    assert freshness["stale"] is True
    assert "old" in freshness["note"]


def test_confidence_high_with_fresh_complete_data():
    confidence = assess_confidence(
        aqi=160,
        weather_fetched_at="2026-12-19T04:50:00Z",
        air_quality_fetched_at="2026-12-19T04:55:00Z",
        now_utc=NOW,
    )
    assert confidence["key"] == "high"
    assert confidence["label"] == "High confidence"


def test_confidence_medium_when_air_quality_missing():
    confidence = assess_confidence(
        aqi=None,
        weather_fetched_at="2026-12-19T04:50:00Z",
        air_quality_fetched_at="2026-12-19T04:55:00Z",
        now_utc=NOW,
    )
    assert confidence["key"] == "medium"
    assert "Air quality data is missing" in confidence["note"]


def test_confidence_medium_when_data_is_aging():
    confidence = assess_confidence(
        aqi=160,
        weather_fetched_at="2026-12-19T04:00:00Z",
        air_quality_fetched_at="2026-12-19T04:55:00Z",
        now_utc=NOW,
    )
    assert confidence["key"] == "medium"


def test_confidence_low_when_data_is_stale():
    confidence = assess_confidence(
        aqi=160,
        weather_fetched_at="2026-12-19T02:00:00Z",
        air_quality_fetched_at="2026-12-19T04:55:00Z",
        now_utc=NOW,
    )
    assert confidence["key"] == "low"
    assert "old" in confidence["note"]
