"""Unit tests for multimodal sprite-sheet slicer and foot-center aligner."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.sheet_slicer import _extract_row_frames_uncut, _remove_border_bleed, slice_sprite_sheet


class SheetSlicerTests(unittest.TestCase):
    def test_sheet_with_black_outer_border_and_grid_lines_extracts_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw_path = Path(tmp) / "grid_sheet.png"
            sheet = Image.new("RGB", (400, 200), (255, 255, 255))
            d = ImageDraw.Draw(sheet)
            # Outer black border (so pixel (0,0) is black!) and interior grid lines
            d.rectangle((0, 0, 399, 199), outline=(0, 0, 0), width=2)
            for gx in (100, 200, 300):
                d.line((gx, 0, gx, 199), fill=(0, 0, 0), width=2)
            d.line((0, 100, 399, 100), fill=(0, 0, 0), width=2)
            # Draw 8 characters inside cells
            for idx in range(8):
                cx = (idx % 4) * 100 + 50
                cy = (idx // 4) * 100 + 82
                d.rectangle((cx - 12, cy - 42, cx + 12, cy), fill=(30, 90, 200))
            sheet.save(raw_path)

            out_dir = Path(tmp) / "out"
            res = slice_sprite_sheet(raw_path, out_dir, cols=4, rows=2, label="dash", fps=12)
            self.assertEqual(res["frame_count"], 8)
            for i in range(8):
                with Image.open(out_dir / f"frame_{i:02}.png") as fr:
                    self.assertIsNotNone(fr.getbbox(), f"frame_{i:02} should not be empty")

    def test_fused_wide_characters_touching_across_gutters_split_cleanly(self) -> None:
        # 4 wide golems in a 400x100 row whose hands touch by 2px across x=100, 200, 300
        row = Image.new("RGB", (400, 100), (255, 255, 255))
        d = ImageDraw.Draw(row)
        for c in range(4):
            cx = c * 100 + 50
            d.rectangle((cx - 46, 15, cx + 46, 90), fill=(70, 90, 80))
        # Touching 2px hand bridges between column 0-1, 1-2, 2-3
        d.rectangle((95, 50, 105, 55), fill=(70, 90, 80))
        d.rectangle((195, 50, 205, 55), fill=(70, 90, 80))
        d.rectangle((295, 50, 305, 55), fill=(70, 90, 80))

        frames = _extract_row_frames_uncut(row.convert("RGBA"), cols=4, bg_tolerance=28)
        self.assertEqual(len(frames), 4)
        for fr in frames:
            # Every single frame must be ~92-99px wide (1 character), never empty and never 4x merged
            self.assertGreaterEqual(fr.width, 85)
            self.assertLessEqual(fr.width, 105)

    def test_row_with_extra_ai_character_never_merges_two_characters_into_one_frame(self) -> None:
        # AI accidentally drew 5 characters in a 4-column row (400x100)
        row = Image.new("RGB", (400, 100), (255, 255, 255))
        d = ImageDraw.Draw(row)
        for cx in (40, 120, 200, 280, 360):
            d.rectangle((cx - 14, 15, cx + 14, 90), fill=(40, 80, 180))

        frames = _extract_row_frames_uncut(row.convert("RGBA"), cols=4, bg_tolerance=28)
        self.assertEqual(len(frames), 4)
        for fr in frames:
            # Each frame must contain exactly 1 character (~29px wide), never 2 merged (~110px)
            self.assertLessEqual(fr.width, 40)

    def test_row_ownership_slicing_keeps_wide_slash_uncut_with_zero_neighbor_bleed(self) -> None:
        # 2-column row band (200x100): nominal split is at x=100
        row = Image.new("RGB", (200, 100), (255, 255, 255))
        d = ImageDraw.Draw(row)
        # Frame 0 character body (x=30..65) + wide cyan slash extending past x=100 to x=118!
        d.rectangle((30, 25, 65, 90), fill=(40, 80, 180))
        d.rectangle((65, 45, 118, 56), fill=(0, 240, 255))
        # Frame 1 character body (x=140..175), no cyan at all
        d.rectangle((140, 25, 175, 90), fill=(40, 80, 180))

        frames = _extract_row_frames_uncut(row.convert("RGBA"), cols=2, bg_tolerance=28)
        self.assertEqual(len(frames), 2)
        # Frame 0 must retain the FULL uncut slash width (119 - 30 = 89px)
        self.assertGreaterEqual(frames[0].width, 85)
        # Frame 1 must contain ONLY Frame 1's body (width ~36px) and ZERO cyan bleed
        self.assertLessEqual(frames[1].width, 40)
        f1_pixels = list(frames[1].getdata())
        cyan_in_f1 = sum(1 for r, g, b, a in f1_pixels if a > 0 and g > 200 and b > 200 and r < 50)
        self.assertEqual(cyan_in_f1, 0)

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

    def test_vfx_burst_particles_chain_to_emitting_character_not_next_frame(self) -> None:
        """Multi-particle VFX bursts extending toward the next frame must stay with the emitter."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "raw_sheet.png"
            sheet = Image.new("RGB", (400, 120), (255, 255, 255))
            d = ImageDraw.Draw(sheet)
            # 4 character bodies in a 1-row 4-col sheet
            # Char 0 at x=15..45, Char 1 at x=130..160 (shifted right so its particles reach toward Char 1)
            bodies = [(15, 45), (130, 160), (220, 250), (320, 350)]
            for x0, x1 in bodies:
                d.rectangle((x0, 20, x1, 100), fill=(40, 80, 160))
            # Char 0 emits a chain of 3 brown dust puffs extending right:
            # Puff A (x=52..60) is 7px from Char 0, Puff B (x=68..76), Puff C (x=84..94)
            # Notice Puff C (mid=89) is 36px from Char 1 (130) vs 44px from Char 0 (45),
            # so 1D body-only distance would leak Puff C to Char 1, but 2D chaining keeps all 3 on Char 0.
            for px0, px1 in ((52, 60), (68, 76), (84, 94)):
                d.rectangle((px0, 35, px1, 45), fill=(150, 110, 80))
            sheet.save(raw_path)

            out_dir = tmp_path / "sliced"
            slice_sprite_sheet(raw_path, out_dir, cols=4, rows=1, label="punch", fps=10)
            f0 = Image.open(out_dir / "frame_00.png").convert("RGBA")
            f1 = Image.open(out_dir / "frame_01.png").convert("RGBA")
            # Frame 0 must contain brown dust pixels (R > 120, B < 100); Frame 1 must have none
            f0_brown = sum(1 for r, g, b, a in f0.getdata() if a > 0 and r > 120 and b < 100)
            f1_brown = sum(1 for r, g, b, a in f1.getdata() if a > 0 and r > 120 and b < 100)
            self.assertGreater(f0_brown, 100)
            self.assertEqual(f1_brown, 0)

    def test_aligned_multicolor_idle_characters_not_striped_by_grid_remover(self) -> None:
        """Tall multi-colored idle characters aligned across 3 rows must not be mistaken for vertical grid lines."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "raw_sheet.png"
            sheet = Image.new("RGB", (400, 300), (255, 255, 255))
            d = ImageDraw.Draw(sheet)
            # 4x3 grid where every character spans 96% of each cell height and aligns at the exact same X
            for r in range(3):
                y0 = r * 100 + 2
                for c in range(4):
                    cx = c * 100 + 50
                    d.rectangle((cx - 12, y0, cx + 12, y0 + 32), fill=(90, 50, 30))      # hair
                    d.rectangle((cx - 10, y0 + 32, cx + 10, y0 + 60), fill=(240, 195, 165))  # skin/shirt
                    d.rectangle((cx - 11, y0 + 60, cx + 11, y0 + 96), fill=(60, 85, 130))    # jeans
            sheet.save(raw_path)

            out_dir = tmp_path / "sliced"
            res = slice_sprite_sheet(raw_path, out_dir, cols=4, rows=3, label="idle", fps=12)
            self.assertEqual(res["frame_count"], 12)
            f0 = Image.open(out_dir / "frame_00.png").convert("RGBA")
            # Center column of character in Frame 0 must remain fully opaque (not striped transparent)
            w0, h0 = f0.size
            center_opaque = sum(1 for y in range(h0) if f0.getpixel((w0 // 2, y))[3] > 200)
            self.assertGreater(center_opaque, 80)


if __name__ == "__main__":
    unittest.main()
