"""Unit tests for FLUX.1 Kontext / Gemini sprite-sheet generator client (mocked HTTP)."""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from sprite_generator.sheet_generator import (
    build_sprite_sheet_prompt,
    generate_and_slice_sprite_sheet,
)


def _dummy_sheet_bytes() -> bytes:
    sheet = Image.new("RGB", (400, 200), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for idx in range(8):
        cx = (idx % 4) * 100 + 50
        cy = (idx // 4) * 100 + 85
        d.rectangle((cx - 10, cy - 40, cx + 10, cy), fill=(180, 60, 60))
    buf = io.BytesIO()
    sheet.save(buf, format="PNG")
    return buf.getvalue()


class SheetGeneratorTests(unittest.TestCase):
    def test_prompt_builder_includes_grid_and_white_bg(self) -> None:
        prompt = build_sprite_sheet_prompt("sword slash", cols=4, rows=2, facing="right")
        self.assertIn("4-column by 2-row", prompt)
        self.assertIn("#FFFFFF", prompt)
        self.assertIn("sword slash", prompt)

    def test_generate_and_slice_with_mocked_gemini_api(self) -> None:
        sheet_bytes = _dummy_sheet_bytes()
        mock_resp = {
            "candidates": [{
                "content": {
                    "parts": [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(sheet_bytes).decode()}}]
                }
            }]
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref = tmp_path / "ref.png"
            Image.new("RGBA", (32, 32), (100, 50, 50, 255)).save(ref)
            out_dir = tmp_path / "out"
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                    patch("sprite_generator.sheet_generator._post_json", return_value=mock_resp):
                res = generate_and_slice_sprite_sheet(ref, "slash", out_dir, provider="gemini", label="slash")
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "spritesheet.png").exists())
            self.assertTrue((out_dir / "spritesheet.json").exists())

    def test_generate_and_slice_with_mocked_flux_api(self) -> None:
        sheet_bytes = _dummy_sheet_bytes()

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return sheet_bytes

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref = tmp_path / "ref.png"
            Image.new("RGBA", (32, 32), (100, 50, 50, 255)).save(ref)
            out_dir = tmp_path / "out_flux"
            with patch.dict(os.environ, {"FAL_KEY": "test-fal-key"}), \
                    patch("sprite_generator.sheet_generator._post_json", return_value={"images": [{"url": "https://example.com/s.png"}]}), \
                    patch("urllib.request.urlopen", return_value=_FakeResp()):
                res = generate_and_slice_sprite_sheet(ref, "run", out_dir, provider="flux", label="run")
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "spritesheet.png").exists())

    def test_generate_and_slice_with_mocked_together_api(self) -> None:
        sheet_bytes = _dummy_sheet_bytes()
        mock_resp = {"data": [{"b64_json": base64.b64encode(sheet_bytes).decode()}]}
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref = tmp_path / "ref.png"
            Image.new("RGBA", (32, 32), (100, 50, 50, 255)).save(ref)
            out_dir = tmp_path / "out_together"
            with patch.dict(os.environ, {"TOGETHER_API_KEY": "test-tgp-key"}), \
                    patch("sprite_generator.sheet_generator._post_json", return_value=mock_resp):
                res = generate_and_slice_sprite_sheet(ref, "slash", out_dir, provider="together", label="slash")
            self.assertEqual(res["frame_count"], 8)
            self.assertTrue((out_dir / "spritesheet.png").exists())

    def test_together_dimensions_satisfy_pixel_bounds(self) -> None:
        from sprite_generator.sheet_generator import _resolve_together_dimensions

        models = [
            "google/flash-image-2.5",
            "google/flash-image-3.1",
            "openai/gpt-image-2",
            "ByteDance-Seed/Seedream-4.0",
            "black-forest-labs/FLUX.2-dev",
            "Wan-AI/Wan2.1",
        ]
        for model in models:
            for cols, rows in ((4, 2), (4, 3), (4, 4)):
                w, h = _resolve_together_dimensions(model, cols=cols, rows=rows)
                pixels = w * h
                self.assertGreaterEqual(pixels, 921600, f"{model} ({cols}x{rows}) below 921600 px")
                self.assertLessEqual(pixels, 16777216, f"{model} ({cols}x{rows}) above 16777216 px")

    def test_companion_spatial_lock_and_no_double_frame_scaling(self) -> None:
        from sprite_generator.sheet_generator import build_sprite_sheet_prompt

        pre_scaled = "12-frame walk with pet companion: Frame 1 step, Frame 4 mid, Frame 12 loop"
        prompt = build_sprite_sheet_prompt(pre_scaled, cols=4, rows=3, facing="right")
        self.assertIn("COMPANION SPATIAL LOCK", prompt)
        self.assertIn("strictly on the LEFT side", prompt)
        self.assertIn("LOOP & RETURN RULE", prompt)
        self.assertIn("Frame 4 mid", prompt)
        self.assertIn("Frame 12 loop", prompt)

        defeat_prompt = build_sprite_sheet_prompt("8-frame knock-out collapse", cols=4, rows=2, facing="right")
        self.assertNotIn("LOOP & RETURN RULE", defeat_prompt)


if __name__ == "__main__":
    unittest.main()
