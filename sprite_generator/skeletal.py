"""Hierarchical 2D skeletal animation engine for layered pixel-art characters.

Implements Forward Kinematics (parent -> child bone propagation) over complete
overlapping RGBA part layers, exporting game-ready spritesheets, GIFs, and
contact sheets with nearest-neighbor sampling.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .pixel_grid import UPSCALE


def _rot(dx: float, dy: float, angle_deg: float) -> tuple[float, float]:
    """Rotate local offset (dx, dy) counter-clockwise by angle_deg (PIL convention)."""
    if not angle_deg:
        return dx, dy
    rad = math.radians(-angle_deg)
    c, s = math.cos(rad), math.sin(rad)
    return dx * c - dy * s, dx * s + dy * c


def compute_world_transforms(
    bones: dict[str, dict[str, Any]],
    pose_angles: dict[str, float],
    root_offset: tuple[float, float] = (0.0, 0.0),
) -> dict[str, dict[str, float]]:
    """Propagate parent -> child world position (of pivot) and cumulative rotation."""
    world: dict[str, dict[str, float]] = {}

    def resolve(name: str) -> dict[str, float]:
        if name in world:
            return world[name]
        spec = bones[name]
        local_ang = float(pose_angles.get(name, 0.0))
        parent_name = spec.get("parent")
        if parent_name is None:
            px, py = spec["anchor"]
            world[name] = {
                "wx": px + root_offset[0],
                "wy": py + root_offset[1],
                "angle": local_ang,
            }
        else:
            pw = resolve(parent_name)
            ox, oy = spec["offset_from_parent"]
            rx, ry = _rot(ox, oy, pw["angle"])
            world[name] = {
                "wx": pw["wx"] + rx,
                "wy": pw["wy"] + ry,
                "angle": pw["angle"] + local_ang,
            }
        return world[name]

    for bone_name in bones:
        resolve(bone_name)
    return world


def render_skeletal_sequence(
    layers_dir: Path,
    skeleton: dict[str, Any],
    pose_frames: list[dict[str, Any]],
    output_dir: Path,
    *,
    label: str = "skeletal",
    fps: int = 10,
    upscale: int = UPSCALE,
) -> dict[str, Any]:
    """Render a list of bone-angle poses over layered PNG parts using FK."""
    bones: dict[str, dict[str, Any]] = skeleton["bones"]
    gw, gh = skeleton["canvas_size"]
    pad = int(skeleton.get("pad", 12))
    cw, ch = gw + pad * 2, gh + pad * 2
    up_w, up_h = cw * upscale, ch * upscale

    parts: dict[str, Image.Image] = {}
    for name, spec in bones.items():
        parts[name] = Image.open(layers_dir / spec["file"]).convert("RGBA")

    draw_order = sorted(bones.keys(), key=lambda n: bones[n].get("z", 0))
    output_dir.mkdir(parents=True, exist_ok=True)
    upscaled_frames: list[Image.Image] = []
    previews: list[Image.Image] = []

    for index, frame_pose in enumerate(pose_frames):
        root_off = tuple(frame_pose.get("root_offset", (0.0, 0.0)))
        angles = frame_pose.get("angles", {})
        part_offsets = frame_pose.get("offsets", {})
        world = compute_world_transforms(bones, angles, root_offset=root_off)

        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        for name in draw_order:
            part = parts[name]
            piv_x, piv_y = bones[name]["pivot"]
            w_info = world[name]
            ox, oy = part_offsets.get(name, (0.0, 0.0))
            wx, wy = w_info["wx"] + ox, w_info["wy"] + oy
            # Place part so its local pivot sits at (wx + pad, wy + pad), then rotate around it.
            layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            paste_x = round(wx + pad - piv_x)
            paste_y = round(wy + pad - piv_y)
            layer.paste(part, (paste_x, paste_y))
            if w_info["angle"]:
                layer = layer.rotate(
                    w_info["angle"],
                    center=(wx + pad, wy + pad),
                    resample=Image.Resampling.NEAREST,
                )
            canvas.alpha_composite(layer)

        upscaled = canvas.resize((up_w, up_h), Image.Resampling.NEAREST)
        upscaled.save(output_dir / f"frame_{index:02}.png")
        upscaled_frames.append(upscaled)

        bg = Image.new("RGB", (up_w, up_h), "#f1f3f5")
        bg.paste(upscaled, mask=upscaled.getchannel("A"))
        previews.append(bg.resize((266, round(266 * up_h / up_w)), Image.Resampling.NEAREST))

    # Game-ready transparent horizontal strip + Aseprite/TexturePacker JSON.
    strip_w = up_w * len(upscaled_frames)
    strip = Image.new("RGBA", (strip_w, up_h), (0, 0, 0, 0))
    atlas_frames: dict[str, Any] = {}
    duration_ms = round(1000 / fps)
    for index, uframe in enumerate(upscaled_frames):
        strip.paste(uframe, (index * up_w, 0))
        atlas_frames[f"{label}_{index:02}.png"] = {
            "frame": {"x": index * up_w, "y": 0, "w": up_w, "h": up_h},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": up_w, "h": up_h},
            "sourceSize": {"w": up_w, "h": up_h},
            "duration": duration_ms,
        }
    sheet_path = output_dir / "spritesheet.png"
    strip.save(sheet_path)
    json_path = output_dir / "spritesheet.json"
    json_path.write_text(json.dumps({
        "frames": atlas_frames,
        "meta": {
            "app": "sprite-generator-skeletal-2d",
            "format": "RGBA8888",
            "size": {"w": strip_w, "h": up_h},
            "scale": 1,
            "fps": fps,
            "pivot": {"x": 0.5, "y": round((pad + gh) / ch, 4)},
            "frameTags": [{"name": label, "from": 0, "to": len(upscaled_frames) - 1, "direction": "forward"}],
        },
    }, indent=2) + "\n", encoding="utf-8")

    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=duration_ms, loop=0)
    pw, ph = previews[0].size
    cols = min(4, len(previews))
    rows = math.ceil(len(previews) / cols)
    contact = Image.new("RGB", (pw * cols, (ph + 28) * rows), "white")
    draw = ImageDraw.Draw(contact)
    for index, p in enumerate(previews):
        x, y = (index % cols) * pw, (index // cols) * (ph + 28)
        draw.text((x + 8, y + 7), f"{label} #{index + 1}", fill="#24292f")
        contact.paste(p, (x, y + 28))
    contact_path = output_dir / "contact_sheet.png"
    contact.save(contact_path)
    return {
        "spritesheet": str(sheet_path),
        "spritesheet_json": str(json_path),
        "contact_sheet": str(contact_path),
        "preview_gif": str(output_dir / "preview.gif"),
        "frame_count": len(upscaled_frames),
    }


def mld_to_side_skeletal_poses(mld_path: Path, frame_count: int = 8) -> list[dict[str, Any]]:
    """Convert (T, 22, 3) MLD 3D joints into side-view FK bone angles (2-segment arms & legs)."""
    motion = np.load(mld_path)
    if motion.ndim != 3 or motion.shape[1:] != (22, 3):
        raise ValueError(f"Expected MLD shape (T, 22, 3), got {motion.shape}")

    root_steps = np.linalg.norm(np.diff(motion[:, 0, :], axis=0), axis=1)
    active = np.flatnonzero(root_steps > max(0.01, float(root_steps.max()) * 0.1))
    start = int(active[0]) if len(active) else 0
    end = min(int(active[-1]) + 1, len(motion) - 1) if len(active) else len(motion) - 1
    indices = np.linspace(start, end, frame_count).round().astype(int)

    pelvis_y0 = float(motion[indices[0], 0, 1])

    def bone_angle_2d(p0: np.ndarray, p1: np.ndarray) -> float:
        # Side-view: z is forward (+x on screen), y is up (-y on screen).
        dz = float(p1[2] - p0[2])
        dy = float(p1[1] - p0[1])
        # 0 deg = straight down (dz=0, dy<0); +angle = forward/CCW in PIL.
        return math.degrees(math.atan2(dz, -dy))

    poses: list[dict[str, Any]] = []
    for idx in indices:
        f = motion[int(idx)]
        root_dy = float(np.clip(-(f[0, 1] - pelvis_y0) * 14.0, -7.0, 4.0))
        torso_ang = float(np.clip(-math.degrees(math.atan2(f[12, 2] - f[0, 2], f[12, 1] - f[0, 1])), -18, 18))
        head_ang = float(np.clip(-math.degrees(math.atan2(f[15, 2] - f[12, 2], f[15, 1] - f[12, 1])) - torso_ang, -15, 15))

        # 2-segment legs (hip->knee, knee->ankle)
        f_thigh = float(np.clip(bone_angle_2d(f[2], f[5]), -55, 65))
        f_calf = float(np.clip(bone_angle_2d(f[5], f[8]) - f_thigh, -80, 25))
        b_thigh = float(np.clip(bone_angle_2d(f[1], f[4]), -55, 65))
        b_calf = float(np.clip(bone_angle_2d(f[4], f[7]) - b_thigh, -80, 25))

        # 2-segment arms (shoulder->elbow, elbow->wrist)
        f_uarm = float(np.clip(bone_angle_2d(f[17], f[19]) - torso_ang, -75, 95))
        f_farm = float(np.clip(bone_angle_2d(f[19], f[21]) - torso_ang - f_uarm, -10, 100))
        b_uarm = float(np.clip(bone_angle_2d(f[16], f[18]) - torso_ang, -75, 95))
        b_farm = float(np.clip(bone_angle_2d(f[18], f[20]) - torso_ang - b_uarm, -10, 100))

        poses.append({
            "root_offset": (0.0, root_dy),
            "angles": {
                "torso": torso_ang,
                "backpack": -torso_ang * 0.25,
                "scarf_tail": -torso_ang * 0.6 - root_dy * 1.5,
                "head": head_ang,
                "front_upper_arm": f_uarm,
                "front_forearm": f_farm,
                "back_upper_arm": b_uarm,
                "back_forearm": b_farm,
                "front_thigh": f_thigh,
                "front_calf": f_calf,
                "back_thigh": b_thigh,
                "back_calf": b_calf,
            },
        })
    return poses
