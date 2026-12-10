"""Unit tests for the articulated 2D pixel-art rig and animation modes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from experiments.pixel_rig_motion import (
    DEFAULT_RIG,
    MODES,
    PAD,
    generate_mode,
    partition,
    pose_at,
)
from sprite_generator.extraction import extract_character


ROOT = Path(__file__).resolve().parents[1]
PIXEL_REF = ROOT / "assets/pixel_character_reference.png"


class PixelRigMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sprite = extract_character(
            Image.open(PIXEL_REF), method="flat", tolerance=20
        ).cropped

    def test_partition_preserves_every_source_pixel(self) -> None:
        parts = partition(self.sprite, rig=DEFAULT_RIG)
        self.assertEqual(
            set(parts),
            {"head", "left_arm", "right_arm", "left_leg", "right_leg", "torso"},
        )
        union = Image.new("L", self.sprite.size, 0)
        for part in parts.values():
            union = ImageChops.add(union, part.getchannel("A"))
        self.assertIsNone(ImageChops.difference(union, self.sprite.getchannel("A")).getbbox())

    def test_all_modes_have_internal_limb_motion_and_valid_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for mode in MODES:
                with self.subTest(mode=mode):
                    out_dir = tmp_path / mode
                    sheet = generate_mode(
                        self.sprite, out_dir, mode=mode, source_label=str(PIXEL_REF)
                    )
                    self.assertTrue(sheet.exists())
                    with Image.open(out_dir / "preview.gif") as gif:
                        self.assertEqual(getattr(gif, "n_frames", 1), 8)
                    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
                    self.assertEqual(manifest["frame_count"], 8)
                    self.assertEqual(manifest["mode"], mode)

                    # Frame 0 is neutral and preserves source cutout pixels.
                    with Image.open(out_dir / "frame_00.png") as frame0:
                        crop0 = frame0.crop(
                            (PAD, PAD, PAD + self.sprite.width, PAD + self.sprite.height)
                        )
                        self.assertIsNone(
                            ImageChops.difference(crop0.getchannel("A"), self.sprite.getchannel("A")).getbbox()
                        )

                    # Verify internal limb/head motion relative to torso (not just global shift).
                    transforms = [pose_at(i, mode=mode) for i in range(8)]
                    relative_changes = any(
                        t[part] != t["torso"]
                        for t in transforms[1:]
                        for part in ("head", "left_arm", "right_arm", "left_leg", "right_leg")
                    )
                    self.assertTrue(relative_changes, f"Mode {mode} has no internal relative motion")


if __name__ == "__main__":
    unittest.main()
