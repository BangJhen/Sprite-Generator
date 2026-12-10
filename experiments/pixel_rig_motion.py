"""Articulated 2D pixel-art sprite rig from one reference image.

Partitions the cutout into head, torso, arms, and legs using a reviewable
rig definition (JSON-serializable masks and pivots), then renders nearest-neighbor
articulated animations for idle, walk, jump, attack, and defense.
No generative model is used; this cannot synthesize a genuine side view.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw

from sprite_generator.extraction import extract_character


ROOT = Path(__file__).resolve().parents[1]
PAD = 110
FPS = 8
MODES = ("idle", "walk", "jump", "attack", "defense")

DEFAULT_RIG: dict[str, Any] = {
    "expected_size": [666, 1010],
    "masks": {
        "head": [[0, 0], [666, 0], [666, 375], [545, 375], [545, 495],
                 [220, 495], [0, 500]],
        "left_arm": [[167, 573], [240, 570], [283, 616], [265, 695],
                     [257, 753], [205, 790], [119, 785], [105, 695]],
        "right_arm": [[494, 574], [555, 579], [595, 618], [661, 648],
                      [665, 770], [608, 790], [513, 787], [490, 716]],
        "left_leg": [[170, 788], [364, 788], [364, 1010], [125, 1010],
                     [125, 943], [170, 890]],
        "right_leg": [[365, 788], [567, 788], [635, 940], [665, 1010],
                      [365, 1010]],
    },
    "pivots": {
        "head": [356, 478],
        "left_arm": [227, 591],
        "right_arm": [528, 592],
        "left_leg": [282, 803],
        "right_leg": [469, 803],
    },
    "underpaint_boxes": [
        [240, 445, 480, 565],
        [115, 560, 265, 815],
        [490, 560, 585, 725],
        [215, 775, 345, 860],
        [410, 775, 545, 860],
    ],
}

MASKS = {k: [tuple(p) for p in v] for k, v in DEFAULT_RIG["masks"].items()}
PIVOTS = {k: tuple(v) for k, v in DEFAULT_RIG["pivots"].items()}

# Keyframe tables: list of 8 dicts mapping part -> (angle_deg, dx, dy)
_IDLE_KEYFRAMES: list[dict[str, tuple[float, int, int]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 4),
     "left_arm": (-3, 0, 5), "right_arm": (3, 0, 5), "head": (1, 0, 6)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 9),
     "left_arm": (-6, -2, 10), "right_arm": (6, 2, 10), "head": (1.5, 0, 12)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 11),
     "left_arm": (-7, -2, 12), "right_arm": (7, 2, 12), "head": (1.5, 0, 14)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 8),
     "left_arm": (-5, -1, 9), "right_arm": (5, 1, 9), "head": (0, 0, 10)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 4),
     "left_arm": (-2, 0, 4), "right_arm": (2, 0, 4), "head": (-1, 0, 5)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 1),
     "left_arm": (-1, 0, 1), "right_arm": (1, 0, 1), "head": (-1, 0, 2)},
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (1, 0, 0), "right_arm": (-1, 0, 0), "head": (0, 0, 1)},
]

_JUMP_KEYFRAMES: list[dict[str, tuple[float, int, int]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-12, -4, 4), "right_leg": (12, 4, 4), "torso": (0, 0, 18),
     "left_arm": (22, 6, 18), "right_arm": (-22, -6, 18), "head": (-4, 0, 22)},
    {"left_leg": (6, 0, -20), "right_leg": (-6, 0, -20), "torso": (0, 0, -24),
     "left_arm": (-35, -4, -26), "right_arm": (35, 4, -26), "head": (3, 0, -26)},
    {"left_leg": (18, -6, -58), "right_leg": (-18, 6, -58), "torso": (0, 0, -55),
     "left_arm": (-48, -6, -58), "right_arm": (48, 6, -58), "head": (4, 0, -58)},
    {"left_leg": (22, -8, -74), "right_leg": (-22, 8, -74), "torso": (0, 0, -68),
     "left_arm": (-55, -8, -70), "right_arm": (55, 8, -70), "head": (0, 0, -72)},
    {"left_leg": (10, -4, -40), "right_leg": (-10, 4, -40), "torso": (0, 0, -38),
     "left_arm": (-28, -4, -40), "right_arm": (28, 4, -40), "head": (-2, 0, -40)},
    {"left_leg": (-14, -5, 6), "right_leg": (14, 5, 6), "torso": (0, 0, 22),
     "left_arm": (-24, -4, 22), "right_arm": (24, 4, 22), "head": (-5, 0, 26)},
    {"left_leg": (-4, -1, 2), "right_leg": (4, 1, 2), "torso": (0, 0, 6),
     "left_arm": (-8, 0, 6), "right_arm": (8, 0, 6), "head": (-1, 0, 8)},
]

_ATTACK_KEYFRAMES: list[dict[str, tuple[float, int, int]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-8, -4, 4), "right_leg": (10, 6, 2), "torso": (0, -4, 10),
     "left_arm": (18, 4, 10), "right_arm": (-32, -10, 8), "head": (-6, -4, 12)},
    {"left_leg": (-12, -6, 6), "right_leg": (14, 8, 4), "torso": (0, -8, 14),
     "left_arm": (24, 6, 14), "right_arm": (-48, -16, 4), "head": (-8, -6, 16)},
    {"left_leg": (-14, -8, 4), "right_leg": (12, 4, 4), "torso": (0, 12, 8),
     "left_arm": (-22, -6, 8), "right_arm": (68, 22, -18), "head": (6, 10, 10)},
    {"left_leg": (-16, -10, 6), "right_leg": (14, 6, 6), "torso": (0, 16, 12),
     "left_arm": (-28, -8, 12), "right_arm": (88, 28, -12), "head": (8, 14, 14)},
    {"left_leg": (-12, -8, 4), "right_leg": (10, 4, 4), "torso": (0, 10, 10),
     "left_arm": (-18, -4, 10), "right_arm": (96, 24, 6), "head": (5, 8, 12)},
    {"left_leg": (-5, -3, 2), "right_leg": (5, 2, 2), "torso": (0, 4, 4),
     "left_arm": (-8, 0, 4), "right_arm": (36, 10, 4), "head": (2, 2, 5)},
    {"left_leg": (-2, 0, 0), "right_leg": (2, 0, 0), "torso": (0, 0, 2),
     "left_arm": (-3, 0, 2), "right_arm": (12, 3, 2), "head": (0, 0, 2)},
]

_DEFENSE_KEYFRAMES: list[dict[str, tuple[float, int, int]]] = [
    {"left_leg": (0, 0, 0), "right_leg": (0, 0, 0), "torso": (0, 0, 0),
     "left_arm": (0, 0, 0), "right_arm": (0, 0, 0), "head": (0, 0, 0)},
    {"left_leg": (-8, -4, 2), "right_leg": (8, 4, 2), "torso": (0, 0, 10),
     "left_arm": (28, 14, -10), "right_arm": (-28, -14, -10), "head": (-3, 0, 13)},
    {"left_leg": (-12, -6, 4), "right_leg": (12, 6, 4), "torso": (0, 0, 16),
     "left_arm": (42, 20, -18), "right_arm": (-42, -20, -18), "head": (-5, 0, 20)},
    {"left_leg": (-12, -6, 4), "right_leg": (12, 6, 4), "torso": (0, 0, 18),
     "left_arm": (46, 22, -18), "right_arm": (-46, -22, -18), "head": (-6, 0, 22)},
    {"left_leg": (-14, -7, 5), "right_leg": (14, 7, 5), "torso": (0, 0, 22),
     "left_arm": (48, 24, -16), "right_arm": (-48, -24, -16), "head": (-7, 0, 26)},
    {"left_leg": (-12, -6, 4), "right_leg": (12, 6, 4), "torso": (0, 0, 17),
     "left_arm": (42, 20, -18), "right_arm": (-42, -20, -18), "head": (-5, 0, 20)},
    {"left_leg": (-6, -3, 2), "right_leg": (6, 3, 2), "torso": (0, 0, 8),
     "left_arm": (20, 10, -8), "right_arm": (-20, -10, -8), "head": (-2, 0, 10)},
    {"left_leg": (-2, 0, 0), "right_leg": (2, 0, 0), "torso": (0, 0, 2),
     "left_arm": (6, 2, -2), "right_arm": (-6, -2, -2), "head": (0, 0, 3)},
]

_KEYFRAME_MODES = {
    "idle": _IDLE_KEYFRAMES,
    "jump": _JUMP_KEYFRAMES,
    "attack": _ATTACK_KEYFRAMES,
    "defense": _DEFENSE_KEYFRAMES,
}


def load_rig(path: Path | None) -> dict[str, Any]:
    """Load rig manifest from JSON or return DEFAULT_RIG."""
    if path is None:
        return DEFAULT_RIG
    return json.loads(path.read_text(encoding="utf-8"))


def partition(sprite: Image.Image, rig: dict[str, Any] = DEFAULT_RIG) -> dict[str, Image.Image]:
    """Split cutout RGBA sprite into non-overlapping body-part layers."""
    expected = tuple(rig["expected_size"])
    if sprite.size != expected:
        raise ValueError(f"Rig masks expect a {expected[0]}x{expected[1]} cutout, got {sprite.size}")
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
    union = Image.new("L", sprite.size, 0)
    for part in parts.values():
        union = ImageChops.add(union, part.getchannel("A"))
    if ImageChops.difference(union, sprite.getchannel("A")).getbbox():
        raise AssertionError("Rig masks lost or duplicated pixels")
    return parts


def position_part(part: Image.Image, name: str, size: tuple[int, int],
                  *, angle: float = 0.0, dx: int = 0, dy: int = 0,
                  pivots: dict[str, Any] = PIVOTS) -> Image.Image:
    """Rotate a part around its pivot using nearest-neighbor and translate."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    layer.paste(part, (PAD, PAD))
    if angle:
        pivot = pivots[name]
        layer = layer.rotate(angle, center=(pivot[0] + PAD, pivot[1] + PAD),
                             resample=Image.Resampling.NEAREST)
    if dx or dy:
        moved = Image.new("RGBA", size, (0, 0, 0, 0))
        moved.paste(layer, (dx, dy))
        layer = moved
    return layer


