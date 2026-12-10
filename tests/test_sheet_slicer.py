"""Unit tests for multimodal sprite-sheet slicer and foot-center aligner."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.sheet_slicer import _remove_border_bleed, slice_sprite_sheet


class SheetSlicerTests(unittest.TestCase):
    def test_remove_border_bleed_prunes_edge_sliver_and_keeps_interior_fx(self) -> None:
        cell = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        d = ImageDraw.Draw(cell)
        # Main character body in center (large component)
        d.rectangle((35, 25, 65, 90), fill=(40, 80, 180, 255))
        # Foreign slash sliver touching left cut border x=0..6
        d.rectangle((0, 30, 6, 55), fill=(0, 240, 255, 255))
        # Intentional interior spark not touching cut borders
        d.rectangle((74, 42, 78, 46), fill=(0, 240, 255, 255))

        cleaned = _remove_border_bleed(cell)
        # Left border bleed must be completely transparent
        self.assertEqual(cleaned.getpixel((2, 40))[3], 0)
        # Main body and interior spark must remain intact
        self.assertEqual(cleaned.getpixel((50, 50))[3], 255)
        self.assertEqual(cleaned.getpixel((76, 44))[3], 255)

    def test_slice_4x2_sheet_produces_aligned_frames_and_atlas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "raw_sheet.png"
            sheet = Image.new("RGB", (400, 200), (255, 255, 255))
            d = ImageDraw.Draw(sheet)
            for idx in range(8):
                cx = (idx % 4) * 100 + 50
                cy = (idx // 4) * 100 + 85
                d.rectangle((cx - 12 - idx, cy - 45, cx + 12 + idx, cy), fill=(50, 90, 180))
            sheet.save(raw_path)

            out_dir = tmp_path / "sliced"
            res = slice_sprite_sheet(raw_path, out_dir, cols=4, rows=2, label="slash", fps=10)
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "spritesheet.png").exists())
            atlas = json.loads((out_dir / "spritesheet.json").read_text(encoding="utf-8"))
            self.assertEqual(len(atlas["frames"]), 8)
            self.assertEqual(atlas["meta"]["frameTags"][0]["name"], "slash")
            with Image.open(out_dir / "preview.gif") as gif:
                self.assertEqual(getattr(gif, "n_frames", 1), 8)


if __name__ == "__main__":
    unittest.main()
