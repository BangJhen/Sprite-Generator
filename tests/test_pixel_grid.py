"""Unit tests for native pixel-grid sprite animator."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from experiments.pixel_grid_animator import (
    MODES,
    estimate_grid_size,
    generate_grid_mode,
    segment_grid_parts,
    to_native_grid,
)
from sprite_generator.extraction import extract_character


ROOT = Path(__file__).resolve().parents[1]
PIXEL_REF = ROOT / "assets/pixel_character_reference.png"


class PixelGridAnimatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with Image.open(PIXEL_REF) as img:
            cls.sprite = extract_character(img, method="flat", tolerance=20).cropped

    def test_estimate_grid_and_segment_parts(self) -> None:
        gw, gh = estimate_grid_size(self.sprite)
        self.assertGreaterEqual(gw, 20)
        self.assertLessEqual(gw, 40)
        grid = to_native_grid(self.sprite, gw, gh)
        parts = segment_grid_parts(grid)
        self.assertEqual(
            set(parts),
            {
                "headband_tail", "cape_tail", "head", "left_arm",
                "right_arm", "left_leg", "right_leg", "torso",
            },
        )
        union = Image.new("L", grid.size, 0)
        for part in parts.values():
            union = ImageChops.add(union, part.getchannel("A"))
        self.assertIsNone(ImageChops.difference(union, grid.getchannel("A")).getbbox())

    def test_generate_grid_modes_produce_distinct_frames_and_gif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for mode in MODES:
                with self.subTest(mode=mode):
                    out_dir = tmp_path / mode
                    sheet = generate_grid_mode(self.sprite, out_dir, mode)
                    self.assertTrue(sheet.exists())
                    with Image.open(out_dir / "preview.gif") as gif:
                        self.assertEqual(getattr(gif, "n_frames", 1), 8)
                    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
                    self.assertEqual(manifest["frame_count"], 8)
                    with Image.open(out_dir / "frame_00.png") as f0, \
                            Image.open(out_dir / "frame_03.png") as f3:
                        self.assertIsNotNone(ImageChops.difference(f0, f3).getbbox())


if __name__ == "__main__":
    unittest.main()
