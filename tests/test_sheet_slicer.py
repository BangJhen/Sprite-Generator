"""Unit tests for multimodal sprite-sheet slicer and foot-center aligner."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.sheet_slicer import slice_sprite_sheet


class SheetSlicerTests(unittest.TestCase):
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
