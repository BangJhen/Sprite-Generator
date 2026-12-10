"""Unit tests for the modular FastAPI backend and SQLite history persistence."""

from __future__ import annotations

import io
import tempfile
import unittest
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

                # Local mirror should flip right -> left at $0.00
                mirrored = self.client.post(f"/api/history/{job_id}/mirror")
                self.assertEqual(mirrored.status_code, 200)
                m_body = mirrored.json()
                self.assertEqual(m_body["facing"], "left")
                self.assertEqual(m_body["cost_usd"], 0.0)
                self.assertEqual(m_body["source"], "mirror")
                self.assertEqual(m_body["frame_count"], 8)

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


if __name__ == "__main__":
    unittest.main()
