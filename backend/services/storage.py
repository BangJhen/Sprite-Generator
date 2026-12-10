"""Job directory management, upload storage, and public asset URL builders."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from ..core.config import ALLOWED_IMAGE_EXTENSIONS, STUDIO_OUTPUT_DIR


def ensure_output_root() -> Path:
    STUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return STUDIO_OUTPUT_DIR


def sanitize_label(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_() -]+", "_", value.strip()).strip("_ ").lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "anim"


def sanitize_slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_").lower()
    return cleaned or "anim"


def create_job_workspace(base_dir: Path | None = None) -> tuple[str, Path]:
    root = base_dir if base_dir is not None else ensure_output_root()
    job_id = uuid.uuid4().hex[:10]
    job_dir = root / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_id, job_dir


def save_reference_image(job_dir: Path, filename: str | None, raw_bytes: bytes) -> Path:
    ext = Path(filename or "reference.png").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".png"
    ref_path = job_dir / f"reference{ext}"
    ref_path.write_bytes(raw_bytes)
    return ref_path


def save_job_prompt_metadata(job_dir: Path, metadata: dict[str, Any]) -> Path:
    """Persist prompt and generation parameters as prompt.json inside the job folder."""
    prompt_path = job_dir / "prompt.json"
    prompt_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return prompt_path


def load_job_prompt_metadata(job_dir: Path) -> dict[str, Any]:
    """Read prompt.json from a job folder if present, returning {} otherwise."""
    prompt_path = job_dir / "prompt.json"
    if not prompt_path.is_file():
        return {}
    try:
        data = json.loads(prompt_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def delete_job_workspace(job_id: str, base_dir: Path | None = None) -> None:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", job_id):
        return
    root = base_dir if base_dir is not None else ensure_output_root()
    target = (root / job_id).resolve()
    if target.parent == root.resolve() and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)


def build_asset_urls(job_id: str, frame_count: int, reference_name: str = "reference.png") -> dict[str, object]:
    return {
        "reference_url": f"/files/{job_id}/{reference_name}",
        "preview_gif_url": f"/files/{job_id}/preview.gif",
        "contact_sheet_url": f"/files/{job_id}/contact_sheet.png",
        "spritesheet_url": f"/files/{job_id}/spritesheet.png",
        "spritesheet_json_url": f"/files/{job_id}/spritesheet.json",
        "raw_sheet_url": f"/files/{job_id}/raw_sheet.png",
        "frame_urls": [f"/files/{job_id}/frame_{i:02}.png" for i in range(frame_count)],
    }
