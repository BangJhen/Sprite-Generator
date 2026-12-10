# Sprite Sheet Generator backend architecture

## Objective and scope

Given one reference image and an animation choice, the backend will produce a character-conditioned pose sequence, render RGBA frames, and export a sprite sheet with metadata. The system runs locally and does not require a user-supplied pose sequence. The first working milestones in this repository are **character extraction** and **joint-based pose sequence generation**.

The source image cannot reveal hidden body parts. Future rigging and rendering stages must expose uncertainty and permit correction rather than assume they can reconstruct occluded anatomy. The initial animation target is one-view humanoid characters, starting with idle, walk, and jump.

## Pipeline

```text
Image + animation request
  -> Extractor            -> CharacterCutout (RGBA, mask, crop geometry)
  -> Character analyzer   -> CharacterProfile (structure, proportions, accessories)
  -> Rig builder          -> CharacterRig (parts, joints, pivots, layer order)
  -> Motion planner       -> PoseSequence (framewise joints, contacts, timing)
  -> Pose validator       -> ValidatedPoseSequence
  -> Frame renderer       -> RGBA frames
  -> Atlas exporter       -> sprite_sheet.png + animation.json + preview
```

Each stage consumes a versioned artifact from the prior stage. The motion planner depends on the profile and rig, but not on pixels. The frame renderer depends on the source cutout, rig, and pose sequence. This separation makes it possible to test motion independently from visual rendering.

## Milestone 1: extraction

`sprite_generator.extraction.extract_character` is the current library boundary. It accepts a Pillow image and returns an `ExtractionResult` containing:

- `cutout`: original-size RGBA image;
- `mask`: original-size 8-bit alpha image;
- `cropped`: RGBA cutout cropped to the visible bounding box and optional padding;
- `bbox` and `crop_box`: pixel coordinates in `left, top, right, bottom` order, with right and bottom exclusive;
- `method`: the extraction method actually used.

The CLI, `python -m sprite_generator`, writes `character.png`, `mask.png`, and `extraction.json`. The original-size mask and crop coordinates preserve the mapping back to the source image for later joint and rig annotations.

`auto` preserves an existing alpha channel when the image contains transparency. Otherwise it uses `flat`, which estimates a uniform background from the corners and removes matching regions connected to the image border. A nonuniform border is rejected. This is a deterministic baseline for transparent assets and simple flat backgrounds; it is not a general image segmentation model. A future local model adapter can provide a mask through the same result interface for complex backgrounds.

## Milestone 2: pose sequence

`assets/character_rig.json` holds approximate joint locations and a small character profile. `sprite_generator.pose` generates periodic `idle` and `walk` sequences plus a one-shot `jump`, maintains limb lengths through two-bone inverse kinematics or bone rotation, and exports JSON plus skeleton previews. It can project the front-view rig into approximate right- and left-facing poses; the current side-view walk uses eight frames and records horizontal root motion. See [pose sequence notes](POSE_SEQUENCE.md). The rig was marked manually because a single stylized illustration does not reliably reveal hidden joints or the character's side appearance.

## Next backend milestones

1. **Character profile and rig refinement:** turn the manually marked joints into reviewed part layers, then add vision suggestions. Store uncertainty explicitly.
2. **Frame rendering and export:** transform source layers according to the pose sequence, validate consistent baseline and transparency, then write frames and atlas metadata.

The frontend is outside these milestones. A Python CLI can drive each stage while the contracts and algorithms stabilize.

## Quality gates

Extraction must preserve existing transparency, reject unsupported backgrounds clearly, and write PNG and JSON outputs that can be reopened. Later stages will require explicit checks for disconnected parts, implausible joint transforms, foot sliding, frame clipping, alpha halos, and loop continuity.
