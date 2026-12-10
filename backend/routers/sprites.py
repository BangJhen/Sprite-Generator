"""Sprite sheet generation routes."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..schemas.sprite import BodyType, FacingDirection, GenerateResponse
from ..services.sprite_service import run_sprite_generation


router = APIRouter(prefix="/api", tags=["sprites"])


@router.post("/generate", response_model=GenerateResponse)
async def generate_sprite(
    image: UploadFile = File(...),
    prompt: str = Form(...),
    model: str = Form("google/flash-image-2.5"),
    provider: str = Form("together"),
    facing: str = Form("right"),
    body_type: str = Form("auto"),
    fps: int = Form(10),
    label: str = Form("anim"),
    force_regenerate: bool = Form(False),
) -> GenerateResponse:
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="Animation prompt cannot be empty.")
    if facing not in ("right", "left", "front"):
        raise HTTPException(status_code=400, detail="Facing must be right, left, or front.")
    if body_type not in ("auto", "non_humanoid"):
        raise HTTPException(status_code=400, detail="Body type must be auto or non_humanoid.")
    if not 2 <= fps <= 24:
        raise HTTPException(status_code=400, detail="FPS must be between 2 and 24.")

    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    try:
        return run_sprite_generation(
            image_bytes=raw_bytes,
            filename=image.filename,
            prompt=prompt,
            model=model,
            provider=provider,
            facing=cast(FacingDirection, facing),
            body_type=cast(BodyType, body_type),
            fps=fps,
            label=label,
            force_regenerate=force_regenerate,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
