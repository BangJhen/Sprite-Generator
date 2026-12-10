# Sprite & Code Verification Standards

## Animation Verification
- **No fake animation claims**: Whole-sprite translation (bouncing/shifting the entire cutout without moving internal parts) is NOT valid character animation.
- Before claiming an animation works, verify that internal parts (`head`, `arms`, `legs`, `torso`) move relative to each other across frames.
- Always generate and inspect a **contact sheet** (PNG) or **GIF** (using `read_file` on the contact sheet image) to visually confirm joint alignment, silhouette, and motion clarity.

## Automated Testing
- Run the full test suite after any backend or experiment change:
  ```sh
  python3 -m unittest discover -s tests -q
  ```
- When adding new animation modes or rig features, add unit tests verifying:
  - Frame count and output artifacts (PNG frames, GIF, contact sheet, manifest).
  - Neutral frame fidelity against the source cutout where applicable.
  - Measurable pose differences between frames (relative limb/part movement, not just global bounding-box translation).
