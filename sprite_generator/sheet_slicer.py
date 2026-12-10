"""Slice a multimodal-generated sprite sheet grid into aligned, game-ready RGBA assets."""

from __future__ import annotations

from collections import deque
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .extraction import extract_character
from .pixel_grid import to_native_grid


def _find_gutters(sheet_rgba: Image.Image, count: int, axis: int, tol: int = 28) -> list[int]:
    """Find cleanest background-only split lines near uniform grid boundaries."""
    rgb = np.array(sheet_rgba.convert("RGB"), dtype=np.int16)
    bg = rgb[0, 0]
    fg = np.abs(rgb - bg).sum(axis=2) > tol * 2
    # Sum foreground pixels along the orthogonal axis
    density = fg.sum(axis=0 if axis == 1 else 1)
    total = sheet_rgba.width if axis == 1 else sheet_rgba.height
    splits = [0]
    margin = max(4, round(total / count * 0.18))
    for i in range(1, count):
        nominal = round(i * total / count)
        lo, hi = max(1, nominal - margin), min(total - 1, nominal + margin)
        best = lo + int(np.argmin(density[lo:hi]))
        splits.append(best)
    splits.append(total)
    return splits


def _remove_border_bleed(cell_cutout: Image.Image, max_area_ratio: float = 0.30) -> Image.Image:
    """Erase disconnected foreign fragments (e.g. neighbor slash bleed) touching cell cut borders."""
    arr = np.array(cell_cutout.convert("RGBA"))
    alpha = arr[:, :, 3] > 16
    h, w = alpha.shape
    if not alpha.any():
        return cell_cutout

    visited = np.zeros((h, w), dtype=bool)
    components: list[tuple[int, bool, list[tuple[int, int]]]] = []

    ys, xs = np.nonzero(alpha)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        pixels: list[tuple[int, int]] = []
        touches_border = False
        while q:
            cy, cx = q.popleft()
            pixels.append((cy, cx))
            if cx <= 1 or cx >= w - 2 or cy <= 1 or cy >= h - 2:
                touches_border = True
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and alpha[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        components.append((len(pixels), touches_border, pixels))

    if len(components) <= 1:
        return cell_cutout

    main_area = max(c[0] for c in components)
    cleaned = arr.copy()
    for area, touches_border, pixels in components:
        if touches_border and area < main_area * max_area_ratio:
            for py, px in pixels:
                cleaned[py, px, 3] = 0
    return Image.fromarray(cleaned, mode="RGBA")


def slice_sprite_sheet(
    sheet_path: Path,
    output_dir: Path,
    *,
    cols: int = 4,
    rows: int = 2,
    label: str = "anim",
    fps: int = 10,
    bg_tolerance: int = 28,
    grid_width: int | None = None,
    upscale: int = 8,
) -> dict[str, Any]:
    """Slice a cols x rows sprite sheet, extract alpha, align by foot-center, and pack."""
    if cols < 1 or rows < 1:
        raise ValueError("cols and rows must be >= 1")

    with Image.open(sheet_path) as raw_sheet:
        sheet_rgba = raw_sheet.convert("RGBA")

    y_splits = _find_gutters(sheet_rgba, rows, axis=0, tol=bg_tolerance)
    extracted: list[Image.Image] = []

    for r in range(rows):
        row_band = sheet_rgba.crop((0, y_splits[r], sheet_rgba.width, y_splits[r + 1]))
        x_splits = _find_gutters(row_band, cols, axis=1, tol=bg_tolerance)
        for c in range(cols):
            cell = row_band.crop((x_splits[c], 0, x_splits[c + 1], row_band.height))
            try:
                res = extract_character(cell, method="auto", tolerance=bg_tolerance)
                cleaned = _remove_border_bleed(res.cutout)
                bbox = cleaned.getbbox()
                extracted.append(cleaned.crop(bbox) if bbox else res.cropped)
            except Exception:
                # Fallback if cell is empty or faint: keep transparent placeholder.
                extracted.append(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))

    max_w = max(im.width for im in extracted)
    max_h = max(im.height for im in extracted)
    pad = max(8, round(max(max_w, max_h) * 0.08))
    norm_w, norm_h = max_w + pad * 2, max_h + pad * 2

    if grid_width is not None:
        gh = max(12, round(grid_width * norm_h / max(1, norm_w)))
        out_w, out_h = grid_width * upscale, gh * upscale
    else:
        out_w, out_h = norm_w, norm_h

    output_dir.mkdir(parents=True, exist_ok=True)
    final_frames: list[Image.Image] = []
    previews: list[Image.Image] = []

    for idx, im in enumerate(extracted):
        canvas = Image.new("RGBA", (norm_w, norm_h), (0, 0, 0, 0))
        # Anchor at bottom-center (feet) so character stays grounded across frames.
        canvas.paste(im, ((norm_w - im.width) // 2, norm_h - pad - im.height))
        if grid_width is not None:
            native = to_native_grid(canvas, grid_width, gh)
            out_im = native.resize((out_w, out_h), Image.Resampling.NEAREST)
        else:
            out_im = canvas

        out_im.save(output_dir / f"frame_{idx:02}.png")
        final_frames.append(out_im)

        bg = Image.new("RGB", out_im.size, "#f1f3f5")
        bg.paste(out_im, mask=out_im.getchannel("A"))
        previews.append(bg.resize((266, round(266 * out_h / out_w)), Image.Resampling.NEAREST))

    strip_w = out_w * len(final_frames)
    strip = Image.new("RGBA", (strip_w, out_h), (0, 0, 0, 0))
    atlas_frames: dict[str, Any] = {}
    duration_ms = round(1000 / fps)

    for idx, f_im in enumerate(final_frames):
        strip.paste(f_im, (idx * out_w, 0))
        atlas_frames[f"{label}_{idx:02}.png"] = {
            "frame": {"x": idx * out_w, "y": 0, "w": out_w, "h": out_h},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": out_w, "h": out_h},
            "sourceSize": {"w": out_w, "h": out_h},
            "duration": duration_ms,
        }

    spritesheet_path = output_dir / "spritesheet.png"
    strip.save(spritesheet_path)
    json_path = output_dir / "spritesheet.json"
    json_path.write_text(json.dumps({
        "frames": atlas_frames,
        "meta": {
            "app": "sprite-generator-sheet-slicer",
            "format": "RGBA8888",
            "size": {"w": strip_w, "h": out_h},
            "scale": 1,
            "fps": fps,
            "pivot": {"x": 0.5, "y": round((norm_h - pad) / norm_h, 4)},
            "frameTags": [{"name": label, "from": 0, "to": len(final_frames) - 1, "direction": "forward"}],
        },
    }, indent=2) + "\n", encoding="utf-8")

    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=duration_ms, loop=0)

    pw, ph = previews[0].size
    c_cols = min(4, len(previews))
    c_rows = math.ceil(len(previews) / c_cols)
    contact = Image.new("RGB", (pw * c_cols, (ph + 28) * c_rows), "white")
    draw = ImageDraw.Draw(contact)
    for idx, p in enumerate(previews):
        x, y = (idx % c_cols) * pw, (idx // c_cols) * (ph + 28)
        draw.text((x + 8, y + 7), f"{label} #{idx + 1}", fill="#24292f")
        contact.paste(p, (x, y + 28))
    contact_path = output_dir / "contact_sheet.png"
    contact.save(contact_path)

    return {
        "frame_count": len(final_frames),
        "spritesheet": str(spritesheet_path),
        "spritesheet_json": str(json_path),
        "contact_sheet": str(contact_path),
        "preview_gif": str(output_dir / "preview.gif"),
    }
