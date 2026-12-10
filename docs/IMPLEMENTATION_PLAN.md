# Backend Sprite Generator: extraction milestone

## Goal

Build a Python-only entry point that converts one character image into a transparent cutout, alpha mask, and machine-readable extraction record. This is the first milestone of the sprite generation pipeline.

## Boundaries

The extraction module accepts a Pillow image and a method (`auto`, `alpha`, or `flat`). It returns the original-size RGBA cutout, an 8-bit mask, and extraction details. The CLI handles files and writes a cropped cutout, original-size mask, and JSON metadata. No pose detection, rigging, animation, frontend, or network inference is part of this milestone.

## Steps

1. Add behavior tests for an existing alpha channel, a flat background with a character-colored center, rejection of an unsuitable background, and file outputs.
2. Run the tests to confirm they fail because the package does not exist.
3. Implement the extraction module and CLI using Pillow and Python's standard library.
4. Run the tests again and exercise the CLI with a generated example image.
5. Document the full backend architecture and this milestone's limits.

## Verification

`python3 -m unittest discover -s tests -v` must pass. A generated image must produce a readable RGBA PNG, grayscale mask, and metadata JSON.
