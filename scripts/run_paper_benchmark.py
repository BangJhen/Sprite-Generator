#!/usr/bin/env python3
"""Resumable benchmark runner for the 6-provider Together AI Sprite Sheet comparative study."""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.core.config import ANIMATION_PRESETS  # noqa: E402
from sprite_generator.sheet_generator import (  # noqa: E402
    build_sprite_sheet_prompt,
    generate_and_slice_sprite_sheet,
)

PROVIDERS: list[dict[str, Any]] = [
    {"slug": "flux2_dev", "provider": "Black Forest Labs", "label": "FLUX.2 Dev", "model": "black-forest-labs/FLUX.2-dev", "cost_usd": 0.015, "size": (1408, 704)},
    {"slug": "seedream4", "provider": "ByteDance", "label": "Seedream 4.0", "model": "ByteDance-Seed/Seedream-4.0", "cost_usd": 0.030, "size": (1408, 704)},
    {"slug": "wan26", "provider": "Wan-AI", "label": "Wan 2.6 Image", "model": "Wan-AI/Wan2.6-image", "cost_usd": 0.030, "size": (1792, 896)},
    {"slug": "gpt_image_2", "provider": "OpenAI", "label": "GPT Image 2", "model": "openai/gpt-image-2", "cost_usd": 0.053, "size": (1536, 1024)},
    {"slug": "qwen_image_20", "provider": "Qwen", "label": "Qwen Image 2.0", "model": "Qwen/Qwen-Image-2.0", "cost_usd": 0.035, "size": (1408, 704)},
    {"slug": "gemini25_flash", "provider": "Google", "label": "Gemini 2.5 Flash", "model": "google/flash-image-2.5", "cost_usd": 0.039, "size": (1264, 848)},
]

# Existing completed Unarmed runs in output/studio_jobs (zero extra cost!)
EXISTING_UNARMED_JOBS: dict[tuple[str, str], str] = {
    ("flux2_dev", "punch"): "edc3550f34",
    ("seedream4", "punch"): "3b011982da",
    ("gemini25_flash", "walk"): "fa0652401b",
    ("gemini25_flash", "jump"): "4de673397d",
    ("gemini25_flash", "punch"): "ca5e2fba56",
}

PRESET_BY_ID = {p["id"]: p["prompt"] for p in ANIMATION_PRESETS}

CHARACTERS: dict[str, dict[str, Any]] = {
    "unarmed": {
        "ref_path": ROOT / "assets" / "Chibi-Blue-Unarmed.png",
        "actions": [
            ("walk", PRESET_BY_ID["walk"]),
            ("jump", PRESET_BY_ID["jump"]),
            ("punch", PRESET_BY_ID["punch"]),
        ],
    },
    "armed": {
        "ref_path": ROOT / "assets" / "Green-Scarf-Swordsman.png",
        "actions": [
            ("walk", PRESET_BY_ID["walk"]),
            ("jump", PRESET_BY_ID["jump"]),
            (
                "sword_slash",
                "Frame 1 ready stance holding sword, Frame 2-3 draw sword overhead wind-up, "
                "Frame 4-6 dynamic forward lunge sword slash with bright pixel slash arc, "
                "Frame 7-8 recovery back to ready stance holding sword",
            ),
        ],
    },
}


def color_hist(img_rgba: Image.Image) -> np.ndarray:
    arr = np.asarray(img_rgba)
    mask = arr[..., 3] > 128
    if mask.sum() == 0:
        return np.zeros(48, dtype=np.float32)
    rgb = arr[mask, :3]
    h = np.concatenate([np.histogram(rgb[:, c], bins=16, range=(0, 256))[0] for c in range(3)]).astype(np.float32)
    return h / (np.linalg.norm(h) + 1e-8)


def edge_sharpness(img_rgba: Image.Image) -> float:
    arr = np.asarray(img_rgba, dtype=np.float32)
    alpha = arr[..., 3] > 128
    if alpha.sum() < 20:
        return 0.0
    gray = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    gx = np.abs(np.diff(gray, axis=1))
    gy = np.abs(np.diff(gray, axis=0))
    m_x = alpha[:, :-1] & alpha[:, 1:]
    m_y = alpha[:-1, :] & alpha[1:, :]
    vals = np.concatenate([gx[m_x], gy[m_y]])
    active = vals[vals > 5.0]
    if len(active) == 0:
        return 0.0
    return float((active > 25.0).mean())


def compute_metrics(ref_path: Path, run_dir: Path, elapsed_seconds: float, cost_usd: float) -> dict[str, Any]:
    ref = Image.open(ref_path).convert("RGBA")
    ref_h = color_hist(ref)
    frames = sorted(run_dir.glob("frame_*.png"))
    s_ids, s_sharps, pivots = [], [], []
    for fp in frames:
        im = Image.open(fp).convert("RGBA")
        s_ids.append(float(np.dot(ref_h, color_hist(im))))
        s_sharps.append(edge_sharpness(im))
        arr = np.asarray(im)
        ys, xs = np.where(arr[..., 3] > 128)
        if len(ys) > 0:
            pivots.append((float(xs.mean()) / arr.shape[1], float(ys.max()) / arr.shape[0]))
    if len(pivots) >= 2:
        ys = np.array([p[1] for p in pivots])
        xs = np.array([p[0] for p in pivots])
        s_temp = max(0.0, 1.0 - float(np.std(ys) + 0.5 * np.std(xs)) * 4.0)
    else:
        s_temp = 0.0
    return {
        "frame_count": len(frames),
        "s_id": round(float(np.mean(s_ids)) if s_ids else 0.0, 4),
        "s_sharp": round(float(np.mean(s_sharps)) if s_sharps else 0.0, 4),
        "s_temp": round(s_temp, 4),
        "elapsed_seconds": round(float(elapsed_seconds), 2),
        "cost_usd": cost_usd,
    }


