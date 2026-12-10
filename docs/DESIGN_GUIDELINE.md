# Sprite Studio — Design Guideline

## 1. Product Direction
Sprite Studio is a minimalist, single-page 2D sprite animation workbench for game developers. Users upload one character reference image, describe the animation they want, and export engine-ready RGBA sprite sheets (`spritesheet.png` + `spritesheet.json`) plus `preview.gif`.

The visual language draws from precision creative tools (Figma, Aseprite): quiet chrome, generous whitespace, high legibility, and a crisp transparency checkerboard stage so the pixel-art sprite itself is the hero.

## 2. Color Tokens
| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--bg-canvas` | `#F7F8FA` | Page background canvas |
| `--bg-surface` | `#FFFFFF` | Workbench panels, inputs, stage header |
| `--bg-subtle` | `#F1F3F6` | Secondary controls, segmented track, hover fill |
| `--border-hairline` | `#E4E7EC` | 1px structural dividers and panel borders |
| `--ink-primary` | `#111827` | Headings, primary labels, active tabs |
| `--ink-secondary` | `#4B5563` | Helper copy, inactive tabs, metadata |
| `--accent-primary` | `#2563EB` | Primary action button, active focus ring |
| `--accent-hover` | `#1D4ED8` | Primary action hover |
| `--status-ok` | `#16A34A` | Live backend health indicator |
| `--status-err` | `#DC2626` | Validation and API error messages |

## 3. Typography
- **UI & Headings**: `Plus Jakarta Sans` (weights 400, 500, 600). Sentence case only — never use tracked-out ALL-CAPS eyebrows.
- **Technical Metadata**: `JetBrains Mono` (weight 400, 500) strictly for numeric dimensions, FPS, cost estimates, and filenames (`spritesheet.png`).
- **Scale**:
  - Top bar title: `15px` / `600`
  - Panel section heading: `14px` / `600`
  - Body / inputs / buttons: `13px–14px` / `400–500`
  - Technical metadata: `12px` / `400`

## 4. Layout & Geometry (Single Page)
- **Container**: Centered `max-width: 1240px`, equal `24px` horizontal padding (`16px` on mobile).
- **Top Bar**: `56px` height, bottom hairline border, displays studio title, active model cost note, and FastAPI connection indicator.
- **Main Grid**: Two-column workbench (`380px` left composer + `1fr` right live stage) with `20px` gap on desktop (`>= 1024px`), stacking cleanly into one column on tablet/mobile.
- **Radius & Depth**: `12px` for primary panels, `8px` for inputs/buttons/dropzone, `6px` for segmented pills. Flat hairline borders instead of heavy drop shadows.

## 5. Sprite Stage & Motion Principles
- **Pixel Fidelity**: All sprite previews enforce `image-rendering: pixelated` so pixel art never blurs.
- **Transparency Checkerboard**: Subtle `#F2F4F7` / `#FFFFFF` 12px checkerboard behind rendered sprites to make alpha cutouts immediately inspectable.
- **Restrained Motion**: No decorative page-load slide-ins or floating cards. Motion is strictly user-triggered (button press feedback, frame scrubber, play/pause animation).
- **Clear Voice**: Active verbs on buttons (`Generate sprite sheet`, `Download spritesheet.png`), direct actionable error messages without filler.
