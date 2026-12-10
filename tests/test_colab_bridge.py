"""Unit tests for the Colab GPU bridge (OpenPose 2D export and rendered frame packing)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from sprite_generator.colab_bridge import (
    export_mld_to_openpose,
    pack_rendered_frames_to_spritesheet,
)


ROOT = Path(__file__).resolve().parents[1]
MLD_DEMO = ROOT / "output/mld_prompt_demo/crouch_jump.npy"


class ColabBridgeTests(unittest.TestCase):
    def test_export_mld_to_openpose_creates_pngs_and_gif(self) -> None:
        if not MLD_DEMO.exists():
            self.skipTest("MLD demo file not present")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "pose_out"
            res = export_mld_to_openpose(MLD_DEMO, out_dir, facing="right", sample_count=8, fps=10)
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "pose_000.png").exists())
            self.assertTrue((out_dir / "pose_007.png").exists())
            with Image.open(out_dir / "pose_preview.gif") as gif:
                self.assertEqual(getattr(gif, "n_frames", 1), 8)

    def test_pack_rendered_frames_to_spritesheet_outputs_clean_atlas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_dir = tmp_path / "raw_frames"
            raw_dir.mkdir()
            for idx in range(8):
                im = Image.new("RGB", (128, 160), (255, 255, 255))
                d = ImageDraw.Draw(im)
                d.rectangle((40 + idx, 30, 88 + idx, 140), fill=(40, 90, 180))
                im.save(raw_dir / f"frame_{idx:03}.png")

            out_dir = tmp_path / "packed"
            res = pack_rendered_frames_to_spritesheet(
                raw_dir, out_dir, label="side_jump", frame_count=8, fps=10, grid_width=24
            )
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "spritesheet.png").exists())
            atlas = json.loads((out_dir / "spritesheet.json").read_text(encoding="utf-8"))
            self.assertEqual(len(atlas["frames"]), 8)
            self.assertEqual(atlas["meta"]["frameTags"][0]["name"], "side_jump")
            with Image.open(out_dir / "spritesheet.png") as sheet, \
                    Image.open(out_dir / "frame_00.png") as f0:
                self.assertEqual(sheet.mode, "RGBA")
                self.assertEqual(sheet.size, (f0.width * 8, f0.height))


if __name__ == "__main__":
    unittest.main()
