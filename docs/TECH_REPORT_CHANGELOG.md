# Tech Report Changelog — Sprite Generator (2D Character to Game Sprite Sheet)

Dokumen ini mencatat secara kronologis seluruh eksperimen, temuan kegagalan, keputusan arsitektur, benchmark model AI, serta implementasi backend dan frontend yang dilakukan selama pengembangan **Sprite Generator**. Dokumen disusun sebagai referensi utama untuk penulisan *Technical Report*.

---

## 1. Konteks Proyek & Batasan Perangkat

- **Tujuan**: Membangun sistem end-to-end untuk mengubah **1 gambar referensi karakter 2D** + **deskripsi teks gerakan** menjadi **sprite sheet animasi 8-frame siap pakai untuk game engine** (`spritesheet.png`, `spritesheet.json` format Aseprite/TexturePacker, `frame_00..07.png`, `preview.gif`, dan `contact_sheet.png`) dengan identitas karakter tetap konsisten.
- **Lingkungan Lokal**: Apple MacBook M4, RAM terpadu 16 GB, macOS, tanpa GPU NVIDIA/CUDA.
- **Prinsip Teknis**:
  - Tidak mengunduh atau menjalankan model difusi/video besar di lokal CPU.
  - Mempertahankan ketajaman piksel (*nearest-neighbor resampling*, CSS `image-rendering: pixelated`) untuk aset pixel art.
  - Setiap klaim hasil animasi harus diverifikasi secara visual (contact sheet / GIF) dan lewat automated unit tests (`unittest`).

---

## 2. Konfigurasi Workflow & Agent Customizations

Sebelum pengembangan fitur lanjutan dan UI, ditambahkan aturan proyek di `.agents/rules/` (`project-constraints.md`, `verification-standards.md`) serta 9 *agent skills* di `.agents/skills/`:
- **Pipeline & Riset**: `jupyter-notebook`, `ml-pipeline-workflow`, `media-use`, `agent-browser`, `paper-context-resolver`.
- **Frontend & Desain UI**: `frontend-design`, `design-taste-frontend`, `vercel-react-best-practices`, `vercel-composition-patterns`.

---

## 3. Kronologi Eksperimen & Pivot Arsitektur

### Fase 1 — Pose Sequence MLD & Rigging Pixel Art Prosedural
- **Modul**: `sprite_generator/pose.py`, `sprite_generator/rig.py`, `sprite_generator/pixel_grid.py`, `sprite_generator/extraction.py`.
- **Yang Dilakukan**:
  - Menguji kembali pipeline MLD (*Motion Latent Diffusion*) di CPU yang menghasilkan tensor sendi 3D `(frames, 22, 3)` dan proyeksi skeleton 2D.
  - Mengembangkan sistem rigging pixel-grid native (snapping resolusi ke grid piksel asli, translasi & rotasi nearest-neighbor, kompensasi *gap/hole* pada area cape/jubah).
  - Menambahkan ekspor pose mentah (`pose_preview.gif`) dan format standar game engine (`spritesheet.png` horizontal strip + `spritesheet.json` format Aseprite/TexturePacker).
- **Temuan & Keterbatasan**:
  - Untuk karakter tampak depan atau samping kompleks, rigging 2D dari satu gambar datar tetap memiliki **batas data oklusi** (bagian tubuh/jubah di balik lengan tidak tersedia), sehingga pada gerakan dinamis masih terlihat kaku atau menyisakan celah piksel.
  - Tidak dapat menyintesis sudut pandang baru (mis. tampak samping dari gambar depan tunggal).

