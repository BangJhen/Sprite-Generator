# Project Constraints & Guidelines

## Language & Communication
- Respond to the user in **Bahasa Indonesia**.
- Focus on concrete local experiments and working backend code rather than abstract recommendations.

## Hardware & Execution Environment
- Target machine: **Apple M4, 16 GB unified RAM, no NVIDIA/CUDA**.
- Prefer CPU-compatible (or lightweight local) pipelines. Never assume CUDA-only dependencies (`xformers`, `bitsandbytes`, `triton`, etc.) will run.
- Be mindful of disk space: do not download multi-gigabyte model caches without informing the user first, and clean up temporary caches when an experiment is concluded.

## Architecture & Scope Priority
- **Backend first**: Focus on character extraction, rigging, pose sequences, and consistent sprite sheet generation. Frontend UI work is deferred.
- **Character identity preservation**: Any motion/pose pipeline must preserve the source character's identity (face, outfit, proportions, palette).
- **Pixel art fidelity**: Always use nearest-neighbor resampling (`NEAREST`) when transforming pixel art layers or sprites. Never apply smoothing, anti-aliasing, or diffusion re-rendering over pixel art assets.

## Asset & Viewpoint Limits
- Do not claim a single front-facing image can faithfully generate a side-view (`left`/`right`) walk cycle for asymmetric characters (e.g., backpacks, scarves, weapons).
- Explain data/viewpoint limitations explicitly and build clean pipelines for side-view or layered source assets when provided.
