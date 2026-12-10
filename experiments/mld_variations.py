"""Small, isolated inference probe for pretrained MLD motion variation.

Requires julien-blanchon's motion_latent_diffusion_standalone on PYTHONPATH.
Writes raw 3D joints before any 2D retargeting or sprite rendering.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch


PROMPT_VARIANTS = (
    ("relaxed", 11, "A person walks forward at a relaxed pace."),
    ("brisk", 23, "A person walks forward quickly with energetic steps."),
    ("cautious", 41, "A person walks forward cautiously with short steps."),
)
SEED_VARIANTS = tuple(
    (f"seed_{seed}", seed, "A person walks forward steadily.")
    for seed in (11, 23, 41)
)
JUMP_VARIANTS = tuple(
    (f"jump_{seed}", seed, "A person jumps straight up and lands on both feet.")
    for seed in (5, 17, 29)
)
STUDIES = {"prompts": PROMPT_VARIANTS, "seeds": SEED_VARIANTS,
           "jump-seeds": JUMP_VARIANTS}


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare pretrained MLD motion variations.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--length", type=int, default=60)
    parser.add_argument("--device", choices=("cpu", "mps"), default="cpu")
    parser.add_argument("--study", choices=tuple(STUDIES), default="prompts")
    parser.add_argument("--prompt", help="Run one custom text prompt instead of a preset study")
    parser.add_argument("--seed", type=int, default=73)
    parser.add_argument("--name", default="custom")
    args = parser.parse_args()
    if not 16 <= args.length <= 196:
        parser.error("length must be between 16 and 196")
    if args.prompt is not None and not args.prompt.strip():
        parser.error("prompt must not be empty")
    if args.prompt is not None and (not args.name or not args.name.replace("_", "").isalnum()):
        parser.error("name must contain only letters, digits, and underscores")

    from motion_latent_diffusion_standalone import MotionLatentDiffusionModel

    args.output.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    model = MotionLatentDiffusionModel(
        vae_repo_id="blanchon/motion-latent-diffusion-standalone-vae",
        denoiser_repo_id="blanchon/motion-latent-diffusion-standalone-denoiser",
        text_encoder_repo_id="openai/clip-vit-large-patch14",
    ).to(args.device)
    model.eval()
    print(f"Model ready after {time.monotonic() - started:.1f}s", flush=True)

    manifest = {"source": "julien-blanchon/minimal-motion-generation",
                "model": "Motion Latent Diffusion (pretrained)",
                "device": args.device, "fps": 20, "length": args.length,
                "study": "custom" if args.prompt else args.study, "variants": []}
    variants = ((args.name, args.seed, args.prompt),) if args.prompt else STUDIES[args.study]
    for name, seed, prompt in variants:
        torch.manual_seed(seed)
        if args.device == "mps":
            torch.mps.manual_seed(seed)
        started = time.monotonic()
        joints = model.generate(prompt, args.length, device=args.device)
        array = joints.detach().cpu().numpy()
        if array.shape != (args.length, 22, 3) or not np.isfinite(array).all():
            raise RuntimeError(f"Invalid motion for {name}: {array.shape}")
        path = args.output / f"{name}.npy"
        np.save(path, array)
        record = {"name": name, "seed": seed, "prompt": prompt,
                  "file": path.name, "shape": list(array.shape),
                  "seconds": round(time.monotonic() - started, 2)}
        manifest["variants"].append(record)
        (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                     encoding="utf-8")
        print(json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