### Fase 2 — Cloud GPU Pose-Guided Video Diffusion (Google Colab T4)
- **Modul**: `sprite_generator/colab_bridge.py`, `sprite_generator/colab_cli.py`, `notebooks/colab_pose_to_sprite.ipynb`.
- **Yang Dilakukan**:
  - Membangun bridge lokal→Google Drive (`MyDrive/Sprite-Generator/`) untuk mengirim gambar referensi + sequence pose skeleton PNG ke Google Colab GPU Tesla T4 (15 GB VRAM, 12,7 GB RAM sistem).
  - Mengintegrasikan `One-to-All-Animation 1.3B` (berbasis `Wan2.1-T2V-1.3B`) dengan optimasi Low-RAM 2 fase:
    - *Fase 1*: Memuat `UMT5-XXL text_encoder` terpisah, menghitung embedding, lalu `del` + `gc.collect()` agar ~10 GB RAM bebas kembali.
    - *Fase 2*: Memuat `Transformer 1.3B + VAE` dengan `enable_model_cpu_offload()` dan memperbaiki error kompatibilitas `diffusers==0.33.0` + `transformers==4.49.0` serta mismatch dtype `BFloat16` vs `Float32`.
- **Temuan & Alasan Dihentikan**:
  - Video diffusion (`One-to-All-Animation`) menghasilkan artefak blur, "melelehkan" garis tepi pixel art, dan mendistorsi wajah/proporsi karakter. Tidak layak untuk aset sprite game 2D yang membutuhkan ketajaman piksel konsisten.

### Fase 3 — 2D Skeletal Berbasis Dekomposisi Layer PSD
- **Modul**: `sprite_generator/psd_importer.py`, `sprite_generator/skeletal.py`.
- **Yang Dilakukan**:
  - Menguji pendekatan *See-Through: Single-image Layer Decomposition for Anime Characters* menggunakan file PSD berlapis (`Tactical-Commando.psd`, `seethrough_output.psd`) untuk animasi skeletal berbasis layer utuh.
- **Temuan & Alasan Dihentikan**:
  - Model dekomposisi otomatis gagal memisahkan bagian pakaian gelap (celana taktis hilang/berlubang) dan memisahkan `face`/`head` secara tidak konsisten, sehingga hasil deformasi skeletal terlihat terputus dan rusak.

### Fase 4 — Terobosan Utama: Multimodal Image-to-Sprite-Sheet + Local Slicer
- **Modul**: `sprite_generator/sheet_generator.py`, `sprite_generator/sheet_slicer.py`, `sprite_generator/sheet_cli.py`.
- **Konsep Arsitektur**:
  1. Mengirim **1 gambar referensi karakter** (di-encode Base64) + **prompt grid terstruktur 4×2 (8 frame)** dalam **1 kali panggilan API** ke model multimodal image-to-image.
  2. Model menghasilkan 1 gambar `raw_sheet.png` berisi 8 pose berurutan di atas latar putih solid (`#FFFFFF`).
  3. Proses *post-processing* berjalan **100% lokal di CPU (< 1 detik)** lewat `slice_sprite_sheet()`:
     - **Adaptive Gutter Detection (`_find_gutters`)**: menghitung densitas piksel foreground pada sumbu X dan Y, lalu memotong pada garis dengan densitas minimum di sekitar batas grid nominal (±12%) agar anggota tubuh/senjata tidak terpotong.
     - **Alpha Extraction**: menghapus latar putih menjadi RGBA transparan per sel (`extract_character(..., method="auto", tolerance=28)`).
     - **Normalisasi & Foot-Center Anchoring**: menyamakan ukuran kanvas ke bounding box maksimum + padding 8% dan menjangkarkan posisi bawah-tengah (kaki) agar karakter stabil (*grounded*) antar frame.
     - **Game-Ready Packing**: menghasilkan `frame_00..07.png`, `spritesheet.png` (strip 8×1 RGBA), `spritesheet.json` (metadata Aseprite/TexturePacker dengan `frames`, `frameTags`, `duration`, `fps`, `pivot`), `preview.gif`, dan `contact_sheet.png`.
- **Hasil**: Lompatan kualitas drastis—identitas karakter, palet warna, siluet pixel art, serta dinamika pose (lari, lompat, menembak, tebasan pedang) terjaga dengan sangat baik.

---

## 4. Benchmark Model AI di Together AI (Kualitas vs Biaya)

Pengujian dilakukan menggunakan endpoint `https://api.together.xyz/v1/images/generations` dengan prompt grid 4×2 yang seragam:

