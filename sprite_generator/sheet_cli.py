"""CLI to generate (via FLUX.1 Kontext / Gemini) or slice a sprite sheet grid."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .sheet_generator import generate_and_slice_sprite_sheet
from .sheet_slicer import slice_sprite_sheet


def main() -> int:
    # Backward-compatible: if first arg is a file path (no subcommand), treat as slice.
    argv = sys.argv[1:]
    if argv and argv[0] not in ("slice", "generate", "-h", "--help"):
        argv = ["slice", *argv]

    parser = argparse.ArgumentParser(description="Generate or slice sprite sheet grids.")
    sub = parser.add_subparsers(dest="command", required=True)

    sl = sub.add_parser("slice", help="Slice an existing cols x rows sprite sheet PNG.")
    sl.add_argument("input", type=Path)
    sl.add_argument("--output", type=Path, required=True)
    sl.add_argument("--cols", type=int, default=4)
    sl.add_argument("--rows", type=int, default=2)
    sl.add_argument("--label", default="anim")
    sl.add_argument("--fps", type=int, default=10)
    sl.add_argument("--tolerance", type=int, default=28)
    sl.add_argument("--grid-width", type=int, default=0)

    gen = sub.add_parser("generate", help="Generate a 4x2 sprite sheet via FLUX.1 Kontext or Gemini, then slice.")
    gen.add_argument("input", type=Path, help="Reference character image PNG/JPG")
    gen.add_argument("--prompt", required=True, help="Action description (e.g. 'menyerang dengan pedang')")
    gen.add_argument("--output", type=Path, required=True)
    gen.add_argument("--provider", choices=("together", "flux", "gemini"), default="together")
    gen.add_argument("--model", default=None, help="Override model ID (e.g. black-forest-labs/FLUX.2-dev, google/flash-image-2.5)")
    gen.add_argument("--cols", type=int, default=4)
    gen.add_argument("--rows", type=int, default=2)
    gen.add_argument("--facing", choices=("right", "left", "front"), default="right")
    gen.add_argument("--label", default="anim")
    gen.add_argument("--fps", type=int, default=10)

    args = parser.parse_args(argv)
    try:
        if args.command == "slice":
            gw = None if args.grid_width <= 0 else args.grid_width
            res = slice_sprite_sheet(
                args.input, args.output,
                cols=args.cols, rows=args.rows, label=args.label,
                fps=args.fps, bg_tolerance=args.tolerance, grid_width=gw,
            )
            print(f"Sliced {res['frame_count']} frames -> {res['spritesheet']}")
        elif args.command == "generate":
            res = generate_and_slice_sprite_sheet(
                args.input, args.prompt, args.output,
                provider=args.provider, model=args.model,
                cols=args.cols, rows=args.rows, facing=args.facing,
                label=args.label, fps=args.fps,
            )
            print(f"Generated & sliced {res['frame_count']} frames -> {res['spritesheet']}")
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
