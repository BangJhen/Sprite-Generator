"""Pydantic response schemas for Sprite Studio API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


FacingDirection = Literal["right", "left", "front"]
BodyType = Literal["auto", "non_humanoid"]
PresetCategory = Literal["general", "non_humanoid", "weapon", "pet"]
GenerationSource = Literal["api", "cache", "mirror"]


class HealthResponse(BaseModel):
    status: str = "ok"
    together_configured: bool
    gemini_configured: bool
    fal_configured: bool


class ModelOption(BaseModel):
    id: str
    label: str
    provider: str
    cost_usd: float
    recommended: bool
    note: str


class AnimationPreset(BaseModel):
    id: str
    label: str
    category: PresetCategory = "general"
    requires: str | None = None
    prompt: str


class ConfigResponse(BaseModel):
    models: list[ModelOption]
    presets: list[AnimationPreset]


class CharacterRecord(BaseModel):
    character_id: str
    name: str
    body_type: BodyType = "auto"
    image_filename: str
    image_url: str
    created_at: str
    animation_count: int = 0


class CharacterListResponse(BaseModel):
    items: list[CharacterRecord]


class DeleteCharacterResponse(BaseModel):
    deleted: bool
    character_id: str


class GenerateResponse(BaseModel):
    job_id: str
    created_at: str
    character_id: str | None = None
    character_name: str | None = None
    label: str
    prompt: str
    model: str
    provider: str
    facing: FacingDirection
    body_type: BodyType = "auto"
    fps: int
    frame_count: int
    elapsed_seconds: float
    cost_usd: float = 0.0
    cached: bool = False
    source: GenerationSource = "api"
    reference_filename: str
    reference_url: str
    preview_gif_url: str
    contact_sheet_url: str
    spritesheet_url: str
    spritesheet_json_url: str
    raw_sheet_url: str
    frame_urls: list[str]


class HistoryListResponse(BaseModel):
    items: list[GenerateResponse]
    total_cost_usd: float = 0.0


class DeleteHistoryResponse(BaseModel):
    deleted: bool
    job_id: str


class UpdateFpsRequest(BaseModel):
    fps: int
