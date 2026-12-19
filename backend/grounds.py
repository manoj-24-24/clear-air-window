"""Ground management for Clear Air Window.

Local development stores grounds in memory (STORAGE_BACKEND=memory, the default).
On AWS, set STORAGE_BACKEND=dynamodb and TABLE_NAME to keep grounds in DynamoDB.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone as dt_timezone
from typing import Any

from . import storage
from .models import Ground


# In-memory store: ground_id -> ground dict (used when STORAGE_BACKEND=memory)
_grounds: dict[str, dict[str, Any]] = {}

_GROUND_PK = "GROUND"


# Sample grounds (clearly marked as sample locations)
SAMPLE_GROUNDS: list[dict[str, Any]] = [
    {
        "name": "Sample: University Cricket Ground",
        "city": "New Delhi",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "description": "Sample location - verify coordinates before use",
    },
    {
        "name": "Sample: College Sports Field",
        "city": "Mumbai",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "description": "Sample location - verify coordinates before use",
    },
    {
        "name": "Sample: Institute Ground",
        "city": "Kolkata",
        "latitude": 22.5726,
        "longitude": 88.3639,
        "description": "Sample location - verify coordinates before use",
    },
    {
        "name": "Sample: City Sports Ground",
        "city": "Bengaluru",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "description": "Sample location - verify coordinates before use",
    },
    {
        "name": "Sample: University Playfield",
        "city": "Bengaluru",
        "latitude": 12.9352,
        "longitude": 77.6245,
        "description": "Sample location - verify coordinates before use",
    },
]


def _now_iso() -> str:
    return datetime.now(dt_timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _ground_sk(ground_id: str) -> str:
    return f"GROUND#{ground_id}"


def init_sample_grounds() -> None:
    """Load sample grounds if no grounds exist yet."""
    if not list_grounds():
        for sample in SAMPLE_GROUNDS:
            create_ground(
                name=sample["name"],
                city=sample["city"],
                latitude=sample["latitude"],
                longitude=sample["longitude"],
                description=sample["description"],
            )


def list_grounds() -> list[Ground]:
    """Return all stored grounds."""
    if storage.use_dynamodb():
        return [Ground(**g) for g in storage.query_items(_GROUND_PK, newest_first=False)]
    return [Ground(**g) for g in _grounds.values()]


def get_ground(ground_id: str) -> Ground | None:
    """Return a single ground by ID, or None if not found."""
    if storage.use_dynamodb():
        data = storage.get_item(_GROUND_PK, _ground_sk(ground_id))
    else:
        data = _grounds.get(ground_id)
    if data is None:
        return None
    return Ground(**data)


def create_ground(
    name: str,
    city: str,
    latitude: float,
    longitude: float,
    description: str | None = None,
) -> Ground:
    """Create and store a new ground. Returns the created ground."""
    ground_id = str(uuid.uuid4())
    ground_data = {
        "id": ground_id,
        "name": name,
        "city": city,
        "latitude": latitude,
        "longitude": longitude,
        "description": description,
        "image_url": None,
        "created_at": _now_iso(),
    }
    if storage.use_dynamodb():
        storage.put_item(_GROUND_PK, _ground_sk(ground_id), ground_data)
    else:
        _grounds[ground_id] = ground_data
    return Ground(**ground_data)


def set_ground_image(ground_id: str, image_url: str | None) -> bool:
    """Set the image URL of a ground. Returns True if the ground exists."""
    if storage.use_dynamodb():
        data = storage.get_item(_GROUND_PK, _ground_sk(ground_id))
        if data is None:
            return False
        data["image_url"] = image_url
        storage.put_item(_GROUND_PK, _ground_sk(ground_id), data)
        return True
    g_data = _grounds.get(ground_id)
    if g_data is None:
        return False
    g_data["image_url"] = image_url
    return True


def delete_ground(ground_id: str) -> bool:
    """Delete a ground by ID. Returns True if deleted, False if not found."""
    if storage.use_dynamodb():
        if storage.get_item(_GROUND_PK, _ground_sk(ground_id)) is None:
            return False
        storage.delete_item(_GROUND_PK, _ground_sk(ground_id))
        return True
    if ground_id in _grounds:
        del _grounds[ground_id]
        return True
    return False


def clear_grounds() -> None:
    """Clear all in-memory grounds. Used by tests."""
    _grounds.clear()
