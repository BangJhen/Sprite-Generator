"""Generate a pose sequence without rendering character pixels."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pose import generate_pose_sequence, load_rig, save_pose_sequence


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate idle, walk, or jump joint poses from a rig JSON file.")
    parser.add_argument("--rig", type=Path, required=True)
    parser.add_argument("--animation", choices=("idle", "walk", "jump"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument("--intensity", type=float, default=0.6)
    parser.add_argument("--facing", choices=("front", "right", "left"),
                        help="Direction; walk defaults to right, idle/jump to front.")
    args = parser.parse_args()
    try:
        rig = load_rig(args.rig)
        sequence = generate_pose_sequence(rig, args.animation, frame_count=args.frames,
                                          fps=args.fps, intensity=args.intensity,
                                          facing=args.facing)
        save_pose_sequence(sequence, rig, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Pose generation failed: {error}", file=sys.stderr)
        return 2
    print(f"Generated {len(sequence['frames'])} {args.animation} poses: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
