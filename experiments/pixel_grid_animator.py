"""Native pixel-grid 2D sprite animator with secondary motion and seam bridging.

Downsamples an upscaled pixel-art cutout to its native pixel grid (e.g. 31x47),
animates body parts + secondary motion (headband tail, cape) on the discrete
pixel grid with squash/stretch and crisp pixel-grid VFX, bridges 1-px interior
seams, and upscales by an integer factor with nearest-neighbor sampling.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from sprite_generator.extraction import extract_character


ROOT = Path(__file__).resolve().parents[1]
MODES = ("idle", "walk", "jump", "attack", "defense")
GRID_PAD = 7
UPSCALE = 16
FPS = 8
OUTLINE_RGBA = (36, 16, 16, 255)


def estimate_grid_size(sprite: Image.Image, min_w: int = 20, max_w: int = 40) -> tuple[int, int]:
    """Find the native (gw, gh) pixel grid that minimizes nearest-neighbor reconstruction error."""
    arr = np.array(sprite.convert("RGBA"), dtype=np.int16)
    best_gw, best_gh, best_err = 31, round(31 * sprite.height / sprite.width), float("inf")
    for gw in range(min_w, max_w + 1):
        gh = max(12, round(gw * sprite.height / sprite.width))
        ys = np.round(np.linspace(0, sprite.height - 1, gh * 2 + 1)[1::2]).astype(int)
        xs = np.round(np.linspace(0, sprite.width - 1, gw * 2 + 1)[1::2]).astype(int)
        sampled = Image.fromarray(arr[np.ix_(ys, xs)].astype(np.uint8), mode="RGBA")
        recon = np.array(sampled.resize(sprite.size, Image.Resampling.NEAREST), dtype=np.int16)
        err = float(np.abs(recon - arr).mean())
        if err < best_err:
            best_gw, best_gh, best_err = gw, gh, err
    return best_gw, best_gh


def to_native_grid(sprite: Image.Image, gw: int, gh: int) -> Image.Image:
    """Sample sprite at cell centers onto a crisp binary-alpha (gw, gh) RGBA grid."""
    arr = np.array(sprite.convert("RGBA"))
    ys = np.round(np.linspace(0, sprite.height - 1, gh * 2 + 1)[1::2]).astype(int)
    xs = np.round(np.linspace(0, sprite.width - 1, gw * 2 + 1)[1::2]).astype(int)
    grid = arr[np.ix_(ys, xs)].copy()
    grid[:, :, 3] = np.where(grid[:, :, 3] >= 128, 255, 0).astype(np.uint8)
    return Image.fromarray(grid, mode="RGBA")


def segment_grid_parts(grid: Image.Image) -> dict[str, Image.Image]:
    """Partition a native-grid character into semantic layers including secondary-motion tails."""
    gw, gh = grid.size
    arr = np.array(grid)
    alpha = arr[:, :, 3] > 0

    # Locate leg split from bottom upward and neck narrowing.
    hip_y = round(gh * 0.78)
    split_x = gw // 2
    for y in range(gh - 3, round(gh * 0.55), -1):
        xs = np.flatnonzero(alpha[y])
        if len(xs) >= 2:
            diffs = np.diff(xs)
            gaps = np.flatnonzero(diffs > 1)
            if len(gaps):
                best = min(gaps, key=lambda idx: abs((xs[idx] + xs[idx + 1]) / 2 - gw / 2))
                split_x = int((xs[best] + xs[best + 1]) // 2)
                hip_y = y
            else:
                hip_y = y + 1
                break
    hip_y = min(gh - 4, max(round(gh * 0.55), hip_y - 1))

    neck_y = round(gh * 0.48)
    best_w = 10**9
    for y in range(round(gh * 0.16), min(hip_y - 4, round(gh * 0.56))):
        xs = np.flatnonzero(alpha[y])
        if len(xs) and (xs[-1] - xs[0] + 1) < best_w:
            best_w = int(xs[-1] - xs[0] + 1)
            neck_y = y

    masks = {name: np.zeros((gh, gw), dtype=bool) for name in (
        "headband_tail", "cape_tail", "head", "left_arm", "right_arm",
        "left_leg", "right_leg", "torso"
    )}

    for y in range(gh):
        for x in range(gw):
            if not alpha[y, x]:
                continue
            if y < neck_y:
                if x <= round(gw * 0.20) and y >= round(gh * 0.25):
                    masks["headband_tail"][y, x] = True
                else:
                    masks["head"][y, x] = True
            elif y >= hip_y:
                if x <= split_x:
                    masks["left_leg"][y, x] = True
                else:
                    masks["right_leg"][y, x] = True
            else:
                if x <= round(gw * 0.16) and y >= round(gh * 0.55):
                    masks["cape_tail"][y, x] = True
                elif x <= round(gw * 0.30) and y >= neck_y + 2:
                    masks["left_arm"][y, x] = True
                elif x >= round(gw * 0.72) and y >= neck_y + 2:
                    masks["right_arm"][y, x] = True
                else:
                    masks["torso"][y, x] = True

    parts: dict[str, Image.Image] = {}
    for name, mask in masks.items():
        part_arr = arr.copy()
        part_arr[:, :, 3] = np.where(mask, 255, 0).astype(np.uint8)
        parts[name] = Image.fromarray(part_arr, mode="RGBA")
    return parts


def _pivots_for_grid(gw: int, gh: int) -> dict[str, tuple[int, int]]:
    return {
        "headband_tail": (round(gw * 0.22), round(gh * 0.35)),
        "cape_tail": (round(gw * 0.18), round(gh * 0.58)),
        "head": (gw // 2, round(gh * 0.47)),
        "left_arm": (round(gw * 0.28), round(gh * 0.58)),
        "right_arm": (round(gw * 0.72), round(gh * 0.58)),
        "left_leg": (round(gw * 0.38), round(gh * 0.79)),
        "right_leg": (round(gw * 0.62), round(gh * 0.79)),
        "torso": (gw // 2, round(gh * 0.65)),
    }


def _grid_pose_at(index: int, mode: str) -> dict[str, Any]:
    """Return discrete pixel-grid transforms + squash/stretch + secondary motion."""
    if mode == "idle":
        bob = (0, 0, 1, 1, 1, 0, 0, 0)[index]
        tail_dy = (0, 0, 0, 1, 1, 1, 1, 1)[index]
        tail_dx = (0, -1, 0, 0, -1, 0, -1, 0)[index]
        return {
            "squash_x": 0, "squash_y": 0,
            "parts": {
                "left_leg": (0, 0, 0), "right_leg": (0, 0, 0),
                "torso": (0, 0, bob),
                "left_arm": (0, 0, bob), "right_arm": (0, 0, bob),
                "cape_tail": (0, tail_dx, tail_dy),
                "head": (0, 0, bob),
                "headband_tail": (0, tail_dx, tail_dy),
            },
        }
    if mode == "walk":
        phase = 2 * math.pi * index / 8
        s = math.sin(phase)
        bob = 1 if math.cos(2 * phase) < 0 else 0
        l_lift = -1 if s > 0.35 else 0
        r_lift = -1 if s < -0.35 else 0
        l_dx = -1 if s > 0.5 else (1 if s < -0.5 else 0)
        r_dx = -l_dx
        tail_lag = -1 if bob else 1
        return {
            "squash_x": 0, "squash_y": 0,
            "parts": {
                "left_leg": (-6 * s, l_dx, l_lift),
                "right_leg": (6 * s, r_dx, r_lift),
                "torso": (0, 0, bob),
                "left_arm": (-10 * s, -l_dx, bob),
                "right_arm": (10 * s, l_dx, bob),
                "cape_tail": (-5 * s, -1 if bob else 0, tail_lag),
                "head": (2 * s, 0, bob),
                "headband_tail": (-6 * s, -1 if bob else 0, tail_lag),
            },
        }
    if mode == "jump":
        # Keep head/torso/legs vertically connected (no floating slices).
        table = [
            (0, 0, 0, 0, 0, 0, 0),
            (2, -2, 2, 1, -1, 2, 1),
            (-1, 1, -2, -2, 2, -2, -1),
            (0, 0, -4, -3, 3, -4, -1),
            (0, 0, -5, -4, 3, -5, 0),
            (0, 0, -3, -2, 2, -3, 1),
            (2, -2, 2, 1, -1, 2, 1),
            (0, 0, 1, 0, 0, 1, 0),
        ]
        sx, sy, body_dy, leg_dy, arm_ang, head_dy, tail_dy = table[index]
        return {
            "squash_x": sx, "squash_y": sy,
            "parts": {
                "left_leg": (-arm_ang * 0.4, 0, leg_dy),
                "right_leg": (arm_ang * 0.4, 0, leg_dy),
                "torso": (0, 0, body_dy),
                "left_arm": (-arm_ang * 6, -1 if body_dy < 0 else 0, body_dy),
                "right_arm": (arm_ang * 6, 1 if body_dy < 0 else 0, body_dy),
                "cape_tail": (0, -1 if body_dy < 0 else 0, body_dy + tail_dy),
                "head": (0, 0, head_dy),
                "headband_tail": (0, -1 if body_dy < 0 else 0, head_dy + tail_dy),
            },
        }
    if mode == "attack":
        # 0: ready, 1-2: coil back, 3-4: forward lunge & slash, 5: follow-through, 6-7: recover
        table = [
            (0, 0, 0, 0, 0, 0),
            (-1, 1, -20, 0, 0, 0),
            (-1, 1, -30, 0, -1, 1),
            (1, 1, 48, 1, -2, 0),
            (2, 1, 65, 2, -3, -1),
            (1, 1, 42, 1, -1, 0),
            (1, 0, 15, 0, 0, 0),
            (0, 0, 0, 0, 0, 0),
        ]
        lunge_x, body_dy, r_ang, r_dx, r_dy, tail_dy = table[index]
        return {
            "squash_x": 1 if index in (2, 4) else 0,
            "squash_y": -1 if index in (2, 4) else 0,
            "parts": {
                "left_leg": (0, -1 if lunge_x > 0 else 0, 0),
                "right_leg": (0, 1 if lunge_x > 0 else 0, 0),
                "torso": (0, lunge_x, body_dy),
                "left_arm": (-10 if lunge_x > 0 else 8, lunge_x, body_dy),
                "right_arm": (r_ang, lunge_x + r_dx, body_dy + r_dy),
                "cape_tail": (-4 * lunge_x, lunge_x - (1 if lunge_x > 0 else 0), body_dy + tail_dy),
                "head": (0, lunge_x, body_dy),
                "headband_tail": (-4 * lunge_x, lunge_x - (1 if lunge_x > 0 else 0), body_dy + tail_dy),
            },
        }
    if mode == "defense":
        brace = (0, 1, 2, 2, 2, 2, 1, 0)[index]
        return {
            "squash_x": 1 if brace >= 2 else 0,
            "squash_y": -1 if brace >= 2 else 0,
            "parts": {
                "left_leg": (0, -1 if brace else 0, 0),
                "right_leg": (0, 1 if brace else 0, 0),
                "torso": (0, 0, brace),
                "left_arm": (18 * brace, brace, -brace),
                "right_arm": (-18 * brace, -brace, -brace),
                "cape_tail": (0, 0, brace),
                "head": (0, 0, brace),
                "headband_tail": (0, 0, brace),
            },
        }
    raise ValueError(f"Unsupported mode: {mode}")


def _build_underlay(grid: Image.Image, parts: dict[str, Image.Image]) -> Image.Image:
    """Inpaint solid cape and torso pixels behind moving arms/tails so no holes appear."""
    gw, gh = grid.size
    arr = np.array(grid)
    alpha = arr[:, :, 3] > 0
    under = np.zeros((gh, gw, 4), dtype=np.uint8)

    # Sample actual cape red and tunic blue from the sprite so colors match 100%.
    cape_arr = np.array(parts["cape_tail"])
    cape_reds = cape_arr[(cape_arr[:, :, 3] > 0) & (cape_arr[:, :, 0] > 130) & (cape_arr[:, :, 1] < 80)]
    cape_fill = np.append(np.median(cape_reds[:, :3], axis=0).astype(np.uint8), 255) if len(cape_reds) else np.array([185, 38, 38, 255], dtype=np.uint8)

    torso_arr = np.array(parts["torso"])
    tunic_blues = torso_arr[(torso_arr[:, :, 3] > 0) & (torso_arr[:, :, 2] > 120) & (torso_arr[:, :, 0] < 90)]
    tunic_fill = np.append(np.median(tunic_blues[:, :3], axis=0).astype(np.uint8), 255) if len(tunic_blues) else np.array([45, 88, 168, 255], dtype=np.uint8)

    # Fill the cape region behind left_arm (from leftmost cape edge to torso) and torso shoulders.
    cape_mask = np.array(parts["cape_tail"])[:, :, 3] > 0
    l_arm_mask = np.array(parts["left_arm"])[:, :, 3] > 0
    r_arm_mask = np.array(parts["right_arm"])[:, :, 3] > 0
    for y in range(round(gh * 0.50), round(gh * 0.80)):
        row_xs = np.flatnonzero(alpha[y])
        if len(row_xs) < 2:
            continue
        x_min, x_max = int(row_xs[0]), int(row_xs[-1])
        # Fill interior of cape/left-arm zone with solid cape red, bordered by dark outline.
        if cape_mask[y].any() or l_arm_mask[y].any():
            for x in range(x_min + 1, min(gw - 1, round(gw * 0.34))):
                under[y, x] = cape_fill
            under[y, x_min] = OUTLINE_RGBA
        if r_arm_mask[y].any():
            torso_right = min(x_max, round(gw * 0.72))
            for x in range(max(1, round(gw * 0.65)), torso_right):
                under[y, x] = tunic_fill
            under[y, torso_right] = OUTLINE_RGBA
    return Image.fromarray(under, mode="RGBA")


def _fill_enclosed_holes(canvas: Image.Image) -> Image.Image:
    """Fill enclosed transparent pockets and 1-px interior gaps using neighbor colors."""
    arr = np.array(canvas)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3] > 0

    # 1. Flood-fill exterior transparent pixels from the canvas border.
    exterior = np.zeros((h, w), dtype=bool)
    stack: list[tuple[int, int]] = []
    for x in range(w):
        for y in (0, h - 1):
            if not alpha[y, x] and not exterior[y, x]:
                exterior[y, x] = True
                stack.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if not alpha[y, x] and not exterior[y, x]:
                exterior[y, x] = True
                stack.append((y, x))
    while stack:
        cy, cx = stack.pop()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not alpha[ny, nx] and not exterior[ny, nx]:
                exterior[ny, nx] = True
                stack.append((ny, nx))

    enclosed = (~alpha) & (~exterior)

    # 2. Also bridge 1-px horizontal/vertical gaps between opaque pixels.
    padded = np.pad(alpha, 1, mode="constant", constant_values=False)
    horiz_bridge = padded[1:-1, :-2] & padded[1:-1, 2:]
    vert_bridge = padded[:-2, 1:-1] & padded[2:, 1:-1]
    holes = enclosed | ((~alpha) & (horiz_bridge | vert_bridge))

    for y, x in np.argwhere(holes):
        # Pick median color of opaque 4-neighbors if available, else dark outline.
        nbrs = []
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and alpha[ny, nx]:
                nbrs.append(arr[ny, nx, :3])
        if nbrs:
            arr[y, x, :3] = np.median(nbrs, axis=0).astype(np.uint8)
            arr[y, x, 3] = 255
        else:
            arr[y, x] = OUTLINE_RGBA
    return Image.fromarray(arr, mode="RGBA")


def _grid_fx(mode: str, index: int, size: tuple[int, int], gw: int, gh: int) -> Image.Image | None:
    fx = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(fx)
    if mode == "attack" and index in (3, 4, 5):
        ox, oy = GRID_PAD + gw - 1, GRID_PAD + round(gh * 0.30)
        if index == 3:
            pts = [(1, 0, "#fff8d6"), (2, 1, "#ffffff"), (3, 2, "#ffd447"), (3, 3, "#ff9f1c")]
        elif index == 4:
            pts = [
                (0, -2, "#ffd447"), (1, -2, "#fff8d6"), (2, -1, "#ffffff"),
                (3, 0, "#ffffff"), (4, 1, "#fff8d6"), (4, 2, "#ffffff"),
                (4, 3, "#ffd447"), (3, 4, "#fff8d6"), (2, 5, "#ffd447"),
                (1, 6, "#ff9f1c"), (0, 6, "#ff7b00"), (-1, 6, "#d9480f"),
            ]
        else:
            pts = [(2, 5, "#ffd447"), (1, 6, "#ff9f1c"), (0, 6, "#ff7b00"), (-1, 6, "#d9480f")]
        for x, y, color in pts:
            draw.point((ox + x, oy + y), fill=color)
        return fx
    if mode == "defense" and index in (3, 4):
        ox, oy = GRID_PAD + gw // 2, GRID_PAD + round(gh * 0.64)
        color = "#e0f2fe" if index == 4 else "#7dd3fc"
        for dx, dy in ((-2, 0), (-1, -1), (0, -1), (1, -1), (2, 0), (-1, 1), (0, 2), (1, 1)):
            draw.point((ox + dx, oy + dy), fill=color)
        return fx
    return None


def render_grid_frame(parts: dict[str, Image.Image], grid_size: tuple[int, int],
                      index: int, mode: str,
                      underlay: Image.Image | None = None) -> Image.Image:
    """Render one native-grid frame and return it on the padded native grid."""
    gw, gh = grid_size
    canvas_size = (gw + GRID_PAD * 2, gh + GRID_PAD * 2)
    pivots = _pivots_for_grid(gw, gh)
    pose = _grid_pose_at(index, mode)

    frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    if underlay is not None and index != 0:
        _, t_dx, t_dy = pose["parts"]["torso"]
        u_layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        u_layer.paste(underlay, (GRID_PAD + int(round(t_dx)), GRID_PAD + int(round(t_dy))))
        frame.alpha_composite(u_layer)

    order = ("cape_tail", "headband_tail", "left_leg", "right_leg",
             "torso", "left_arm", "right_arm", "head")
    for name in order:
        ang, dx, dy = pose["parts"][name]
        layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        layer.paste(parts[name], (GRID_PAD, GRID_PAD))
        if ang:
            px, py = pivots[name]
            layer = layer.rotate(ang, center=(px + GRID_PAD, py + GRID_PAD),
                                 resample=Image.Resampling.NEAREST)
        if dx or dy:
            shifted = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
            shifted.paste(layer, (int(round(dx)), int(round(dy))))
            layer = shifted
        frame.alpha_composite(layer)

    # Apply discrete squash & stretch anchored at the feet.
    sx, sy = pose["squash_x"], pose["squash_y"]
    if sx or sy:
        bbox = frame.getbbox()
        if bbox:
            cropped = frame.crop(bbox)
            nw = max(4, cropped.width + sx)
            nh = max(4, cropped.height + sy)
            squashed = cropped.resize((nw, nh), Image.Resampling.NEAREST)
            new_frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
            nx = bbox[0] - (nw - cropped.width) // 2
            ny = bbox[3] - nh
            new_frame.paste(squashed, (nx, ny))
            frame = new_frame

    if index != 0:
        frame = _fill_enclosed_holes(frame)
    fx = _grid_fx(mode, index, canvas_size, gw, gh)
    if fx is not None:
        frame.alpha_composite(fx)
    return frame


def generate_grid_mode(sprite: Image.Image, output_dir: Path, mode: str) -> Path:
    """Generate native-grid 8-frame animation, upscaled PNGs, GIF, contact sheet, and manifest."""
    gw, gh = estimate_grid_size(sprite)
    grid = to_native_grid(sprite, gw, gh)
    parts = segment_grid_parts(grid)
    underlay = _build_underlay(grid, parts)
    output_dir.mkdir(parents=True, exist_ok=True)
    grid.save(output_dir / "native_grid_source.png")

    up_w = (gw + GRID_PAD * 2) * UPSCALE
    up_h = (gh + GRID_PAD * 2) * UPSCALE
    previews: list[Image.Image] = []
    for index in range(8):
        native_frame = render_grid_frame(parts, (gw, gh), index, mode, underlay=underlay)
        upscaled = native_frame.resize((up_w, up_h), Image.Resampling.NEAREST)
        upscaled.save(output_dir / f"frame_{index:02}.png")
        bg = Image.new("RGB", (up_w, up_h), "#f1f3f5")
        bg.paste(upscaled, mask=upscaled.getchannel("A"))
        previews.append(bg.resize((266, round(266 * up_h / up_w)), Image.Resampling.NEAREST))

    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=round(1000 / FPS), loop=0)
    cell_w, cell_h = previews[0].size
    sheet = Image.new("RGB", (cell_w * 4, (cell_h + 28) * 2), "white")
    draw = ImageDraw.Draw(sheet)
    for index, preview in enumerate(previews):
        x, y = (index % 4) * cell_w, (index // 4) * (cell_h + 28)
        draw.text((x + 8, y + 7), f"grid {mode} #{index + 1}", fill="#24292f")
        sheet.paste(preview, (x, y + 28))
    sheet_path = output_dir / "contact_sheet.png"
    sheet.save(sheet_path)
    (output_dir / "manifest.json").write_text(json.dumps({
        "mode": mode, "native_grid": [gw, gh], "upscale": UPSCALE,
        "fps": FPS, "frame_count": 8,
        "method": "native_pixel_grid_secondary_motion_and_seam_bridging",
    }, indent=2) + "\n", encoding="utf-8")
    return sheet_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "assets/pixel_character_reference.png")
    parser.add_argument("--output", type=Path, default=ROOT / "output/pixel_grid")
    parser.add_argument("--mode", choices=(*MODES, "all"), default="all")
    args = parser.parse_args()

    sprite = extract_character(Image.open(args.input), method="flat", tolerance=20).cropped
    modes = MODES if args.mode == "all" else (args.mode,)
    for mode in modes:
        sheet = generate_grid_mode(sprite, args.output / mode, mode)
        print(f"[{mode}] {sheet}")


if __name__ == "__main__":
    main()
