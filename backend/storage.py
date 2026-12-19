"""DynamoDB storage backend for the AWS deployment.

Local development keeps using the in-memory stores (default: STORAGE_BACKEND=memory).
On AWS, set STORAGE_BACKEND=dynamodb and TABLE_NAME to the DynamoDB table name.

Single-table layout (partition key ``pk``, sort key ``sk``):

    GROUND / GROUND#<ground_id>          saved grounds
    PLAN / PLAN#<plan_id>                practice plans
    SNAPSHOT#<ground_id> / <fetched_at>  hourly forecast snapshots (EventBridge job)

Snapshots have a ``ttl`` attribute so DynamoDB removes old rows automatically.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any


def use_dynamodb() -> bool:
    """Return True when the app should store data in DynamoDB."""
    return os.getenv("STORAGE_BACKEND", "memory").strip().lower() == "dynamodb"


def _table():
    """Return the DynamoDB Table resource. Imported lazily so local runs need no AWS."""
    import boto3  # type: ignore

    table_name = os.getenv("TABLE_NAME", "").strip()
    if not table_name:
        raise RuntimeError("TABLE_NAME must be set when STORAGE_BACKEND=dynamodb")
    kwargs: dict[str, Any] = {}
    region = os.getenv("AWS_REGION", "").strip() or os.getenv("AWS_DEFAULT_REGION", "").strip()
    if region:
        kwargs["region_name"] = region
    return boto3.resource("dynamodb", **kwargs).Table(table_name)


def _to_dynamo(value: Any) -> Any:
    """Convert Python floats to Decimal, which DynamoDB accepts."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _to_dynamo(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(item) for item in value]
    return value


def _from_dynamo(value: Any) -> Any:
    """Convert DynamoDB Decimal values back to int or float for JSON output."""
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {key: _from_dynamo(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(item) for item in value]
    return value


def _clean(item: dict[str, Any]) -> dict[str, Any]:
    return _from_dynamo(
        {key: value for key, value in item.items() if key not in ("pk", "sk")}
    )


def put_item(pk: str, sk: str, item: dict[str, Any]) -> None:
    """Create or replace one item."""
    data = _to_dynamo(dict(item))
    data["pk"] = pk
    data["sk"] = sk
    _table().put_item(Item=data)


def get_item(pk: str, sk: str) -> dict[str, Any] | None:
    """Read one item, or None when it does not exist."""
    response = _table().get_item(Key={"pk": pk, "sk": sk})
    item = response.get("Item")
    return _clean(item) if item else None


def delete_item(pk: str, sk: str) -> None:
    """Delete one item. Deleting a missing item is not an error in DynamoDB."""
    _table().delete_item(Key={"pk": pk, "sk": sk})


def query_items(
    pk: str,
    *,
    newest_first: bool = True,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return all items for one partition key, with paging."""
    from boto3.dynamodb.conditions import Key  # type: ignore

    kwargs: dict[str, Any] = {"KeyConditionExpression": Key("pk").eq(pk)}
    if newest_first:
        kwargs["ScanIndexForward"] = False
    if limit is not None:
        kwargs["Limit"] = limit

    table = _table()
    items: list[dict[str, Any]] = []
    while True:
        response = table.query(**kwargs)
        items.extend(_clean(item) for item in response.get("Items", []))
        if limit is not None or "LastEvaluatedKey" not in response:
            break
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
    return items
