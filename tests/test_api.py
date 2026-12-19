"""Tests for Clear Air Window API."""

from datetime import datetime, timezone as dt_timezone

import pytest
from fastapi.testclient import TestClient

from backend import air_quality, grounds, main, weather
from backend.errors import UpstreamError


def now_iso():
    return datetime.now(dt_timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def make_weather_result(fetched_at=None):
    return {
        "current": {
            "time": "2026-12-19T10:15",
            "temperature_c": 14.2,
            "apparent_temperature_c": 12.9,
            "humidity_percent": 68.0,
            "wind_speed_kmh": 7.5,
            "weather_code": 45,
            "condition": "Fog",
        },
        "hourly": [
            {
                "time": "2026-12-19T10:00",
                "temperature_c": 14.2,
                "apparent_temperature_c": 12.9,
                "humidity_percent": 68.0,
                "wind_speed_kmh": 7.5,
                "precipitation_probability": 5,
                "weather_code": 45,
                "condition": "Fog",
            },
            {
                "time": "2026-12-19T11:00",
                "temperature_c": 15.8,
                "apparent_temperature_c": 14.5,
                "humidity_percent": 63.0,
                "wind_speed_kmh": 8.0,
                "precipitation_probability": 10,
                "weather_code": 2,
                "condition": "Partly cloudy",
            },
        ],
        "timezone": "Asia/Kolkata",
        "utc_offset_seconds": 19800,
        "fetched_at": fetched_at or now_iso(),
    }


def make_air_result(us_aqi=168.0, hourly_aqi=(168.0, 185.0), fetched_at=None):
    return {
        "current": {
            "time": "2026-12-19T10:15",
            "us_aqi": us_aqi,
            "pm2_5": 82.5,
            "pm10": 140.0,
        },
        "hourly": [
            {"time": "2026-12-19T10:00", "us_aqi": hourly_aqi[0], "pm2_5": 82.5, "pm10": 140.0},
            {"time": "2026-12-19T11:00", "us_aqi": hourly_aqi[1], "pm2_5": 90.0, "pm10": 150.0},
        ],
        "timezone": "Asia/Kolkata",
        "utc_offset_seconds": 19800,
        "fetched_at": fetched_at or now_iso(),
    }


@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def fake_sources(monkeypatch):
    calls = {"weather": [], "air_quality": []}

    async def fake_get_weather(client, *, latitude, longitude, timezone="auto", settings=None):
        calls["weather"].append((latitude, longitude, timezone))
        return make_weather_result()

    async def fake_get_air_quality(client, *, latitude, longitude, timezone="auto", settings=None):
        calls["air_quality"].append((latitude, longitude, timezone))
        return make_air_result()

    def fake_upcoming_hours(rows, *, utc_offset_seconds, hours, now_utc=None):
        return rows[:hours]

    monkeypatch.setattr(weather, "get_weather", fake_get_weather)
    monkeypatch.setattr(air_quality, "get_air_quality", fake_get_air_quality)
    monkeypatch.setattr(weather, "upcoming_hours", fake_upcoming_hours)
    return calls


@pytest.fixture(autouse=True)
def clear_grounds():
    grounds.clear_grounds()
    grounds.init_sample_grounds()
    yield
    grounds.clear_grounds()


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "clear-air-window-api"


# --------------------------------------------------------------------------- #
# Grounds
# --------------------------------------------------------------------------- #


def test_list_grounds(client):
    response = client.get("/api/grounds")
    assert response.status_code == 200
    body = response.json()
    assert "grounds" in body
    assert "count" in body
    assert body["count"] >= 3  # sample grounds


def test_create_ground(client):
    payload = {
        "name": "Test Ground",
        "city": "Test City",
        "latitude": 28.6,
        "longitude": 77.2,
        "description": "A test ground",
    }
    response = client.post("/api/grounds", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Test Ground"
    assert body["city"] == "Test City"
    assert body["latitude"] == 28.6
    assert body["longitude"] == 77.2
    assert body["description"] == "A test ground"
    assert "id" in body


def test_create_ground_validation(client):
    # Missing required fields
    response = client.post("/api/grounds", json={})
    assert response.status_code == 422

    # Invalid latitude
    response = client.post("/api/grounds", json={
        "name": "Test",
        "city": "City",
        "latitude": 200,
        "longitude": 77.2,
    })
    assert response.status_code == 422

    # Empty name
    response = client.post("/api/grounds", json={
        "name": "  ",
        "city": "City",
        "latitude": 28.6,
        "longitude": 77.2,
    })
    assert response.status_code == 422


def test_delete_ground(client):
    # Create a ground first
    payload = {
        "name": "To Delete",
        "city": "Test",
        "latitude": 28.6,
        "longitude": 77.2,
    }
    create_resp = client.post("/api/grounds", json=payload)
    ground_id = create_resp.json()["id"]

    # Delete it
    delete_resp = client.delete(f"/api/grounds/{ground_id}")
    assert delete_resp.status_code == 200

    # Verify it's gone
    list_resp = client.get("/api/grounds")
    ids = [g["id"] for g in list_resp.json()["grounds"]]
    assert ground_id not in ids


def test_delete_nonexistent_ground(client):
    response = client.delete("/api/grounds/nonexistent-id")
    assert response.status_code == 404


# --------------------------------------------------------------------------- #
# Weather
# --------------------------------------------------------------------------- #


def test_weather_returns_current_conditions(client, fake_sources):
    response = client.get("/api/weather")
    assert response.status_code == 200
    body = response.json()
    assert body["current"]["temperature_c"] == 14.2
    assert body["current"]["condition"] == "Fog"
    assert body["current"]["humidity_percent"] == 68.0
    assert body["current"]["wind_speed_kmh"] == 7.5
    assert body["location"]["timezone"] == "Asia/Kolkata"
    assert "Open-Meteo" in body["source"]
    assert body["fetched_at"].endswith("Z")


def test_weather_uses_given_location(client, fake_sources):
    response = client.get(
        "/api/weather", params={"latitude": 26.85, "longitude": 80.95, "timezone": "Asia/Kolkata"}
    )
    assert response.status_code == 200
    assert fake_sources["weather"][0] == (26.85, 80.95, "Asia/Kolkata")


def test_weather_requires_both_coordinates(client, fake_sources):
    response = client.get("/api/weather", params={"latitude": 26.85})
    assert response.status_code == 422


def test_weather_rejects_latitude_out_of_range(client, fake_sources):
    response = client.get("/api/weather", params={"latitude": 200, "longitude": 77})
    assert response.status_code == 422


def test_weather_upstream_error_returns_503(client, fake_sources, monkeypatch):
    async def failing_weather(*args, **kwargs):
        raise UpstreamError("weather", "The weather service took too long to answer.")

    monkeypatch.setattr(weather, "get_weather", failing_weather)
    response = client.get("/api/weather")
    assert response.status_code == 503


# --------------------------------------------------------------------------- #
# Air quality
# --------------------------------------------------------------------------- #


def test_air_quality_returns_category(client, fake_sources):
    response = client.get("/api/air-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["current"]["us_aqi"] == 168.0
    assert body["current"]["category"] == "Unhealthy"
    assert body["current"]["category_key"] == "unhealthy"
    assert "Open-Meteo" in body["source"]


def test_air_quality_missing_aqi_is_unknown(client, fake_sources, monkeypatch):
    async def no_aqi(client, *, latitude, longitude, timezone="auto", settings=None):
        return make_air_result(us_aqi=None)

    monkeypatch.setattr(air_quality, "get_air_quality", no_aqi)
    response = client.get("/api/air-quality")
    assert response.status_code == 200
    current = response.json()["current"]
    assert current["us_aqi"] is None
    assert current["category"] == "Unknown"
    assert current["category_key"] == "unknown"


def test_air_quality_upstream_error_returns_503(client, fake_sources, monkeypatch):
    async def failing_air_quality(*args, **kwargs):
        raise UpstreamError("air_quality", "Could not reach the air quality service.")

    monkeypatch.setattr(air_quality, "get_air_quality", failing_air_quality)
    response = client.get("/api/air-quality")
    assert response.status_code == 503


# --------------------------------------------------------------------------- #
# Forecast
# --------------------------------------------------------------------------- #


def test_forecast_combines_weather_and_air_quality(client, fake_sources):
    response = client.get("/api/forecast")
    assert response.status_code == 200
    body = response.json()
    assert len(body["hourly"]) == 2
    first = body["hourly"][0]
    assert first["temperature_c"] == 14.2
    assert first["aqi"] == 168.0
    assert first["aqi_category"] == "Unhealthy"
    assert first["aqi_key"] == "unhealthy"
    assert body["warnings"] == []
    assert set(body["sources"]) == {"weather", "air_quality"}


def test_forecast_respects_hours_parameter(client, fake_sources):
    response = client.get("/api/forecast", params={"hours": 1})
    assert response.status_code == 200
    assert len(response.json()["hourly"]) == 1


def test_forecast_works_when_air_quality_is_down(client, fake_sources, monkeypatch):
    async def failing_air_quality(*args, **kwargs):
        raise UpstreamError("air_quality", "Could not reach the air quality service.")

    monkeypatch.setattr(air_quality, "get_air_quality", failing_air_quality)
    response = client.get("/api/forecast")
    assert response.status_code == 200
    body = response.json()
    assert len(body["hourly"]) == 2
    for hour in body["hourly"]:
        assert hour["aqi"] is None
        assert hour["aqi_key"] == "unknown"
        assert hour["temperature_c"] is not None
    assert len(body["warnings"]) == 1
    assert "air_quality" not in body["sources"]


# --------------------------------------------------------------------------- #
# Compare
# --------------------------------------------------------------------------- #


def test_compare_returns_items(client, fake_sources):
    response = client.post("/api/compare", json={"ground_ids": []})
    assert response.status_code == 200
    body = response.json()
    assert "items" in body
    assert len(body["items"]) >= 3  # sample grounds
    assert "recommendation_summary" in body
    assert "generated_at" in body


def test_compare_with_specific_grounds(client, fake_sources):
    # Create a ground first
    payload = {
        "name": "Compare Test",
        "city": "Test City",
        "latitude": 28.6,
        "longitude": 77.2,
    }
    create_resp = client.post("/api/grounds", json=payload)
    ground_id = create_resp.json()["id"]

    response = client.post("/api/compare", json={"ground_ids": [ground_id]})
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["ground_name"] == "Compare Test"


def test_compare_with_inline_grounds(client, fake_sources):
    response = client.post("/api/compare", json={
        "grounds": [
            {
                "name": "Inline Ground",
                "city": "Inline City",
                "latitude": 28.6,
                "longitude": 77.2,
            }
        ]
    })
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["ground_name"] == "Inline Ground"


# --------------------------------------------------------------------------- #
# Reliability
# --------------------------------------------------------------------------- #


def test_reliability_returns_info(client, fake_sources):
    response = client.get("/api/reliability")
    assert response.status_code == 200
    body = response.json()
    assert "reliability" in body
    rel = body["reliability"]
    assert rel["is_modelled"] is True
    assert rel["data_source_type"] == "modelled_forecast"
    assert rel["station_distance_km"] is None
    assert rel["station_name"] is None
    assert len(rel["limitations"]) > 0
    assert "freshness" in rel
    assert "confidence" in rel
    assert "spatial_relevance" in rel


# --------------------------------------------------------------------------- #
# Recommendations
# --------------------------------------------------------------------------- #


def test_recommendations_returns_items(client, fake_sources):
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    body = response.json()
    assert "recommendations" in body
    assert len(body["recommendations"]) > 0
    rec = body["recommendations"][0]
    assert "recommendation_type" in rec
    assert "recommendation_label" in rec
    assert "score" in rec
    assert "reasons" in rec
    assert "explanation" in rec


# --------------------------------------------------------------------------- #
# Frontend
# --------------------------------------------------------------------------- #


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Clear Air Window" in response.text