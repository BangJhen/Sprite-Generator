"""Generate inspectable 2D joint sequences from a manually reviewed rig."""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw


REQUIRED_JOINTS = {
    "pelvis", "chest", "neck", "head",
    "left_shoulder", "left_elbow", "left_wrist", "right_shoulder", "right_elbow", "right_wrist",
    "left_hip", "left_knee", "left_ankle", "left_toe",
    "right_hip", "right_knee", "right_ankle", "right_toe",
}

BONES = [
    ("pelvis", "chest"), ("chest", "neck"), ("neck", "head"),
    ("chest", "left_shoulder"), ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
    ("chest", "right_shoulder"), ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"),
    ("pelvis", "left_hip"), ("left_hip", "left_knee"), ("left_knee", "left_ankle"), ("left_ankle", "left_toe"),
    ("pelvis", "right_hip"), ("right_hip", "right_knee"), ("right_knee", "right_ankle"), ("right_ankle", "right_toe"),
]


def load_rig(path: Path) -> dict:
    """Read and validate a pixel-coordinate humanoid rig."""
    rig = json.loads(Path(path).read_text(encoding="utf-8"))
    if rig.get("schema_version") != 1:
        raise ValueError("Unsupported rig schema_version.")
    width, height = rig["image_size"]
    if width <= 0 or height <= 0:
        raise ValueError("Rig image_size must be positive.")
    missing = REQUIRED_JOINTS - rig["joints"].keys()
    if missing:
        raise ValueError(f"Rig is missing joints: {', '.join(sorted(missing))}")
    for name, point in rig["joints"].items():
        if len(point) != 2 or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in point):
            raise ValueError(f"Invalid joint: {name}")
        if not 0 <= point[0] < width or not 0 <= point[1] < height:
            raise ValueError(f"Joint outside image: {name}")
    return rig


def _solve_bend(start: tuple[float, float], target: tuple[float, float], original: dict,
                first: str, middle: str, last: str):
    """Two-bone IK; project an unreachable end point onto the reachable arc."""
    base_start = original[first]
    base_bend = original[middle]
    base_end = original[last]
    upper = math.dist(base_start, base_bend)
    lower = math.dist(base_bend, base_end)
    dx, dy = target[0] - start[0], target[1] - start[1]
    distance = math.hypot(dx, dy)
    if distance < 1e-9:
        dx, dy, distance = 0.0, 1.0, 1.0
    ux, uy = dx / distance, dy / distance
    reach = min(max(distance, abs(upper - lower) + 1e-6), upper + lower - 1e-6)
    actual_end = (start[0] + ux * reach, start[1] + uy * reach)
    along = (upper * upper - lower * lower + reach * reach) / (2 * reach)
    across = math.sqrt(max(0.0, upper * upper - along * along))
    base_dx, base_dy = base_end[0] - base_start[0], base_end[1] - base_start[1]
    bend = base_dx * (base_bend[1] - base_start[1]) - base_dy * (base_bend[0] - base_start[0])
    side_sign = 1 if bend >= 0 else -1
    middle_point = (start[0] + ux * along - side_sign * uy * across,
                    start[1] + uy * along + side_sign * ux * across)
    return middle_point, actual_end


def _solve_knee(hip: tuple[float, float], ankle: tuple[float, float], original: dict, side: str):
    return _solve_bend(hip, ankle, original, f"{side}_hip", f"{side}_knee", f"{side}_ankle")


def _keep_hands_near_pockets(joints: dict, base: dict) -> None:
    for side in ("left", "right"):
        shoulder_name, elbow_name, wrist_name = (f"{side}_{part}" for part in ("shoulder", "elbow", "wrist"))
        elbow, wrist = _solve_bend(joints[shoulder_name], joints[wrist_name], base,
                                   shoulder_name, elbow_name, wrist_name)
        joints[elbow_name] = elbow
        joints[wrist_name] = wrist


def _sample_keys(progress: float, keys: tuple[tuple[float, float], ...]) -> float:
    """Interpolate a small motion curve with zero velocity at its key poses."""
    for (start_time, start_value), (end_time, end_value) in zip(keys, keys[1:]):
        if progress <= end_time:
            fraction = max(0.0, min(1.0, (progress - start_time) / (end_time - start_time)))
            eased = fraction * fraction * (3 - 2 * fraction)
            return start_value + (end_value - start_value) * eased
    return keys[-1][1]


