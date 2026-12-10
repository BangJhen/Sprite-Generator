"""General native pixel-grid animator driven by presets, custom pose JSON, or MLD 3D joints."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


GRID_PAD = 7
UPSCALE = 16
OUTLINE_RGBA = (36, 16, 16, 255)
MODES = ("idle", "walk", "jump", "attack", "defense", "eat")


def estimate_grid_size(sprite: Image.Image, min_w: int = 16, max_w: int = 48) -> tuple[int, int]:
    """Find the native (gw, gh) pixel grid that minimizes nearest-neighbor reconstruction error."""
    arr = np.array(sprite.convert("RGBA"), dtype=np.int16)
    best_gw = min(max_w, max(min_w, sprite.width))
    best_gh = max(12, round(best_gw * sprite.height / max(1, sprite.width)))
    if sprite.width <= max_w:
        return sprite.width, sprite.height
    best_err = float("inf")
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
    if sprite.size == (gw, gh):
        arr = np.array(sprite.convert("RGBA"))
    else:
        arr = np.array(sprite.convert("RGBA"))
        ys = np.round(np.linspace(0, sprite.height - 1, gh * 2 + 1)[1::2]).astype(int)
        xs = np.round(np.linspace(0, sprite.width - 1, gw * 2 + 1)[1::2]).astype(int)
        arr = arr[np.ix_(ys, xs)].copy()
    arr[:, :, 3] = np.where(arr[:, :, 3] >= 128, 255, 0).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def segment_grid_parts(grid: Image.Image) -> tuple[dict[str, Image.Image], dict[str, tuple[int, int]]]:
    """Auto-segment any native-grid character into 6 core parts and estimate joint pivots."""
    gw, gh = grid.size
    arr = np.array(grid)
    alpha = arr[:, :, 3] > 0

    # Walk upward from ankles to find crotch/hip split.
    hip_y = round(gh * 0.72)
    split_x = gw // 2
    for y in range(gh - 2, round(gh * 0.48), -1):
        xs = np.flatnonzero(alpha[y])
        if len(xs) >= 2:
            diffs = np.diff(xs)
            gaps = np.flatnonzero(diffs > 1)
            if len(gaps):
                best = min(gaps, key=lambda idx: abs((xs[idx] + xs[idx + 1]) / 2 - gw / 2))
                if abs((xs[best] + xs[best + 1]) / 2 - gw / 2) < 0.25 * gw:
                    split_x = int((xs[best] + xs[best + 1]) // 2)
                    hip_y = y
                    continue
            hip_y = y + 1
            break
    hip_y = min(gh - 3, max(round(gh * 0.46), hip_y - 1))

    # Find neck narrowing above hips.
    neck_y = round(gh * 0.35)
    best_w = 10**9
    for y in range(max(2, round(gh * 0.14)), min(hip_y - 3, round(gh * 0.56))):
        xs = np.flatnonzero(alpha[y])
        if len(xs) and (xs[-1] - xs[0] + 1) < best_w:
            best_w = int(xs[-1] - xs[0] + 1)
            neck_y = y

    torso_slice = alpha[neck_y:hip_y]
    txs = np.flatnonzero(torso_slice.any(axis=0)) if torso_slice.size else np.array([0, gw - 1])
    t_left, t_right = (int(txs[0]), int(txs[-1])) if len(txs) else (0, gw - 1)
    t_width = max(6, t_right - t_left + 1)
    left_arm_x = t_left + round(0.26 * t_width)
    right_arm_x = t_right - round(0.26 * t_width)

    masks = {name: np.zeros((gh, gw), dtype=bool)
             for name in ("head", "left_arm", "right_arm", "left_leg", "right_leg", "torso")}
    for y in range(gh):
        for x in range(gw):
            if not alpha[y, x]:
                continue
            if y < neck_y:
                masks["head"][y, x] = True
            elif y >= hip_y:
                masks["left_leg" if x <= split_x else "right_leg"][y, x] = True
            elif x <= left_arm_x and y >= neck_y + 1:
                masks["left_arm"][y, x] = True
            elif x >= right_arm_x and y >= neck_y + 1:
                masks["right_arm"][y, x] = True
            else:
                masks["torso"][y, x] = True

    parts: dict[str, Image.Image] = {}
    for name, mask in masks.items():
        part_arr = arr.copy()
        part_arr[:, :, 3] = np.where(mask, 255, 0).astype(np.uint8)
        parts[name] = Image.fromarray(part_arr, mode="RGBA")

    pivots = {
        "head": (split_x, neck_y),
        "left_arm": (left_arm_x, neck_y + 2),
        "right_arm": (right_arm_x, neck_y + 2),
        "left_leg": (max(1, (t_left + split_x) // 2), hip_y),
        "right_leg": (min(gw - 2, (split_x + t_right) // 2), hip_y),
        "torso": (split_x, (neck_y + hip_y) // 2),
    }
    return parts, pivots


def _build_general_underlay(grid: Image.Image, parts: dict[str, Image.Image],
                            pivots: dict[str, tuple[int, int]]) -> Image.Image:
    """Inpaint hidden pixels behind joints using each row's adjacent interior torso color."""
    gw, gh = grid.size
    arr = np.array(grid)
    torso_arr = np.array(parts["torso"])
    under = np.zeros((gh, gw, 4), dtype=np.uint8)
    left_arm_x = pivots["left_arm"][0]
    right_arm_x = pivots["right_arm"][0]
    neck_y = pivots["head"][1]
    hip_y = pivots["left_leg"][1]

    for y in range(max(0, neck_y - 1), min(gh, hip_y + 2)):
        torso_xs = np.flatnonzero(torso_arr[y, :, 3] > 0)
        if not len(torso_xs):
            continue
        # Sample interior torso color (avoiding dark outline if possible).
        row_colors = torso_arr[y, torso_xs, :3]
        bright = row_colors[row_colors.mean(axis=1) > 45]
        fill_rgb = np.median(bright if len(bright) else row_colors, axis=0).astype(np.uint8)
        fill_rgba = np.array([fill_rgb[0], fill_rgb[1], fill_rgb[2], 255], dtype=np.uint8)

        l_xs = np.flatnonzero(np.array(parts["left_arm"])[y, :, 3] > 0)
        if len(l_xs):
            for x in range(max(0, left_arm_x - 2), min(gw, left_arm_x + 2)):
                under[y, x] = fill_rgba
        r_xs = np.flatnonzero(np.array(parts["right_arm"])[y, :, 3] > 0)
        if len(r_xs):
            for x in range(max(0, right_arm_x - 1), min(gw, right_arm_x + 2)):
                under[y, x] = fill_rgba
    return Image.fromarray(under, mode="RGBA")


