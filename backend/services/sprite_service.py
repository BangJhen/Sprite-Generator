"""Sprite sheet generation & zero-cost local mirror services decoupled from HTTP."""

from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from PIL import Image, ImageDraw

from sprite_generator.sheet_generator import generate_and_slice_sprite_sheet

from ..core.config import FRAME_GRID_MAP, get_model_cost
from ..db.sqlite import find_history_by_cache_key, get_history, insert_history, update_history_fps
from ..schemas.sprite import BodyType, FacingDirection, GenerateResponse
from .storage import (
    build_asset_urls,
    create_job_workspace,
    ensure_output_root,
    load_job_prompt_metadata,
    sanitize_label,
    save_job_prompt_metadata,
    save_reference_image,
)


def compute_cache_key(
    *,
    image_bytes: bytes,
    prompt: str,
    model: str,
    provider: str,
    facing: str,
    body_type: str,
    frame_count: int = 8,
) -> str:
    h = hashlib.sha256()
    h.update(image_bytes)
    h.update(
        f"|{prompt.strip()}|{model}|{provider}|{facing}|{body_type}|{frame_count}".encode("utf-8")
    )
    return h.hexdigest()


def run_sprite_generation(
    *,
    image_bytes: bytes,
    filename: str | None,
    prompt: str,
    model: str,
    provider: str,
    facing: FacingDirection,
    body_type: BodyType = "auto",
    fps: int,
    label: str,
    frame_count: int = 8,
    character_id: str | None = None,
    character_name: str | None = None,
    force_regenerate: bool = False,
) -> GenerateResponse:
    """Persist reference image, return cached hit ($0) when available, else generate + save."""
    cols, rows = FRAME_GRID_MAP.get(frame_count, (4, 2))
    clean_prompt = prompt.strip()
    cache_key = compute_cache_key(
        image_bytes=image_bytes,
        prompt=clean_prompt,
        model=model,
        provider=provider,
        facing=facing,
        body_type=body_type,
        frame_count=frame_count,
    )

    if not force_regenerate:
        cached_row = find_history_by_cache_key(cache_key)
        if cached_row is not None:
            cached_dir = ensure_output_root() / cached_row["job_id"]
            if (cached_dir / "spritesheet.png").exists():
                cached_row["cached"] = True
                cached_row["cost_usd"] = 0.0
                cached_row["source"] = "cache"
                return GenerateResponse(**cached_row)

    job_id, job_dir = create_job_workspace()
    ref_path = save_reference_image(job_dir, filename, image_bytes)
    safe_label = sanitize_label(label)

    started = time.monotonic()
    result = generate_and_slice_sprite_sheet(
        ref_path,
        clean_prompt,
        job_dir,
        provider=provider,
        model=model,
        cols=cols,
        rows=rows,
        facing=facing,
        body_type=body_type,
        label=safe_label,
        fps=fps,
    )
    elapsed = round(time.monotonic() - started, 2)
    urls = build_asset_urls(job_id, result["frame_count"], reference_name=ref_path.name)
    created_at = datetime.now(timezone.utc).isoformat()
    cost_usd = get_model_cost(model)

    response = GenerateResponse(
        job_id=job_id,
        created_at=created_at,
        character_id=character_id,
        character_name=character_name,
        label=safe_label,
        prompt=clean_prompt,
        model=model,
        provider=provider,
        facing=facing,
        body_type=body_type,
        fps=fps,
        frame_count=result["frame_count"],
        elapsed_seconds=elapsed,
        cost_usd=cost_usd,
        cached=False,
        source="api",
        reference_filename=filename or ref_path.name,
        reference_url=str(urls["reference_url"]),
        preview_gif_url=str(urls["preview_gif_url"]),
        contact_sheet_url=str(urls["contact_sheet_url"]),
        spritesheet_url=str(urls["spritesheet_url"]),
        spritesheet_json_url=str(urls["spritesheet_json_url"]),
        raw_sheet_url=str(urls["raw_sheet_url"]),
        frame_urls=list(urls["frame_urls"]),  # type: ignore[arg-type]
    )
    save_job_prompt_metadata(
        job_dir,
        {
            "job_id": job_id,
            "created_at": created_at,
            "character_id": character_id,
            "character_name": character_name,
            "label": safe_label,
            "model": model,
            "provider": provider,
            "facing": facing,
            "body_type": body_type,
            "frame_count": result["frame_count"],
            "fps": fps,
            "cost_usd": cost_usd,
            "source": "api",
            "user_prompt": clean_prompt,
            "full_prompt": result.get("prompt", clean_prompt),
        },
    )
    insert_history(response.model_dump(), cache_key=cache_key)
    return response


