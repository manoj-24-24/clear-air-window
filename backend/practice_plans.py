"""Practice plan management for Clear Air Window.

Local development stores plans in memory (STORAGE_BACKEND=memory, the default).
On AWS, set STORAGE_BACKEND=dynamodb and TABLE_NAME to keep plans in DynamoDB.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone as dt_timezone
from typing import Any

from . import storage
from .models import PracticePlan


# In-memory store: plan_id -> plan dict (used when STORAGE_BACKEND=memory)
_plans: dict[str, dict[str, Any]] = {}

_PLAN_PK = "PLAN"


def _now_iso() -> str:
    return datetime.now(dt_timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _plan_sk(plan_id: str) -> str:
    return f"PLAN#{plan_id}"


def list_plans() -> list[PracticePlan]:
    """Return all stored practice plans, newest first."""
    if storage.use_dynamodb():
        return [PracticePlan(**p) for p in storage.query_items(_PLAN_PK, newest_first=True)]
    return [PracticePlan(**p) for p in sorted(_plans.values(), key=lambda x: x.get("created_at", ""), reverse=True)]


def get_plan(plan_id: str) -> PracticePlan | None:
    if storage.use_dynamodb():
        data = storage.get_item(_PLAN_PK, _plan_sk(plan_id))
    else:
        data = _plans.get(plan_id)
    if data is None:
        return None
    return PracticePlan(**data)


def create_plan(
    ground_id: str,
    ground_name: str | None,
    date: str,
    time: str,
    notes: str | None = None,
    weather_summary: str | None = None,
    aqi_summary: str | None = None,
    data_source: str = "Open-Meteo modelled forecast",
    reliability_note: str | None = None,
    recommendation: str | None = None,
) -> PracticePlan:
    plan_id = str(uuid.uuid4())
    plan_data = {
        "id": plan_id,
        "ground_id": ground_id,
        "ground_name": ground_name,
        "date": date,
        "time": time,
        "notes": notes,
        "weather_summary": weather_summary,
        "aqi_summary": aqi_summary,
        "data_source": data_source,
        "reliability_note": reliability_note,
        "recommendation": recommendation,
        "created_at": _now_iso(),
    }
    if storage.use_dynamodb():
        storage.put_item(_PLAN_PK, _plan_sk(plan_id), plan_data)
    else:
        _plans[plan_id] = plan_data
    return PracticePlan(**plan_data)


def delete_plan(plan_id: str) -> bool:
    if storage.use_dynamodb():
        if storage.get_item(_PLAN_PK, _plan_sk(plan_id)) is None:
            return False
        storage.delete_item(_PLAN_PK, _plan_sk(plan_id))
        return True
    if plan_id in _plans:
        del _plans[plan_id]
        return True
    return False


def clear_plans() -> None:
    """Clear all in-memory plans. Used by tests."""
    _plans.clear()