| Model (Together AI) | Estimasi Biaya / Sheet (8 Frame) | Resolusi Output | Kualitas Identitas & Animasi | Kesimpulan |
|---|---:|---|---|---|
| `google/flash-image-2.5` | **\$0.039** | 1264 × 848 | Sangat konsisten, pose dinamis, cepat (~13–14 dtk) | **Default Utama (Terbaik Cost/Quality)** |
| `google/flash-image-3.1` | \$0.047 | 1264 × 848 | Detail & efek arc tertinggi | Opsi kualitas maksimal |
| `openai/gpt-image-2` | \$0.053 | 1024 × 512 | Kepatuhan pose per-frame sangat kuat | Opsi presisi pose |
| `ByteDance-Seed/Seedream-4.0` | \$0.030 | 1024 × 512 | Gaya piksel tajam, biaya lebih rendah | Opsi hemat menengah |
| `ByteDance-Seed/Seedream-3.0` | ~\$0.030 | 1024 × 512 | Cenderung membalik arah hadap / menambah efek tak diminta di frame tengah | Ditinggalkan (kalah dari 4.0 & Flash 2.5) |
| `black-forest-labs/FLUX.2-dev` | \$0.015 | 1024 × 512 | Cukup untuk draft kasar, konsistensi karakter lebih rendah | Opsi draft termurah |
| `Juggernaut` / `SDXL` / `WAN` / `Qwen-Image` | Murah | Bervariasi | Mengabaikan gambar referensi / gagal mempertahankan karakter | Ditinggalkan |

- **Catatan Teknis Integrasi**: Penambahan header `User-Agent: sprite-generator/1.0` diperlukan untuk menghindari blokir Cloudflare `403` pada API Together AI, serta penyesuaian dimensi otomatis per model (`1264×848` untuk `flash-image`/`gemini`, `1792×896` untuk `wan`, `1024×512` default).

---

## 5. Pengembangan Aplikasi Web Full-Stack (Next.js + FastAPI)

### 5.1 Design Guideline UI
- Dibuat di `docs/DESIGN_GUIDELINE.md` dengan arah estetika **Atelier / Drafting-Table Minimalism** (tema terang `#F7F8FA`, permukaan `#FFFFFF`, hairline `#E4E7EC`, aksen biru `#2563EB`, tipografi `Plus Jakarta Sans` + `JetBrains Mono`, latar checkerboard transparansi, dan rendering `.pixelated`).

### 5.2 Arsitektur Backend Modular (`backend/`)
Awalnya dibuat dalam 2 file, kemudian di-refactor menjadi arsitektur berlapis yang terpisah tanggung jawabnya:
- `backend/main.py` — App factory tipis (`create_app()`), registrasi `CORSMiddleware` (mendukung semua port `localhost`/`127.0.0.1` via `allow_origin_regex` untuk mengatasi perpindahan port Next.js ke `3001`), static mount `/files` → `output/studio_jobs/`, dan registrasi router.
- `backend/core/config.py` — Path proyek, loader `.env`, katalog model + lookup biaya (`get_model_cost`), dan katalog 24 preset animasi berkategori.
- `backend/schemas/sprite.py` — Skema Pydantic v2 (`HealthResponse`, `ConfigResponse`, `GenerateResponse`, `HistoryListResponse`, `DeleteHistoryResponse`).
- `backend/db/sqlite.py` — Persistensi lokal **SQLite** di `output/studio_jobs/history.db` dengan koneksi aman `contextmanager` (bebas `ResourceWarning`), auto-migrasi skema (`ALTER TABLE` otomatis untuk kolom `body_type`, `cost_usd`, `source`, `cache_key`), query riwayat, lookup cache SHA-256, dan agregasi total pengeluaran.
- `backend/services/storage.py` — Manajemen folder job terisolasi (`output/studio_jobs/<job_id>/`), sanitasi label, penyimpanan upload referensi, builder URL aset, dan pembersihan direktori saat history dihapus.
- `backend/services/sprite_service.py` — Orkestrasi bisnis generasi sprite, pengecekan cache SHA-256, serta fungsi `mirror_sprite_job()` (flip horizontal lokal di CPU \$0.00).
- `backend/services/history_service.py` — Layanan baca/hapus riwayat dan total biaya.
- `backend/routers/system.py`, `sprites.py`, `history.py` — Endpoint HTTP:
  - `GET /api/health`
  - `GET /api/config`
  - `POST /api/generate`
  - `GET /api/history`, `GET /api/history/{job_id}`, `DELETE /api/history/{job_id}`
  - `POST /api/history/{job_id}/mirror`

