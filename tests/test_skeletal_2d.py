"""Unit tests for hierarchical 2D skeletal FK engine."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from experiments.skeletal_2d_demo import (
    build_layered_side_adventurer,
    side_attack_poses,
    side_walk_poses,
)
from sprite_generator.skeletal import (
    compute_world_transforms,
    mld_to_side_skeletal_poses,
    render_skeletal_sequence,
)


ROOT = Path(__file__).resolve().parents[1]
MLD_DEMO = ROOT / "output/mld_prompt_demo/crouch_jump.npy"


class Skeletal2DTests(unittest.TestCase):
    def test_fk_propagates_parent_rotation_to_child_position(self) -> None:
        bones = {
            "torso": {"parent": None, "anchor": [10, 10]},
            "upper": {"parent": "torso", "offset_from_parent": [0, 5]},
            "fore": {"parent": "upper", "offset_from_parent": [0, 5]},
        }
        world = compute_world_transforms(bones, {"torso": 0.0, "upper": 90.0, "fore": 0.0})
        self.assertAlmostEqual(world["fore"]["wx"], 15.0, places=4)
        self.assertAlmostEqual(world["fore"]["wy"], 15.0, places=4)
        self.assertAlmostEqual(world["fore"]["angle"], 90.0, places=4)

    def test_layered_character_renders_walk_attack_and_mld(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            layers_dir = tmp_path / "layers"
            skeleton = build_layered_side_adventurer(layers_dir)
            for label, poses in (("walk", side_walk_poses()), ("attack", side_attack_poses())):
                out_dir = tmp_path / label
                res = render_skeletal_sequence(layers_dir, skeleton, poses, out_dir, label=label, fps=10)
                self.assertEqual(res["frame_count"], 8)
                self.assertTrue((out_dir / "spritesheet.png").exists())
                atlas = json.loads((out_dir / "spritesheet.json").read_text(encoding="utf-8"))
                self.assertEqual(len(atlas["frames"]), 8)
                with Image.open(out_dir / "preview.gif") as gif:
                    self.assertEqual(getattr(gif, "n_frames", 1), 8)
                with Image.open(out_dir / "frame_00.png") as f0, \
                        Image.open(out_dir / "frame_03.png") as f3:
                    self.assertIsNotNone(ImageChops.difference(f0, f3).getbbox())

            if MLD_DEMO.exists():
                mld_poses = mld_to_side_skeletal_poses(MLD_DEMO, frame_count=8)
                res_mld = render_skeletal_sequence(
                    layers_dir, skeleton, mld_poses, tmp_path / "mld", label="mld", fps=8
                )
                self.assertEqual(res_mld["frame_count"], 8)


if __name__ == "__main__":
    unittest.main()
