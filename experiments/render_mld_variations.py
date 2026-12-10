"""Render MLD 3D motion as side-projected skeleton previews for comparison."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


CHAINS = (
    (0, 3, 6, 9, 12, 15),
    (9, 14, 17, 19, 21),
    (9, 13, 16, 18, 20),
    (0, 2, 5, 8, 11),
    (0, 1, 4, 7, 10),
)
COLORS = ("#344054", "#1c6799", "#bb6652", "#1c6799", "#bb6652")
SIZE = (256, 320)


def project_side(motion: np.ndarray, scale: float, floor: float) -> np.ndarray:
    travel = motion[-1, 0, [0, 2]] - motion[0, 0, [0, 2]]
    distance = float(np.linalg.norm(travel))
    forward = travel / distance if distance > 0.05 else np.array([1.0, 0.0])
    root = motion[:, 0:1, [0, 2]]
    horizontal = np.sum((motion[:, :, [0, 2]] - root) * forward, axis=2)
    x = SIZE[0] / 2 + horizontal * scale
    y = SIZE[1] - 25 - (motion[:, :, 1] - floor) * scale
    return np.stack((x, y), axis=2)


def draw_frame(points: np.ndarray, label: str) -> Image.Image:
    image = Image.new("RGB", SIZE, "#f7f9fc")
    draw = ImageDraw.Draw(image)
    draw.line((10, SIZE[1] - 25, SIZE[0] - 10, SIZE[1] - 25), fill="#cbd5e1", width=2)
    for chain, color in zip(CHAINS, COLORS):
        for first, second in zip(chain, chain[1:]):
            draw.line((tuple(points[first]), tuple(points[second])), fill=color, width=4)
    for x, y in points:
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill="#ffffff", outline="#29313d")
    draw.text((10, 8), label, fill="#29313d")
    return image


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.directory / "manifest.json").read_text(encoding="utf-8"))
    motions = [(item, np.load(args.directory / item["file"])) for item in manifest["variants"]]
    if not motions:
        raise SystemExit("No completed motions found.")
    heights = [np.percentile(motion[:, 15, 1], 95) - np.percentile(motion[:, [10, 11], 1], 5)
               for _, motion in motions]
    scale = 230 / max(float(np.median(heights)), 0.1)
    rows = []
    for item, motion in motions:
        floor = float(np.percentile(motion[:, [10, 11], 1], 5))
        points = project_side(motion, scale, floor)
        frames = [draw_frame(frame, f"{item['name']}  {index + 1:02d}/{len(motion)}")
                  for index, frame in enumerate(points)]
        frames[0].save(args.directory / f"{item['name']}.gif", save_all=True,
                       append_images=frames[1:], duration=50, loop=0)
        root_steps = np.linalg.norm(np.diff(motion[:, 0, :], axis=0), axis=1)
        active = np.flatnonzero(root_steps > max(0.01, float(root_steps.max()) * 0.1))
        start = int(active[0]) if len(active) else 0
        end = min(int(active[-1]) + 1, len(frames) - 1) if len(active) else len(frames) - 1
        indices = np.linspace(start, end, 8).round().astype(int)
        rows.append([frames[index] for index in indices])
        item["preview_indices"] = indices.tolist()
        item["root_travel_3d"] = round(float(np.linalg.norm(
            motion[-1, 0, [0, 2]] - motion[0, 0, [0, 2]])), 3)
        print(item["name"], "root travel", item["root_travel_3d"])
    sheet = Image.new("RGB", (SIZE[0] * 8, SIZE[1] * len(rows)), "white")
    for row_index, row in enumerate(rows):
        for column, frame in enumerate(row):
            sheet.paste(frame, (column * SIZE[0], row_index * SIZE[1]))
    sheet.save(args.directory / "comparison_8_samples.png")
    (args.directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                   encoding="utf-8")


if __name__ == "__main__":
    main()