def _fill_enclosed_holes(canvas: Image.Image) -> Image.Image:
    """Fill enclosed transparent pockets and 1-px interior gaps using neighbor colors."""
    arr = np.array(canvas)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3] > 0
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

    padded = np.pad(alpha, 1, mode="constant", constant_values=False)
    horiz_bridge = padded[1:-1, :-2] & padded[1:-1, 2:]
    vert_bridge = padded[:-2, 1:-1] & padded[2:, 1:-1]
    holes = ((~alpha) & (~exterior)) | ((~alpha) & (horiz_bridge | vert_bridge))

    for y, x in np.argwhere(holes):
        nbrs = [
            arr[ny, nx, :3]
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
            if 0 <= ny < h and 0 <= nx < w and alpha[ny, nx]
        ]
        if nbrs:
            arr[y, x, :3] = np.median(nbrs, axis=0).astype(np.uint8)
            arr[y, x, 3] = 255
        else:
            arr[y, x] = OUTLINE_RGBA
    return Image.fromarray(arr, mode="RGBA")


def preset_pose_sequence(mode: str, frame_count: int = 8) -> list[dict[str, Any]]:
    """Generate a list of per-frame pose dicts for built-in modes."""
    if mode not in MODES:
        raise ValueError(f"Unsupported mode: {mode}")
    seq: list[dict[str, Any]] = []
    for i in range(frame_count):
        if mode == "idle":
            bob = 1 if i in (2, 3, 4) else 0
            sway = -1 if i in (1, 4, 6) else 0
            seq.append({
                "squash_x": 0, "squash_y": 0,
                "parts": {
                    "left_leg": (0, 0, 0), "right_leg": (0, 0, 0),
                    "torso": (0, 0, bob),
                    "left_arm": (2 * sway, 0, bob), "right_arm": (-2 * sway, 0, bob),
                    "head": (0, 0, bob),
                },
            })
        elif mode == "walk":
            phase = 2 * math.pi * i / frame_count
            s = math.sin(phase)
            bob = 1 if math.cos(2 * phase) < 0 else 0
            l_lift = -1 if s > 0.35 else 0
            r_lift = -1 if s < -0.35 else 0
            l_dx = -1 if s > 0.5 else (1 if s < -0.5 else 0)
            seq.append({
                "squash_x": 0, "squash_y": 0,
                "parts": {
                    "left_leg": (-6 * s, l_dx, l_lift),
                    "right_leg": (6 * s, -l_dx, r_lift),
                    "torso": (0, 0, bob),
                    "left_arm": (-10 * s, -l_dx, bob),
                    "right_arm": (10 * s, l_dx, bob),
                    "head": (2 * s, 0, bob),
                },
            })
        elif mode == "jump":
            table = [
                (0, 0, 0, 0, 0), (2, -2, 2, 1, -1), (-1, 1, -2, -2, 2),
                (0, 0, -4, -3, 3), (0, 0, -5, -4, 3), (0, 0, -3, -2, 2),
                (2, -2, 2, 1, -1), (0, 0, 1, 0, 0),
            ]
            sx, sy, b_dy, l_dy, arm_k = table[i % 8]
            seq.append({
                "squash_x": sx, "squash_y": sy,
                "parts": {
                    "left_leg": (-2 * arm_k, 0, l_dy), "right_leg": (2 * arm_k, 0, l_dy),
                    "torso": (0, 0, b_dy),
                    "left_arm": (-6 * arm_k, -1 if b_dy < 0 else 0, b_dy),
                    "right_arm": (6 * arm_k, 1 if b_dy < 0 else 0, b_dy),
                    "head": (0, 0, b_dy),
                },
            })
        elif mode == "attack":
            table = [
                (0, 0, 0, 0, 0), (-1, 1, -20, 0, 0), (-1, 1, -30, 0, -1),
                (1, 1, 48, 1, -2), (2, 1, 65, 2, -3), (1, 1, 42, 1, -1),
                (1, 0, 15, 0, 0), (0, 0, 0, 0, 0),
            ]
            lx, b_dy, r_ang, r_dx, r_dy = table[i % 8]
            seq.append({
                "squash_x": 1 if i in (2, 4) else 0,
                "squash_y": -1 if i in (2, 4) else 0,
                "parts": {
                    "left_leg": (0, -1 if lx > 0 else 0, 0),
                    "right_leg": (0, 1 if lx > 0 else 0, 0),
                    "torso": (0, lx, b_dy),
                    "left_arm": (-10 if lx > 0 else 8, lx, b_dy),
                    "right_arm": (r_ang, lx + r_dx, b_dy + r_dy),
                    "head": (0, lx, b_dy),
                },
            })
        elif mode == "defense":
            brace = (0, 1, 2, 2, 2, 2, 1, 0)[i % 8]
            seq.append({
                "squash_x": 1 if brace >= 2 else 0,
                "squash_y": -1 if brace >= 2 else 0,
                "parts": {
                    "left_leg": (0, -1 if brace else 0, 0),
                    "right_leg": (0, 1 if brace else 0, 0),
                    "torso": (0, 0, brace),
                    "left_arm": (18 * brace, brace, -brace),
                    "right_arm": (-18 * brace, -brace, -brace),
                    "head": (0, 0, brace),
                },
            })
        elif mode == "eat":
            lift = (0, 1, 2, 3, 3, 2, 1, 0)[i % 8]
            head_nod = 1 if i in (3, 5) else 0
            seq.append({
                "squash_x": 0, "squash_y": 0,
                "parts": {
                    "left_leg": (0, 0, 0), "right_leg": (0, 0, 0),
                    "torso": (0, 0, 1 if lift >= 2 else 0),
                    "left_arm": (0, 0, 1 if lift >= 2 else 0),
                    "right_arm": (-16 * lift, -lift, -lift),
                    "head": (4 * head_nod, 0, head_nod),
                },
            })
    return seq