### 5.3 Frontend Single-Page (`frontend/` — Next.js 16 + React 19 + TypeScript + Tailwind CSS v4)
- `frontend/src/app/layout.tsx` — Font `Plus_Jakarta_Sans` & `JetBrains_Mono`, ditambah `suppressHydrationWarning` pada `<body>` untuk mencegah hydration mismatch dari ekstensi browser (ColorZilla `cz-shortcut-listen`).
- `frontend/src/components/StudioProvider.tsx` — State management terpusat berbasis React 19 Context (`state / actions / meta`), auto-retry koneksi backend tiap 4 detik saat offline, cleanup `URL.revokeObjectURL`, dan pemulihan input+output saat kartu history diklik.
- `frontend/src/components/TopBar.tsx` — Status live FastAPI, estimasi biaya per 8 frame, dan tracker `Total spent`.
- `frontend/src/components/CharacterUploader.tsx` — Drag-and-drop / upload referensi karakter + pratinjau pixelated di atas checkerboard.
- `frontend/src/components/AnimationComposer.tsx` — Toggle **Character anatomy (`Auto` | `Non-humanoid`)**, tab 3 kategori preset (**General (12)**, **Non-humanoid (8)**, **Weapon (4)** dengan keterangan *Requires asset*), textarea prompt, pemilihan model, arah hadap (*Facing*), dan slider FPS.
- `frontend/src/components/SpriteStage.tsx` — 3 tab preview (**Animation** dengan play/pause, scrubber, zoom 1x/2x; **Frames (8)**; **Sprite strip**), badge **`Cached · $0.00`** / **`Mirrored · $0.00`**, tombol **`Flip Left/Right (Free)`**, serta unduh langsung `spritesheet.png`, `spritesheet.json`, dan `preview.gif`.
- `frontend/src/components/HistoryStrip.tsx` — Grid tile ringkas 2–4 kolom per baris (`max-h-[270px]` scrollable) menampilkan thumbnail **Input → Output**, label, jam, `facing · fps`, tag `$0`, tooltip prompt lengkap, dan tombol hapus.

---

## 6. Perbaikan Kualitas Prompt & Optimasi Efisiensi Biaya

### 6.1 Pemecahan Masalah Halusinasi Anatomi Non-Humanoid
- **Masalah yang Ditemukan**: Saat menguji karakter *hover-bot* (melayang tanpa kaki dengan thruster hijau), prompt preset standar yang menyebut *"standing stance"*, *"feet"*, dan *"knees"* membuat AI **menambahkan kaki manusia** pada robot tersebut.
- **Solusi Teknis**:
  1. Menambahkan aturan **Anatomy Preservation** default di `build_sprite_sheet_prompt()`, serta **CRITICAL ANATOMY LOCK** saat `body_type == "non_humanoid"` yang secara eksplisit melarang penciptaan kaki, tangan, lutut, jari, leher, torso manusia, atau rambut—memfokuskan animasi pada *squash-and-stretch*, *tilt*, *bounce*, *bobbing*, efek hover/thruster, dan ekspresi wajah.
  2. Memisahkan katalog preset menjadi **24 template** dalam 3 kategori: **General (12)** untuk karakter umum, **Non-humanoid (8)** bebas istilah anatomi manusia (*Hover / Float*, *Glide / Bounce*, *Hop / Boost*, *Zip Dash*, *Pulse / Tackle*, *Guard / Shield*, *Wobble Hurt*, *Happy / Cheer*), dan **Weapon (4)** dengan peringatan kebutuhan aset (*Sword slash*, *Rifle shoot*, *Bow shot*, *Magic cast*).

