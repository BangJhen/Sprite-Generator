"""Auto-rigging, prompt-to-motion routing, and articulated 2D sprite rendering."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw


MODES = ("idle", "walk", "jump", "attack", "defense", "eat")

_PROMPT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "attack": (
        "serang", "menyerang", "tebas", "menebas", "pukul", "memukul",
        "tendang", "tembak", "attack", "slash", "strike", "hit", "punch", "fight",
    ),
    "defense": (
        "tahan", "bertahan", "tangkis", "menangkis", "lindung", "perisai",
        "defend", "defense", "guard", "block", "shield",
    ),
    "jump": (
        "lompat", "melompat", "loncat", "meloncat", "jump", "hop", "leap",
    ),
    "walk": (
        "jalan", "berjalan", "lari", "berlari", "langkah", "maju",
        "walk", "run", "move", "march",
    ),
    "eat": (
        "makan", "memakan", "minum", "suap", "eat", "drink", "consume",
    ),
    "idle": (
        "diam", "berdiri", "napas", "bernapas", "santai", "tunggu",
        "idle", "stand", "breathe", "rest",
    ),
}

_FAST_WORDS = ("cepat", "kencang", "enerjik", "fast", "quick", "rapid")
_SLOW_WORDS = ("lambat", "pelan", "santai", "slow", "gentle")
_SIDE_WORDS = ("kanan", "kiri", "samping", "right", "left", "side")

# Keyframe tables: 8 frames, part -> (angle_deg, dx_norm, dy_norm)
# dx_norm / dy_norm are fractions of sprite height so poses scale to any character size.
_IDLE_KEYFRAMES: list[dict[str, tuple[float, float, float]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.004),
     "left_arm": (-3, 0, 0.005), "right_arm": (3, 0, 0.005), "head": (1, 0, 0.006)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.009),
     "left_arm": (-6, -0.002, 0.010), "right_arm": (6, 0.002, 0.010), "head": (1.5, 0, 0.012)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.011),
     "left_arm": (-7, -0.002, 0.012), "right_arm": (7, 0.002, 0.012), "head": (1.5, 0, 0.014)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.008),
     "left_arm": (-5, -0.001, 0.009), "right_arm": (5, 0.001, 0.009), "head": (0, 0, 0.010)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.004),
     "left_arm": (-2, 0, 0.004), "right_arm": (2, 0, 0.004), "head": (-1, 0, 0.005)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0.001),
     "left_arm": (-1, 0, 0.001), "right_arm": (1, 0, 0.001), "head": (-1, 0, 0.002)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (1, 0, 0), "right_arm": (-1, 0, 0), "head": (0, 0, 0.001)},
]

_JUMP_KEYFRAMES: list[dict[str, tuple[float, float, float]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-12, -0.004, 0.004), "right_leg": (12, 0.004, 0.004), "torso": (0, 0, 0.018),
     "left_arm": (22, 0.006, 0.018), "right_arm": (-22, -0.006, 0.018), "head": (-4, 0, 0.022)},
    {"left_leg": (6, 0, -0.020), "right_leg": (-6, 0, -0.020), "torso": (0, 0, -0.024),
     "left_arm": (-35, -0.004, -0.026), "right_arm": (35, 0.004, -0.026), "head": (3, 0, -0.026)},
    {"left_leg": (18, -0.006, -0.058), "right_leg": (-18, 0.006, -0.058), "torso": (0, 0, -0.055),
     "left_arm": (-48, -0.006, -0.058), "right_arm": (48, 0.006, -0.058), "head": (4, 0, -0.058)},
    {"left_leg": (22, -0.008, -0.074), "right_leg": (-22, 0.008, -0.074), "torso": (0, 0, -0.068),
     "left_arm": (-55, -0.008, -0.070), "right_arm": (55, 0.008, -0.070), "head": (0, 0, -0.072)},
    {"left_leg": (10, -0.004, -0.040), "right_leg": (-10, 0.004, -0.040), "torso": (0, 0, -0.038),
     "left_arm": (-28, -0.004, -0.040), "right_arm": (28, 0.004, -0.040), "head": (-2, 0, -0.040)},
    {"left_leg": (-14, -0.005, 0.006), "right_leg": (14, 0.005, 0.006), "torso": (0, 0, 0.022),
     "left_arm": (-24, -0.004, 0.022), "right_arm": (24, 0.004, 0.022), "head": (-5, 0, 0.026)},
    {"left_leg": (-4, -0.001, 0.002), "right_leg": (4, 0.001, 0.002), "torso": (0, 0, 0.006),
     "left_arm": (-8, 0, 0.006), "right_arm": (8, 0, 0.006), "head": (-1, 0, 0.008)},
]

_ATTACK_KEYFRAMES: list[dict[str, tuple[float, float, float]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-8, -0.004, 0.004), "right_leg": (10, 0.006, 0.002), "torso": (0, -0.004, 0.010),
     "left_arm": (18, 0.004, 0.010), "right_arm": (-32, -0.010, 0.008), "head": (-6, -0.004, 0.012)},
    {"left_leg": (-12, -0.006, 0.006), "right_leg": (14, 0.008, 0.004), "torso": (0, -0.008, 0.014),
     "left_arm": (24, 0.006, 0.014), "right_arm": (-48, -0.016, 0.004), "head": (-8, -0.006, 0.016)},
    {"left_leg": (-14, -0.008, 0.004), "right_leg": (12, 0.004, 0.004), "torso": (0, 0.012, 0.008),
     "left_arm": (-22, -0.006, 0.008), "right_arm": (68, 0.022, -0.018), "head": (6, 0.010, 0.010)},
    {"left_leg": (-16, -0.010, 0.006), "right_leg": (14, 0.006, 0.006), "torso": (0, 0.016, 0.012),
     "left_arm": (-28, -0.008, 0.012), "right_arm": (88, 0.028, -0.012), "head": (8, 0.014, 0.014)},
    {"left_leg": (-12, -0.008, 0.004), "right_leg": (10, 0.004, 0.004), "torso": (0, 0.010, 0.010),
     "left_arm": (-18, -0.004, 0.010), "right_arm": (96, 0.024, 0.006), "head": (5, 0.008, 0.012)},
    {"left_leg": (-5, -0.003, 0.002), "right_leg": (5, 0.002, 0.002), "torso": (0, 0.004, 0.004),
     "left_arm": (-8, 0, 0.004), "right_arm": (36, 0.010, 0.004), "head": (2, 0.002, 0.005)},
    {"left_leg": (-2, 0, 0), "right_leg": (2, 0, 0), "torso": (0, 0, 0.002),
     "left_arm": (-3, 0, 0.002), "right_arm": (12, 0.003, 0.002), "head": (0, 0, 0.002)},
]

_DEFENSE_KEYFRAMES: list[dict[str, tuple[float, float, float]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-8, -0.004, 0.002), "right_leg": (8, 0.004, 0.002), "torso": (0, 0, 0.010),
     "left_arm": (28, 0.014, -0.010), "right_arm": (-28, -0.014, -0.010), "head": (-3, 0, 0.013)},
    {"left_leg": (-12, -0.006, 0.004), "right_leg": (12, 0.006, 0.004), "torso": (0, 0, 0.016),
     "left_arm": (42, 0.020, -0.018), "right_arm": (-42, -0.020, -0.018), "head": (-5, 0, 0.020)},
    {"left_leg": (-12, -0.006, 0.004), "right_leg": (12, 0.006, 0.004), "torso": (0, 0, 0.018),
     "left_arm": (46, 0.022, -0.018), "right_arm": (-46, -0.022, -0.018), "head": (-6, 0, 0.022)},
    {"left_leg": (-14, -0.007, 0.005), "right_leg": (14, 0.007, 0.005), "torso": (0, 0, 0.022),
     "left_arm": (48, 0.024, -0.016), "right_arm": (-48, -0.024, -0.016), "head": (-7, 0, 0.026)},
    {"left_leg": (-12, -0.006, 0.004), "right_leg": (12, 0.006, 0.004), "torso": (0, 0, 0.017),
     "left_arm": (42, 0.020, -0.018), "right_arm": (-42, -0.020, -0.018), "head": (-5, 0, 0.020)},
    {"left_leg": (-6, -0.003, 0.002), "right_leg": (6, 0.003, 0.002), "torso": (0, 0, 0.008),
     "left_arm": (20, 0.010, -0.008), "right_arm": (-20, -0.010, -0.008), "head": (-2, 0, 0.010)},
    {"left_leg": (-2, 0, 0), "right_leg": (2, 0, 0), "torso": (0, 0, 0.002),
     "left_arm": (6, 0.002, -0.002), "right_arm": (-6, -0.002, -0.002), "head": (0, 0, 0.003)},
]

_KEYFRAME_MODES = {
    "idle": _IDLE_KEYFRAMES,
    "jump": _JUMP_KEYFRAMES,
    "attack": _ATTACK_KEYFRAMES,
    "defense": _DEFENSE_KEYFRAMES,
}


def resolve_animation_prompt(prompt: str) -> dict[str, Any]:
    """Map a free-text Indonesian or English prompt to an animation mode and parameters."""
    cleaned = prompt.strip().lower()
    if not cleaned:
        raise ValueError("Prompt animasi tidak boleh kosong.")
    matched_mode: str | None = None
    for mode, keywords in _PROMPT_KEYWORDS.items():
        if any(word in cleaned for word in keywords):
            matched_mode = mode
            break
    if matched_mode is None:
        supported = ", ".join(MODES)
        raise ValueError(
            f"Belum mengenali gerakan dari prompt '{prompt}'. "
            f"Gunakan kata kunci untuk: {supported} "
            f"(misal: 'serang', 'lompat', 'jalan', 'bertahan', 'diam')."
        )
    fps = 8
    if any(word in cleaned for word in _FAST_WORDS):
        fps = 12
    elif any(word in cleaned for word in _SLOW_WORDS):
        fps = 6
    note = None
    if any(word in cleaned for word in _SIDE_WORDS):
        note = (
            "Referensi tunggal tampak depan menghasilkan animasi hadap depan; "
            "untuk walk/attack tampak samping kanan/kiri diperlukan aset referensi side-view."
        )
    return {"prompt": prompt, "mode": matched_mode, "fps": fps, "note": note}


def _find_two_leg_split(alpha: np.ndarray) -> tuple[int, int]:
    """Locate hip_y and leg_split_x by walking upward from the ankles to the crotch."""
    h, w = alpha.shape
    y_bottom = int(0.92 * h)
    y_top = int(0.48 * h)
    min_gap = max(3, int(0.025 * w))

    # Find a starting row near the ankles/shins that has two separated leg spans.
    anchor_y = None
    mid_xs: list[int] = []
    for y in range(y_bottom, int(0.68 * h), -1):
        xs = np.flatnonzero(alpha[y])
        if len(xs) < 4:
            continue
        diffs = np.diff(xs)
        big_gaps = np.flatnonzero(diffs > min_gap)
        if len(big_gaps) >= 1:
            best = min(big_gaps, key=lambda idx: abs((xs[idx] + xs[idx + 1]) / 2 - w / 2))
            gap_center = (xs[best] + xs[best + 1]) / 2
            if abs(gap_center - w / 2) < 0.25 * w:
                anchor_y = y
                mid_xs.append(int(gap_center))
                break

    if anchor_y is None:
        return int(0.74 * h), w // 2

    # Walk upward from anchor_y while the central gap between legs stays open.
    crotch_y = anchor_y
    for y in range(anchor_y - 1, y_top, -1):
        xs = np.flatnonzero(alpha[y])
        if len(xs) < 4:
            break
        diffs = np.diff(xs)
        big_gaps = np.flatnonzero(diffs > min_gap)
        central_gaps = [
            idx for idx in big_gaps
            if abs((xs[idx] + xs[idx + 1]) / 2 - w / 2) < 0.25 * w
        ]
        if not central_gaps:
            crotch_y = y + 1
            break
        best = min(central_gaps, key=lambda idx: abs((xs[idx] + xs[idx + 1]) / 2 - w / 2))
        mid_xs.append(int((xs[best] + xs[best + 1]) // 2))
        crotch_y = y

    hip_y = max(int(0.45 * h), crotch_y - int(0.02 * h))
    split_x = int(np.median(mid_xs)) if mid_xs else w // 2
    return hip_y, split_x


def _find_neck_y(alpha: np.ndarray, hip_y: int) -> int:
    """Locate the neck narrowing between head and shoulders."""
    h, _ = alpha.shape
    y_start = int(0.14 * h)
    y_end = max(y_start + 2, min(hip_y - int(0.16 * h), int(0.55 * h)))
    best_y, best_width = int(0.28 * h), 10**9
    for y in range(y_start, y_end):
        xs = np.flatnonzero(alpha[y])
        if len(xs) == 0:
            continue
        width = int(xs[-1] - xs[0] + 1)
        if width < best_width:
            best_width = width
            best_y = y
    return best_y


def auto_rig_from_sprite(sprite: Image.Image) -> dict[str, Any]:
    """Estimate body-part masks and pivots from an RGBA character silhouette."""
    rgba = sprite.convert("RGBA")
    alpha = np.array(rgba.getchannel("A")) > 0
    h, w = alpha.shape
    if not alpha.any():
        raise ValueError("Sprite tidak memiliki piksel terlihat.")

    hip_y, split_x = _find_two_leg_split(alpha)
    neck_y = _find_neck_y(alpha, hip_y)
    shoulder_y = min(hip_y - 4, neck_y + max(2, int(0.04 * h)))

    torso_slice = alpha[shoulder_y:hip_y]
    txs = np.flatnonzero(torso_slice.any(axis=0))
    if len(txs):
        t_left, t_right = int(txs[0]), int(txs[-1])
    else:
        t_left, t_right = 0, w - 1
    t_width = max(8, t_right - t_left + 1)
    left_arm_x = t_left + int(0.24 * t_width)
    right_arm_x = t_right - int(0.24 * t_width)
    neck_cx = split_x

    # Sample a dark interior color for joint underpaint so seams blend naturally.
    rgb = np.array(rgba.convert("RGB"))
    visible_rgb = rgb[alpha]
    luma = visible_rgb.mean(axis=1)
    dark_pixels = visible_rgb[luma <= np.percentile(luma, 20)]
    underpaint = (
        [int(c) for c in np.median(dark_pixels, axis=0)] + [255]
        if len(dark_pixels)
        else [44, 20, 22, 255]
    )

    masks = {
        "head": [[0, 0], [w, 0], [w, neck_y], [0, neck_y]],
        "left_arm": [[0, shoulder_y], [left_arm_x, shoulder_y],
                     [left_arm_x, hip_y], [0, hip_y]],
        "right_arm": [[right_arm_x, shoulder_y], [w, shoulder_y],
                      [w, hip_y], [right_arm_x, hip_y]],
        "left_leg": [[0, hip_y], [split_x, hip_y], [split_x, h], [0, h]],
        "right_leg": [[split_x, hip_y], [w, hip_y], [w, h], [split_x, h]],
    }
    pivots = {
        "head": [neck_cx, neck_y],
        "left_arm": [left_arm_x, shoulder_y + int(0.04 * h)],
        "right_arm": [right_arm_x, shoulder_y + int(0.04 * h)],
        "left_leg": [max(0, (t_left + split_x) // 2), hip_y + int(0.02 * h)],
        "right_leg": [min(w - 1, (split_x + t_right) // 2), hip_y + int(0.02 * h)],
    }
    pad_band = max(4, int(0.05 * h))
    underpaint_boxes = [
        [max(0, neck_cx - int(0.16 * t_width)), max(0, neck_y - pad_band),
         min(w, neck_cx + int(0.16 * t_width)), min(h, neck_y + pad_band)],
        [max(0, left_arm_x - pad_band), shoulder_y,
         min(w, left_arm_x + pad_band), hip_y],
        [max(0, right_arm_x - pad_band), shoulder_y,
         min(w, right_arm_x + pad_band), hip_y],
        [t_left, max(0, hip_y - pad_band // 2),
         t_right, min(h, hip_y + pad_band)],
    ]
    return {
        "expected_size": [w, h],
        "masks": masks,
        "pivots": pivots,
        "underpaint_boxes": underpaint_boxes,
        "underpaint_rgba": underpaint,
    }


def partition(sprite: Image.Image, rig: dict[str, Any]) -> dict[str, Image.Image]:
    """Split cutout RGBA sprite into non-overlapping body-part layers."""
    expected = tuple(rig["expected_size"])
    if sprite.size != expected:
        raise ValueError(f"Rig masks expect {expected[0]}x{expected[1]}, got {sprite.size}")
    remaining = sprite.getchannel("A")
    parts = {}
    for name, raw_poly in rig["masks"].items():
        polygon = [tuple(p) for p in raw_poly]
        region = Image.new("L", sprite.size, 0)
        ImageDraw.Draw(region).polygon(polygon, fill=255)
        selected = ImageChops.multiply(remaining, region)
        remaining = ImageChops.subtract(remaining, selected)
        part = sprite.copy()
        part.putalpha(selected)
        parts[name] = part
    torso = sprite.copy()
    torso.putalpha(remaining)
    parts["torso"] = torso
    return parts


def pose_at(index: int, mode: str, sprite_height: int) -> dict[str, tuple[float, int, int]]:
    """Return per-part (angle_deg, dx_px, dy_px) scaled to sprite_height."""
    if mode == "walk":
        phase = 2 * math.pi * index / 8
        swing = math.sin(phase)
        bob = round(0.005 * sprite_height * (1 - math.cos(2 * phase)) / 2)
        left_lift = round(-0.010 * sprite_height * max(0.0, swing))
        right_lift = round(-0.010 * sprite_height * max(0.0, -swing))
        return {
            "left_leg": (-9 * swing, 0, bob + left_lift),
            "right_leg": (9 * swing, 0, bob + right_lift),
            "torso": (0.0, 0, bob),
            "left_arm": (-11 * swing, 0, bob),
            "right_arm": (11 * swing, 0, bob),
            "head": (2.5 * swing, round(0.002 * sprite_height * swing),
                     bob - round(0.002 * sprite_height * abs(swing))),
        }
    if mode in _KEYFRAME_MODES:
        raw = _KEYFRAME_MODES[mode][index % len(_KEYFRAME_MODES[mode])]
        return {
            part: (ang, round(dx_n * sprite_height), round(dy_n * sprite_height))
            for part, (ang, dx_n, dy_n) in raw.items()
        }
    raise ValueError(f"Unsupported mode: {mode}")


def _position_part(part: Image.Image, name: str, size: tuple[int, int], pad: int,
                   angle: float, dx: int, dy: int, pivots: dict[str, Any]) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    layer.paste(part, (pad, pad))
    if angle:
        pivot = pivots[name]
        layer = layer.rotate(angle, center=(pivot[0] + pad, pivot[1] + pad),
                             resample=Image.Resampling.NEAREST)
    if dx or dy:
        moved = Image.new("RGBA", size, (0, 0, 0, 0))
        moved.paste(layer, (dx, dy))
        layer = moved
    return layer


def _fx_overlay(mode: str, index: int, size: tuple[int, int],
                sprite_size: tuple[int, int], pad: int) -> Image.Image | None:
    w, h = sprite_size
    block = max(4, round(h / 42))
    if mode == "attack" and index in (3, 4, 5):
        fx = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(fx)
        ox, oy = pad + int(w * 0.50), pad + int(h * 0.40)
        if index == 3:
            blocks = [(14, 0, "#fff8d6"), (15, 0, "#ffd447"), (15, 1, "#fff8d6"),
                      (16, 1, "#ffd447"), (16, 2, "#fff8d6"), (16, 3, "#ff9f1c"),
                      (15, 4, "#ff9f1c"), (14, 5, "#ff7b00")]
        elif index == 4:
            blocks = [(12, -1, "#fff8d6"), (13, -1, "#fff8d6"), (14, 0, "#ffffff"),
                      (15, 0, "#fff8d6"), (16, 1, "#ffffff"), (16, 2, "#ffd447"),
                      (17, 2, "#ffffff"), (17, 3, "#fff8d6"), (17, 4, "#ffd447"),
                      (16, 5, "#fff8d6"), (15, 6, "#ffd447"), (14, 7, "#ff9f1c"),
                      (13, 7, "#ff9f1c"), (12, 8, "#ff7b00"), (11, 8, "#ff7b00"),
                      (10, 8, "#d9480f")]
        else:
            blocks = [(12, 7, "#ffd447"), (11, 8, "#ff9f1c"), (10, 8, "#ff7b00"),
                      (9, 8, "#d9480f"), (13, 6, "#ff9f1c")]
        for gx, gy, color in blocks:
            x0, y0 = ox + gx * block, oy + gy * block
            draw.rectangle((x0, y0, x0 + block - 1, y0 + block - 1), fill=color)
        return fx
    if mode == "defense" and index == 4:
        fx = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(fx)
        ox, oy = pad + int(w * 0.46), pad + int(h * 0.55)
        for gx, gy, color in ((0, 2, "#a5f3fc"), (1, 1, "#e0f2fe"), (2, 1, "#ffffff"),
                              (3, 2, "#a5f3fc"), (1, 3, "#38bdf8"), (2, 3, "#e0f2fe")):
            x0, y0 = ox + gx * block, oy + gy * block
            draw.rectangle((x0, y0, x0 + block - 1, y0 + block - 1), fill=color)
        return fx
    return None


def generate_animation(sprite: Image.Image, output_dir: Path, mode: str, *,
                       rig: dict[str, Any] | None = None, fps: int = 8,
                       prompt: str | None = None, note: str | None = None,
                       source_label: str = "") -> dict[str, Any]:
    """Auto-rig if needed and render 8 RGBA frames, preview.gif, contact_sheet.png, and manifest."""
    active_rig = rig or auto_rig_from_sprite(sprite)
    parts = partition(sprite, active_rig)
    pad = max(24, round(max(sprite.size) * 0.11))
    size = (sprite.width + pad * 2, sprite.height + pad * 2)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "rig.json").write_text(json.dumps(active_rig, indent=2) + "\n", encoding="utf-8")

    source_alpha = Image.new("L", size, 0)
    source_alpha.paste(sprite.getchannel("A"), (pad, pad))
    under_color = tuple(active_rig.get("underpaint_rgba", (44, 20, 22, 255)))

    frames: list[Image.Image] = []
    transforms_log: list[dict[str, dict[str, float | int]]] = []
    for index in range(8):
        frame = Image.new("RGBA", size, (0, 0, 0, 0))
        under = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(under)
        for box in active_rig["underpaint_boxes"]:
            draw.rectangle(tuple(v + pad for v in box), fill=under_color)
        under.putalpha(ImageChops.multiply(under.getchannel("A"), source_alpha))
        frame.alpha_composite(under)

        pose = pose_at(index, mode, sprite.height)
        transforms_log.append({
            name: {"rotation_degrees": round(vals[0], 3), "dx": vals[1], "dy": vals[2]}
            for name, vals in pose.items()
        })
        for name in ("left_leg", "right_leg", "torso", "left_arm", "right_arm", "head"):
            ang, dx, dy = pose[name]
            frame.alpha_composite(_position_part(
                parts[name], name, size, pad, ang, dx, dy, active_rig["pivots"]
            ))
        fx = _fx_overlay(mode, index, size, sprite.size, pad)
        if fx is not None:
            frame.alpha_composite(fx)
        frame.save(output_dir / f"frame_{index:02}.png")
        frames.append(frame)

    cell_h = 369
    cell_w = max(120, round(cell_h * size[0] / size[1]))
    previews = []
    for frame in frames:
        backdrop = Image.new("RGB", size, "#f1f3f5")
        backdrop.paste(frame, mask=frame.getchannel("A"))
        previews.append(backdrop.resize((cell_w, cell_h), Image.Resampling.NEAREST))
    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=round(1000 / fps), loop=0)

    sheet = Image.new("RGB", (cell_w * 4, (cell_h + 28) * 2), "white")
    draw = ImageDraw.Draw(sheet)
    for index, preview in enumerate(previews):
        x, y = (index % 4) * cell_w, (index // 4) * (cell_h + 28)
        draw.text((x + 8, y + 7), f"{mode} #{index + 1}", fill="#24292f")
        sheet.paste(preview, (x, y + 28))
    sheet_path = output_dir / "contact_sheet.png"
    sheet.save(sheet_path)

    manifest = {
        "source": source_label,
        "prompt": prompt,
        "mode": mode,
        "fps": fps,
        "frame_count": len(frames),
        "pad": pad,
        "layers": list(parts),
        "frame_transforms": transforms_log,
        "note": note,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"output_dir": str(output_dir), "contact_sheet": str(sheet_path), "manifest": manifest}
