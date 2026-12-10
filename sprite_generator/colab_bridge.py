"""Bridge between local MLD/pose sequences, Colab GPU inference, and game-ready spritesheets.

1. Local -> Cloud: Convert (T, 22, 3) MLD 3D joints into OpenPose-style 2D skeleton PNGs
   and an optional pose preview GIF without downloading heavy video models locally.
2. Cloud -> Local: Extract transparent RGBA frames from Colab output, optionally snap to
   a crisp pixel grid, and pack into spritesheet.png + spritesheet.json.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .extraction import extract_character
from .pixel_grid import UPSCALE, to_native_grid


# Standard OpenPose BODY_18 limb pairs and RGB colors.
_OPENPOSE_LIMBS: tuple[tuple[int, int, tuple[int, int, int]], ...] = (
    (1, 2, (255, 0, 0)),      # neck -> R shoulder
    (1, 5, (255, 85, 0)),     # neck -> L shoulder
    (2, 3, (255, 170, 0)),    # R shoulder -> R elbow
    (3, 4, (255, 255, 0)),    # R elbow -> R wrist
    (5, 6, (170, 255, 0)),    # L shoulder -> L elbow
    (6, 7, (85, 255, 0)),     # L elbow -> L wrist
    (1, 8, (0, 255, 0)),      # neck -> R hip
    (8, 9, (0, 255, 85)),     # R hip -> R knee
    (9, 10, (0, 255, 170)),   # R knee -> R ankle
    (1, 11, (0, 255, 255)),   # neck -> L hip
    (11, 12, (0, 170, 255)),  # L hip -> L knee
    (12, 13, (0, 85, 255)),   # L knee -> L ankle
    (1, 0, (0, 0, 255)),      # neck -> nose/head
)


def _mld_frame_to_openpose18(joints_3d: np.ndarray, facing: str = "right") -> np.ndarray:
    """Map 22 HumanML3D 3D joints to 14+2D coordinates (x, y) in OpenPose order."""
    # HumanML3D indices:
    # 0=pelvis, 1=L_hip, 2=R_hip, 4=L_knee, 5=R_knee, 7=L_ankle, 8=R_ankle,
    # 12=neck, 15=head, 16=L_shoulder, 17=R_shoulder, 18=L_elbow, 19=R_elbow,
    # 20=L_wrist, 21=R_wrist
    hml_map = {
        0: 15,   # nose/head
        1: 12,   # neck
        2: 17,   # R shoulder
        3: 19,   # R elbow
        4: 21,   # R wrist
        5: 16,   # L shoulder
        6: 18,   # L elbow
        7: 20,   # L wrist
        8: 2,    # R hip
        9: 5,    # R knee
        10: 8,   # R ankle
        11: 1,   # L hip
        12: 4,   # L knee
        13: 7,   # L ankle
    }
    pts = np.zeros((14, 2), dtype=np.float32)
    for op_idx, hml_idx in hml_map.items():
        x3, y3, z3 = joints_3d[hml_idx]
        if facing == "right":
            pts[op_idx] = (z3, -y3)
        elif facing == "left":
            pts[op_idx] = (-z3, -y3)
        else:  # front
            pts[op_idx] = (x3, -y3)
    return pts


def export_mld_to_openpose(
    mld_path: Path,
    output_dir: Path,
    *,
    facing: str = "right",
    size: tuple[int, int] = (512, 512),
    sample_count: int | None = None,
    fps: int = 12,
) -> dict[str, Any]:
    """Export MLD (T, 22, 3) joints to OpenPose-style 2D skeleton PNGs and pose_preview.gif."""
    motion = np.load(mld_path)
    if motion.ndim != 3 or motion.shape[1:] != (22, 3):
        raise ValueError(f"Expected MLD shape (T, 22, 3), got {motion.shape}")

    if sample_count is not None and sample_count < len(motion):
        indices = np.linspace(0, len(motion) - 1, sample_count).round().astype(int)
    else:
        indices = np.arange(len(motion))

    # Align forward travel direction when facing right/left.
    raw_seq = np.stack([_mld_frame_to_openpose18(motion[int(i)], facing=facing) for i in indices])
    # Center around frame-0 pelvis/neck and scale to fit 70% of canvas height.
    all_x = raw_seq[:, :, 0]
    all_y = raw_seq[:, :, 1]
    span_y = max(float(all_y.max() - all_y.min()), 0.2)
    scale = (size[1] * 0.68) / span_y
    cx_world = float(np.median(raw_seq[:, 1, 0]))
    y_min = float(all_y.min())

    output_dir.mkdir(parents=True, exist_ok=True)
    frames: list[Image.Image] = []
    for frame_idx, pts in enumerate(raw_seq):
        img = Image.new("RGB", size, (0, 0, 0))
        draw = ImageDraw.Draw(img)
        px = size[0] / 2 + (pts[:, 0] - cx_world) * scale
        py = size[1] * 0.16 + (pts[:, 1] - y_min) * scale
        coords = [(float(x), float(y)) for x, y in zip(px, py)]

        for a, b, color in _OPENPOSE_LIMBS:
            draw.line((coords[a], coords[b]), fill=color, width=6)
        for x, y in coords:
            draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 255, 255))

        img.save(output_dir / f"pose_{frame_idx:03}.png")
        frames.append(img)

    gif_path = output_dir / "pose_preview.gif"
    frames[0].save(gif_path, save_all=True, append_images=frames[1:],
                   duration=round(1000 / fps), loop=0)
    meta = {
        "source_mld": str(mld_path),
        "facing": facing,
        "frame_count": len(frames),
        "size": list(size),
        "fps": fps,
    }
    (output_dir / "pose_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return {"output_dir": str(output_dir), "pose_gif": str(gif_path), "frame_count": len(frames)}


def pack_rendered_frames_to_spritesheet(
    frames_dir: Path,
    output_dir: Path,
    *,
    label: str = "cloud_anim",
    frame_count: int = 8,
    fps: int = 8,
    grid_width: int | None = 36,
    bg_tolerance: int = 24,
) -> dict[str, Any]:
    """Extract, optionally pixel-snap, and pack Colab-rendered PNG frames into a game spritesheet."""
    pngs = sorted(frames_dir.glob("*.png"))
    if not pngs:
        raise FileNotFoundError(f"No PNG frames found in {frames_dir}")

    if len(pngs) > frame_count:
        pick = np.linspace(0, len(pngs) - 1, frame_count).round().astype(int)
        pngs = [pngs[int(i)] for i in pick]

    extracted: list[Image.Image] = []
    for path in pngs:
        with Image.open(path) as raw:
            res = extract_character(raw, method="auto", tolerance=bg_tolerance)
            extracted.append(res.cropped)

    # Normalize all frames onto a uniform canvas anchored at bottom-center (feet).
    max_w = max(im.width for im in extracted)
    max_h = max(im.height for im in extracted)
    if grid_width is not None:
        gh = max(12, round(grid_width * max_h / max(1, max_w)))
        cell_w, cell_h = grid_width * UPSCALE, gh * UPSCALE
    else:
        cell_w, cell_h = max_w, max_h

    output_dir.mkdir(parents=True, exist_ok=True)
    final_frames: list[Image.Image] = []
    previews: list[Image.Image] = []
    for index, im in enumerate(extracted):
        canvas = Image.new("RGBA", (max_w, max_h), (0, 0, 0, 0))
        canvas.paste(im, ((max_w - im.width) // 2, max_h - im.height))
        if grid_width is not None:
            native = to_native_grid(canvas, grid_width, gh)
            out_im = native.resize((cell_w, cell_h), Image.Resampling.NEAREST)
        else:
            out_im = canvas
        out_im.save(output_dir / f"frame_{index:02}.png")
        final_frames.append(out_im)

        bg = Image.new("RGB", out_im.size, "#f1f3f5")
        bg.paste(out_im, mask=out_im.getchannel("A"))
        previews.append(bg.resize((266, round(266 * cell_h / cell_w)), Image.Resampling.NEAREST))

    strip_w = cell_w * len(final_frames)
    strip = Image.new("RGBA", (strip_w, cell_h), (0, 0, 0, 0))
    atlas_frames: dict[str, Any] = {}
    duration_ms = round(1000 / fps)
    for index, f_im in enumerate(final_frames):
        strip.paste(f_im, (index * cell_w, 0))
        atlas_frames[f"{label}_{index:02}.png"] = {
            "frame": {"x": index * cell_w, "y": 0, "w": cell_w, "h": cell_h},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": cell_w, "h": cell_h},
            "sourceSize": {"w": cell_w, "h": cell_h},
            "duration": duration_ms,
        }

    sheet_path = output_dir / "spritesheet.png"
    strip.save(sheet_path)
    json_path = output_dir / "spritesheet.json"
    json_path.write_text(json.dumps({
        "frames": atlas_frames,
        "meta": {
            "app": "sprite-generator",
            "format": "RGBA8888",
            "size": {"w": strip_w, "h": cell_h},
            "scale": 1,
            "fps": fps,
            "pivot": {"x": 0.5, "y": 1.0},
            "frameTags": [{"name": label, "from": 0, "to": len(final_frames) - 1, "direction": "forward"}],
        },
    }, indent=2) + "\n", encoding="utf-8")

    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=duration_ms, loop=0)
    cw, ch = previews[0].size
    cols = min(4, len(previews))
    rows = math.ceil(len(previews) / cols)
    contact = Image.new("RGB", (cw * cols, (ch + 28) * rows), "white")
    draw = ImageDraw.Draw(contact)
    for index, p in enumerate(previews):
        x, y = (index % cols) * cw, (index // cols) * (ch + 28)
        draw.text((x + 8, y + 7), f"{label} #{index + 1}", fill="#24292f")
        contact.paste(p, (x, y + 28))
    contact_path = output_dir / "contact_sheet.png"
    contact.save(contact_path)
    return {
        "spritesheet": str(sheet_path),
        "spritesheet_json": str(json_path),
        "contact_sheet": str(contact_path),
        "frame_count": len(final_frames),
    }