def pose_at(index: int, mode: str = "walk") -> dict[str, tuple[float, int, int]]:
    """Return per-part (angle_deg, dx, dy) for a given frame index and mode."""
    if mode == "walk":
        phase = 2 * math.pi * index / 8
        swing = math.sin(phase)
        bob = round(5 * (1 - math.cos(2 * phase)) / 2)
        left_lift = round(-10 * max(0, swing))
        right_lift = round(-10 * max(0, -swing))
        return {
            "left_leg": (-9 * swing, 0, bob + left_lift),
            "right_leg": (9 * swing, 0, bob + right_lift),
            "torso": (0, 0, bob),
            "left_arm": (-11 * swing, 0, bob),
            "right_arm": (11 * swing, 0, bob),
            "head": (2.5 * swing, round(2 * swing), bob - round(2 * abs(swing))),
        }
    if mode in _KEYFRAME_MODES:
        return _KEYFRAME_MODES[mode][index % len(_KEYFRAME_MODES[mode])]
    raise ValueError(f"Unsupported mode: {mode}")


def _draw_pixel_blocks(draw: ImageDraw.ImageDraw, blocks: list[tuple[int, int, str]],
                       origin: tuple[int, int], block_px: int = 24) -> None:
    ox, oy = origin
    for gx, gy, color in blocks:
        x0, y0 = ox + gx * block_px, oy + gy * block_px
        draw.rectangle((x0, y0, x0 + block_px - 1, y0 + block_px - 1), fill=color)