### 6.2 Lima Strategi Efisiensi Biaya API
1. **1-Call 8-Frames (8× Lebih Hemat)**: Grid 4×2 menghasilkan 8 frame dalam 1 request (~\$0.039 total, ~\$0.0049/frame) + slicing lokal gratis di CPU.
2. **SHA-256 Deduplication Cache (\$0.00)**: Request identik `(image + prompt + model + provider + facing + body_type)` langsung dilayani dari SQLite & disk lokal tanpa memanggil API.
3. **Zero-Cost Local Mirror / Flip (\$0.00, Hemat 50%)**: Endpoint `POST /api/history/{job_id}/mirror` membalik 8 frame & mengemas ulang seluruh aset untuk arah berlawanan (`right` ↔ `left`) secara lokal dalam < 0,2 detik.
4. **Auto-Downscale Referensi (Maks 512px)**: `_image_to_base64()` memperkecil gambar input beresolusi besar (nearest-neighbor) sebelum dikirim ke API untuk menekan ukuran payload & token input.
5. **Monitoring Pengeluaran Real-Time**: Pencatatan `cost_usd` per job di SQLite dan tampilan `Total spent` di header UI.

---

## 7. Rebranding **BitMotion** & Evolusi UI (*Modern Pixel Atelier*)

- **Identitas Aplikasi (`4352e01`, `e44068b`)**: Studio dinamai ulang menjadi **BitMotion** di seluruh UI, metadata Next.js, FastAPI, dan README, lengkap dengan logo pixel-art kustom transparan & favicon (`frontend/public/icon.png`).
- **Modern Pixel Atelier (`40b7dd2`, `115dca3`, `51e7124`, `5fcbb83`, `c392bd8`)**:
  - Memperbarui guideline desain ke arah *Modern Pixel Atelier* (border tegas taktil, piksel tajam, kartu history persegi lebih besar dengan *Picture-in-Picture* thumbnail karakter input).
  - **Direct Blob Download**: Klik `spritesheet.png`, `spritesheet.json`, atau `preview.gif` langsung mengunduh file ke perangkat tanpa redirect halaman baru.
  - **Fullscreen Sprite Preview**: Overlay layar penuh dengan kontrol keyboard dan zoom hingga `3x`.
  - **Sequential Pixel Loader**: Animasi loading berurutan 1 hingga 8 blok biru saat generasi berjalan.

---

## 8. Multi-Frame (`8F` / `12F` / `16F`), Character Library & Batch Pack

- **Configurable Grid (`11f6aaf`, `E11`)**: Mendukung `8F (4×2)`, `12F (4×3)`, dan `16F (4×4)` dalam **1 panggilan API** yang sama (biaya API tetap per gambar sheet).
- **Dynamic Prompt Scaling (`ccb30ae`, `E20`)**:
  - Frontend (`scalePromptToFrames` di `AnimationComposer.tsx`) dan Backend (`_adapt_action_for_frame_count` + `CRITICAL GRID COMPLETENESS` di `sheet_generator.py`) otomatis menskalakan referensi `8-frame` dan `Frame 1..8` menjadi `12-frame`/`16-frame` serta `Frame 1..12`/`Frame 1..16` agar AI tidak meninggalkan sel grid kosong.
- **Persistent Character Library & 1-Click ZIP Export (`3a348df`, `E14`)**:
  - Karakter referensi tersimpan permanen sehingga user dapat membuat paket animasi per karakter tanpa upload ulang, dan mengekspor seluruh animasi karakter tersebut dalam 1 file `.zip`.
- **Starter Animation Pack (`2e4eded`, `dff077f`)**:
  - Generator batch untuk paket siap pakai (*Idle, Walk, Jump, Punch, Block, Hurt*) dilengkapi **Cost Warning Modal** (total biaya eksplisit) dan **Duplicate Warning Modal** (penamaan otomatis `(2)` jika animasi serupa sudah ada).

---

## 9. Editing Pasca-Generasi Tanpa Biaya API (\$0.00)

1. **Live Playback FPS Retiming (`9099756`)**: Endpoint `PATCH /api/history/{job_id}/fps` memperbarui metadata `spritesheet.json`, `preview.gif`, dan database SQLite secara lokal tanpa memanggil AI lagi.
2. **In-Place Horizontal Flip (`c23581e`)**: Endpoint `POST /api/history/{job_id}/flip` membalik arah hadap seluruh frame sprite sheet yang sudah ada langsung di tempat (*in-place*) jika AI menghasilkan arah hadap yang keliru, tanpa membuat aset duplikat.

