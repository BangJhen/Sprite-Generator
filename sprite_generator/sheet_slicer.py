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


def _label_components(alpha_mask: np.ndarray) -> list[dict[str, Any]]:
    """Find 4-connected foreground components in a boolean mask."""
    h, w = alpha_mask.shape
    visited = np.zeros((h, w), dtype=bool)
    components: list[dict[str, Any]] = []
    ys, xs = np.nonzero(alpha_mask)

    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        pixels: list[tuple[int, int]] = []
        min_x = max_x = sx
        min_y = max_y = sy
        touches_border = False
        while q:
            cy, cx = q.popleft()
            pixels.append((cy, cx))
            if cx < min_x:
                min_x = cx
            if cx > max_x:
                max_x = cx
            if cy < min_y:
                min_y = cy
            if cy > max_y:
                max_y = cy
            if cx <= 1 or cx >= w - 2 or cy <= 1 or cy >= h - 2:
                touches_border = True
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and alpha_mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        components.append(
            {
                "area": len(pixels),
                "touches_border": touches_border,
                "pixels": pixels,
                "bbox": (min_x, min_y, max_x + 1, max_y + 1),
            }
        )
    return components


def _remove_border_bleed(cell_cutout: Image.Image, max_area_ratio: float = 0.30) -> Image.Image:
    """Erase disconnected foreign fragments (e.g. neighbor slash bleed) touching cell cut borders."""
    arr = np.array(cell_cutout.convert("RGBA"))
    alpha = arr[:, :, 3] > 16
    if not alpha.any():
        return cell_cutout

    components = _label_components(alpha)
    if len(components) <= 1:
        return cell_cutout

    main_area = max(c["area"] for c in components)
    cleaned = arr.copy()
    for comp in components:
        if comp["touches_border"] and comp["area"] < main_area * max_area_ratio:
            for py, px in comp["pixels"]:
                cleaned[py, px, 3] = 0
    return Image.fromarray(cleaned, mode="RGBA")


def _extract_row_frames_uncut(
    row_band: Image.Image,
    cols: int,
    bg_tolerance: int,
) -> list[Image.Image]:
    """Slice a row band using component ownership so wide slash/trail arcs stay 100% uncut."""
    x_splits = _find_gutters(row_band, cols, axis=1, tol=bg_tolerance)
    try:
        row_res = extract_character(row_band, method="auto", tolerance=bg_tolerance)
        row_arr = np.array(row_res.cutout.convert("RGBA"))
    except Exception:
        return [Image.new("RGBA", (16, 16), (0, 0, 0, 0)) for _ in range(cols)]

    alpha = row_arr[:, :, 3] > 16
    h, w = alpha.shape
    components = _label_components(alpha)
    cell_w = w / max(1, cols)
    col_centers = [(x_splits[c] + x_splits[c + 1]) / 2.0 for c in range(cols)]

    def _col_for_x(x: int) -> int:
        for c in range(cols):
            if x < x_splits[c + 1]:
                return c
        return cols - 1

    # Assign each component to its owning column without chopping wide slashes/trails.
    owned_arrays = [np.zeros((h, w, 4), dtype=np.uint8) for _ in range(cols)]

    for comp in components:
        min_x, _min_y, max_x, _max_y = comp["bbox"]
        comp_w = max_x - min_x
        col_counts = [0] * cols
        for _py, px in comp["pixels"]:
            col_counts[_col_for_x(px)] += 1

        # Detect if two distinct characters physically fused across a gutter
        heavy_cols = [c for c, cnt in enumerate(col_counts) if cnt >= comp["area"] * 0.28]
        if len(heavy_cols) >= 2 and comp_w > cell_w * 1.25:
            # Split fused characters along gutter boundaries
            for py, px in comp["pixels"]:
                c = _col_for_x(px)
                owned_arrays[c][py, px] = row_arr[py, px]
            continue

        # Otherwise keep the entire component 100% intact in its primary owning column!
        best_col = int(np.argmax(col_counts))
        if col_counts[best_col] == 0:
            mid_x = (min_x + max_x) / 2.0
            best_col = int(np.argmin([abs(mid_x - cx) for cx in col_centers]))
        for py, px in comp["pixels"]:
            owned_arrays[best_col][py, px] = row_arr[py, px]

    frames: list[Image.Image] = []
    for c in range(cols):
        frame_im = Image.fromarray(owned_arrays[c], mode="RGBA")
        bbox = frame_im.getbbox()
        if bbox:
            frames.append(frame_im.crop(bbox))
        else:
            frames.append(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
    return frames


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
        extracted.extend(_extract_row_frames_uncut(row_band, cols=cols, bg_tolerance=bg_tolerance))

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
