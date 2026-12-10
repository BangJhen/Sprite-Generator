# Sprite Studio — Design Guideline v2.0 (Modern Pixel Atelier)

## 1. Visual Direction
- **Aesthetic**: **Modern Pixel Atelier** (*Aseprite × Teenage Engineering × Playdate*) — modern, minimalist, and uncluttered, yet unmistakably crafted for 2D pixel-art creators.
- **Core Principle**: The user's pixel art stays the undisputed hero on a neutral transparency checkerboard, framed by warm tactile drafting surfaces, crisp pixel borders, hard offset shadows, and playful stepped micro-details.

---

## 2. Color Tokens
| Token | Hex | Usage |
|---|---|---|
| `--bg-canvas` | `#F4F3EE` | Warm drafting-mat page canvas with 16px pixel dot-matrix (`#DCD9CE`) |
| `--bg-surface` | `#FFFFFF` | Primary cards, header bar, stage frame |
| `--bg-subtle` | `#ECEAE2` | Segmented controls, inactive preset chips, recessed inputs |
| `--border-hairline` | `#D6D3C7` | Secondary dividers and inner panel borders |
| `--border-ink` | `#18181B` | Signature crisp pixel-ink borders & hard offset shadows |
| `--ink-primary` | `#18181B` | Headings, active labels, primary contrast |
| `--ink-secondary` | `#57534E` | Helper text, metadata, timestamps |
| `--accent-primary` | `#2563EB` | Primary CTA, active frame ring, focus border |
| `--accent-hover` | `#1D4ED8` | Primary CTA hover |
| `--status-ok` | `#10B981` | FastAPI online dot, `$0` cached/mirrored badges |
| `--status-warn` | `#D97706` | Weapon/gear asset requirement notice |
| `--status-err` | `#DC2626` | Offline badge, validation & error alerts |

---

## 3. Typography Pairing
1. **Pixel Display Accent (`Silkscreen`)** — used *sparingly* for brand wordmark (`SPRITE STUDIO`), micro-badges (`4×2 GRID`, `LIVE`, `FRAME #1`), and empty-state titles. Never used for multi-line body text or prompts.
2. **UI Sans (`Plus Jakarta Sans`)** — all form labels, prompt textarea, buttons, helper copy, and history labels for effortless readability.
3. **Technical Mono (`JetBrains Mono`)** — FPS, elapsed seconds, job IDs, cost (`$0.039`), and model identifiers.

---

## 4. Signature Pixel Craft Rules
- **Hard Pixel Offset Shadows** (no blurry generic shadows):
  - Cards: `border-[1.5px] border-[#18181B]` with `shadow-[3px_3px_0px_#D6D3C7]` (or `#18181B` on interactive primary buttons).
  - Tactile Press Physics: primary & secondary pixel buttons translate `+2px, +2px` on `:active` while collapsing their offset shadow—feeling like a physical handheld button.
- **Stepped Motion**: pixel loaders and idle accents animate in crisp `steps(...)` increments instead of smooth linear spins.
- **Pixel-Exact Rendering**: every character preview, frame, and sprite strip uses `image-rendering: pixelated` over a crisp `16px` checkerboard (`#F7F6F2` / `#EAE8DF`).
- **Drafting Registration Marks**: subtle 8px corner brackets on the main preview stage frame the sprite like a real animation sheet.

---

## 5. Layout & Restraint
- **Single-Page 2-Column Studio**: `380px` left control rail (Character Reference + Animation Composer) and `1fr` right stage (Preview Stage + Compact 3–4 column History Strip).
- **Do**: Keep generous whitespace, crisp 1-word/short labels, and consistent `1.5px` border weight.
- **Don't**: No dark neon cyberpunk gradients, no glowing purple blobs, no pixelated body paragraphs, and no cluttered multi-page navigation.
