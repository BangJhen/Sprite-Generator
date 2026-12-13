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


def _detect_sheet_bg(rgb: np.ndarray) -> np.ndarray:
    """Estimate true background RGB from an inset border strip so 1-4px outer black frames are ignored."""
    h, w, _ = rgb.shape
    iy = min(6, max(1, h // 12))
    ix = min(6, max(1, w // 12))
    samples = np.concatenate(
        [
            rgb[iy, :],
            rgb[h - 1 - iy, :],
            rgb[:, ix],
            rgb[:, w - 1 - ix],
        ],
        axis=0,
    )
    return np.median(samples, axis=0).astype(np.int16)


def _find_gutters(sheet_rgba: Image.Image, count: int, axis: int, tol: int = 28) -> list[int]:
    """Find cleanest background-only split lines near uniform grid boundaries."""
    rgb = np.array(sheet_rgba.convert("RGB"), dtype=np.int16)
    bg = _detect_sheet_bg(rgb)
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


def _strip_grid_lines(sheet_rgba: Image.Image, tol: int = 28) -> Image.Image:
    """Erase full-span AI-drawn grid lines (horizontal/vertical) by replacing them with bg color."""
    arr = np.array(sheet_rgba.convert("RGBA"))
    rgb = arr[:, :, :3].astype(np.int16)
    bg = _detect_sheet_bg(rgb)
    non_bg = np.abs(rgb - bg).sum(axis=2) > tol * 2
    h, w = non_bg.shape

    # Any row or column where >= 92% of pixels are non-background AND have nearly uniform color
    # (low RGB std) is an unwanted solid grid line — never a multi-colored character silhouette.
    bad_rows = non_bg.sum(axis=1) >= w * 0.92
    for r in np.where(bad_rows)[0]:
        if float(rgb[r, non_bg[r, :]].std(axis=0).mean()) >= 24.0:
            bad_rows[r] = False

    bad_cols = non_bg.sum(axis=0) >= h * 0.92
    for c in np.where(bad_cols)[0]:
        if float(rgb[non_bg[:, c], c].std(axis=0).mean()) >= 24.0:
            bad_cols[c] = False

    if not (bad_rows.any() or bad_cols.any()):
        return sheet_rgba

    cleaned = arr.copy()
    bg_rgba = np.array([int(bg[0]), int(bg[1]), int(bg[2]), 255], dtype=np.uint8)
    # Dilate by 1px to remove anti-aliased fringe around the drawn grid line
    rows_dilated = bad_rows.copy()
    rows_dilated[1:] |= bad_rows[:-1]
    rows_dilated[:-1] |= bad_rows[1:]
    cols_dilated = bad_cols.copy()
    cols_dilated[1:] |= bad_cols[:-1]
    cols_dilated[:-1] |= bad_cols[1:]

    cleaned[rows_dilated, :] = bg_rgba
    cleaned[:, cols_dilated] = bg_rgba
    return Image.fromarray(cleaned, mode="RGBA")


def _extract_row_frames_uncut(
    row_band: Image.Image,
    cols: int,
    bg_tolerance: int,
) -> list[Image.Image]:
    """Slice a row band using body-cluster detection so each frame has 1 character and uncut VFX."""
    x_splits = _find_gutters(row_band, cols, axis=1, tol=bg_tolerance)
    try:
        row_res = extract_character(row_band, method="auto", tolerance=bg_tolerance)
        row_arr = np.array(row_res.cutout.convert("RGBA"))
    except Exception:
        # Per-cell inset fallback when row-band border still fails uniformity
        fallback: list[Image.Image] = []
        for c in range(cols):
            x0 = min(row_band.width - 1, x_splits[c] + 4)
            x1 = max(x0 + 2, x_splits[c + 1] - 4)
            cell = row_band.crop((x0, 4, x1, max(6, row_band.height - 4)))
            try:
                res = extract_character(cell, method="auto", tolerance=bg_tolerance)
                fallback.append(res.cropped)
            except Exception:
                fallback.append(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
        return fallback

    alpha = row_arr[:, :, 3] > 16
    h, w = alpha.shape
    cell_w = w / max(1, cols)

    # 0. Pre-split any fused wide chain (e.g., wide characters whose hands barely touch across gutters)
    raw_components = _label_components(alpha)
    if not raw_components:
        return [Image.new("RGBA", (16, 16), (0, 0, 0, 0)) for _ in range(cols)]

    split_alpha = alpha.copy()
    has_fused_split = False
    for comp in raw_components:
        min_x, _min_y, max_x, _max_y = comp["bbox"]
        if (max_x - min_x) > cell_w * 1.35:
            # Erase a 1-px vertical seam at interior x_splits inside this fused component
            for sx in x_splits[1:-1]:
                if min_x + 4 < sx < max_x - 4:
                    split_alpha[:, sx] = False
                    has_fused_split = True

    components = _label_components(split_alpha) if has_fused_split else raw_components
    if not components:
        return [Image.new("RGBA", (16, 16), (0, 0, 0, 0)) for _ in range(cols)]

    # 1. Identify primary character body clusters (tall & large components, excluding floating VFX blasts)
    max_area = max(c["area"] for c in components)
    max_h = max(c["bbox"][3] - c["bbox"][1] for c in components)
    body_candidates: list[dict[str, Any]] = []
    small_components: list[dict[str, Any]] = []
    for comp in components:
        min_x, min_y, max_x, max_y = comp["bbox"]
        comp_w = max_x - min_x
        comp_h = max_y - min_y
        if comp["area"] >= max_area * 0.30 and comp_h >= max_h * 0.68 and comp_w <= cell_w * 1.35:
            body_candidates.append(comp)
        else:
            small_components.append(comp)

    # Sort detected character bodies left-to-right and merge overlapping sub-parts of the same body
    body_candidates.sort(key=lambda c: (c["bbox"][0] + c["bbox"][2]) / 2.0)
    merged_bodies: list[dict[str, Any]] = []
    for comp in body_candidates:
        if not merged_bodies:
            merged_bodies.append({"bbox": list(comp["bbox"]), "comps": [comp]})
            continue
        prev = merged_bodies[-1]
        prev_cx = (prev["bbox"][0] + prev["bbox"][2]) / 2.0
        cur_cx = (comp["bbox"][0] + comp["bbox"][2]) / 2.0
        # Merge only if horizontally overlapping significantly (e.g. detached head/hat of same character)
        overlap = min(prev["bbox"][2], comp["bbox"][2]) - max(prev["bbox"][0], comp["bbox"][0])
        min_w = min(prev["bbox"][2] - prev["bbox"][0], comp["bbox"][2] - comp["bbox"][0])
        if overlap > min_w * 0.35 or abs(cur_cx - prev_cx) < cell_w * 0.30:
            prev["bbox"][0] = min(prev["bbox"][0], comp["bbox"][0])
            prev["bbox"][1] = min(prev["bbox"][1], comp["bbox"][1])
            prev["bbox"][2] = max(prev["bbox"][2], comp["bbox"][2])
            prev["bbox"][3] = max(prev["bbox"][3], comp["bbox"][3])
            prev["comps"].append(comp)
        else:
            merged_bodies.append({"bbox": list(comp["bbox"]), "comps": [comp]})

    # 2. If we cleanly detected >= cols distinct character bodies, assign VFX to nearest body!
    if len(merged_bodies) >= cols:
        cluster_arrays = [np.zeros((h, w, 4), dtype=np.uint8) for _ in range(len(merged_bodies))]
        for idx, body in enumerate(merged_bodies):
            for comp in body["comps"]:
                for py, px in comp["pixels"]:
                    cluster_arrays[idx][py, px] = row_arr[py, px]

        # Attach smaller VFX / pet / spark pieces using greedy 2D nearest-component chaining
        # so multi-particle bursts (e.g. punch dust) stay together with the emitting character.
        # Track individual component bboxes per cluster for accurate 2D particle chaining
        cluster_comp_boxes: list[list[tuple[int, int, int, int]]] = [
            [comp["bbox"] for comp in body["comps"]] for body in merged_bodies
        ]
        remaining = list(small_components)
        while remaining:
            best_comp_pos = 0
            best_cluster_idx = 0
            best_dist = float("inf")
            for c_pos, comp in enumerate(remaining):
                cx0, cy0, cx1, cy1 = comp["bbox"]
                for idx, boxes in enumerate(cluster_comp_boxes):
                    for bx0, by0, bx1, by1 in boxes:
                        dx = max(0, cx0 - bx1, bx0 - cx1)
                        dy = max(0, cy0 - by1, by0 - cy1)
                        dist = (dx * dx + dy * dy) ** 0.5
                        if dist < best_dist:
                            best_dist = dist
                            best_comp_pos = c_pos
                            best_cluster_idx = idx
                            if dist == 0.0:
                                break
                    if best_dist == 0.0:
                        break
                if best_dist == 0.0:
                    break
            chosen = remaining.pop(best_comp_pos)
            cluster_comp_boxes[best_cluster_idx].append(chosen["bbox"])
            for py, px in chosen["pixels"]:
                cluster_arrays[best_cluster_idx][py, px] = row_arr[py, px]

        # If AI accidentally drew extra characters in this row (e.g. 5 in a 4-col row),
        # select `cols` evenly-spaced single-character frames rather than merging 2 into 1.
        if len(cluster_arrays) > cols:
            if cols == 1:
                chosen_indices = [0]
            else:
                chosen_indices = [
                    round(i * (len(cluster_arrays) - 1) / (cols - 1))
                    for i in range(cols)
                ]
            cluster_arrays = [cluster_arrays[i] for i in chosen_indices]

        frames: list[Image.Image] = []
        for arr in cluster_arrays:
            frame_im = Image.fromarray(arr, mode="RGBA")
            bbox = frame_im.getbbox()
            frames.append(frame_im.crop(bbox) if bbox else Image.new("RGBA", (16, 16), (0, 0, 0, 0)))
        return frames

    # 3. Fallback when characters are fused or fewer than cols: column-gutter ownership slicing
    col_centers = [(x_splits[c] + x_splits[c + 1]) / 2.0 for c in range(cols)]

    def _col_for_x(x: int) -> int:
        for c in range(cols):
            if x < x_splits[c + 1]:
                return c
        return cols - 1

    owned_arrays = [np.zeros((h, w, 4), dtype=np.uint8) for _ in range(cols)]
    for comp in components:
        min_x, _min_y, max_x, _max_y = comp["bbox"]
        comp_w = max_x - min_x
        col_counts = [0] * cols
        for _py, px in comp["pixels"]:
            col_counts[_col_for_x(px)] += 1

        heavy_cols = [c for c, cnt in enumerate(col_counts) if cnt >= comp["area"] * 0.28]
        if len(heavy_cols) >= 2 and comp_w > cell_w * 1.25:
            for py, px in comp["pixels"]:
                c = _col_for_x(px)
                owned_arrays[c][py, px] = row_arr[py, px]
            continue

        best_col = int(np.argmax(col_counts))
        if col_counts[best_col] == 0:
            mid_x = (min_x + max_x) / 2.0
            best_col = int(np.argmin([abs(mid_x - cx) for cx in col_centers]))
        for py, px in comp["pixels"]:
            owned_arrays[best_col][py, px] = row_arr[py, px]

    frames = []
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
        sheet_rgba = _strip_grid_lines(raw_sheet.convert("RGBA"), tol=bg_tolerance)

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