---

## 10. Penyempurnaan Algoritma *Local Sheet Slicer* (`E12`–`E20`)

Serangkaian perbaikan pada `sprite_generator/sheet_slicer.py` untuk menangani edge-case gambar mentah dari model multimodal:
- **`E12` — Cross-Cell VFX Bleed (`f85fbc0`)**: *Border component pruning*, gutter lebih lebar, dan isolasi prompt antar sel agar efek tebasan (*slash*) frame N tidak bocor ke frame N+1.
- **`E13` — Uncut Wide VFX Ownership (`44a9ffd`)**: Kepemilikan komponen level baris (*row-level component ownership*) agar efek slash/trail yang lebar tetap utuh 100% dan tidak terpotong di batas sel.
- **`E15` — Duplicate Character Filtering (`f0ef799`)**: Deteksi klaster tubuh karakter aktual per baris untuk mencegah dua karakter ikut terbawa dalam satu frame.
- **`E18` — Fused Wide Character Chains (`da48a3f`)**: Memisahkan rantai karakter lebar yang saling menyatu di celah (*seam*) gutter sebelum ekstraksi.
- **`E20` — Black Outer Border & Grid Line Stripping (`ccb30ae`)**: Menggunakan *inset border median* (`_detect_sheet_bg`) + `_strip_grid_lines()` agar sheet yang digambar AI dengan bingkai luar & garis grid hitam (seperti pada kasus `8066a1f580`) tidak disangka berlatar hitam dan menghasilkan frame kosong.

---

## 11. Playable 2D Pixel Sandbox Arena (`E16`–`E19`)

Dibangun di `frontend/src/components/PixelSandbox.tsx` sebagai arena uji coba aset sprite sheet secara langsung di dalam game:
- **Kontrol Player Lengkap**: Walk (`A/D`), Jump (`Space`), Attack (`J`), Kick (`U` dengan knockback besar), Defense/Block (`K`, bebas berbalik arah tanpa border box), Dash (`Shift/L` dengan *dodge i-frames*), serta mode **Fullscreen (`F` / `Esc`)** dan tombol **Start / Pause** sebelum pertarungan dimulai.
- **Auto-Binding & Per-Slot Invert**: Pencocokan slot animasi otomatis berbasis regex ketat pada label/prompt per karakter aktif, plus tombol mirror/invert per slot.
- **Enemy AI & Multi-Enemy Waves (`E17`, `E19`, `db1409d`)**: Mendukung 1–3 musuh (mis. Golem) dengan AI pengejaran/serangan, *cleave hits*, HP numerik, progresi Wave, serta state lengkap `hurt`, `victory`, dan `defeat` untuk player maupun musuh.
- **Action-Lock Frame Scaling (`f69e524`)**: Menambahkan `overrideDuration` pada `drawSpriteActor()` (`effectiveFps = totalFrames / overrideDuration`) agar animasi `dash`, `attack`, `kick`, dan `hurt` berdurasi kunci pendek tetap memutar **100% seluruh frame (`8F`/`12F`/`16F`)** dari Frame 1 hingga Frame terakhir.

---

## 12. Status Verifikasi Terkini

- **Python Test Suite**: `PYTHONPATH=. python3 -m unittest discover -s tests -q` → **49 tests OK** (mencakup seluruh modul inti, SQLite cache & migrasi, ZIP export, flip/fps endpoint, serta regresi `sheet_slicer` `E12`–`E20`).
- **Next.js Production Build & TypeScript**: `cd frontend && npm run build` → **Compiled & TypeScript OK**.
- **Next.js ESLint**: `cd frontend && npm run lint` → **0 errors** (11 warnings `@next/next/no-img-element` yang disengaja untuk pixel art).
- **Repositori GitHub**: Seluruh perubahan tercatat dan tersinkronisasi di `https://github.com/BangJhen/Sprite-Generator.git`.
