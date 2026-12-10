"""Concrete demo of Pendekatan 1: Hierarchical 2D Skeletal Rigging over whole layers.

Generates a layered side-view pixel-art adventurer (with rounded overlapping joints)
in assets/side_adventurer_layered/ and renders walk, attack, and MLD crouch_jump.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.skeletal import (
    mld_to_side_skeletal_poses,
    render_skeletal_sequence,
)


ROOT = Path(__file__).resolve().parents[1]
OUTLINE = (28, 16, 18, 255)


def _save_part(out_dir: Path, name: str, size: tuple[int, int], draw_fn) -> None:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im))
    im.save(out_dir / f"{name}.png")


def build_layered_side_adventurer(out_dir: Path) -> dict:
    """Create 12 whole, overlapping pixel-art layers and skeleton.json."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Head (facing right, with goggles, spiky dark hair, skin face, eye)
    def draw_head(d: ImageDraw.ImageDraw) -> None:
        d.rectangle((3, 2, 14, 13), fill=OUTLINE)
        d.rectangle((2, 4, 15, 11), fill=OUTLINE)
        # Hair spikes
        d.rectangle((4, 1, 10, 3), fill=(42, 38, 52, 255))
        d.rectangle((1, 4, 4, 8), fill=(42, 38, 52, 255))
        d.rectangle((4, 3, 13, 8), fill=(52, 46, 64, 255))
        # Goggles strap + blue lens
        d.rectangle((4, 5, 10, 7), fill=(140, 88, 50, 255))
        d.rectangle((10, 4, 15, 7), fill=(72, 148, 210, 255))
        d.point((11, 5), fill=(190, 235, 255, 255))
        # Face + eye
        d.rectangle((7, 8, 14, 12), fill=(246, 204, 164, 255))
        d.rectangle((11, 9, 12, 10), fill=(30, 24, 30, 255))
        d.rectangle((6, 12, 13, 13), fill=OUTLINE)

    _save_part(out_dir, "head", (17, 15), draw_head)

    # 2. Torso (blue vest, brown belt, red scarf collar)
    def draw_torso(d: ImageDraw.ImageDraw) -> None:
        d.rectangle((1, 0, 9, 11), fill=OUTLINE)
        d.rectangle((2, 1, 8, 9), fill=(46, 86, 150, 255))
        # Red scarf collar at top
        d.rectangle((1, 0, 9, 2), fill=(198, 48, 48, 255))
        # Brown belt + gold buckle
        d.rectangle((2, 8, 8, 9), fill=(120, 72, 42, 255))
        d.rectangle((6, 8, 7, 9), fill=(235, 198, 74, 255))
        # Pelvis rounded bottom
        d.rectangle((2, 10, 8, 11), fill=(48, 54, 78, 255))

    _save_part(out_dir, "torso", (11, 13), draw_torso)

    # 3. Backpack
    def draw_backpack(d: ImageDraw.ImageDraw) -> None:
        d.rectangle((0, 1, 6, 10), fill=OUTLINE)
        d.rectangle((1, 2, 5, 9), fill=(146, 94, 54, 255))
        d.rectangle((1, 0, 5, 2), fill=(186, 144, 96, 255))  # bedroll
        d.rectangle((2, 5, 4, 6), fill=(198, 154, 92, 255))

    _save_part(out_dir, "backpack", (7, 11), draw_backpack)

    # 4. Scarf tail
    def draw_scarf_tail(d: ImageDraw.ImageDraw) -> None:
        d.rectangle((0, 0, 6, 3), fill=OUTLINE)
        d.rectangle((1, 1, 5, 2), fill=(214, 54, 54, 255))
        d.point((0, 2), fill=(164, 36, 36, 255))

    _save_part(out_dir, "scarf_tail", (7, 4), draw_scarf_tail)

    # 5-8. 2-segment Arms (rounded joint caps at pivot so bending never gaps!)
    def make_upper_arm(color: tuple[int, int, int, int]):
        def _draw(d: ImageDraw.ImageDraw) -> None:
            d.ellipse((0, 0, 4, 4), fill=OUTLINE)
            d.rectangle((0, 2, 4, 6), fill=OUTLINE)
            d.rectangle((1, 1, 3, 5), fill=color)
        return _draw

    def make_forearm(sleeve: tuple[int, int, int, int], glove: tuple[int, int, int, int]):
        def _draw(d: ImageDraw.ImageDraw) -> None:
            d.ellipse((0, 0, 4, 4), fill=OUTLINE)
            d.rectangle((0, 2, 4, 7), fill=OUTLINE)
            d.rectangle((1, 1, 3, 4), fill=sleeve)
            d.rectangle((1, 5, 3, 6), fill=glove)
        return _draw

    _save_part(out_dir, "front_upper_arm", (5, 7), make_upper_arm((232, 224, 212, 255)))
    _save_part(out_dir, "front_forearm", (5, 8), make_forearm((244, 200, 160, 255), (140, 82, 46, 255)))
    _save_part(out_dir, "back_upper_arm", (5, 7), make_upper_arm((180, 172, 162, 255)))
    _save_part(out_dir, "back_forearm", (5, 8), make_forearm((198, 158, 124, 255), (105, 60, 34, 255)))

    # 9-12. 2-segment Legs (thigh + calf/boot with rounded knee/hip overlap)
    def make_thigh(color: tuple[int, int, int, int]):
        def _draw(d: ImageDraw.ImageDraw) -> None:
            d.ellipse((0, 0, 5, 4), fill=OUTLINE)
            d.rectangle((0, 2, 5, 7), fill=OUTLINE)
            d.rectangle((1, 1, 4, 6), fill=color)
        return _draw

    def make_calf(pants: tuple[int, int, int, int], boot: tuple[int, int, int, int]):
        def _draw(d: ImageDraw.ImageDraw) -> None:
            d.ellipse((0, 0, 5, 4), fill=OUTLINE)
            d.rectangle((0, 2, 5, 8), fill=OUTLINE)
            d.rectangle((0, 6, 7, 8), fill=OUTLINE)  # boot toe pointing right
            d.rectangle((1, 1, 4, 3), fill=pants)
            d.rectangle((1, 4, 4, 7), fill=boot)
            d.rectangle((4, 7, 6, 7), fill=boot)
        return _draw

    _save_part(out_dir, "front_thigh", (6, 8), make_thigh((58, 66, 94, 255)))
    _save_part(out_dir, "front_calf", (8, 9), make_calf((58, 66, 94, 255), (138, 82, 46, 255)))
    _save_part(out_dir, "back_thigh", (6, 8), make_thigh((42, 48, 70, 255)))
    _save_part(out_dir, "back_calf", (8, 9), make_calf((42, 48, 70, 255), (102, 58, 32, 255)))

    skeleton = {
        "canvas_size": [34, 44],
        "pad": 12,
        "bones": {
            "torso": {"file": "torso.png", "parent": None, "anchor": [17, 25], "pivot": [5, 10], "z": 5},
            "backpack": {"file": "backpack.png", "parent": "torso", "offset_from_parent": [-5, -5], "pivot": [5, 5], "z": 3},
            "scarf_tail": {"file": "scarf_tail.png", "parent": "torso", "offset_from_parent": [-3, -9], "pivot": [6, 1], "z": 7},
            "head": {"file": "head.png", "parent": "torso", "offset_from_parent": [0, -10], "pivot": [8, 13], "z": 6},
            "back_upper_arm": {"file": "back_upper_arm.png", "parent": "torso", "offset_from_parent": [2, -8], "pivot": [2, 2], "z": 1},
            "back_forearm": {"file": "back_forearm.png", "parent": "back_upper_arm", "offset_from_parent": [0, 4], "pivot": [2, 2], "z": 2},
            "front_upper_arm": {"file": "front_upper_arm.png", "parent": "torso", "offset_from_parent": [-1, -8], "pivot": [2, 2], "z": 8},
            "front_forearm": {"file": "front_forearm.png", "parent": "front_upper_arm", "offset_from_parent": [0, 4], "pivot": [2, 2], "z": 9},
            "back_thigh": {"file": "back_thigh.png", "parent": "torso", "offset_from_parent": [1, 0], "pivot": [2, 2], "z": 1},
            "back_calf": {"file": "back_calf.png", "parent": "back_thigh", "offset_from_parent": [0, 5], "pivot": [2, 2], "z": 2},
            "front_thigh": {"file": "front_thigh.png", "parent": "torso", "offset_from_parent": [-1, 0], "pivot": [2, 2], "z": 4},
            "front_calf": {"file": "front_calf.png", "parent": "front_thigh", "offset_from_parent": [0, 5], "pivot": [2, 2], "z": 4},
        },
    }
    (out_dir / "skeleton.json").write_text(json.dumps(skeleton, indent=2) + "\n", encoding="utf-8")
    return skeleton


