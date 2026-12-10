"""Unit tests for auto-rigging, prompt routing, and sprite animation generation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from sprite_generator.extraction import extract_character
from sprite_generator.rig import (
    auto_rig_from_sprite,
    generate_animation,
    partition,
    resolve_animation_prompt,
)


ROOT = Path(__file__).resolve().parents[1]
PIXEL_REF = ROOT / "assets/pixel_character_reference.png"
ILLUST_REF = ROOT / "assets/character_reference.png"


class RigAndPromptTests(unittest.TestCase):
    def test_resolve_animation_prompt_indonesian_and_english(self) -> None:
        self.assertEqual(resolve_animation_prompt("menyerang cepat")["mode"], "attack")
        self.assertEqual(resolve_animation_prompt("menyerang cepat")["fps"], 12)
        self.assertEqual(resolve_animation_prompt("lompat")["mode"], "jump")
        self.assertEqual(resolve_animation_prompt("bertahan")["mode"], "defense")
        self.assertEqual(resolve_animation_prompt("diam santai")["mode"], "idle")
        self.assertEqual(resolve_animation_prompt("diam santai")["fps"], 6)
        walk_right = resolve_animation_prompt("jalan ke kanan")
        self.assertEqual(walk_right["mode"], "walk")
        self.assertIsNotNone(walk_right["note"])

        with self.assertRaises(ValueError):
            resolve_animation_prompt("")
        with self.assertRaises(ValueError):
            resolve_animation_prompt("terbang ke bulan dengan roket")

    def test_auto_rig_works_on_both_chibi_and_realistic_characters(self) -> None:
        for path in (PIXEL_REF, ILLUST_REF):
            with self.subTest(path=path.name):
                with Image.open(path) as img:
                    sprite = extract_character(img, method="auto", tolerance=20).cropped
                rig = auto_rig_from_sprite(sprite)
                self.assertEqual(rig["expected_size"], [sprite.width, sprite.height])
                self.assertLess(rig["pivots"]["head"][1], rig["pivots"]["left_leg"][1])
                parts = partition(sprite, rig)
                self.assertEqual(
                    set(parts),
                    {"head", "left_arm", "right_arm", "left_leg", "right_leg", "torso"},
                )

    def test_generate_animation_outputs_and_internal_motion(self) -> None:
        with Image.open(PIXEL_REF) as img:
            sprite = extract_character(img, method="flat", tolerance=20).cropped
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "attack"
            intent = resolve_animation_prompt("serang")
            result = generate_animation(
                sprite, out_dir, mode=intent["mode"], fps=intent["fps"], prompt="serang"
            )
            self.assertTrue(Path(result["contact_sheet"]).exists())
            self.assertTrue((out_dir / "rig.json").exists())
            with Image.open(out_dir / "preview.gif") as gif:
                self.assertEqual(getattr(gif, "n_frames", 1), 8)
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["frame_count"], 8)
            pad = manifest["pad"]
            with Image.open(out_dir / "frame_00.png") as f0:
                crop0 = f0.crop((pad, pad, pad + sprite.width, pad + sprite.height))
                self.assertIsNone(
                    ImageChops.difference(crop0.getchannel("A"), sprite.getchannel("A")).getbbox()
                )
            has_relative_motion = any(
                frame_tf[part] != frame_tf["torso"]
                for frame_tf in manifest["frame_transforms"][1:]
                for part in ("head", "left_arm", "right_arm", "left_leg", "right_leg")
            )
            self.assertTrue(has_relative_motion)


if __name__ == "__main__":
    unittest.main()
