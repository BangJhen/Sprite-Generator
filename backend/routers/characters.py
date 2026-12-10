"""Saved character library and animation package ZIP routes."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile

from ..schemas.sprite import (
    BodyType,
    CharacterListResponse,
    CharacterRecord,
    DeleteCharacterResponse,
)
from ..services.character_service import (
    build_character_package_zip,
    create_character_asset,
    list_saved_characters,
    remove_saved_character,
)


router = APIRouter(prefix="/api/characters", tags=["characters"])


@router.get("", response_model=CharacterListResponse)
def list_characters_endpoint() -> CharacterListResponse:
    return CharacterListResponse(items=list_saved_characters())


@router.post("", response_model=CharacterRecord)
async def create_character_endpoint(
    name: str = Form(...),
    body_type: str = Form("auto"),
    image: UploadFile = File(...),
) -> CharacterRecord:
    if not name.strip():
        raise HTTPException(status_code=400, detail="Character name cannot be empty.")
    if body_type not in ("auto", "non_humanoid"):
        raise HTTPException(status_code=400, detail="Body type must be auto or non_humanoid.")

    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded character image is empty.")

    return create_character_asset(
        name=name,
        body_type=cast(BodyType, body_type),
        image_bytes=raw_bytes,
        filename=image.filename,
    )


@router.delete("/{character_id}", response_model=DeleteCharacterResponse)
def delete_character_endpoint(character_id: str) -> DeleteCharacterResponse:
    deleted = remove_saved_character(character_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Character not found.")
    return DeleteCharacterResponse(deleted=True, character_id=character_id)


@router.get("/{character_id}/package.zip")
def download_character_package(character_id: str) -> Response:
    try:
        filename, payload = build_character_package_zip(character_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