def _fx_overlay(mode: str, index: int, size: tuple[int, int]) -> Image.Image | None:
    """Draw crisp pixel-art action effects (slash arc for attack, guard glint for defense)."""
    if mode == "attack" and index in (3, 4, 5):
        fx = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(fx)
        origin = (PAD + 320, PAD + 410)
        if index == 3:
            blocks = [
                (14, 0, "#fff8d6"), (15, 0, "#ffd447"), (15, 1, "#fff8d6"),
                (16, 1, "#ffd447"), (16, 2, "#fff8d6"), (16, 3, "#ff9f1c"),
                (15, 4, "#ff9f1c"), (14, 5, "#ff7b00"),
            ]
        elif index == 4:
            blocks = [
                (12, -1, "#fff8d6"), (13, -1, "#fff8d6"), (14, 0, "#ffffff"),
                (15, 0, "#fff8d6"), (16, 1, "#ffffff"), (16, 2, "#ffd447"),
                (17, 2, "#ffffff"), (17, 3, "#fff8d6"), (17, 4, "#ffd447"),
                (16, 5, "#fff8d6"), (15, 6, "#ffd447"), (14, 7, "#ff9f1c"),
                (13, 7, "#ff9f1c"), (12, 8, "#ff7b00"), (11, 8, "#ff7b00"),
                (10, 8, "#d9480f"),
            ]
        else:
            blocks = [
                (12, 7, "#ffd447"), (11, 8, "#ff9f1c"), (10, 8, "#ff7b00"),
                (9, 8, "#d9480f"), (13, 6, "#ff9f1c"),
            ]
        _draw_pixel_blocks(draw, blocks, origin, block_px=24)
        return fx
    if mode == "defense" and index == 4:
        fx = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(fx)
        blocks = [
            (0, 2, "#a5f3fc"), (1, 1, "#e0f2fe"), (2, 1, "#ffffff"),
            (3, 2, "#a5f3fc"), (1, 3, "#38bdf8"), (2, 3, "#e0f2fe"),
        ]
        _draw_pixel_blocks(draw, blocks, (PAD + 310, PAD + 560), block_px=22)
        return fx
    return None


