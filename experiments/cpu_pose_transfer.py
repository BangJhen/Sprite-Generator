"""CPU-only pose-guided character generation from an MLD motion and reference.

Example:
  HF_HOME=/tmp/sprite-anim-hf python experiments/cpu_pose_transfer.py --download-only
  python experiments/cpu_pose_transfer.py --prepare-only
  HF_HOME=/tmp/sprite-anim-hf python experiments/cpu_pose_transfer.py --frames 16 25

Models must already be cached in HF_HOME; inference never downloads weights.
The separate --download-only command populates that cache.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
SIZE = (384, 512)
OPENPOSE_LIMBS = (
    (1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7),
    (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
    (1, 0), (0, 14), (14, 16), (0, 15), (15, 17),
)
OPENPOSE_COLORS = (
    (255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0),
    (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85),
    (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255),
    (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255),
    (255, 0, 170), (255, 0, 85),
)
# HumanML3D 22-joint indices mapped into OpenPose COCO-18 order.
OPENPOSE_FROM_MLD = (15, 12, 17, 19, 21, 16, 18, 20, 2, 5, 8, 1, 4, 7)


def make_guides(motion: np.ndarray, frames: list[int], out: Path) -> None:
    """Project HumanML3D's 22 joints consistently to a 2D side view."""
    travel = motion[-1, 0, [0, 2]] - motion[0, 0, [0, 2]]
    distance = float(np.linalg.norm(travel))
    forward = travel / distance if distance > 0.05 else np.array([1.0, 0.0])
    floor = float(np.percentile(motion[:, [10, 11], 1], 5))
    heights = motion[:, 15, 1] - np.mean(motion[:, [10, 11], 1], axis=1)
    scale = min(
        395 / max(float(np.percentile(heights, 95)), 0.1),
        450 / max(float(np.max(motion[frames, :, 1] - floor)), 0.1),
    )
    center = float(np.mean(np.sum((motion[frames, :, :][:, 0, [0, 2]] - motion[0, 0, [0, 2]]) * forward, axis=1)))
    for index in frames:
        joints = motion[index]
        horizontal = np.sum((joints[:, [0, 2]] - motion[0, 0, [0, 2]]) * forward, axis=1)
        x = SIZE[0] / 2 + (horizontal - center) * scale
        y = SIZE[1] - 31 - (joints[:, 1] - floor) * scale
        points = [tuple(point) for point in np.stack((x, y), axis=1)[list(OPENPOSE_FROM_MLD)]]
        nose = points[0]
        points.extend([
            (nose[0] + 7, nose[1] - 3), (nose[0] - 5, nose[1] - 3),
            (nose[0] + 12, nose[1] + 4), (nose[0] - 12, nose[1] + 4),
        ])
        image = Image.new("RGB", SIZE, "black")
        draw = ImageDraw.Draw(image)
        for (first, second), color in zip(OPENPOSE_LIMBS, OPENPOSE_COLORS):
            dim = tuple(int(c * 0.6) for c in color)
            draw.line((points[first], points[second]), fill=dim, width=8, joint="curve")
        for (px, py), color in zip(points, OPENPOSE_COLORS):
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)
        image.save(out / f"pose_{index:02}.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motion", type=Path, default=ROOT / "output/mld_jump_variations/jump_5.npy")
    parser.add_argument("--reference", type=Path, default=ROOT / "assets/character_reference.png")
    parser.add_argument("--output", type=Path, default=ROOT / "output/local_cpu_pose")
    parser.add_argument("--frames", type=int, nargs="+", default=[16, 25])
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--control-scale", type=float, default=1.5)
    parser.add_argument("--reference-scale", type=float, default=0.8)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()
    if args.download_only:
        from huggingface_hub import snapshot_download

        snapshot_download(
            "stable-diffusion-v1-5/stable-diffusion-v1-5",
            allow_patterns=["model_index.json", "scheduler/*", "tokenizer/*", "feature_extractor/*",
                            "text_encoder/config.json", "text_encoder/model.fp16.safetensors",
                            "unet/config.json", "unet/diffusion_pytorch_model.fp16.safetensors",
                            "vae/config.json", "vae/diffusion_pytorch_model.fp16.safetensors"],
            max_workers=2,
        )
        snapshot_download(
            "lllyasviel/sd-controlnet-openpose",
            allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"],
            max_workers=2,
        )
        snapshot_download(
            "h94/IP-Adapter",
            allow_patterns=["models/image_encoder/config.json", "models/image_encoder/model.safetensors",
                            "models/ip-adapter_sd15.safetensors"],
            max_workers=2,
        )
        return
    args.output.mkdir(parents=True, exist_ok=True)
    motion = np.load(args.motion)
    if motion.ndim != 3 or motion.shape[1:] != (22, 3):
        raise ValueError(f"Expected motion shape (frames, 22, 3), got {motion.shape}")
    if any(i < 0 or i >= len(motion) for i in args.frames):
        raise ValueError(f"Frame index must be within 0..{len(motion) - 1}")
    make_guides(motion, args.frames, args.output)
    reference_rgba = Image.open(args.reference).convert("RGBA")
    reference = Image.new("RGB", reference_rgba.size, "white")
    reference.paste(reference_rgba, mask=reference_rgba.getchannel("A"))
    reference.save(args.output / "reference_white.png")
    if args.prepare_only:
        return

    # Keep the run strictly on CPU, including models and random number generation.
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import torch
    from diffusers import ControlNetModel, DPMSolverMultistepScheduler, StableDiffusionControlNetPipeline
    from huggingface_hub import snapshot_download

    t0 = time.perf_counter()
    base = snapshot_download("stable-diffusion-v1-5/stable-diffusion-v1-5", local_files_only=True)
    control = snapshot_download("lllyasviel/sd-controlnet-openpose", local_files_only=True)
    adapter = snapshot_download("h94/IP-Adapter", local_files_only=True)
    controlnet = ControlNetModel.from_pretrained(control, torch_dtype=torch.float32, use_safetensors=True, local_files_only=True)
    pipe = StableDiffusionControlNetPipeline.from_pretrained(
        base, controlnet=controlnet, torch_dtype=torch.float32, variant="fp16",
        use_safetensors=True, safety_checker=None, requires_safety_checker=False,
        local_files_only=True,
    )
    pipe.load_ip_adapter(adapter, subfolder="models", weight_name="ip-adapter_sd15.safetensors", local_files_only=True)
    pipe.set_ip_adapter_scale(args.reference_scale)
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config)
    pipe.to("cpu")
    print(f"MODEL_READY seconds={time.perf_counter() - t0:.1f}", flush=True)
    results = []
    for index in args.frames:
        start = time.perf_counter()
        guide = Image.open(args.output / f"pose_{index:02}.png").convert("RGB")
        result = pipe(
            prompt=("full body 2D cartoon game character, one young man with wavy dark brown hair, "
                    "red zip hoodie, black backpack, white t-shirt, charcoal cargo pants, white sneakers, "
                    "side profile, jumping action pose, clean line art, flat white background"),
            negative_prompt="photorealistic, multiple people, duplicate character, extra limbs, missing feet, text, watermark",
            image=guide,
            ip_adapter_image=reference,
            width=SIZE[0], height=SIZE[1], num_inference_steps=args.steps,
            guidance_scale=6.5, controlnet_conditioning_scale=args.control_scale,
            generator=torch.Generator(device="cpu").manual_seed(73),
        ).images[0]
        path = args.output / f"frame_{index:02}.png"
        result.save(path)
        elapsed = round(time.perf_counter() - start, 1)
        print(f"FRAME_READY index={index} seconds={elapsed} path={path}", flush=True)
        results.append({"frame": index, "seconds": elapsed, "file": str(path)})
    (args.output / "manifest.json").write_text(json.dumps({
        "device": "cpu", "models": ["SD 1.5", "ControlNet OpenPose", "IP-Adapter SD 1.5"],
        "motion": str(args.motion), "reference": str(args.reference),
        "steps": args.steps, "control_scale": args.control_scale,
        "reference_scale": args.reference_scale, "results": results,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
