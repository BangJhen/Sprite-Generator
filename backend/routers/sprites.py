"""Sprite sheet generation routes."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..core.config import FRAME_GRID_MAP
from ..schemas.sprite import BodyType, FacingDirection, GenerateResponse
from ..services.character_service import get_character_image_path, get_saved_character
from ..services.sprite_service import run_sprite_generation


router = APIRouter(prefix="/api", tags=["sprites"])


@router.post("/generate", response_model=GenerateResponse)
async def generate_sprite(
    image: UploadFile | None = File(None),
    character_id: str | None = Form(None),
    prompt: str = Form(...),
    model: str = Form("google/flash-image-2.5"),
    provider: str = Form("together"),
    facing: str = Form("right"),
    body_type: str = Form("auto"),
    fps: int = Form(10),
    frame_count: int = Form(8),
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
    if frame_count not in FRAME_GRID_MAP:
        raise HTTPException(status_code=400, detail="Frame count must be 8, 12, or 16.")

    resolved_char_id: str | None = None
    resolved_char_name: str | None = None
    raw_bytes: bytes = b""
    filename: str | None = None

    if character_id and character_id.strip():
        char = get_saved_character(character_id.strip())
        if char is None:
            raise HTTPException(status_code=404, detail="Saved character not found.")
        resolved_char_id = char.character_id
        resolved_char_name = char.name
        if image is None:
            char_img_path = get_character_image_path(char.character_id)
            if char_img_path is None:
                raise HTTPException(status_code=404, detail="Saved character image file is missing.")
            raw_bytes = char_img_path.read_bytes()
            filename = char.image_filename

    if image is not None:
        raw_bytes = await image.read()
        filename = image.filename

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Upload an image or select a saved character.")

    try:
        return run_sprite_generation(
            image_bytes=raw_bytes,
            filename=filename,
            prompt=prompt,
            model=model,
            provider=provider,
            facing=cast(FacingDirection, facing),
            body_type=cast(BodyType, body_type),
            fps=fps,
            frame_count=frame_count,
            label=label,
            character_id=resolved_char_id,
            character_name=resolved_char_name,
            force_regenerate=force_regenerate,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
