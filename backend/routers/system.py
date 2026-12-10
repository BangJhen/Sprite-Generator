"""System health and studio configuration routes."""

from __future__ import annotations

from fastapi import APIRouter

from ..core.config import ANIMATION_PRESETS, MODEL_CATALOG, get_provider_status
from ..schemas.sprite import ConfigResponse, HealthResponse


router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    status = get_provider_status()
    return HealthResponse(status="ok", **status)


@router.get("/config", response_model=ConfigResponse)
def get_config() -> ConfigResponse:
    return ConfigResponse(
        models=MODEL_CATALOG,
        presets=ANIMATION_PRESETS,
    )
