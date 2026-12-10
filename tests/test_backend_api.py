"""Unit tests for the modular FastAPI backend and SQLite history persistence."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from backend.main import app


class BackendApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_and_config_endpoints(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        cfg = self.client.get("/api/config")
        self.assertEqual(cfg.status_code, 200)
        data = cfg.json()
        self.assertGreaterEqual(len(data["models"]), 3)
        self.assertGreaterEqual(len(data["presets"]), 4)
        self.assertEqual(data["models"][0]["id"], "google/flash-image-2.5")

    def test_generate_persists_history_and_supports_list_get_delete(self) -> None:
        buf = io.BytesIO()
        Image.new("RGBA", (32, 32), (80, 120, 200, 255)).save(buf, format="PNG")
        buf.seek(0)

        def fake_gen(image_path: Path, action: str, output_dir: Path, **kwargs):
            for i in range(8):
                Image.new("RGBA", (32, 32), (80, 120, 200, 255)).save(output_dir / f"frame_{i:02}.png")
            Image.new("RGBA", (256, 32), (80, 120, 200, 255)).save(output_dir / "spritesheet.png")
            return {"frame_count": 8}

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            test_db = tmp_dir / "test_history.db"

            with (
                patch("backend.db.sqlite.HISTORY_DB_PATH", test_db),
                patch("backend.services.storage.STUDIO_OUTPUT_DIR", tmp_dir),
                patch("backend.services.sprite_service.generate_and_slice_sprite_sheet", side_effect=fake_gen) as mock_gen,
            ):
                resp = self.client.post(
                    "/api/generate",
                    files={"image": ("hero.png", buf.getvalue(), "image/png")},
                    data={
                        "prompt": "hover celebration",
                        "model": "google/flash-image-2.5",
                        "facing": "right",
                        "body_type": "non_humanoid",
                        "fps": "10",
                        "label": "cheer",
                    },
                )
                self.assertEqual(resp.status_code, 200)
                body = resp.json()
                job_id = body["job_id"]
                self.assertEqual(body["frame_count"], 8)
                self.assertEqual(body["prompt"], "hover celebration")
                self.assertEqual(body["body_type"], "non_humanoid")
                self.assertFalse(body["cached"])
                self.assertAlmostEqual(body["cost_usd"], 0.039)
                self.assertEqual(mock_gen.call_count, 1)

                # Identical second request should hit SHA-256 cache at $0.00 without calling API
                cached_resp = self.client.post(
                    "/api/generate",
                    files={"image": ("hero.png", buf.getvalue(), "image/png")},
                    data={
                        "prompt": "hover celebration",
                        "model": "google/flash-image-2.5",
                        "facing": "right",
                        "body_type": "non_humanoid",
                        "fps": "10",
                        "label": "cheer",
                    },
                )
                self.assertEqual(cached_resp.status_code, 200)
                self.assertTrue(cached_resp.json()["cached"])
                self.assertEqual(cached_resp.json()["cost_usd"], 0.0)
                self.assertEqual(mock_gen.call_count, 1)

                prompt_json = tmp_dir / job_id / "prompt.json"
                self.assertTrue(prompt_json.is_file())
                prompt_data = json.loads(prompt_json.read_text(encoding="utf-8"))
                self.assertEqual(prompt_data["user_prompt"], "hover celebration")
                self.assertEqual(prompt_data["model"], "google/flash-image-2.5")

                # Local mirror should flip right -> left at $0.00
                mirrored = self.client.post(f"/api/history/{job_id}/mirror")
                self.assertEqual(mirrored.status_code, 200)
                m_body = mirrored.json()
                self.assertEqual(m_body["facing"], "left")
                self.assertEqual(m_body["cost_usd"], 0.0)
                self.assertEqual(m_body["source"], "mirror")
                self.assertEqual(m_body["frame_count"], 8)

                # Local zero-cost FPS retime should update DB, spritesheet.json, and preview.gif without calling API
                (tmp_dir / job_id / "spritesheet.json").write_text(
                    json.dumps({"frames": {"f0": {"duration": 100}}, "meta": {"fps": 10}}),
                    encoding="utf-8",
                )
                retimed = self.client.patch(f"/api/history/{job_id}/fps", json={"fps": 16})
                self.assertEqual(retimed.status_code, 200)
                self.assertEqual(retimed.json()["fps"], 16)
                self.assertEqual(mock_gen.call_count, 1)
                updated_atlas = json.loads((tmp_dir / job_id / "spritesheet.json").read_text(encoding="utf-8"))
                self.assertEqual(updated_atlas["meta"]["fps"], 16)
                self.assertEqual(updated_atlas["frames"]["f0"]["duration"], 62)

                # In-place flip should mutate the existing job without adding a new history item
                # Paint an asymmetric pixel on x=2 of frame_00.png to verify horizontal flip
                asym = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
                asym.putpixel((2, 10), (255, 0, 0, 255))
                asym.save(tmp_dir / job_id / "frame_00.png")
                flipped = self.client.post(f"/api/history/{job_id}/flip")
                self.assertEqual(flipped.status_code, 200)
                self.assertEqual(flipped.json()["job_id"], job_id)
                with Image.open(tmp_dir / job_id / "frame_00.png") as f0_after:
                    self.assertEqual(f0_after.getpixel((29, 10))[0], 255)
                    self.assertEqual(f0_after.getpixel((2, 10))[3], 0)

                listed = self.client.get("/api/history")
                self.assertEqual(listed.status_code, 200)
                items = listed.json()["items"]
                self.assertEqual(len(items), 2)
                self.assertAlmostEqual(listed.json()["total_cost_usd"], 0.039)

                fetched = self.client.get(f"/api/history/{job_id}")
                self.assertEqual(fetched.status_code, 200)
                self.assertEqual(fetched.json()["prompt"], "hover celebration")

                deleted = self.client.delete(f"/api/history/{job_id}")
                self.assertEqual(deleted.status_code, 200)
                self.assertTrue(deleted.json()["deleted"])
                self.assertFalse((tmp_dir / job_id).exists())

                after = self.client.get(f"/api/history/{job_id}")
                self.assertEqual(after.status_code, 404)

    def test_generate_rejects_invalid_inputs(self) -> None:
        buf = io.BytesIO()
        Image.new("RGBA", (16, 16), (0, 0, 0, 255)).save(buf, format="PNG")
        resp = self.client.post(
            "/api/generate",
            files={"image": ("hero.png", buf.getvalue(), "image/png")},
            data={"prompt": "   ", "facing": "right", "fps": "10"},
        )
        self.assertEqual(resp.status_code, 400)

        bad_frames = self.client.post(
            "/api/generate",
            files={"image": ("hero.png", buf.getvalue(), "image/png")},
            data={"prompt": "run", "facing": "right", "fps": "10", "frame_count": "24"},
        )
        self.assertEqual(bad_frames.status_code, 400)

    def test_character_library_reuse_without_reupload_and_zip_package(self) -> None:
        buf = io.BytesIO()
        Image.new("RGBA", (32, 32), (60, 180, 120, 255)).save(buf, format="PNG")
        img_bytes = buf.getvalue()

        def fake_gen(image_path: Path, action: str, output_dir: Path, **kwargs):
            for i in range(8):
                Image.new("RGBA", (32, 32), (60, 180, 120, 255)).save(output_dir / f"frame_{i:02}.png")
            Image.new("RGBA", (256, 32), (60, 180, 120, 255)).save(output_dir / "spritesheet.png")
            (output_dir / "spritesheet.json").write_text('{"frames":{}}', encoding="utf-8")
            return {"frame_count": 8}

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            test_db = tmp_dir / "test_chars.db"
            with (
                patch("backend.db.sqlite.HISTORY_DB_PATH", test_db),
                patch("backend.services.storage.STUDIO_OUTPUT_DIR", tmp_dir),
                patch("backend.services.sprite_service.generate_and_slice_sprite_sheet", side_effect=fake_gen),
            ):
                created = self.client.post(
                    "/api/characters",
                    files={"image": ("hoverbot.png", img_bytes, "image/png")},
                    data={"name": "HoverBot", "body_type": "non_humanoid"},
                )
                self.assertEqual(created.status_code, 200)
                char = created.json()
                char_id = char["character_id"]
                self.assertEqual(char["name"], "HoverBot")
                self.assertEqual(char["body_type"], "non_humanoid")

                # Generate using ONLY character_id (no image upload!)
                gen = self.client.post(
                    "/api/generate",
                    data={
                        "character_id": char_id,
                        "prompt": "gentle hover idle",
                        "model": "google/flash-image-2.5",
                        "facing": "right",
                        "body_type": "non_humanoid",
                        "fps": "10",
                        "label": "idle",
                    },
                )
                self.assertEqual(gen.status_code, 200)
                self.assertEqual(gen.json()["character_id"], char_id)
                self.assertEqual(gen.json()["character_name"], "HoverBot")

                # Duplicate label like "walk (2)" with force_regenerate=True should keep label and zip safely
                dup_gen = self.client.post(
                    "/api/generate",
                    data={
                        "character_id": char_id,
                        "prompt": "gentle hover idle",
                        "model": "google/flash-image-2.5",
                        "facing": "right",
                        "body_type": "non_humanoid",
                        "fps": "10",
                        "label": "idle (2)",
                        "force_regenerate": "true",
                    },
                )
                self.assertEqual(dup_gen.status_code, 200)
                self.assertEqual(dup_gen.json()["label"], "idle (2)")

                # Character list should reflect animation_count == 2
                chars_list = self.client.get("/api/characters").json()["items"]
                self.assertEqual(len(chars_list), 1)
                self.assertEqual(chars_list[0]["animation_count"], 2)

                # Download character animation package ZIP
                pkg = self.client.get(f"/api/characters/{char_id}/package.zip")
                self.assertEqual(pkg.status_code, 200)
                self.assertEqual(pkg.headers["content-type"], "application/zip")
                with zipfile.ZipFile(io.BytesIO(pkg.content), "r") as zf:
                    names = set(zf.namelist())
                    self.assertIn("manifest.json", names)
                    self.assertIn("reference.png", names)
                    self.assertIn("idle_right/spritesheet.png", names)
                    self.assertIn("idle_right/frame_00.png", names)
                    self.assertIn("idle_2_right/spritesheet.png", names)
                    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                    self.assertEqual(manifest["name"], "HoverBot")
                    self.assertEqual(manifest["animation_count"], 2)

                # Delete character
                deleted = self.client.delete(f"/api/characters/{char_id}")
                self.assertEqual(deleted.status_code, 200)
                self.assertTrue(deleted.json()["deleted"])


if __name__ == "__main__":
    unittest.main()
