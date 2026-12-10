# BitMotion — 2D Sprite Sheet & Pixel Sandbox Studio

**BitMotion** turns a single 2D / pixel-art character reference into game-ready sprite sheets (8, 12, or 16 frames), persistent character animation packages (`.zip`), and lets you playtest them immediately inside a 60fps 2D Pixel Combat Sandbox.

## Quick Start (Full-Stack Studio)

1. Copy `.env.example` to `.env` and set `TOGETHER_API_KEY`.
2. Start the modular FastAPI backend (port `8000`):
   ```bash
   PYTHONPATH=. python3 -m uvicorn backend.main:app --reload --port 8000
   ```
3. Start the Next.js frontend (port `3000`):
   ```bash
   cd frontend && npm run dev
   ```

See [docs/ABLATION_STUDY.md](docs/ABLATION_STUDY.md), [docs/TECH_REPORT_CHANGELOG.md](docs/TECH_REPORT_CHANGELOG.md), and [docs/DESIGN_GUIDELINE.md](docs/DESIGN_GUIDELINE.md) for the full technical report log.

---

## Core Python Backend & CLI (Legacy / Research Modules)

Python backend for a local, character-conditioned 2D sprite sheet generator. The first implemented stage extracts one character from a transparent image or a flat background. See [architecture](docs/ARCHITECTURE.md) for the pipeline and planned backend boundaries.

## Requirements

- Python 3.11 or newer
- Pillow 10 or newer

Install in a virtual environment with `python -m pip install -e .`, or run directly when Pillow is already available.

## Extract a character

```bash
python -m sprite_generator path/to/character.png --output output/character
```

Options:

- `--method auto` uses an existing alpha channel if present; otherwise removes a flat border-connected background.
- `--method alpha` requires existing transparency.
- `--method flat` removes a uniform background; `--tolerance 20` controls accepted color difference.
- `--padding 4` adds transparent space around the cropped result, up to the source image bounds.

The output directory contains `character.png` (cropped RGBA), `mask.png` (original-size alpha mask), and `extraction.json` (source dimensions and crop coordinates). No model download or cloud service is used by this stage. Complex scenes, textured backgrounds, and partly hidden limbs are not reliably handled by the current flat-background method.

The reference character supplied for this project is saved as `assets/character_reference.png`. It already contains transparency. Reproduce its extraction with:

```bash
python -m sprite_generator assets/character_reference.png --method alpha --output output/character_reference
```

## Generate a pose sequence

The reference character has a manually marked front-view rig in `assets/character_rig.json`. Generate an eight-frame side-view walk in either direction:

```bash
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation walk --facing right --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/walk_right
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation walk --facing left --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/walk_left
```

The same `--facing` option works for `idle` and `jump`. For one side-view jump:

```bash
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation jump --facing right --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/jump_right
```

Each command writes `pose_sequence.json`, `pose_preview.gif`, and `pose_contact_sheet.png`. Side views are approximate projected skeletons, not rendered character sprites. See [pose sequence notes](docs/POSE_SEQUENCE.md) for the motion rules and current limits.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Menjaga karakter pixel art tetap identik

Contoh karakter baru disimpan di `assets/pixel_character_reference.png`. Jalankan prototipe gerak delapan frame di CPU:

```bash
PYTHONPATH=. python experiments/pixel_preserve_motion.py
```

Hasilnya ada di `output/pixel_character/hop_preserved/`: `character.png` transparan, delapan `frame_*.png` transparan, `preview.gif`, `contact_sheet.png`, dan `manifest.json`. Setiap frame diperiksa byte per byte terhadap potongan karakter sumber. Prototipe ini menggeser seluruh karakter pada koordinat piksel bulat; wajah, pakaian, palet, dan perlengkapan tidak digambar ulang. Geraknya masih kaku karena bagian tubuh belum dipisah. Untuk jalan atau lompatan yang menekuk kaki, langkah berikutnya adalah menyiapkan lapisan kepala, badan, lengan, kaki, dan perlengkapan beserta titik putarnya. Tampak samping yang akurat memerlukan gambar tampak samping atau penyuntingan aset tambahan.

Prototipe berikutnya **benar-benar menggerakkan bagian tubuh** pada tampak depan:

```bash
PYTHONPATH=. python experiments/pixel_rig_motion.py
```

Hasil `output/pixel_character/rig_walk_front/` memuat delapan PNG transparan, GIF, contact sheet, enam lapisan hasil pemisahan, dan sudut serta pergeseran tiap lapisan dalam `manifest.json`. Lengan dan kaki diputar pada titik sendi; kepala miring dan badan sedikit naik turun. Frame netral terbukti sama dengan potongan sumber pada piksel yang terlihat. Sambungan bahu dan pinggul pada frame bergerak masih kasar karena gambar sumber tidak memiliki piksel untuk bagian tubuh yang semula tertutup. Ini adalah contoh jalan di tempat dari depan, bukan siklus berjalan samping yang siap untuk game.
