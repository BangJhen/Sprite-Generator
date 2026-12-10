"""Unit tests for See-Through PSD importer and skeletal animation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from sprite_generator.psd_importer import (
    front_attack_poses,
    front_walk_poses,
    import_seethrough_psd,
)
from sprite_generator.skeletal import render_skeletal_sequence


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PSD = ROOT / "Tactical-Commando.psd"


class PsdImporterTests(unittest.TestCase):
    def test_import_and_animate_tactical_commando_psd(self) -> None:
        if not SAMPLE_PSD.exists():
            self.skipTest("Tactical-Commando.psd not present")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            layers_dir = tmp_path / "layers"
            skeleton = import_seethrough_psd(SAMPLE_PSD, layers_dir, target_width=64)
            self.assertEqual(
                set(skeleton["bones"]),
                {"head", "torso", "left_arm", "right_arm", "left_leg", "right_leg"},
            )
            for label, poses in (("walk", front_walk_poses()), ("attack", front_attack_poses())):
                out_dir = tmp_path / label
                res = render_skeletal_sequence(
                    layers_dir, skeleton, poses, out_dir, label=label, fps=10, upscale=2
                )
                self.assertEqual(res["frame_count"], 8)
                atlas = json.loads((out_dir / "spritesheet.json").read_text(encoding="utf-8"))
                self.assertEqual(len(atlas["frames"]), 8)
                with Image.open(out_dir / "frame_00.png") as f0, \
                        Image.open(out_dir / "frame_03.png") as f3:
                    self.assertIsNotNone(ImageChops.difference(f0, f3).getbbox())


if __name__ == "__main__":
    unittest.main()