def mirror_sprite_job(source_job_id: str) -> GenerateResponse:
    """Horizontally flip an existing sprite job locally on CPU ($0.00 API cost)."""
    src = get_history(source_job_id)
    if src is None:
        raise FileNotFoundError(f"History job not found: {source_job_id}")

    root = ensure_output_root()
    src_dir = root / source_job_id
    frame_paths = sorted(src_dir.glob("frame_*.png"))
    if not frame_paths:
        raise FileNotFoundError(f"No frame PNGs found for job {source_job_id}")

    started = time.monotonic()
    new_job_id, dst_dir = create_job_workspace()

    # Flip reference image
    ref_candidates = list(src_dir.glob("reference.*"))
    ref_name = ref_candidates[0].name if ref_candidates else "reference.png"
    if ref_candidates:
        with Image.open(ref_candidates[0]) as ref_im:
            ref_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(dst_dir / ref_name)

    # Flip raw sheet if present
    raw_src = src_dir / "raw_sheet.png"
    if raw_src.exists():
        with Image.open(raw_src) as raw_im:
            raw_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(dst_dir / "raw_sheet.png")

    fps = int(src["fps"])
    duration_ms = round(1000 / max(1, fps))
    next_facing: FacingDirection = (
        "left" if src["facing"] == "right" else ("right" if src["facing"] == "left" else "front")
    )
    new_label = f"{src['label']}_{next_facing}"

    flipped_frames: list[Image.Image] = []
    previews: list[Image.Image] = []
    for idx, fp in enumerate(frame_paths):
        with Image.open(fp) as im:
            fl = im.convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            fl.save(dst_dir / f"frame_{idx:02}.png")
            flipped_frames.append(fl)
            bg = Image.new("RGB", fl.size, "#f1f3f5")
            bg.paste(fl, mask=fl.getchannel("A"))
            previews.append(bg.resize((266, round(266 * fl.height / max(1, fl.width))), Image.Resampling.NEAREST))

    out_w, out_h = flipped_frames[0].size
    strip_w = out_w * len(flipped_frames)
    strip = Image.new("RGBA", (strip_w, out_h), (0, 0, 0, 0))
    atlas_frames: dict[str, Any] = {}
    for idx, f_im in enumerate(flipped_frames):
        strip.paste(f_im, (idx * out_w, 0))
        atlas_frames[f"{new_label}_{idx:02}.png"] = {
            "frame": {"x": idx * out_w, "y": 0, "w": out_w, "h": out_h},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": out_w, "h": out_h},
            "sourceSize": {"w": out_w, "h": out_h},
            "duration": duration_ms,
        }

    strip.save(dst_dir / "spritesheet.png")
    (dst_dir / "spritesheet.json").write_text(
        json.dumps(
            {
                "frames": atlas_frames,
                "meta": {
                    "app": "sprite-generator-local-mirror",
                    "format": "RGBA8888",
                    "size": {"w": strip_w, "h": out_h},
                    "scale": 1,
                    "fps": fps,
                    "frameTags": [{"name": new_label, "from": 0, "to": len(flipped_frames) - 1, "direction": "forward"}],
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    previews[0].save(
        dst_dir / "preview.gif",
        save_all=True,
        append_images=previews[1:],
        duration=duration_ms,
        loop=0,
    )

    pw, ph = previews[0].size
    c_cols = min(4, len(previews))
    c_rows = math.ceil(len(previews) / c_cols)
    contact = Image.new("RGB", (pw * c_cols, (ph + 28) * c_rows), "white")
    draw = ImageDraw.Draw(contact)
    for idx, p in enumerate(previews):
        x, y = (idx % c_cols) * pw, (idx // c_cols) * (ph + 28)
        draw.text((x + 8, y + 7), f"{new_label} #{idx + 1}", fill="#24292f")
        contact.paste(p, (x, y + 28))
    contact.save(dst_dir / "contact_sheet.png")

    elapsed = round(time.monotonic() - started, 2)
    urls = build_asset_urls(new_job_id, len(flipped_frames), reference_name=ref_name)
    response = GenerateResponse(
        job_id=new_job_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        character_id=src.get("character_id"),
        character_name=src.get("character_name"),
        label=new_label,
        prompt=src["prompt"],
        model=src["model"],
        provider="local-mirror",
        facing=next_facing,
        body_type=cast(BodyType, src.get("body_type", "auto")),
        fps=fps,
        frame_count=len(flipped_frames),
        elapsed_seconds=elapsed,
        cost_usd=0.0,
        cached=False,
        source="mirror",
        reference_filename=src["reference_filename"],
        reference_url=str(urls["reference_url"]),
        preview_gif_url=str(urls["preview_gif_url"]),
        contact_sheet_url=str(urls["contact_sheet_url"]),
        spritesheet_url=str(urls["spritesheet_url"]),
        spritesheet_json_url=str(urls["spritesheet_json_url"]),
        raw_sheet_url=str(urls["raw_sheet_url"]),
        frame_urls=list(urls["frame_urls"]),  # type: ignore[arg-type]
    )
    src_prompt_meta = load_job_prompt_metadata(src_dir)
    save_job_prompt_metadata(
        dst_dir,
        {
            "job_id": new_job_id,
            "created_at": response.created_at,
            "character_id": response.character_id,
            "character_name": response.character_name,
            "label": new_label,
            "model": response.model,
            "provider": response.provider,
            "facing": next_facing,
            "body_type": response.body_type,
            "frame_count": response.frame_count,
            "fps": fps,
            "cost_usd": 0.0,
            "source": "mirror",
            "source_job_id": source_job_id,
            "user_prompt": src["prompt"],
            "full_prompt": src_prompt_meta.get("full_prompt", src["prompt"]),
        },
    )
    insert_history(response.model_dump())
    return response


def retime_sprite_job(job_id: str, fps: int) -> GenerateResponse:
    """Update FPS on an existing job locally ($0.00): rebuilds preview.gif, spritesheet.json, and DB."""
    if not 2 <= fps <= 24:
        raise ValueError("FPS must be between 2 and 24.")
    src = get_history(job_id)
    if src is None:
        raise FileNotFoundError(f"History job not found: {job_id}")

    job_dir = ensure_output_root() / job_id
    frame_paths = sorted(job_dir.glob("frame_*.png"))
    if not frame_paths:
        raise FileNotFoundError(f"No frame PNGs found for job {job_id}")

    duration_ms = round(1000 / max(1, fps))

    # Rebuild preview.gif with new duration
    previews: list[Image.Image] = []
    for fp in frame_paths:
        with Image.open(fp) as im:
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, "#f1f3f5")
            bg.paste(rgba, mask=rgba.getchannel("A"))
            previews.append(
                bg.resize((266, round(266 * rgba.height / max(1, rgba.width))), Image.Resampling.NEAREST)
            )
    previews[0].save(
        job_dir / "preview.gif",
        save_all=True,
        append_images=previews[1:],
        duration=duration_ms,
        loop=0,
    )

    # Update spritesheet.json duration & fps
    json_path = job_dir / "spritesheet.json"
    if json_path.exists():
        atlas = json.loads(json_path.read_text(encoding="utf-8"))
        for frame_meta in atlas.get("frames", {}).values():
            if isinstance(frame_meta, dict):
                frame_meta["duration"] = duration_ms
        if isinstance(atlas.get("meta"), dict):
            atlas["meta"]["fps"] = fps
        json_path.write_text(json.dumps(atlas, indent=2) + "\n", encoding="utf-8")

    update_history_fps(job_id, fps)
    prompt_meta = load_job_prompt_metadata(job_dir)
    if prompt_meta:
        prompt_meta["fps"] = fps
        save_job_prompt_metadata(job_dir, prompt_meta)
    updated = get_history(job_id)
    return GenerateResponse(**(updated if updated is not None else {**src, "fps": fps}))


def flip_sprite_job_in_place(job_id: str) -> GenerateResponse:
    """Horizontally flip all frames and sheets of an existing job IN PLACE ($0.00, no duplicate history)."""
    src = get_history(job_id)
    if src is None:
        raise FileNotFoundError(f"History job not found: {job_id}")

    job_dir = ensure_output_root() / job_id
    frame_paths = sorted(job_dir.glob("frame_*.png"))
    if not frame_paths:
        raise FileNotFoundError(f"No frame PNGs found for job {job_id}")

    raw_path = job_dir / "raw_sheet.png"
    if raw_path.exists():
        with Image.open(raw_path) as raw_im:
            raw_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(raw_path)

    fps = int(src["fps"])
    duration_ms = round(1000 / max(1, fps))
    label = str(src["label"])

    flipped_frames: list[Image.Image] = []
    previews: list[Image.Image] = []
    for fp in frame_paths:
        with Image.open(fp) as im:
            fl = im.convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            fl.save(fp)
            flipped_frames.append(fl)
            bg = Image.new("RGB", fl.size, "#f1f3f5")
            bg.paste(fl, mask=fl.getchannel("A"))
            previews.append(
                bg.resize((266, round(266 * fl.height / max(1, fl.width))), Image.Resampling.NEAREST)
            )

    out_w, out_h = flipped_frames[0].size
    strip_w = out_w * len(flipped_frames)
    strip = Image.new("RGBA", (strip_w, out_h), (0, 0, 0, 0))
    for idx, f_im in enumerate(flipped_frames):
        strip.paste(f_im, (idx * out_w, 0))
    strip.save(job_dir / "spritesheet.png")

    previews[0].save(
        job_dir / "preview.gif",
        save_all=True,
        append_images=previews[1:],
        duration=duration_ms,
        loop=0,
    )

    pw, ph = previews[0].size
    c_cols = min(4, len(previews))
    c_rows = math.ceil(len(previews) / c_cols)
    contact = Image.new("RGB", (pw * c_cols, (ph + 28) * c_rows), "white")
    draw = ImageDraw.Draw(contact)
    for idx, p in enumerate(previews):
        x, y = (idx % c_cols) * pw, (idx // c_cols) * (ph + 28)
        draw.text((x + 8, y + 7), f"{label} #{idx + 1}", fill="#24292f")
        contact.paste(p, (x, y + 28))
    contact.save(job_dir / "contact_sheet.png")

    prompt_meta = load_job_prompt_metadata(job_dir)
    if prompt_meta:
        prompt_meta["flipped_in_place"] = True
        save_job_prompt_metadata(job_dir, prompt_meta)

    return GenerateResponse(**src)