def side_walk_poses() -> list[dict]:
    poses = []
    for i in range(8):
        p = 2 * math.pi * i / 8
        s = math.sin(p)
        c = math.cos(p)
        bob = 1.0 if math.cos(2 * p) < 0 else 0.0
        poses.append({
            "root_offset": (0.0, bob),
            "angles": {
                "torso": -4.0,
                "head": 4.0,
                "backpack": 2.0 * c,
                "scarf_tail": 8.0 * s + 6.0,
                "front_thigh": 34.0 * s,
                "front_calf": -28.0 * max(0.0, -s) - 10.0 * max(0.0, s),
                "back_thigh": -34.0 * s,
                "back_calf": -28.0 * max(0.0, s) - 10.0 * max(0.0, -s),
                "front_upper_arm": -32.0 * s,
                "front_forearm": 26.0 + 14.0 * max(0.0, -s),
                "back_upper_arm": 32.0 * s,
                "back_forearm": 26.0 + 14.0 * max(0.0, s),
            },
        })
    return poses


def side_attack_poses() -> list[dict]:
    # 0: ready, 1-2: windup, 3-5: lunge punch/slash, 6-7: recover
    keyframes = [
        (0.0, 0.0, 0.0, -10, 25, 10, 20, 15, -15),
        (-1.0, 0.5, 10.0, -45, 70, 25, 25, 25, -25),
        (-1.5, 1.0, 14.0, -60, 85, 35, 30, 32, -32),
        (2.0, 0.5, -12.0, 72, 10, -35, 20, -25, 20),
        (2.5, 1.0, -16.0, 88, 5, -45, 15, -32, 24),
        (1.5, 0.5, -10.0, 78, 12, -30, 15, -20, 15),
        (0.5, 0.0, -4.0, 35, 20, -10, 18, -8, 6),
        (0.0, 0.0, 0.0, 5, 22, 5, 20, -2, 2),
    ]
    poses = []
    for rx, ry, torso_a, fu_a, ff_a, bu_a, bf_a, ft_a, bt_a in keyframes:
        poses.append({
            "root_offset": (rx, ry),
            "angles": {
                "torso": torso_a,
                "head": -torso_a * 0.6,
                "backpack": -torso_a * 0.3,
                "scarf_tail": -torso_a * 1.1 + 6.0,
                "front_upper_arm": fu_a,
                "front_forearm": ff_a,
                "back_upper_arm": bu_a,
                "back_forearm": bf_a,
                "front_thigh": ft_a,
                "front_calf": -abs(ft_a) * 0.6,
                "back_thigh": bt_a,
                "back_calf": -abs(bt_a) * 0.4,
            },
        })
    return poses


def main() -> None:
    layers_dir = ROOT / "assets/side_adventurer_layered"
    skeleton = build_layered_side_adventurer(layers_dir)

    res_walk = render_skeletal_sequence(
        layers_dir, skeleton, side_walk_poses(),
        ROOT / "output/skeletal_2d/walk", label="side_walk", fps=10,
    )
    res_atk = render_skeletal_sequence(
        layers_dir, skeleton, side_attack_poses(),
        ROOT / "output/skeletal_2d/attack", label="side_attack", fps=10,
    )
    print("Walk:", res_walk["contact_sheet"])
    print("Attack:", res_atk["contact_sheet"])

    mld_path = ROOT / "output/mld_prompt_demo/crouch_jump.npy"
    if mld_path.exists():
        mld_poses = mld_to_side_skeletal_poses(mld_path, frame_count=8)
        res_mld = render_skeletal_sequence(
            layers_dir, skeleton, mld_poses,
            ROOT / "output/skeletal_2d/mld_crouch_jump", label="mld_crouch_jump", fps=8,
        )
        print("MLD:", res_mld["contact_sheet"])


if __name__ == "__main__":
    main()
