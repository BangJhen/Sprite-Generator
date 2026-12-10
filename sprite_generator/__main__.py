"""Command-line entry point for the Python backend."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .extraction import ExtractionError, extract_character, save_extraction
from .pixel_grid import (
    preset_pose_sequence,
    render_pose_sequence,
    retarget_mld_to_grid_poses,
)
from .rig import generate_animation, resolve_animation_prompt


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract a character or animate it from an image + text prompt / MLD / pose JSON."
    )
    parser.add_argument("input", type=Path, help="Source PNG, JPEG, or another Pillow-supported image")
    parser.add_argument("--prompt", type=str, help="Animation text prompt (e.g. 'menyerang', 'lompat', 'makan')")
    parser.add_argument("--mld", type=Path, help="Optional MLD (T, 22, 3) .npy motion file to retarget")
    parser.add_argument("--pose-json", type=Path, help="Optional custom pose sequence JSON file")
    parser.add_argument("--pixel-grid", action="store_true",
                        help="Use native pixel-grid pipeline (recommended for pixel-art characters)")
    parser.add_argument("--rig", type=Path, help="Optional custom rig JSON instead of auto-rigging")
    parser.add_argument("--output", type=Path, help="Output directory; default: output/<input stem>")
    parser.add_argument("--method", choices=("auto", "alpha", "flat"), default="auto")
    parser.add_argument("--padding", type=int, default=0, help="Extra transparent pixels around the crop")
    parser.add_argument("--tolerance", type=int, default=20, help="Flat-background color tolerance, 0-255")
    args = parser.parse_args()
    destination = args.output or Path("output") / args.input.stem

    try:
        with Image.open(args.input) as source:
            result = extract_character(source, method=args.method, padding=args.padding, tolerance=args.tolerance)
        if args.prompt is None and args.mld is None and args.pose_json is None:
            save_extraction(result, destination, source_name=args.input.name)
            print(f"Extracted with {result.method}: {destination}")
            return 0

        if args.mld is not None:
            poses = retarget_mld_to_grid_poses(args.mld)
            out = render_pose_sequence(result.cropped, destination, poses, label=args.mld.stem)
            print(f"Retargeted MLD [{args.mld.name}]: {out['contact_sheet']}")
            return 0

        if args.pose_json is not None:
            poses = json.loads(args.pose_json.read_text(encoding="utf-8"))
            out = render_pose_sequence(result.cropped, destination, poses, label=args.pose_json.stem)
            print(f"Rendered custom pose JSON [{args.pose_json.name}]: {out['contact_sheet']}")
            return 0

        intent = resolve_animation_prompt(args.prompt)
        if args.pixel_grid:
            poses = preset_pose_sequence(intent["mode"])
            out = render_pose_sequence(
                result.cropped, destination, poses,
                label=intent["mode"], fps=intent["fps"],
                prompt=args.prompt, note=intent["note"],
            )
            print(f"Pixel-grid [{intent['mode']} @ {intent['fps']} fps]: {out['contact_sheet']}")
        else:
            custom_rig = json.loads(args.rig.read_text(encoding="utf-8")) if args.rig else None
            out = generate_animation(
                result.cropped,
                destination,
                mode=intent["mode"],
                rig=custom_rig,
                fps=intent["fps"],
                prompt=args.prompt,
                note=intent["note"],
                source_label=args.input.name,
            )
            print(f"Animated [{intent['mode']} @ {intent['fps']} fps]: {out['contact_sheet']}")
        if intent["note"]:
            print(f"Note: {intent['note']}")
    except (OSError, UnidentifiedImageError, ExtractionError, ValueError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