def retarget_mld_to_grid_poses(mld_path: Path, frame_count: int = 8) -> list[dict[str, Any]]:
    """Retarget a (T, 22, 3) MLD 3D joint sequence into discrete 2D pixel-grid poses."""
    motion = np.load(mld_path)
    if motion.ndim != 3 or motion.shape[1:] != (22, 3):
        raise ValueError(f"Expected MLD shape (T, 22, 3), got {motion.shape}")

    root_steps = np.linalg.norm(np.diff(motion[:, 0, :], axis=0), axis=1)
    active = np.flatnonzero(root_steps > max(0.01, float(root_steps.max()) * 0.1))
    start = int(active[0]) if len(active) else 0
    end = min(int(active[-1]) + 1, len(motion) - 1) if len(active) else len(motion) - 1
    indices = np.linspace(start, end, frame_count).round().astype(int)

    # HumanML3D joints: 0=pelvis, 12=neck, 15=head, 16/18=L shoulder/elbow,
    # 17/19=R shoulder/elbow, 1/4=L hip/knee, 2/5=R hip/knee.
    pelvis_y0 = float(motion[indices[0], 0, 1])
    seq: list[dict[str, Any]] = []
    for idx in indices:
        f = motion[int(idx)]
        bob_dy = int(np.clip(round(-(f[0, 1] - pelvis_y0) * 10), -5, 3))
        l_arm_vec = f[18, [0, 1]] - f[16, [0, 1]]
        r_arm_vec = f[19, [0, 1]] - f[17, [0, 1]]
        l_leg_vec = f[4, [0, 1]] - f[1, [0, 1]]
        r_leg_vec = f[5, [0, 1]] - f[2, [0, 1]]
        l_arm_ang = float(np.clip(math.degrees(math.atan2(l_arm_vec[0], -l_arm_vec[1])), -45, 45))
        r_arm_ang = float(np.clip(math.degrees(math.atan2(r_arm_vec[0], -r_arm_vec[1])), -45, 45))
        l_leg_ang = float(np.clip(math.degrees(math.atan2(l_leg_vec[0], -l_leg_vec[1])), -20, 20))
        r_leg_ang = float(np.clip(math.degrees(math.atan2(r_leg_vec[0], -r_leg_vec[1])), -20, 20))
        head_tilt = float(np.clip((f[15, 0] - f[12, 0]) * 30, -8, 8))
        seq.append({
            "squash_x": 0, "squash_y": 0,
            "parts": {
                "left_leg": (l_leg_ang, 0, bob_dy if bob_dy < 0 else 0),
                "right_leg": (r_leg_ang, 0, bob_dy if bob_dy < 0 else 0),
                "torso": (0, 0, bob_dy),
                "left_arm": (l_arm_ang, 0, bob_dy),
                "right_arm": (r_arm_ang, 0, bob_dy),
                "head": (head_tilt, 0, bob_dy),
            },
        })
    return seq


