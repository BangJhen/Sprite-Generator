"""Make a lossless motion proof from an existing pixel-art character.

This deliberately moves the entire cutout on integer coordinates. It proves
identity preservation, not articulated jumping or a new camera angle.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.extraction import extract_character, save_extraction


ROOT = Path(__file__).resolve().parents[1]
# A short anticipation, ascent, apex and landing arc. No pixel is repainted.
OFFSETS = ((0, 0), (0, 9), (4, -25), (10, -78), (16, -96), (21, -57), (24, -13), (24, 0))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "assets/pixel_character_reference.png")
    parser.add_argument("--output", type=Path, default=ROOT / "output/pixel_character/hop_preserved")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    source = Image.open(args.input)
    extracted = extract_character(source, method="flat", tolerance=20)
    save_extraction(extracted, args.output, source_name=str(args.input))
    sprite = extracted.cropped
    canvas_size = (sprite.width + 140, sprite.height + 220)
    origin = (65, 125)
    frames = []
    records = []
    for index, (dx, dy) in enumerate(OFFSETS):
        x, y = origin[0] + dx, origin[1] + dy
        frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        frame.paste(sprite, (x, y))
        # Since the sprite is only translated, this must be pixel-identical.
        recovered = frame.crop((x, y, x + sprite.width, y + sprite.height))
        if sprite.tobytes() != recovered.tobytes():
            raise AssertionError(f"Frame {index} differs from the extracted source")
        filename = f"frame_{index:02}.png"
        frame.save(args.output / filename)
        frames.append(frame)
        records.append({"index": index, "offset_xy": [dx, dy], "file": filename,
                        "pixel_identical_to_cutout": True})

    # GIF and contact sheet are previews; lossless RGBA PNGs are the deliverable.
    previews = []
    for frame in frames:
        backdrop = Image.new("RGB", canvas_size, "#f2f4f7")
        backdrop.paste(frame, mask=frame.getchannel("A"))
        previews.append(backdrop.resize((269, 410), Image.Resampling.NEAREST))
    previews[0].save(args.output / "preview.gif", save_all=True,
                     append_images=previews[1:], duration=110, loop=0)
    sheet = Image.new("RGB", (269 * 4, 438 * 2), "white")
    draw = ImageDraw.Draw(sheet)
    for index, preview in enumerate(previews):
        x = (index % 4) * 269
        y = (index // 4) * 438
        draw.text((x + 10, y + 7), f"Frame {index + 1}", fill="#24292f")
        sheet.paste(preview, (x, y + 28))
    sheet.save(args.output / "contact_sheet.png")
    (args.output / "manifest.json").write_text(json.dumps({
        "source": str(args.input), "method": "flat_background_then_integer_translation",
        "sprite_size": list(sprite.size), "canvas_size": list(canvas_size),
        "frames": records, "fps": 9,
        "scope": "Whole-body hop only; no limb articulation or side view from this front image.",
    }, indent=2) + "\n", encoding="utf-8")
    print(args.output / "contact_sheet.png")


if __name__ == "__main__":
    main()
