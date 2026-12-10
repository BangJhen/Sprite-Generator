"""Service layer for querying and managing saved generation history."""

from __future__ import annotations

from ..db.sqlite import delete_history, get_history, get_total_cost_usd, list_history
from ..schemas.sprite import GenerateResponse
from .storage import delete_job_workspace


def get_history_items(limit: int = 30) -> list[GenerateResponse]:
    rows = list_history(limit=limit)
    return [GenerateResponse(**row) for row in rows]


def get_history_total_cost() -> float:
    return get_total_cost_usd()


def get_history_item(job_id: str) -> GenerateResponse | None:
    row = get_history(job_id)
    return GenerateResponse(**row) if row is not None else None


def remove_history_item(job_id: str) -> bool:
    deleted = delete_history(job_id)
    if deleted:
        delete_job_workspace(job_id)
    return deleted
