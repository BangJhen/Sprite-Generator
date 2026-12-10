"""CLI for exporting MLD poses to OpenPose 2D and packing Colab-rendered frames."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .colab_bridge import export_mld_to_openpose, pack_rendered_frames_to_spritesheet


def main() -> int:
    parser = argparse.ArgumentParser(description="Colab GPU bridge for Sprite-Generator.")
    sub = parser.add_subparsers(dest="command", required=True)

    exp = sub.add_parser("export-pose", help="Convert MLD .npy to OpenPose 2D skeleton PNGs + GIF.")
    exp.add_argument("--mld", type=Path, required=True)
    exp.add_argument("--output", type=Path, required=True)
    exp.add_argument("--facing", choices=("right", "left", "front"), default="right")
    exp.add_argument("--samples", type=int, default=16)
    exp.add_argument("--fps", type=int, default=12)

    pack = sub.add_parser("pack-frames", help="Extract & pack Colab PNG frames into spritesheet.png + JSON.")
    pack.add_argument("--input", type=Path, required=True)
    pack.add_argument("--output", type=Path, required=True)
    pack.add_argument("--label", default="cloud_anim")
    pack.add_argument("--frames", type=int, default=8)
    pack.add_argument("--fps", type=int, default=8)
    pack.add_argument("--grid-width", type=int, default=36, help="Snap to pixel grid width (0 to keep original)")

    args = parser.parse_args()
    try:
        if args.command == "export-pose":
            out = export_mld_to_openpose(
                args.mld, args.output, facing=args.facing, sample_count=args.samples, fps=args.fps
            )
            print(f"Exported {out['frame_count']} OpenPose frames: {out['pose_gif']}")
        elif args.command == "pack-frames":
            gw = None if args.grid_width <= 0 else args.grid_width
            out = pack_rendered_frames_to_spritesheet(
                args.input, args.output, label=args.label, frame_count=args.frames, fps=args.fps, grid_width=gw
            )
            print(f"Packed {out['frame_count']} frames: {out['spritesheet']}")
    except (OSError, ValueError, FileNotFoundError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
