"""Pydantic request and response models for Clear Air Window API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .config import TIMEZONE_PATTERN


# ---------------------------------------------------------------------------
# Weather, air quality and forecast (reused from Sardi Sathi)
# ---------------------------------------------------------------------------

class Location(BaseModel):
    latitude: float
    longitude: float
    timezone: str = "auto"


class CurrentWeather(BaseModel):
    time: str | None = None
    temperature_c: float | None = None
    apparent_temperature_c: float | None = None
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None
    weather_code: int | None = None
    condition: str = "Unknown"


class WeatherResponse(BaseModel):
    location: Location
    current: CurrentWeather
    source: str
    fetched_at: str


class CurrentAirQuality(BaseModel):
    time: str | None = None
    us_aqi: float | None = None
    category: str = "Unknown"
    category_key: str = "unknown"
    pm2_5: float | None = None
    pm10: float | None = None


class AirQualityResponse(BaseModel):
    location: Location
    current: CurrentAirQuality
    source: str
    fetched_at: str


class ForecastHour(BaseModel):
    time: str
    temperature_c: float | None = None
    apparent_temperature_c: float | None = None
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None
    precipitation_probability: float | None = None
    weather_code: int | None = None
    condition: str = "Unknown"
    aqi: float | None = None
    aqi_category: str = "Unknown"
    aqi_key: str = "unknown"
    comfort_key: str = "unknown"
    comfort_label: str = "Unknown"


class ForecastResponse(BaseModel):
    location: Location
    hourly: list[ForecastHour] = Field(default_factory=list)
    sources: dict[str, str] = Field(default_factory=dict)
    fetched_at: str
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Grounds
# ---------------------------------------------------------------------------

class Ground(BaseModel):
    id: str
    name: str
    city: str
    latitude: float
    longitude: float
    description: str | None = None
    image_url: str | None = None
    created_at: str


class GroundCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    description: str | None = Field(default=None, max_length=200)
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("name", "city")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned


class GroundListResponse(BaseModel):
    grounds: list[Ground] = Field(default_factory=list)
    count: int = 0


# ---------------------------------------------------------------------------
# Data reliability
# ---------------------------------------------------------------------------

class Freshness(BaseModel):
    weather_age_minutes: int | None = None
    air_quality_age_minutes: int | None = None
    stale: bool = False
    note: str


class Confidence(BaseModel):
    key: str
    label: str
    note: str


class ReliabilityInfo(BaseModel):
    data_source_type: str  # modelled_forecast, station_observation, forecast, community_report
    data_source_label: str
    is_modelled: bool
    freshness: Freshness
    confidence: Confidence
    spatial_relevance: str
    limitations: list[str] = Field(default_factory=list)
    station_distance_km: float | None = None
    station_name: str | None = None


class ReliabilityResponse(BaseModel):
    location: Location
    reliability: ReliabilityInfo
    generated_at: str


# ---------------------------------------------------------------------------
# Ground conditions (weather + air quality for one ground)
# ---------------------------------------------------------------------------

class GroundConditions(BaseModel):
    ground: Ground
    weather: CurrentWeather | None = None
    air_quality: CurrentAirQuality | None = None
    source: str = ""
    fetched_at: str = ""
    reliability: ReliabilityInfo | None = None
    hourly_forecast: list[ForecastHour] = Field(default_factory=list)
    best_window_start: str | None = None
    best_window_end: str | None = None


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

class CompareRequest(BaseModel):
    ground_ids: list[str] = Field(default_factory=list, max_length=10)
    grounds: list[GroundCreate] = Field(default_factory=list, max_length=10)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class GroundComparisonItem(BaseModel):
    ground_id: str
    ground_name: str
    city: str
    latitude: float | None = None
    longitude: float | None = None
    image_url: str | None = None
    distance_km: float | None = None
    weather: CurrentWeather | None = None
    air_quality: CurrentAirQuality | None = None
    aqi_category: str = "Unknown"
    source: str = ""
    fetched_at: str = ""
    reliability: ReliabilityInfo | None = None
    best_window_start: str | None = None
    best_window_end: str | None = None
    recommendation_key: str = "unknown"
    recommendation_label: str = "Unknown"


class CompareResponse(BaseModel):
    items: list[GroundComparisonItem] = Field(default_factory=list)
    best_ground_id: str | None = None
    best_ground_name: str | None = None
    recommendation_summary: str = ""
    generated_at: str


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

class RecommendationItem(BaseModel):
    ground_id: str
    ground_name: str
    recommendation_type: str  # relatively_better, caution, limited_info, postpone
    recommendation_label: str
    score: float
    reasons: list[str] = Field(default_factory=list)
    explanation: str


class RecommendationsResponse(BaseModel):
    recommendations: list[RecommendationItem] = Field(default_factory=list)
    generated_at: str


# ---------------------------------------------------------------------------
# Error detail
# ---------------------------------------------------------------------------

class ErrorDetail(BaseModel):
    code: str
    service: str | None = None
    message: str


# ---------------------------------------------------------------------------
# Image upload
# ---------------------------------------------------------------------------

class ImageUploadResponse(BaseModel):
    image_url: str
    filename: str
    size_bytes: int


# ---------------------------------------------------------------------------
# Practice plans
# ---------------------------------------------------------------------------

class PracticePlan(BaseModel):
    id: str
    ground_id: str
    ground_name: str | None = None
    date: str
    time: str
    notes: str | None = None
    weather_summary: str | None = None
    aqi_summary: str | None = None
    data_source: str = "Open-Meteo modelled forecast"
    reliability_note: str | None = None
    recommendation: str | None = None
    created_at: str


class PracticePlanCreate(BaseModel):
    ground_id: str
    date: str
    time: str
    notes: str | None = Field(default=None, max_length=500)


class PracticePlanListResponse(BaseModel):
    plans: list[PracticePlan] = Field(default_factory=list)
    count: int = 0


class ShareableReport(BaseModel):
    plan_id: str
    report_url: str
    report_text: str