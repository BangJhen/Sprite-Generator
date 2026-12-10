"""Import See-Through layered PSD files into a 2D skeletal rig for sprite_generator.skeletal."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage


_HEAD_KEYWORDS = ("hair", "face", "mouth", "eye", "irides", "brow", "lash", "headwear", "hat", "ear", "neck")
_TORSO_KEYWORDS = ("topwear", "torso", "chest", "neckwear", "waist", "backwear", "cape", "jacket")
_LEFT_ARM_KEYWORDS = ("handwear-r", "arm-r", "left_arm")
_RIGHT_ARM_KEYWORDS = ("handwear-l", "arm-l", "right_arm")
_LEG_KEYWORDS = ("legwear", "footwear", "pants", "boot", "shoe", "leg")


def _iter_pixel_layers(psd: PSDImage):
    for layer in psd:
        if layer.is_group():
            yield from _iter_pixel_layers(layer)
        elif layer.visible and layer.kind == "pixel":
            yield layer


def _composite_group(psd_size: tuple[int, int], layers: list[Any]) -> Image.Image:
    canvas = Image.new("RGBA", psd_size, (0, 0, 0, 0))
    for layer in layers:
        if layer.width == 0 or layer.height == 0:
            continue
        im = layer.topil()
        if im is None:
            continue
        im = im.convert("RGBA")
        # Remove dark/fringe semi-transparent halo from See-Through exports.
        arr = np.array(im)
        arr[:, :, 3] = np.where(arr[:, :, 3] >= 110, 255, 0).astype(np.uint8)
        canvas.alpha_composite(Image.fromarray(arr, mode="RGBA"), (layer.left, layer.top))
    return canvas


def _bridge_vertical_leg_gaps(leg_img: Image.Image, hip_top_y: int | None = None) -> Image.Image:
    """Connect hip->thigh->knee->boot continuously with solid tactical pants pixels."""
    arr = np.array(leg_img)
    alpha = arr[:, :, 3] > 0
    ys = np.flatnonzero(alpha.any(axis=1))
    if len(ys) < 2:
        return leg_img
    y_top = min(int(ys[0]), hip_top_y) if hip_top_y is not None else int(ys[0])
    y_bot = int(ys[-1])

    # Sample dark tactical pants color from upper leg.
    upper_pts = arr[int(ys[0]):min(y_bot, int(ys[0]) + max(4, (y_bot - int(ys[0])) // 2))]
    vis = upper_pts[upper_pts[:, :, 3] > 0]
    fill_rgb = np.median(vis[:, :3], axis=0).astype(np.uint8) if len(vis) else np.array([34, 34, 44], dtype=np.uint8)
    fill_rgba = np.array([fill_rgb[0], fill_rgb[1], fill_rgb[2], 255], dtype=np.uint8)
    outline = np.array([20, 16, 22, 255], dtype=np.uint8)

    # Measure median leg width from legwear rows so shins & upper thighs match naturally.
    widths = [int(np.flatnonzero(alpha[y])[-1] - np.flatnonzero(alpha[y])[0] + 1)
              for y in ys[:max(1, len(ys) // 2)] if alpha[y].any()]
    med_half = max(4, int(np.median(widths) * 0.42)) if widths else 6
    first_xs = np.flatnonzero(alpha[int(ys[0])])
    anchor_cx = int((first_xs[0] + first_xs[-1]) // 2)

    last_cx, last_half = anchor_cx, med_half
    for y in range(y_top, y_bot + 1):
        xs = np.flatnonzero(alpha[y])
        if len(xs):
            last_cx = int((xs[0] + xs[-1]) // 2)
            last_half = max(4, int((xs[-1] - xs[0]) * 0.44))
        else:
            x0 = max(0, last_cx - last_half)
            x1 = min(arr.shape[1] - 1, last_cx + last_half)
            arr[y, x0:x1 + 1] = fill_rgba
            arr[y, x0] = outline
            arr[y, x1] = outline
    return Image.fromarray(arr, mode="RGBA")


def _crop_part(canvas: Image.Image, full_bbox: tuple[int, int, int, int]) -> tuple[Image.Image, tuple[int, int]]:
    """Crop a full-canvas layer to its own tight bbox and return (cropped, (x0, y0) in local coords)."""
    bbox = canvas.getbbox()
    if bbox is None:
        return Image.new("RGBA", (8, 8), (0, 0, 0, 0)), (0, 0)
    cropped = canvas.crop(bbox)
    return cropped, (bbox[0] - full_bbox[0], bbox[1] - full_bbox[1])


def import_seethrough_psd(
    psd_path: Path,
    output_dir: Path,
    *,
    target_width: int = 96,
) -> dict[str, Any]:
    """Convert a See-Through PSD into layered PNGs + skeleton.json for skeletal.py."""
    psd = PSDImage.open(psd_path)
    psd_size = psd.size
    buckets: dict[str, list[Any]] = {
        "head": [], "torso": [], "left_arm": [], "right_arm": [], "legs": []
    }
    for layer in _iter_pixel_layers(psd):
        lname = layer.name.lower()
        if any(k in lname for k in _LEFT_ARM_KEYWORDS):
            buckets["left_arm"].append(layer)
        elif any(k in lname for k in _RIGHT_ARM_KEYWORDS):
            buckets["right_arm"].append(layer)
        elif any(k in lname for k in _LEG_KEYWORDS):
            buckets["legs"].append(layer)
        elif any(k in lname for k in _TORSO_KEYWORDS):
            buckets["torso"].append(layer)
        elif any(k in lname for k in _HEAD_KEYWORDS):
            buckets["head"].append(layer)

    full_layers = {
        "head": _composite_group(psd_size, buckets["head"]),
        "torso": _composite_group(psd_size, buckets["torso"]),
        "left_arm": _composite_group(psd_size, buckets["left_arm"]),
        "right_arm": _composite_group(psd_size, buckets["right_arm"]),
    }
    legs_full = _composite_group(psd_size, buckets["legs"])

    # Downsample cleanly with NEAREST to target_width so skeletal rotation stays crisp.
    union = Image.new("L", psd_size, 0)
    for im in (*full_layers.values(), legs_full):
        union = Image.fromarray(np.maximum(np.array(union), np.array(im.getchannel("A"))))
    raw_bbox = union.getbbox()
    if raw_bbox is None:
        raise ValueError(f"PSD {psd_path} has no visible pixels.")

    raw_w = raw_bbox[2] - raw_bbox[0]
    raw_h = raw_bbox[3] - raw_bbox[1]
    scale = target_width / max(1, raw_w)
    tw, th = target_width, max(16, round(raw_h * scale))

    def norm_crop(im: Image.Image) -> Image.Image:
        c = im.crop(raw_bbox).resize((tw, th), Image.Resampling.NEAREST)
        return c

    norm_layers = {k: norm_crop(v) for k, v in full_layers.items()}
    legs_norm = norm_crop(legs_full)

    # Split legs into left_leg & right_leg at horizontal center gap, extending up behind torso belt.
    t_arr = np.array(norm_layers["torso"])
    t_ys = np.flatnonzero((t_arr[:, :, 3] > 0).any(axis=1))
    hip_top_y = max(0, int(t_ys[-1]) - 3) if len(t_ys) else None

    split_x = tw // 2
    l_arr = np.array(legs_norm)
    r_arr = np.array(legs_norm)
    l_arr[:, split_x:, 3] = 0
    r_arr[:, :split_x, 3] = 0
    norm_layers["left_leg"] = _bridge_vertical_leg_gaps(Image.fromarray(l_arr, mode="RGBA"), hip_top_y=hip_top_y)
    norm_layers["right_leg"] = _bridge_vertical_leg_gaps(Image.fromarray(r_arr, mode="RGBA"), hip_top_y=hip_top_y)

    output_dir.mkdir(parents=True, exist_ok=True)
    local_box = (0, 0, tw, th)
    boxes: dict[str, tuple[int, int, int, int]] = {}
    for name, im in norm_layers.items():
        cropped, pos = _crop_part(im, local_box)
        cropped.save(output_dir / f"{name}.png")
        boxes[name] = (pos[0], pos[1], pos[0] + cropped.width, pos[1] + cropped.height)

    # Compute FK skeleton.json with torso as root.
    tx0, ty0, tx1, ty1 = boxes["torso"]
    torso_anchor = ((tx0 + tx1) // 2, ty1 - 2)
    torso_pivot = (torso_anchor[0] - tx0, torso_anchor[1] - ty0)

    def child_bone(name: str, piv_world: tuple[int, int], z: int) -> dict[str, Any]:
        x0, y0, x1, y1 = boxes[name]
        return {
            "file": f"{name}.png",
            "parent": "torso",
            "offset_from_parent": [piv_world[0] - torso_anchor[0], piv_world[1] - torso_anchor[1]],
            "pivot": [piv_world[0] - x0, piv_world[1] - y0],
            "z": z,
        }

    hx0, hy0, hx1, hy1 = boxes["head"]
    lax0, lay0, lax1, lay1 = boxes["left_arm"]
    rax0, ray0, rax1, ray1 = boxes["right_arm"]
    llx0, lly0, llx1, lly1 = boxes["left_leg"]
    rlx0, rly0, rlx1, rly1 = boxes["right_leg"]

    skeleton = {
        "canvas_size": [tw, th],
        "pad": max(24, round(tw * 0.30)),
        "bones": {
            "left_leg": child_bone("left_leg", ((llx0 + llx1) // 2, lly0 + 3), z=2),
            "right_leg": child_bone("right_leg", ((rlx0 + rlx1) // 2, rly0 + 3), z=2),
            "torso": {"file": "torso.png", "parent": None, "anchor": list(torso_anchor), "pivot": list(torso_pivot), "z": 5},
            "left_arm": child_bone("left_arm", (lax1 - max(4, (lax1 - lax0) // 4), lay0 + 4), z=6),
            "right_arm": child_bone("right_arm", (rax0 + max(4, (rax1 - rax0) // 4), ray0 + 4), z=6),
            "head": child_bone("head", ((hx0 + hx1) // 2, hy1 - 3), z=8),
        },
    }
    (output_dir / "skeleton.json").write_text(json.dumps(skeleton, indent=2) + "\n", encoding="utf-8")
    return skeleton


def front_walk_poses() -> list[dict[str, Any]]:
    poses = []
    for i in range(8):
        p = 2 * math.pi * i / 8
        s = math.sin(p)
        bob = 1.5 if math.cos(2 * p) < 0 else 0.0
        l_lift = -3.0 * max(0.0, s)
        r_lift = -3.0 * max(0.0, -s)
        poses.append({
            "root_offset": (0.0, bob),
            "offsets": {
                "left_leg": (0.0, l_lift),
                "right_leg": (0.0, r_lift),
            },
            "angles": {
                "torso": 1.5 * s,
                "head": -1.5 * s,
                "left_arm": -10.0 * s,
                "right_arm": 10.0 * s,
                "left_leg": -3.0 * s,
                "right_leg": 3.0 * s,
            },
        })
    return poses


def front_attack_poses() -> list[dict[str, Any]]:
    keyframes = [
        (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        (-1.0, 1.5, -5.0, 15.0, -35.0, -8.0, 8.0),
        (-1.5, 2.0, -8.0, 22.0, -52.0, -12.0, 12.0),
        (2.0, 1.0, 8.0, -24.0, 62.0, -14.0, 10.0),
        (2.5, 1.5, 10.0, -30.0, 82.0, -16.0, 12.0),
        (1.5, 1.0, 6.0, -18.0, 68.0, -12.0, 8.0),
        (0.5, 0.5, 2.0, -8.0, 25.0, -5.0, 4.0),
        (0.0, 0.0, 0.0, 0.0, 6.0, 0.0, 0.0),
    ]
    return [
        {
            "root_offset": (rx, ry),
            "angles": {
                "torso": ta,
                "head": -ta * 0.4,
                "left_arm": la,
                "right_arm": ra,
                "left_leg": ll,
                "right_leg": rl,
            },
        }
        for rx, ry, ta, la, ra, ll, rl in keyframes
    ]
