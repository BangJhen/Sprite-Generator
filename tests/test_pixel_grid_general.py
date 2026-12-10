"""Unit tests for general native pixel-grid animation, MLD retargeting, and any-character support."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from sprite_generator.pixel_grid import (
    preset_pose_sequence,
    render_pose_sequence,
    retarget_mld_to_grid_poses,
    segment_grid_parts,
)
from sprite_generator.rig import resolve_animation_prompt


ROOT = Path(__file__).resolve().parents[1]
MLD_DEMO = ROOT / "output/mld_prompt_demo/crouch_jump.npy"


def _make_synthetic_pixel_character() -> Image.Image:
    """Create a simple 24x32 pixel-art character without a cape."""
    img = Image.new("RGBA", (24, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((7, 2, 16, 10), fill=(240, 195, 150, 255))   # head
    d.rectangle((7, 11, 16, 21), fill=(60, 120, 210, 255))   # torso
    d.rectangle((3, 12, 6, 20), fill=(190, 70, 70, 255))     # left_arm
    d.rectangle((17, 12, 20, 20), fill=(190, 70, 70, 255))   # right_arm
    d.rectangle((7, 22, 10, 30), fill=(70, 70, 90, 255))     # left_leg
    d.rectangle((13, 22, 16, 30), fill=(70, 70, 90, 255))    # right_leg
    return img


class GeneralPixelGridTests(unittest.TestCase):
    def test_synthetic_character_without_cape_animates_cleanly(self) -> None:
        sprite = _make_synthetic_pixel_character()
        parts, pivots = segment_grid_parts(sprite)
        self.assertEqual(
            set(parts),
            {"head", "left_arm", "right_arm", "left_leg", "right_leg", "torso"},
        )
        self.assertLess(pivots["head"][1], pivots["left_leg"][1])

        intent = resolve_animation_prompt("makan")
        self.assertEqual(intent["mode"], "eat")
        poses = preset_pose_sequence(intent["mode"])
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "eat"
            res = render_pose_sequence(sprite, out_dir, poses, label="eat", fps=intent["fps"])
            self.assertTrue(Path(res["contact_sheet"]).exists())
            self.assertTrue((out_dir / "pose_sequence_sheet.png").exists())
            self.assertTrue((out_dir / "spritesheet.png").exists())
            atlas = json.loads((out_dir / "spritesheet.json").read_text(encoding="utf-8"))
            self.assertEqual(len(atlas["frames"]), 8)
            self.assertEqual(atlas["meta"]["frameTags"][0]["name"], "eat")
            with Image.open(out_dir / "spritesheet.png") as sheet, \
                    Image.open(out_dir / "frame_00.png") as f0:
                self.assertEqual(sheet.mode, "RGBA")
                self.assertEqual(sheet.size, (f0.width * 8, f0.height))
            with Image.open(out_dir / "preview.gif") as gif:
                self.assertEqual(getattr(gif, "n_frames", 1), 8)
            with Image.open(out_dir / "pose_sequence.gif") as pgif:
                self.assertEqual(getattr(pgif, "n_frames", 1), 8)
            with Image.open(out_dir / "frame_00.png") as f0, \
                    Image.open(out_dir / "frame_03.png") as f3:
                self.assertIsNotNone(ImageChops.difference(f0, f3).getbbox())

    def test_mld_retargeting_drives_pixel_grid(self) -> None:
        if not MLD_DEMO.exists():
            self.skipTest("MLD demo file not present")
        poses = retarget_mld_to_grid_poses(MLD_DEMO, frame_count=8)
        self.assertEqual(len(poses), 8)
        sprite = _make_synthetic_pixel_character()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "mld"
            render_pose_sequence(sprite, out_dir, poses, label="crouch_jump")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["frame_count"], 8)
            self.assertTrue((out_dir / "contact_sheet.png").exists())


if __name__ == "__main__":
    unittest.main()
