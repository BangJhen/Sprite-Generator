"""Extract a character cutout from transparent or flat-background images."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps


class ExtractionError(ValueError):
    """The image cannot be extracted safely with the selected method."""


@dataclass(frozen=True)
class ExtractionResult:
    method: str
    cutout: Image.Image
    mask: Image.Image
    cropped: Image.Image
    bbox: tuple[int, int, int, int]
    crop_box: tuple[int, int, int, int]


def _border_points(width: int, height: int):
    for x in range(width):
        yield x, 0
        yield x, height - 1
    for y in range(1, height - 1):
        yield 0, y
        yield width - 1, y


def _flat_background_mask(image: Image.Image, tolerance: int) -> Image.Image:
    rgb = image.convert("RGB")
    width, height = rgb.size
    corners = [rgb.getpixel(point) for point in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1))]
    background_channels = [sorted(color[channel] for color in corners) for channel in range(3)]
    background = tuple(round((values[1] + values[2]) / 2) for values in background_channels)

    difference = ImageChops.difference(rgb, Image.new("RGB", rgb.size, background))
    red, green, blue = difference.split()
    max_difference = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    candidate = max_difference.point(lambda value: 0 if value <= tolerance else 255)

    border = list(_border_points(width, height))
    agreement = sum(candidate.getpixel(point) == 0 for point in border) / len(border)
    if agreement < 0.85:
        raise ExtractionError(
            "Image background is not sufficiently uniform at the border. "
            "Use a transparent PNG or a flat-background image."
        )

    # Flood only pixels connected to the outer border. Interior colors similar
    # to the background, such as white eyes, remain part of the character.
    for point in border:
        if candidate.getpixel(point) == 0:
            ImageDraw.floodfill(candidate, point, 128, thresh=0)
    return candidate.point(lambda value: 0 if value == 128 else 255)


def extract_character(
    image: Image.Image,
    *,
    method: str = "auto",
    padding: int = 0,
    tolerance: int = 20,
) -> ExtractionResult:
    """Return a cutout, alpha mask, and crop coordinates for one character.

    ``alpha`` preserves an existing alpha channel. ``flat`` removes a uniform
    background connected to the image border. ``auto`` chooses alpha when the
    image contains transparency and flat otherwise.
    """
    if method not in {"auto", "alpha", "flat"}:
        raise ExtractionError("Method must be auto, alpha, or flat.")
    if padding < 0:
        raise ExtractionError("Padding must be zero or greater.")
    if not 0 <= tolerance <= 255:
        raise ExtractionError("Tolerance must be between 0 and 255.")
    if image.width < 2 or image.height < 2:
        raise ExtractionError("Image must be at least 2 by 2 pixels.")

    rgba = ImageOps.exif_transpose(image).convert("RGBA")
    existing_alpha = rgba.getchannel("A")
    has_transparency = existing_alpha.getextrema()[0] < 255
    selected = "alpha" if method == "auto" and has_transparency else "flat" if method == "auto" else method

    if selected == "alpha":
        if not has_transparency:
            raise ExtractionError("Image has no transparency. Use auto or flat for a flat background.")
        mask = existing_alpha
    else:
        mask = _flat_background_mask(rgba, tolerance)
        rgba.putalpha(mask)

    bbox = mask.getbbox()
    if bbox is None:
        raise ExtractionError("No visible character was found in the image.")
    left, top, right, bottom = bbox
    crop_box = (
        max(0, left - padding),
        max(0, top - padding),
        min(rgba.width, right + padding),
        min(rgba.height, bottom + padding),
    )
    return ExtractionResult(selected, rgba, mask, rgba.crop(crop_box), bbox, crop_box)


def save_extraction(result: ExtractionResult, output: Path, *, source_name: str) -> None:
    """Write the cropped character, full-size mask, and extraction metadata."""
    output.mkdir(parents=True, exist_ok=True)
    result.cropped.save(output / "character.png")
    result.mask.save(output / "mask.png")
    metadata = {
        "schema_version": 1,
        "source": source_name,
        "method": result.method,
        "source_size": list(result.cutout.size),
        "bbox_xyxy": list(result.bbox),
        "crop_box_xyxy": list(result.crop_box),
        "cropped_size": list(result.cropped.size),
        "mask": "mask.png",
        "character": "character.png",
    }
    (output / "extraction.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