def lookup_existing_latency(job_id: str) -> float:
    db_path = ROOT / "output" / "studio_jobs" / "history.db"
    if not db_path.exists():
        return 0.0
    con = sqlite3.connect(db_path)
    row = con.execute("SELECT elapsed_seconds FROM generation_history WHERE job_id=?", (job_id,)).fetchone()
    con.close()
    return float(row[0]) if row else 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", choices=["unarmed", "armed"], default="unarmed")
    parser.add_argument("--only-provider", default=None, help="Optional provider slug filter")
    args = parser.parse_args()

    cat_cfg = CHARACTERS[args.category]
    ref_path: Path = cat_cfg["ref_path"]
    out_root = ROOT / "output" / "paper_benchmark" / args.category
    out_root.mkdir(parents=True, exist_ok=True)

    summary: list[dict[str, Any]] = []
    total_spent = 0.0

    for prov in PROVIDERS:
        if args.only_provider and prov["slug"] != args.only_provider:
            continue
        for action_id, action_prompt in cat_cfg["actions"]:
            run_dir = out_root / prov["slug"] / action_id
            run_dir.mkdir(parents=True, exist_ok=True)
            metrics_path = run_dir / "metrics.json"

            # 1. Skip if already completed in benchmark dir
            if metrics_path.exists() and (run_dir / "spritesheet.png").exists():
                m = json.loads(metrics_path.read_text(encoding="utf-8"))
                print(f"[SKIP] {prov['label']:16} | {action_id:11} | S_id={m['s_id']:.3f} S_temp={m['s_temp']:.3f} Lat={m['elapsed_seconds']:.2f}s")
                summary.append(m)
                continue

            # 2. Reuse existing studio_jobs run for Unarmed if available ($0)
            if args.category == "unarmed" and (prov["slug"], action_id) in EXISTING_UNARMED_JOBS:
                jid = EXISTING_UNARMED_JOBS[(prov["slug"], action_id)]
                src_dir = ROOT / "output" / "studio_jobs" / jid
                if src_dir.exists() and (src_dir / "spritesheet.png").exists():
                    for fname in ["reference.png", "raw_sheet.png", "spritesheet.png", "spritesheet.json", "contact_sheet.png", "preview.gif"]:
                        if (src_dir / fname).exists():
                            shutil.copy2(src_dir / fname, run_dir / fname)
                    for fp in sorted(src_dir.glob("frame_*.png")):
                        shutil.copy2(fp, run_dir / fp.name)
                    lat = lookup_existing_latency(jid)
                    m = compute_metrics(ref_path, run_dir, lat, prov["cost_usd"])
                    m.update({
                        "category": args.category,
                        "provider": prov["provider"],
                        "slug": prov["slug"],
                        "label": prov["label"],
                        "model": prov["model"],
                        "action": action_id,
                        "action_prompt": action_prompt,
                        "reused_job_id": jid,
                        "status": "ok",
                    })
                    metrics_path.write_text(json.dumps(m, indent=2), encoding="utf-8")
                    print(f"[REUSE] {prov['label']:15} | {action_id:11} | job={jid} S_id={m['s_id']:.3f} S_temp={m['s_temp']:.3f} Lat={lat:.2f}s ($0 extra)")
                    summary.append(m)
                    continue

            # 3. Run live Together AI Cloud API call
            full_prompt = build_sprite_sheet_prompt(
                action_prompt,
                cols=4,
                rows=2,
                facing="right",
                body_type="auto",
            )
            w, h = prov["size"]
            print(f"[RUN ] {prov['label']:16} | {action_id:11} | model={prov['model']} ({w}x{h}) ...", flush=True)
            t0 = time.perf_counter()
            try:
                generate_and_slice_sprite_sheet(
                    ref_path,
                    action_prompt,
                    run_dir,
                    provider="together",
                    model=prov["model"],
                    cols=4,
                    rows=2,
                    facing="right",
                    fps=10,
                    label=action_id,
                    body_type="auto",
                )
                elapsed = time.perf_counter() - t0
                shutil.copy2(ref_path, run_dir / "reference.png")
                m = compute_metrics(ref_path, run_dir, elapsed, prov["cost_usd"])
                m.update({
                    "category": args.category,
                    "provider": prov["provider"],
                    "slug": prov["slug"],
                    "label": prov["label"],
                    "model": prov["model"],
                    "action": action_id,
                    "action_prompt": action_prompt,
                    "full_prompt": full_prompt,
                    "status": "ok",
                })
                metrics_path.write_text(json.dumps(m, indent=2), encoding="utf-8")
                total_spent += prov["cost_usd"]
                print(f"[DONE] {prov['label']:16} | {action_id:11} | S_id={m['s_id']:.3f} S_sharp={m['s_sharp']:.3f} S_temp={m['s_temp']:.3f} Lat={elapsed:.2f}s (${prov['cost_usd']:.3f})", flush=True)
                summary.append(m)
            except Exception as exc:
                elapsed = time.perf_counter() - t0
                err_rec = {
                    "category": args.category,
                    "provider": prov["provider"],
                    "slug": prov["slug"],
                    "label": prov["label"],
                    "model": prov["model"],
                    "action": action_id,
                    "status": "error",
                    "error": str(exc),
                    "elapsed_seconds": round(elapsed, 2),
                }
                (run_dir / "error.json").write_text(json.dumps(err_rec, indent=2), encoding="utf-8")
                print(f"[FAIL] {prov['label']:16} | {action_id:11} | {exc}", flush=True)
                summary.append(err_rec)

    summary_path = out_root / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved summary -> {summary_path} | New API spend: ${total_spent:.3f}")


if __name__ == "__main__":
    main()