def frame_at(parts: dict[str, Image.Image], index: int, size: tuple[int, int],
             mode: str = "walk", rig: dict[str, Any] = DEFAULT_RIG) -> Image.Image:
    """Composite one articulated RGBA frame for the given mode and frame index."""
    frame = Image.new("RGBA", size, (0, 0, 0, 0))
    under = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(under)
    for box in rig["underpaint_boxes"]:
        draw.rectangle(tuple(v + PAD for v in box), fill=(44, 20, 22, 255))
    source_alpha = Image.new("L", size, 0)
    for part in parts.values():
        padded = Image.new("L", size, 0)
        padded.paste(part.getchannel("A"), (PAD, PAD))
        source_alpha = ImageChops.add(source_alpha, padded)
    under.putalpha(ImageChops.multiply(under.getchannel("A"), source_alpha))
    frame.alpha_composite(under)
    transforms = pose_at(index, mode=mode)
    # Render order: legs -> torso -> left_arm -> right_arm -> head
    for name in ("left_leg", "right_leg", "torso", "left_arm", "right_arm", "head"):
        angle, dx, dy = transforms[name]
        frame.alpha_composite(position_part(
            parts[name], name, size, angle=angle, dx=dx, dy=dy, pivots=rig["pivots"]
        ))
    fx = _fx_overlay(mode, index, size)
    if fx is not None:
        frame.alpha_composite(fx)
    return frame


def generate_mode(sprite: Image.Image, output_dir: Path, mode: str,
                  rig: dict[str, Any] = DEFAULT_RIG, source_label: str = "") -> Path:
    """Generate 8 PNG frames, preview.gif, contact_sheet.png, and manifest.json for one mode."""
    output_dir.mkdir(parents=True, exist_ok=True)
    parts = partition(sprite, rig=rig)
    for name, part in parts.items():
        part.save(output_dir / f"layer_{name}.png")
    (output_dir / "rig_definition.json").write_text(
        json.dumps(rig, indent=2) + "\n", encoding="utf-8"
    )
    size = (sprite.width + PAD * 2, sprite.height + PAD * 2)
    frames = [frame_at(parts, index, size, mode=mode, rig=rig) for index in range(8)]
    for index, frame in enumerate(frames):
        frame.save(output_dir / f"frame_{index:02}.png")
    previews = []
    for frame in frames:
        backdrop = Image.new("RGB", size, "#f1f3f5")
        backdrop.paste(frame, mask=frame.getchannel("A"))
        previews.append(backdrop.resize((266, 369), Image.Resampling.NEAREST))
    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=round(1000 / FPS), loop=0)
    sheet = Image.new("RGB", (266 * 4, 397 * 2), "white")
    draw = ImageDraw.Draw(sheet)
    for index, preview in enumerate(previews):
        x, y = (index % 4) * 266, (index // 4) * 397
        draw.text((x + 8, y + 7), f"{mode} #{index + 1}", fill="#24292f")
        sheet.paste(preview, (x, y + 28))
    sheet_path = output_dir / "contact_sheet.png"
    sheet.save(sheet_path)
    (output_dir / "manifest.json").write_text(json.dumps({
        "source": source_label,
        "animation": f"front_{mode}",
        "mode": mode,
        "method": "rig_part_masks_and_nearest_neighbor_rotation",
        "fps": FPS,
        "frame_count": len(frames),
        "layers": list(parts),
        "frame_transforms": [
            {name: {"rotation_degrees": round(values[0], 3), "dx": values[1], "dy": values[2]}
             for name, values in pose_at(index, mode=mode).items()}
            for index in range(len(frames))
        ],
        "limitation": "Single front reference; hidden pixels are approximated with dark underpaint.",
    }, indent=2) + "\n", encoding="utf-8")
    return sheet_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "assets/pixel_character_reference.png")
    parser.add_argument("--output", type=Path, default=ROOT / "output/pixel_character")
    parser.add_argument("--mode", choices=(*MODES, "all"), default="walk")
    parser.add_argument("--rig", type=Path, default=None, help="Optional JSON rig definition")
    args = parser.parse_args()

    rig = load_rig(args.rig)
    sprite = extract_character(Image.open(args.input), method="flat", tolerance=20).cropped
    selected_modes = MODES if args.mode == "all" else (args.mode,)
    for mode in selected_modes:
        target = args.output / f"rig_{mode}_front" if args.mode == "all" else args.output
        sheet = generate_mode(sprite, target, mode=mode, rig=rig, source_label=str(args.input))
        print(f"[{mode}] {sheet}")


if __name__ == "__main__":
    main()
