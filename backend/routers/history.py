"""Generation history routes backed by local SQLite."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..schemas.sprite import (
    DeleteHistoryResponse,
    GenerateResponse,
    HistoryListResponse,
    UpdateFpsRequest,
)
from ..services.history_service import (
    get_history_item,
    get_history_items,
    get_history_total_cost,
    remove_history_item,
)
from ..services.sprite_service import (
    flip_sprite_job_in_place,
    mirror_sprite_job,
    retime_sprite_job,
)


router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=HistoryListResponse)
def list_history_endpoint(limit: int = Query(30, ge=1, le=100)) -> HistoryListResponse:
    return HistoryListResponse(
        items=get_history_items(limit=limit),
        total_cost_usd=get_history_total_cost(),
    )


@router.get("/{job_id}", response_model=GenerateResponse)
def get_history_endpoint(job_id: str) -> GenerateResponse:
    item = get_history_item(job_id)
    if item is None:
        raise HTTPException(status_code=404, detail="History record not found.")
    return item


@router.post("/{job_id}/mirror", response_model=GenerateResponse)
def mirror_history_endpoint(job_id: str) -> GenerateResponse:
    try:
        return mirror_sprite_job(job_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{job_id}/flip", response_model=GenerateResponse)
def flip_history_in_place_endpoint(job_id: str) -> GenerateResponse:
    try:
        return flip_sprite_job_in_place(job_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{job_id}/fps", response_model=GenerateResponse)
def update_history_fps_endpoint(job_id: str, payload: UpdateFpsRequest) -> GenerateResponse:
    if not 2 <= payload.fps <= 24:
        raise HTTPException(status_code=400, detail="FPS must be between 2 and 24.")
    try:
        return retime_sprite_job(job_id, payload.fps)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{job_id}", response_model=DeleteHistoryResponse)
def delete_history_endpoint(job_id: str) -> DeleteHistoryResponse:
    deleted = remove_history_item(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="History record not found.")
    return DeleteHistoryResponse(deleted=True, job_id=job_id)
