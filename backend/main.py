"""FastAPI application for Clear Air Window.

Helps outdoor sports teams find relatively better times and locations
for outdoor practice during periods of air pollution.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone as dt_timezone
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import air_quality, comparison, grounds, recommendations, reliability, storage, weather
from .config import FRONTEND_DIR, TIMEZONE_PATTERN, Settings, get_settings, utc_now_iso
from .errors import UpstreamError
from .models import (
    CompareRequest,
    CompareResponse,
    ForecastResponse,
    Ground,
    GroundConditions,
    GroundCreate,
    ImageUploadResponse,
    PracticePlan,
    PracticePlanCreate,
    PracticePlanListResponse,
    GroundListResponse,
    Location,
    ReliabilityResponse,
    RecommendationsResponse,
    WeatherResponse,
    AirQualityResponse,
)

API_VERSION = "1.0.0"

# HTTP client for Open-Meteo requests
http_client = httpx.AsyncClient(
    headers={"User-Agent": "ClearAirWindow/1.0 (hackathon project)"}
)

app = FastAPI(
    title="Clear Air Window API",
    version=API_VERSION,
    description="Find the right time. Choose the better ground. Air quality guidance for outdoor sports practice.",
)

# Initialize sample grounds on startup
from . import grounds
from contextlib import asynccontextmanager
from datetime import datetime, timezone as dt_timezone

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize sample grounds
    grounds.init_sample_grounds()
    try:
        yield
    finally:
        pass  # http_client managed separately

app = FastAPI(
    title="Clear Air Window API",
    version=API_VERSION,
    description="Find the right time. Choose the better ground. Air quality guidance for outdoor sports practice.",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.allowed_origins),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(UpstreamError)
async def upstream_error_handler(request: Request, exc: UpstreamError) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": {
                "code": "upstream_unavailable",
                "service": exc.service,
                "message": exc.message,
            }
        },
    )


def resolve_location(
    latitude: Annotated[float | None, Query(ge=-90, le=90)] = None,
    longitude: Annotated[float | None, Query(ge=-180, le=180)] = None,
    timezone: Annotated[str | None, Query(max_length=64)] = None,
    settings: Settings = Depends(get_settings),
) -> tuple[float, float, str]:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="Send both latitude and longitude, or send neither to use the default location.",
        )
    lat = settings.default_latitude if latitude is None else latitude
    lon = settings.default_longitude if longitude is None else longitude
    tz = settings.default_timezone if timezone is None else timezone
    if not TIMEZONE_PATTERN.match(tz):
        raise HTTPException(
            status_code=422,
            detail="timezone must be 'auto' or a valid timezone name such as Asia/Kolkata.",
        )
    return lat, lon, tz


LocationQuery = Annotated[tuple[float, float, str], Depends(resolve_location)]


async def _fetch_conditions(
    client: httpx.AsyncClient, *, lat: float, lon: float, tz: str, hours: int
) -> dict[str, Any]:
    weather_result, air_result = await asyncio.gather(
        weather.get_weather(client, latitude=lat, longitude=lon, timezone=tz),
        air_quality.get_air_quality(client, latitude=lat, longitude=lon, timezone=tz),
        return_exceptions=True,
    )

    if isinstance(weather_result, BaseException):
        if isinstance(weather_result, UpstreamError):
            raise weather_result
        raise UpstreamError("weather", "The weather service is not available right now.")

    warnings: list[str] = []
    sources: dict[str, str] = {"weather": weather.WEATHER_SOURCE}
    air_data: dict[str, Any] | None = None
    air_rows: dict[str, dict[str, Any]] = {}

    if isinstance(air_result, BaseException):
        warnings.append(
            "Air quality data is not available right now. The timeline shows weather only."
        )
    else:
        air_data = air_result
        sources["air_quality"] = air_quality.AIR_QUALITY_SOURCE
        air_rows = {
            row["time"]: row
            for row in air_result["hourly"]
            if isinstance(row.get("time"), str)
        }

    upcoming = weather.upcoming_hours(
        weather_result["hourly"],
        utc_offset_seconds=weather_result["utc_offset_seconds"],
        hours=hours,
    )
    if not upcoming:
        warnings.append("No upcoming forecast hours are available from the weather service.")

    from .rules import classify_aqi, hourly_comfort

    hourly: list = []
    for row in upcoming:
        aq_row = air_rows.get(row["time"], {})
        aqi_value = aq_row.get("us_aqi")
        category = classify_aqi(aqi_value)
        comfort_key, comfort_label = hourly_comfort(
            aqi=aqi_value,
            apparent_temperature_c=row.get("apparent_temperature_c"),
            wind_speed_kmh=row.get("wind_speed_kmh"),
        )
        from .models import ForecastHour

        hourly.append(
            ForecastHour(
                **row,
                aqi=aqi_value,
                aqi_category=category.label,
                aqi_key=category.key,
                comfort_key=comfort_key,
                comfort_label=comfort_label,
            )
        )

    if air_rows and hourly and all(hour.aqi is None for hour in hourly):
        warnings.append("Air quality forecasts are not available for these hours.")

    return {
        "weather": weather_result,
        "air": air_data,
        "hourly": hourly,
        "warnings": warnings,
        "sources": sources,
    }


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "clear-air-window-api",
        "version": API_VERSION,
        "time": utc_now_iso(),
    }


# ---------------------------------------------------------------------------
# Grounds
# ---------------------------------------------------------------------------

@app.get("/api/grounds", response_model=GroundListResponse)
async def api_list_grounds() -> GroundListResponse:
    all_grounds = grounds.list_grounds()
    return GroundListResponse(grounds=all_grounds, count=len(all_grounds))


@app.post("/api/grounds", response_model=Ground)
async def api_create_ground(payload: GroundCreate) -> Ground:
    return grounds.create_ground(
        name=payload.name,
        city=payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        description=payload.description,
    )


@app.delete("/api/grounds/{ground_id}")
async def api_delete_ground(ground_id: str) -> dict[str, str]:
    deleted = grounds.delete_ground(ground_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Ground not found.")
    return {"status": "deleted", "id": ground_id}


# ---------------------------------------------------------------------------
# Weather
# ---------------------------------------------------------------------------

@app.get("/api/weather", response_model=WeatherResponse)
async def api_weather(
    request: Request,
    location: LocationQuery,
) -> WeatherResponse:
    lat, lon, tz = location
    data = await weather.get_weather(
        http_client, latitude=lat, longitude=lon, timezone=tz
    )
    return WeatherResponse(
        location=Location(latitude=lat, longitude=lon, timezone=data["timezone"]),
        current=__import__("backend.models", fromlist=["CurrentWeather"]).CurrentWeather(**data["current"]),
        source=weather.WEATHER_SOURCE,
        fetched_at=data["fetched_at"],
    )


# ---------------------------------------------------------------------------
# Air quality
# ---------------------------------------------------------------------------

@app.get("/api/air-quality", response_model=AirQualityResponse)
async def api_air_quality(
    request: Request,
    location: LocationQuery,
) -> AirQualityResponse:
    from .models import CurrentAirQuality
    from .rules import classify_aqi

    lat, lon, tz = location
    data = await air_quality.get_air_quality(
        http_client, latitude=lat, longitude=lon, timezone=tz
    )
    current = data["current"]
    category = classify_aqi(current.get("us_aqi"))
    return AirQualityResponse(
        location=Location(latitude=lat, longitude=lon, timezone=data["timezone"]),
        current=CurrentAirQuality(
            **current, category=category.label, category_key=category.key
        ),
        source=air_quality.AIR_QUALITY_SOURCE,
        fetched_at=data["fetched_at"],
    )


# ---------------------------------------------------------------------------
# Forecast
# ---------------------------------------------------------------------------

@app.get("/api/forecast", response_model=ForecastResponse)
async def api_forecast(
    request: Request,
    location: LocationQuery,
    hours: Annotated[int | None, Query(ge=1, le=48)] = None,
    settings: Settings = Depends(get_settings),
) -> ForecastResponse:
    lat, lon, tz = location
    limit = settings.forecast_hours if hours is None else hours
    client: httpx.AsyncClient = http_client
    bundle = await _fetch_conditions(client, lat=lat, lon=lon, tz=tz, hours=limit)
    weather_data = bundle["weather"]
    return ForecastResponse(
        location=Location(latitude=lat, longitude=lon, timezone=weather_data["timezone"]),
        hourly=bundle["hourly"],
        sources=bundle["sources"],
        fetched_at=weather_data["fetched_at"],
        warnings=bundle["warnings"],
    )


# ---------------------------------------------------------------------------
# Reliability
# ---------------------------------------------------------------------------

@app.get("/api/reliability", response_model=ReliabilityResponse)
async def api_reliability(
    request: Request,
    location: LocationQuery,
) -> ReliabilityResponse:
    lat, lon, tz = location
    # Fetch air quality to get AQI for reliability assessment
    try:
        air_data = await air_quality.get_air_quality(
            http_client, latitude=lat, longitude=lon, timezone=tz
        )
        aqi = air_data["current"].get("us_aqi")
        fetched_at = air_data["fetched_at"]
    except UpstreamError:
        aqi = None
        fetched_at = None

    try:
        weather_data = await weather.get_weather(
            http_client, latitude=lat, longitude=lon, timezone=tz
        )
        weather_fetched = weather_data["fetched_at"]
    except UpstreamError:
        weather_fetched = None

    rel = reliability.build_reliability_info(
        weather_fetched_at=weather_fetched,
        air_quality_fetched_at=fetched_at,
        aqi=aqi,
        latitude=lat,
        longitude=lon,
    )

    return ReliabilityResponse(
        location=Location(latitude=lat, longitude=lon, timezone=tz),
        reliability=rel,
        generated_at=utc_now_iso(),
    )


# ---------------------------------------------------------------------------
# Compare
# ---------------------------------------------------------------------------

@app.post("/api/compare", response_model=CompareResponse)
async def api_compare(
    request: Request,
    payload: CompareRequest,
) -> CompareResponse:
    from .models import GroundComparisonItem

    client: httpx.AsyncClient = http_client
    settings = get_settings()

    # Build list of grounds to compare
    compare_grounds_list: list = []

    # From saved ground IDs
    for gid in payload.ground_ids:
        g = grounds.get_ground(gid)
        if g:
            compare_grounds_list.append(g)

    # From inline ground definitions
    for gc in payload.grounds:
        g = grounds.create_ground(
            name=gc.name,
            city=gc.city,
            latitude=gc.latitude,
            longitude=gc.longitude,
            description=gc.description,
        )
        compare_grounds_list.append(g)

    if not compare_grounds_list:
        # Use all saved grounds
        compare_grounds_list = grounds.list_grounds()

    if not compare_grounds_list:
        raise HTTPException(status_code=400, detail="No grounds to compare. Add grounds first.")

    # Restrict to grounds within 100 km when a reference location is given
    if payload.latitude is not None and payload.longitude is not None:
        nearby_grounds = [
            g for g in compare_grounds_list
            if comparison.haversine_distance_km(
                payload.latitude, payload.longitude, g.latitude, g.longitude
            ) <= 100
        ]
        if not nearby_grounds:
            return CompareResponse(
                items=[],
                best_ground_id=None,
                best_ground_name=None,
                recommendation_summary="No grounds found within 100 km of your location.",
                generated_at=utc_now_iso(),
            )
        compare_grounds_list = nearby_grounds

    items: list[GroundComparisonItem] = []

    for g in compare_grounds_list:
        # Fetch weather and air quality for this ground
        weather_data = None
        air_data = None
        hourly = None
        best_start = None
        best_end = None

        try:
            w = await weather.get_weather(
                client, latitude=g.latitude, longitude=g.longitude, timezone=settings.default_timezone
            )
            weather_data = w["current"]
            weather_data["fetched_at"] = w["fetched_at"]
        except UpstreamError:
            pass

        try:
            a = await air_quality.get_air_quality(
                client, latitude=g.latitude, longitude=g.longitude, timezone=settings.default_timezone
            )
            air_data = a["current"]
            air_data["fetched_at"] = a["fetched_at"]
        except UpstreamError:
            pass

        # Get hourly forecast for best window
        try:
            bundle = await _fetch_conditions(
                client, lat=g.latitude, lon=g.longitude, tz=settings.default_timezone, hours=12
            )
            hourly = [h.model_dump() for h in bundle["hourly"]]
            from .rules import find_best_window
            window = find_best_window(hourly)
            if window:
                best_start = window["start"]
                best_end = window["end"]
        except UpstreamError:
            pass

        item = comparison.build_comparison_item(
            ground=g,
            weather_data=weather_data,
            air_data=air_data,
            hourly=hourly,
            best_window_start=best_start,
            best_window_end=best_end,
        )
        items.append(item)

    # Calculate distances between grounds for proximity info
    for i, item1 in enumerate(items):
        if item1.latitude is not None and item1.longitude is not None:
            min_dist = float("inf")
            for j, item2 in enumerate(items):
                if i != j and item2.latitude is not None and item2.longitude is not None:
                    dist = comparison.haversine_distance_km(
                        item1.latitude, item1.longitude,
                        item2.latitude, item2.longitude,
                    )
                    if dist < min_dist:
                        min_dist = dist
            if min_dist != float("inf"):
                item1.distance_km = round(min_dist, 2)

    best_id = comparison.find_best_ground(items)
    best_name = None
    if best_id:
        for item in items:
            if item.ground_id == best_id:
                best_name = item.ground_name
                break

    summary = ""
    if best_name:
        summary = f"Among the compared grounds, {best_name} has relatively better conditions."
    else:
        summary = "Could not determine a relatively better ground from available data."

    summary += " This is a relative comparison, not a guarantee of safe outdoor conditions."

    return CompareResponse(
        items=items,
        best_ground_id=best_id,
        best_ground_name=best_name,
        recommendation_summary=summary,
        generated_at=utc_now_iso(),
    )


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

@app.get("/api/recommendations", response_model=RecommendationsResponse)
async def api_recommendations(
    request: Request,
    location: LocationQuery,
) -> RecommendationsResponse:
    lat, lon, tz = location
    client: httpx.AsyncClient = http_client

    weather_data = None
    air_data = None

    try:
        w = await weather.get_weather(client, latitude=lat, longitude=lon, timezone=tz)
        weather_data = w["current"]
    except UpstreamError:
        pass

    try:
        a = await air_quality.get_air_quality(client, latitude=lat, longitude=lon, timezone=tz)
        air_data = a["current"]
    except UpstreamError:
        pass

    rec = recommendations.recommend_for_ground(
        ground_id="current",
        ground_name="Current Location",
        aqi=air_data.get("us_aqi") if air_data else None,
        pm2_5=air_data.get("pm2_5") if air_data else None,
        temperature_c=weather_data.get("temperature_c") if weather_data else None,
        wind_speed_kmh=weather_data.get("wind_speed_kmh") if weather_data else None,
        data_fresh=True,
        has_air_quality=air_data is not None,
        has_reliable_data=air_data is not None,
    )

    return RecommendationsResponse(
        recommendations=[rec],
        generated_at=utc_now_iso(),
    )


# ---------------------------------------------------------------------------
# Image upload
# ---------------------------------------------------------------------------

import os
import uuid as _uuid
from pathlib import Path as _Path

# On AWS Lambda the code folder is read-only, so uploads go to /tmp (not persistent).
if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    UPLOAD_DIR = _Path("/tmp/uploads")
else:
    UPLOAD_DIR = _Path(__file__).resolve().parent.parent / "frontend" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


@app.post("/api/grounds/{ground_id}/image", response_model=ImageUploadResponse)
async def api_upload_ground_image(ground_id: str, file: UploadFile = File(...)) -> ImageUploadResponse:
    g = grounds.get_ground(ground_id)
    if not g:
        raise HTTPException(status_code=404, detail="Ground not found.")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid image type. Use JPG, JPEG, PNG or WebP.")

    contents = await file.read()
    if len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Image too large. Maximum 5 MB.")

    ext = ".jpg"
    if file.content_type == "image/png":
        ext = ".png"
    elif file.content_type == "image/webp":
        ext = ".webp"

    filename = f"{ground_id}_{_uuid.uuid4().hex[:8]}{ext}"
    filepath = UPLOAD_DIR / filename
    filepath.write_bytes(contents)

    image_url = f"/uploads/{filename}"

    # Update ground with image URL (memory or DynamoDB)
    grounds.set_ground_image(ground_id, image_url)

    return ImageUploadResponse(image_url=image_url, filename=filename, size_bytes=len(contents))


# ---------------------------------------------------------------------------
# Practice plans
# ---------------------------------------------------------------------------

from . import practice_plans


@app.get("/api/practice-plans", response_model=PracticePlanListResponse)
async def api_list_practice_plans() -> PracticePlanListResponse:
    plans = practice_plans.list_plans()
    return PracticePlanListResponse(plans=plans, count=len(plans))


@app.post("/api/practice-plans", response_model=PracticePlan)
async def api_create_practice_plan(payload: PracticePlanCreate) -> PracticePlan:
    from .models import PracticePlan as PP
    g = grounds.get_ground(payload.ground_id)
    ground_name = g.name if g else None
    return practice_plans.create_plan(
        ground_id=payload.ground_id,
        ground_name=ground_name,
        date=payload.date,
        time=payload.time,
        notes=payload.notes,
    )


@app.delete("/api/practice-plans/{plan_id}")
async def api_delete_practice_plan(plan_id: str) -> dict[str, str]:
    deleted = practice_plans.delete_plan(plan_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Practice plan not found.")
    return {"status": "deleted", "id": plan_id}


# ---------------------------------------------------------------------------
# Hourly snapshots (written by the EventBridge Lambda on AWS)
# ---------------------------------------------------------------------------

@app.get("/api/snapshots")
async def api_list_snapshots() -> dict[str, Any]:
    """Return the latest forecast snapshot for each saved ground.

    Local runs use memory storage, so the list is empty. On AWS, EventBridge
    runs the snapshot job every hour and stores results in DynamoDB.
    """
    if not storage.use_dynamodb():
        return {"snapshots": [], "count": 0, "storage": "memory"}
    latest: list[dict[str, Any]] = []
    for g in grounds.list_grounds():
        items = storage.query_items(f"SNAPSHOT#{g.id}", newest_first=True, limit=1)
        if items:
            latest.append(items[0])
    return {"snapshots": latest, "count": len(latest), "storage": "dynamodb"}


# ---------------------------------------------------------------------------
# Serve uploads
# ---------------------------------------------------------------------------

if UPLOAD_DIR.is_dir():
    app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)