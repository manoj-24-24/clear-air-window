"""Application settings for Sardi Sathi.

Settings come from environment variables (or a local .env file).
No secrets are stored in this file.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

# Accept 'auto', 'UTC', or a timezone name such as 'Asia/Kolkata'.
TIMEZONE_PATTERN = re.compile(r"^(auto|UTC|[A-Za-z_+\-]{1,64}(/[A-Za-z_+\-0-9]{1,64})?)$")

# Load a local .env file when it exists. Real environment variables win.
load_dotenv(BASE_DIR / ".env")


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


def utc_now_iso() -> str:
    """Return the current UTC time as an ISO string, for example 2026-12-19T04:30:00Z."""
    return datetime.now(dt_timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class Settings:
    environment: str
    weather_api_url: str
    air_quality_api_url: str
    request_timeout_seconds: float
    cache_ttl_seconds: int
    default_latitude: float
    default_longitude: float
    default_timezone: str
    forecast_hours: int
    allowed_origins: tuple[str, ...]


@lru_cache
def get_settings() -> Settings:
    origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
    origins = tuple(origin.strip() for origin in origins_raw.split(",") if origin.strip())
    return Settings(
        environment=os.getenv("APP_ENV", "local"),
        weather_api_url=os.getenv(
            "WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast"
        ),
        air_quality_api_url=os.getenv(
            "AIR_QUALITY_API_URL", "https://air-quality-api.open-meteo.com/v1/air-quality"
        ),
        request_timeout_seconds=_env_float("REQUEST_TIMEOUT_SECONDS", 8.0),
        cache_ttl_seconds=_env_int("CACHE_TTL_SECONDS", 300),
        default_latitude=_env_float("DEFAULT_LATITUDE", 28.6139),
        default_longitude=_env_float("DEFAULT_LONGITUDE", 77.2090),
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "auto"),
        forecast_hours=_env_int("FORECAST_HOURS", 12),
        allowed_origins=origins or ("*",),
    )
