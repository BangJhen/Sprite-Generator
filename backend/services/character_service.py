"""Character library management and game-ready ZIP package export."""

from __future__ import annotations

import io
import json
import re
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from ..core.config import ALLOWED_IMAGE_EXTENSIONS
from ..db.sqlite import (
    delete_character,
    get_character,
    insert_character,
    list_characters,
    list_history,
)
from ..schemas.sprite import BodyType, CharacterRecord
from .storage import ensure_output_root, sanitize_label


def _characters_root() -> Path:
    root = ensure_output_root() / "characters"
    root.mkdir(parents=True, exist_ok=True)
    return root


def get_character_image_path(character_id: str) -> Path | None:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", character_id):
        return None
    char_dir = _characters_root() / character_id
    if not char_dir.is_dir():
        return None
    for cand in sorted(char_dir.iterdir()):
        if cand.is_file() and cand.suffix.lower() in ALLOWED_IMAGE_EXTENSIONS:
            return cand
    return None


def create_character_asset(
    *,
    name: str,
    body_type: BodyType,
    image_bytes: bytes,
    filename: str | None,
) -> CharacterRecord:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Character name cannot be empty.")

    character_id = uuid.uuid4().hex[:10]
    char_dir = _characters_root() / character_id
    char_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(filename or "reference.png").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".png"
    stored_name = f"reference{ext}"
    (char_dir / stored_name).write_bytes(image_bytes)

    record = CharacterRecord(
        character_id=character_id,
        name=clean_name,
        body_type=body_type,
        image_filename=filename or stored_name,
        image_url=f"/files/characters/{character_id}/{stored_name}",
        created_at=datetime.now(timezone.utc).isoformat(),
        animation_count=0,
    )
    insert_character(record.model_dump(exclude={"animation_count"}))
    return record


def list_saved_characters() -> list[CharacterRecord]:
    return [CharacterRecord(**row) for row in list_characters()]


def get_saved_character(character_id: str) -> CharacterRecord | None:
    row = get_character(character_id)
    return CharacterRecord(**row) if row is not None else None


def remove_saved_character(character_id: str) -> bool:
    deleted = delete_character(character_id)
    if deleted and re.fullmatch(r"[a-zA-Z0-9_-]+", character_id):
        root = _characters_root().resolve()
        target = (root / character_id).resolve()
        if target.parent == root and target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
    return deleted


def build_character_package_zip(character_id: str) -> tuple[str, bytes]:
    """Bundle a character reference + all of its generated animations into a game-ready ZIP."""
    char = get_character(character_id)
    if char is None:
        raise FileNotFoundError(f"Character not found: {character_id}")

    animations = list_history(limit=200, character_id=character_id)
    slug = sanitize_label(char["name"])
    output_root = ensure_output_root()

    buf = io.BytesIO()
    manifest_animations: list[dict[str, object]] = []
    used_folders: dict[str, int] = {}

    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        ref_path = get_character_image_path(character_id)
        if ref_path is not None and ref_path.exists():
            zf.write(ref_path, arcname=f"reference{ref_path.suffix.lower()}")

        for anim in animations:
            job_dir = output_root / anim["job_id"]
            if not job_dir.is_dir():
                continue

            base_folder = sanitize_label(f"{anim['label']}_{anim['facing']}")
            count = used_folders.get(base_folder, 0) + 1
            used_folders[base_folder] = count
            folder = base_folder if count == 1 else f"{base_folder}_{count}"

            included_files: list[str] = []
            for fname in ("spritesheet.png", "spritesheet.json", "preview.gif", "contact_sheet.png"):
                fpath = job_dir / fname
                if fpath.exists():
                    arc = f"{folder}/{fname}"
                    zf.write(fpath, arcname=arc)
                    included_files.append(arc)

            for frame_path in sorted(job_dir.glob("frame_*.png")):
                arc = f"{folder}/{frame_path.name}"
                zf.write(frame_path, arcname=arc)
                included_files.append(arc)

            manifest_animations.append(
                {
                    "job_id": anim["job_id"],
                    "label": anim["label"],
                    "folder": folder,
                    "facing": anim["facing"],
                    "fps": anim["fps"],
                    "frame_count": anim["frame_count"],
                    "prompt": anim["prompt"],
                    "model": anim["model"],
                    "files": included_files,
                }
            )

        manifest = {
            "character_id": char["character_id"],
            "name": char["name"],
            "body_type": char["body_type"],
            "animation_count": len(manifest_animations),
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "animations": manifest_animations,
        }
        zf.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")

    return f"{slug}_sprite_package.zip", buf.getvalue()