def _smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def _hermite(start: float, end: float, start_velocity: float, end_velocity: float,
             fraction: float, duration: float) -> float:
    t = max(0.0, min(1.0, fraction))
    return ((2 * t**3 - 3 * t**2 + 1) * start
            + (t**3 - 2 * t**2 + t) * start_velocity * duration
            + (-2 * t**3 + 3 * t**2) * end
            + (t**3 - t**2) * end_velocity * duration)


def _jump_root_y(progress: float, intensity: float) -> float:
    """Crouch, accelerate into a ballistic arc, then absorb the landing."""
    crouch = 28.0 * intensity
    height = 135.0 * intensity
    compression = 25.0 * intensity
    launch, landing = 0.29, 0.82
    flight_velocity = 4 * height / (landing - launch)
    if progress <= 0.16:
        return crouch * _smoothstep(progress / 0.16)
    if progress < launch:
        return _hermite(crouch, 0.0, 0.0, -flight_velocity,
                        (progress - 0.16) / (launch - 0.16), launch - 0.16)
    if progress < landing:
        airborne = (progress - launch) / (landing - launch)
        return -4 * height * airborne * (1 - airborne)
    if progress <= 0.90:
        return _hermite(0.0, compression, flight_velocity, 0.0,
                        (progress - landing) / (0.90 - landing), 0.90 - landing)
    return compression * (1 - _smoothstep((progress - 0.90) / 0.10))


def _animate_jump_arms(joints: dict, base: dict, arm_raise: float, *, side_view: bool = False) -> None:
    """Rotate each arm's two bones while preserving their original lengths."""
    targets = (("left", (0.45, -0.90), (0.55, -0.84)),
               ("right", (0.75, -0.66), (0.80, -0.60))) if side_view else (
               ("left", (-0.95, 0.30), (0.40, -0.90)),
               ("right", (0.95, 0.30), (-0.40, -0.90)))
    for side, upper_target, lower_target in targets:
        shoulder_name, elbow_name, wrist_name = (f"{side}_{part}" for part in ("shoulder", "elbow", "wrist"))
        shoulder = joints[shoulder_name]
        upper_vector = (base[elbow_name][0] - base[shoulder_name][0],
                        base[elbow_name][1] - base[shoulder_name][1])
        lower_vector = (base[wrist_name][0] - base[elbow_name][0],
                        base[wrist_name][1] - base[elbow_name][1])
        lengths = (math.hypot(*upper_vector), math.hypot(*lower_vector))
        angles = []
        for vector, target in ((upper_vector, upper_target), (lower_vector, lower_target)):
            base_angle = math.atan2(vector[1], vector[0])
            target_angle = math.atan2(target[1], target[0])
            change = (target_angle - base_angle + math.pi) % (2 * math.pi) - math.pi
            angles.append(base_angle + arm_raise * change)
        elbow = (shoulder[0] + lengths[0] * math.cos(angles[0]),
                 shoulder[1] + lengths[0] * math.sin(angles[0]))
        wrist = (elbow[0] + lengths[1] * math.cos(angles[1]),
                 elbow[1] + lengths[1] * math.sin(angles[1]))
        joints[elbow_name] = elbow
        joints[wrist_name] = wrist