def _rotate_point(pt: tuple[float, float], origin: tuple[float, float], angle_deg: float) -> tuple[float, float]:
    """Rotate a 2D point counter-clockwise (PIL convention) around origin."""
    if not angle_deg:
        return pt
    rad = math.radians(-angle_deg)
    ox, oy = origin
    dx, dy = pt[0] - ox, pt[1] - oy
    return (ox + dx * math.cos(rad) - dy * math.sin(rad),
            oy + dx * math.sin(rad) + dy * math.cos(rad))


def _render_pose_sequence_assets(
    pose_sequence: list[dict[str, Any]],
    grid_size: tuple[int, int],
    pivots: dict[str, tuple[int, int]],
    cell_size: tuple[int, int],
    output_dir: Path,
    *,
    label: str,
    fps: int,
) -> tuple[Path, Path]:
    """Render raw 2D skeleton pose sequence as pose_sequence.gif and pose_sequence_sheet.png."""
    gw, gh = grid_size
    cw, ch = cell_size
    canvas_w, canvas_h = gw + GRID_PAD * 2, gh + GRID_PAD * 2
    sx, sy = cw / canvas_w, ch / canvas_h

    def to_px(pt: tuple[float, float]) -> tuple[float, float]:
        return ((pt[0] + GRID_PAD) * sx, (pt[1] + GRID_PAD) * sy)

    neck = pivots["head"]
    hip_y = (pivots["left_leg"][1] + pivots["right_leg"][1]) / 2
    pelvis = (neck[0], hip_y)
    head_top = (neck[0], max(1, round(gh * 0.12)))
    l_sh, r_sh = pivots["left_arm"], pivots["right_arm"]
    l_hip, r_hip = pivots["left_leg"], pivots["right_leg"]
    arm_len = max(3, round(gh * 0.16))
    leg_len = max(3, gh - hip_y - 1)
    l_hand = (max(1, l_sh[0] - round(gw * 0.12)), l_sh[1] + arm_len)
    r_hand = (min(gw - 2, r_sh[0] + round(gw * 0.12)), r_sh[1] + arm_len)
    l_foot = (l_hip[0], l_hip[1] + leg_len)
    r_foot = (r_hip[0], r_hip[1] + leg_len)

    pose_frames: list[Image.Image] = []
    for index, pose in enumerate(pose_sequence):
        img = Image.new("RGB", (cw, ch), "#f7f9fc")
        draw = ImageDraw.Draw(img)
        floor_y = to_px((0, gh - 1))[1]
        draw.line((12, floor_y, cw - 12, floor_y), fill="#cbd5e1", width=2)

        p = pose["parts"]
        t_dx, t_dy = p["torso"][1], p["torso"][2]
        h_ang, h_dx, h_dy = p["head"]
        la_ang, la_dx, la_dy = p["left_arm"]
        ra_ang, ra_dx, ra_dy = p["right_arm"]
        ll_ang, ll_dx, ll_dy = p["left_leg"]
        rl_ang, rl_dx, rl_dy = p["right_leg"]

        def xform(pt: tuple[float, float], piv: tuple[float, float], ang: float, dx: float, dy: float) -> tuple[float, float]:
            rp = _rotate_point(pt, piv, ang)
            return to_px((rp[0] + dx, rp[1] + dy))

        p_pelvis = to_px((pelvis[0] + t_dx, pelvis[1] + t_dy))
        p_neck = to_px((neck[0] + t_dx, neck[1] + t_dy))
        p_head = xform(head_top, neck, h_ang, h_dx, h_dy)
        p_lsh = to_px((l_sh[0] + la_dx, l_sh[1] + la_dy))
        p_rsh = to_px((r_sh[0] + ra_dx, r_sh[1] + ra_dy))
        p_lhand = xform(l_hand, l_sh, la_ang, la_dx, la_dy)
        p_rhand = xform(r_hand, r_sh, ra_ang, ra_dx, ra_dy)
        p_lhip = to_px((l_hip[0] + ll_dx, l_hip[1] + ll_dy))
        p_rhip = to_px((r_hip[0] + rl_dx, r_hip[1] + rl_dy))
        p_lfoot = xform(l_foot, l_hip, ll_ang, ll_dx, ll_dy)
        p_rfoot = xform(r_foot, r_hip, rl_ang, rl_dx, rl_dy)

        bones = [
            (p_pelvis, p_neck, "#344054"),
            (p_neck, p_head, "#344054"),
            (p_lsh, p_rsh, "#344054"),
            (p_lsh, p_lhand, "#1c6799"),
            (p_rsh, p_rhand, "#bb6652"),
            (p_pelvis, p_lhip, "#344054"),
            (p_pelvis, p_rhip, "#344054"),
            (p_lhip, p_lfoot, "#1c6799"),
            (p_rhip, p_rfoot, "#bb6652"),
        ]
        for a, b, color in bones:
            draw.line((a, b), fill=color, width=4)
        for jx, jy in (p_pelvis, p_neck, p_head, p_lsh, p_rsh, p_lhand, p_rhand, p_lhip, p_rhip, p_lfoot, p_rfoot):
            draw.ellipse((jx - 4, jy - 4, jx + 4, jy + 4), fill="#ffffff", outline="#29313d", width=2)
        draw.text((8, 7), f"pose {label} #{index + 1}", fill="#24292f")
        pose_frames.append(img)

    gif_path = output_dir / "pose_sequence.gif"
    pose_frames[0].save(gif_path, save_all=True, append_images=pose_frames[1:],
                        duration=round(1000 / fps), loop=0)
    cols = min(4, len(pose_frames))
    rows = math.ceil(len(pose_frames) / cols)
    sheet = Image.new("RGB", (cw * cols, ch * rows), "white")
    for index, pf in enumerate(pose_frames):
        sheet.paste(pf, ((index % cols) * cw, (index // cols) * ch))
    sheet_path = output_dir / "pose_sequence_sheet.png"
    sheet.save(sheet_path)
    return gif_path, sheet_path


def render_pose_sequence(
    sprite: Image.Image,
    output_dir: Path,
    pose_sequence: list[dict[str, Any]],
    *,
    label: str = "custom",
    fps: int = 8,
    prompt: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Render any pose sequence on the character's auto-detected native pixel grid."""
    gw, gh = estimate_grid_size(sprite)
    grid = to_native_grid(sprite, gw, gh)
    parts, pivots = segment_grid_parts(grid)
    underlay = _build_general_underlay(grid, parts, pivots)
    canvas_size = (gw + GRID_PAD * 2, gh + GRID_PAD * 2)
    up_w, up_h = canvas_size[0] * UPSCALE, canvas_size[1] * UPSCALE

    output_dir.mkdir(parents=True, exist_ok=True)
    grid.save(output_dir / "native_grid_source.png")
    previews: list[Image.Image] = []
    upscaled_frames: list[Image.Image] = []

    for index, pose in enumerate(pose_sequence):
        frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        _, t_dx, t_dy = pose["parts"]["torso"]
        u_layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        u_layer.paste(underlay, (GRID_PAD + int(round(t_dx)), GRID_PAD + int(round(t_dy))))
        frame.alpha_composite(u_layer)

        for name in ("left_leg", "right_leg", "torso", "left_arm", "right_arm", "head"):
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

        sx, sy = pose.get("squash_x", 0), pose.get("squash_y", 0)
        if sx or sy:
            bbox = frame.getbbox()
            if bbox:
                cropped = frame.crop(bbox)
                nw, nh = max(4, cropped.width + sx), max(4, cropped.height + sy)
                squashed = cropped.resize((nw, nh), Image.Resampling.NEAREST)
                new_frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
                new_frame.paste(squashed, (bbox[0] - (nw - cropped.width) // 2, bbox[3] - nh))
                frame = new_frame

        if index != 0:
            frame = _fill_enclosed_holes(frame)

        upscaled = frame.resize((up_w, up_h), Image.Resampling.NEAREST)
        upscaled.save(output_dir / f"frame_{index:02}.png")
        upscaled_frames.append(upscaled)
        bg = Image.new("RGB", (up_w, up_h), "#f1f3f5")
        bg.paste(upscaled, mask=upscaled.getchannel("A"))
        previews.append(bg.resize((266, round(266 * up_h / up_w)), Image.Resampling.NEAREST))

    # Clean game-engine-ready transparent RGBA horizontal strip + Aseprite/TexturePacker JSON.
    strip_w = up_w * len(upscaled_frames)
    strip = Image.new("RGBA", (strip_w, up_h), (0, 0, 0, 0))
    duration_ms = round(1000 / fps)
    atlas_frames: dict[str, Any] = {}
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
    spritesheet_path = output_dir / "spritesheet.png"
    strip.save(spritesheet_path)
    spritesheet_json_path = output_dir / "spritesheet.json"
    spritesheet_json_path.write_text(json.dumps({
        "frames": atlas_frames,
        "meta": {
            "app": "sprite-generator",
            "format": "RGBA8888",
            "size": {"w": strip_w, "h": up_h},
            "scale": 1,
            "fps": fps,
            "pivot": {"x": 0.5, "y": round((GRID_PAD + gh) / canvas_size[1], 4)},
            "frameTags": [
                {"name": label, "from": 0, "to": len(upscaled_frames) - 1, "direction": "forward"}
            ],
        },
    }, indent=2) + "\n", encoding="utf-8")

    previews[0].save(output_dir / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=round(1000 / fps), loop=0)
    cell_w, cell_h = previews[0].size
    cols = min(4, len(previews))
    rows = math.ceil(len(previews) / cols)
    sheet = Image.new("RGB", (cell_w * cols, (cell_h + 28) * rows), "white")
    draw = ImageDraw.Draw(sheet)
    for index, preview in enumerate(previews):
        x, y = (index % cols) * cell_w, (index // cols) * (cell_h + 28)
        draw.text((x + 8, y + 7), f"{label} #{index + 1}", fill="#24292f")
        sheet.paste(preview, (x, y + 28))
    sheet_path = output_dir / "contact_sheet.png"
    sheet.save(sheet_path)

    pose_gif_path, pose_sheet_path = _render_pose_sequence_assets(
        pose_sequence, (gw, gh), pivots, (cell_w, cell_h), output_dir, label=label, fps=fps
    )

    manifest = {
        "label": label,
        "prompt": prompt,
        "native_grid": [gw, gh],
        "upscale": UPSCALE,
        "fps": fps,
        "frame_count": len(previews),
        "pivots": pivots,
        "spritesheet": spritesheet_path.name,
        "spritesheet_json": spritesheet_json_path.name,
        "pose_sequence_gif": pose_gif_path.name,
        "pose_sequence_sheet": pose_sheet_path.name,
        "note": note,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "output_dir": str(output_dir),
        "spritesheet": str(spritesheet_path),
        "spritesheet_json": str(spritesheet_json_path),
        "contact_sheet": str(sheet_path),
        "pose_sequence_gif": str(pose_gif_path),
        "pose_sequence_sheet": str(pose_sheet_path),
        "manifest": manifest,
    }