def _jump_pose(base: dict, phase: float, intensity: float, *, side_view: bool = False) -> dict:
    progress = max(0.0, min(1.0, phase / (2 * math.pi)))
    body_y = _jump_root_y(progress, intensity)
    sway = intensity * _sample_keys(progress, (
        (0.0, 0.0), (0.16, -5.0), (0.29, 3.0), (0.55, 2.0),
        (0.82, 0.0), (0.90, -2.0), (1.0, 0.0),
    ))
    chest_lag = intensity * _sample_keys(progress, (
        (0.0, 0.0), (0.16, -5.0), (0.29, 9.0), (0.55, 0.0),
        (0.82, -4.0), (0.90, 3.0), (1.0, 0.0),
    ))
    head_lag = intensity * _sample_keys(progress, (
        (0.0, 0.0), (0.16, -9.0), (0.29, 14.0), (0.55, 3.0),
        (0.82, -8.0), (0.90, 10.0), (1.0, 0.0),
    ))
    arm_raise = _sample_keys(progress, (
        (0.0, 0.0), (0.16, -0.12), (0.29, 0.78), (0.52, 1.0),
        (0.72, 0.68), (0.82, 0.32), (0.90, -0.08), (1.0, 0.0),
    )) * min(1.0, intensity / 0.5)
    joints = {name: (x + sway, y + body_y) for name, (x, y) in base.items()}
    for name in ("chest", "neck", "left_shoulder", "right_shoulder"):
        x, y = joints[name]
        joints[name] = (x - sway * 0.3, y + chest_lag)
    x, y = joints["head"]
    joints["head"] = (x - sway * 0.5, y + head_lag)
    _animate_jump_arms(joints, base, arm_raise, side_view=side_view)

    contacts = {}
    for side, direction in (("left", -1), ("right", 1)):
        ankle_name = f"{side}_ankle"
        takeoff = 0.27 if side == "left" else 0.29
        landing = 0.82 if side == "left" else 0.84
        contact = intensity == 0 or progress <= takeoff or progress >= landing
        if contact:
            foot_y = 0.0
        elif progress < 0.33:
            early = _smoothstep((progress - takeoff) / (0.33 - takeoff))
            foot_y = min(-5.0 * intensity * early, body_y)
        elif progress >= 0.82:
            foot_y = -8.0 * intensity * (1 - _smoothstep((progress - 0.82) / 0.02))
        else:
            delay = 0.0 if side == "left" else 0.04
            tuck = intensity * _sample_keys(progress, (
                (0.0, 0.0), (0.33, 0.0), (0.52 + delay, 60.0 if side == "left" else 40.0),
                (0.72 + delay, 25.0), (0.82, 0.0 if side == "left" else 8.0), (1.0, 0.0),
            ))
            foot_y = body_y - tuck
        airborne_fraction = (progress - 0.29) / (0.82 - 0.29)
        spread = 12.0 * intensity * math.sin(math.pi * airborne_fraction) if 0 < airborne_fraction < 1 else 0.0
        wanted = (base[ankle_name][0] + direction * spread,
                  base[ankle_name][1] + foot_y)
        knee, ankle = _solve_knee(joints[f"{side}_hip"], wanted, base, side)
        joints[f"{side}_knee"] = knee
        joints[ankle_name] = ankle
        joints[f"{side}_toe"] = (
            ankle[0] + base[f"{side}_toe"][0] - base[ankle_name][0],
            ankle[1] + base[f"{side}_toe"][1] - base[ankle_name][1],
        )
        contacts[side] = contact
    return {"joints": joints, "foot_contact": contacts}


def _side_rig(base: dict) -> dict:
    """Approximate a right-facing profile from a single front-view rig."""
    center = base["pelvis"][0]
    side = dict(base)
    for name, dx, dy in (("pelvis", 0, 50), ("chest", 12, 50),
                         ("neck", 23, 50), ("head", 58, 50)):
        side[name] = (center + dx, base[name][1] + dy)
    for limb, depth in (("left", -1), ("right", 1)):
        side[f"{limb}_shoulder"] = (center + 8 * depth, base[f"{limb}_shoulder"][1] + 50)
        side[f"{limb}_elbow"] = (center + 65 * depth, base[f"{limb}_elbow"][1] + 50)
        side[f"{limb}_wrist"] = (center + 8 * depth, base[f"{limb}_wrist"][1] + 50)
        side[f"{limb}_hip"] = (center + 4 * depth, 776.0)
        side[f"{limb}_knee"] = (center + 60, 1050.0)
        side[f"{limb}_ankle"] = (center + 4 * depth, 1336.0)
        side[f"{limb}_toe"] = (center + 45 + 4 * depth, 1395.0)
    return side


def _side_walk_pose(base: dict, phase: float, intensity: float, facing: str) -> dict:
    center = base["pelvis"][0]
    side = _side_rig(base)
    cycle = (phase % (2 * math.pi)) / (2 * math.pi)
    stride = 130.0 * intensity
    lift = 62.0 * intensity
    bob = 5.0 * intensity * (1 - math.cos(4 * math.pi * cycle)) / 2
    joints = dict(side)
    for name in ("pelvis", "chest", "neck", "head", "left_hip", "right_hip",
                 "left_shoulder", "right_shoulder"):
        x, y = joints[name]
        joints[name] = (x, y + bob)
    contacts = {}
    for limb, offset in (("left", 0.0), ("right", 0.5)):
        local = (cycle + offset) % 1.0
        contact = local < 0.5 or intensity == 0
        contacts[limb] = contact
        if contact:
            ankle_x = center + stride * (0.5 - 2 * local)
            ankle_y = side[f"{limb}_ankle"][1]
        else:
            swing = (local - 0.5) * 2
            ankle_x = center + stride * (_smoothstep(swing) - 0.5)
            ankle_y = side[f"{limb}_ankle"][1] - lift * math.sin(math.pi * swing)
        knee, ankle = _solve_knee(joints[f"{limb}_hip"], (ankle_x, ankle_y), side, limb)
        joints[f"{limb}_knee"] = knee
        joints[f"{limb}_ankle"] = ankle
        toe_dx = 45.0
        joints[f"{limb}_toe"] = (ankle[0] + toe_dx, ankle[1] + 59.0)
        hand_target = (center - 0.65 * (ankle_x - center), side[f"{limb}_wrist"][1] + bob)
        elbow, wrist = _solve_bend(joints[f"{limb}_shoulder"], hand_target, side,
                                   f"{limb}_shoulder", f"{limb}_elbow", f"{limb}_wrist")
        joints[f"{limb}_elbow"] = elbow
        joints[f"{limb}_wrist"] = wrist
    root_motion = 2 * stride * cycle
    if facing == "left":
        joints = {name: (2 * center - x, y) for name, (x, y) in joints.items()}
        root_motion = -root_motion
    return {"joints": joints, "foot_contact": contacts, "root_motion_x": root_motion}


def _mirror_pose(pose: dict, center: float) -> dict:
    pose["joints"] = {name: (2 * center - x, y) for name, (x, y) in pose["joints"].items()}
    return pose


def pose_at_phase(rig: dict, animation: str, phase: float, *, intensity: float = 0.6,
                  facing: str | None = None) -> dict:
    """Sample an idle/walk cycle or one jump across phase 0 to 2π."""
    if animation not in {"idle", "walk", "jump"}:
        raise ValueError("Animation must be idle, walk, or jump.")
    if not 0 <= intensity <= 1:
        raise ValueError("Intensity must be between 0 and 1.")
    facing = facing or ("right" if animation == "walk" else "front")
    if facing not in {"front", "right", "left"}:
        raise ValueError("facing must be front, right, or left.")
    base = {name: (float(x), float(y)) for name, (x, y) in rig["joints"].items()}
    if animation == "walk" and facing != "front":
        return _side_walk_pose(base, phase, intensity, facing)
    center = base["pelvis"][0]
    if facing != "front":
        base = _side_rig(base)
    if animation == "jump":
        pose = _jump_pose(base, phase, intensity, side_view=facing != "front")
        return _mirror_pose(pose, center) if facing == "left" else pose
    joints = dict(base)
    phase = phase % (2 * math.pi)

    if animation == "idle":
        breath = 2.5 * intensity * math.sin(phase)
        sway = 2.5 * intensity * math.sin(phase - math.pi / 5)
        for name in ("chest", "neck", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow"):
            x, y = base[name]
            joints[name] = (x + sway, y - breath)
        for side, direction in (("left", -1), ("right", 1)):
            x, y = joints[f"{side}_shoulder"]
            joints[f"{side}_shoulder"] = (x + direction * breath, y)
            x, y = joints[f"{side}_elbow"]
            joints[f"{side}_elbow"] = (x + direction * breath * 0.5, y)
        x, y = base["head"]
        joints["head"] = (x + sway * 0.7, y - 1.2 * intensity * math.sin(phase - math.pi / 4))
        _keep_hands_near_pockets(joints, base)
        pose = {"joints": joints, "foot_contact": {"left": True, "right": True}}
        return _mirror_pose(pose, center) if facing == "left" else pose

    # A front-view walk alternates a planted leg with a lifted passing leg.
    # Weight shifts toward the planted side; hands remain near the pockets.
    cycle = phase / (2 * math.pi)
    sway = -10.0 * intensity * math.sin(phase)
    bob = 5.0 * intensity * (1 + math.sin(2 * phase))
    for name in ("pelvis", "left_hip", "right_hip", "left_wrist", "right_wrist"):
        x, y = base[name]
        joints[name] = (x + sway, y + bob)
    for name in ("chest", "neck", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow"):
        x, y = base[name]
        joints[name] = (x - sway * 0.35, y + bob)
    x, y = base["head"]
    joints["head"] = (x - sway * 0.2, y + bob - 1.5 * intensity * math.sin(2 * phase - 0.5))

    contacts = {}
    for side, offset, inward in (("left", 0.0, 1), ("right", 0.5, -1)):
        ankle_name = f"{side}_ankle"
        local = (cycle + offset) % 1.0
        contacts[side] = local <= 0.60 or intensity == 0
        if contacts[side]:
            wanted_ankle = base[ankle_name]
        else:
            swing = (local - 0.60) / 0.40
            arc = math.sin(math.pi * _smoothstep(swing))
            wanted_ankle = (base[ankle_name][0] + inward * 38.0 * intensity * arc,
                            base[ankle_name][1] - 46.0 * intensity * arc)

        knee, ankle = _solve_knee(joints[f"{side}_hip"], wanted_ankle, base, side)
        joints[f"{side}_knee"] = knee
        joints[ankle_name] = ankle
        toe_offset = (base[f"{side}_toe"][0] - base[ankle_name][0],
                      base[f"{side}_toe"][1] - base[ankle_name][1])
        joints[f"{side}_toe"] = (joints[ankle_name][0] + toe_offset[0],
                                 joints[ankle_name][1] + toe_offset[1])

    _keep_hands_near_pockets(joints, base)
    return {"joints": joints, "foot_contact": contacts}


def _pose_name(animation: str, progress: float) -> str:
    if animation == "idle":
        return "inhale" if math.sin(2 * math.pi * progress) > 0 else "exhale"
    if animation == "walk":
        names = ("contact", "down", "passing", "high")
        return names[min(3, int(((progress * 2) % 1.0) * 4))]
    for until, name in (
        (0.01, "neutral"), (0.16, "anticipation"), (0.29, "takeoff"),
        (0.53, "ascent"), (0.63, "apex"), (0.82, "descent"),
        (0.90, "landing"), (1.01, "recovery"),
    ):
        if progress < until:
            return name
    return "recovery"


def generate_pose_sequence(rig: dict, animation: str, *, frame_count: int = 8, fps: int = 10,
                           intensity: float = 0.6, facing: str | None = None) -> dict:
    """Sample a loop or one jump, including its landing pose."""
    if not 4 <= frame_count <= 64:
        raise ValueError("frame_count must be between 4 and 64.")
    if not 1 <= fps <= 60:
        raise ValueError("fps must be between 1 and 60.")
    facing = facing or ("right" if animation == "walk" else "front")
    frames = []
    for index in range(frame_count):
        progress = index / (frame_count - 1) if animation == "jump" else index / frame_count
        phase = 2 * math.pi * progress
        pose = pose_at_phase(rig, animation, phase, intensity=intensity, facing=facing)
        frames.append({"index": index, "time_seconds": round(index / fps, 6),
                       "phase_radians": round(phase, 6), "progress": round(progress, 6),
                       "pose_name": _pose_name(animation, progress), **pose})
    return {"schema_version": 1, "animation": animation, "facing": facing,
            "loop": animation != "jump", "fps": fps,
            "frame_count": frame_count, "intensity": intensity,
            "source_image": rig["source_image"], "image_size": rig["image_size"],
            "profile": rig["profile"], "frames": frames}


def _draw_pose(rig: dict, frame: dict, *, size: tuple[int, int] = (384, 512)) -> Image.Image:
    image = Image.new("RGB", size, (247, 249, 252))
    draw = ImageDraw.Draw(image)
    scale = min((size[0] - 12) / rig["image_size"][0], (size[1] - 12) / rig["image_size"][1])
    x_offset = (size[0] - rig["image_size"][0] * scale) / 2
    y_offset = (size[1] - rig["image_size"][1] * scale) / 2
    points = {name: (round(x * scale + x_offset), round(y * scale + y_offset))
              for name, (x, y) in frame["joints"].items()}
    draw.line((0, size[1] - 8, size[0], size[1] - 8), fill=(207, 215, 224), width=2)
    for start, end in BONES:
        color = (36, 78, 118) if "left" in start or "left" in end else (171, 72, 56) if "right" in start or "right" in end else (55, 62, 73)
        draw.line((points[start], points[end]), fill=color, width=4, joint="curve")
    for point in points.values():
        x, y = point
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(250, 250, 250), outline=(37, 45, 57), width=1)
    label = f"{frame['index'] + 1:02d}  {frame.get('pose_name', 'pose').upper()}"
    draw.text((12, 10), label, fill=(37, 45, 57))
    return image


def save_pose_sequence(sequence: dict, rig: dict, output: Path) -> None:
    """Write pose JSON, an animated skeleton preview, and a contact sheet."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "pose_sequence.json").write_text(json.dumps(sequence, indent=2) + "\n", encoding="utf-8")
    previews = [_draw_pose(rig, frame) for frame in sequence["frames"]]
    gif_options = {"save_all": True, "append_images": previews[1:],
                   "duration": round(1000 / sequence["fps"]), "optimize": False}
    if sequence["loop"]:
        gif_options["loop"] = 0
    previews[0].save(output / "pose_preview.gif", **gif_options)
    columns = min(5, len(previews))
    rows = math.ceil(len(previews) / columns)
    sheet = Image.new("RGB", (previews[0].width * columns, previews[0].height * rows), "white")
    for index, preview in enumerate(previews):
        sheet.paste(preview, ((index % columns) * preview.width, (index // columns) * preview.height))
    sheet.save(output / "pose_contact_sheet.png")
