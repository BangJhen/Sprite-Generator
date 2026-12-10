# Ablation Study & Approach Evolution — Sprite Generator

Dokumen ini mencatat secara sistematis setiap **perubahan pendekatan, komponen yang diuji/dihapus (*ablation*), hipotesis, hasil observasi, serta keputusan arsitektur** sebagai bahan utama bagian *Ablation Study* pada *Technical Report*.

> **Aturan Pemeliharaan**: Setiap kali ada perubahan pendekatan, model AI, strategi prompting, algoritma slicing/post-processing, atau optimasi sistem baru, tambahkan entri `E<NN>` baru di dokumen ini dan commit bersama kode perubahannya.

---

## 1. Ringkasan Matriks Ablasi (E01 – E10)

| ID | Dimensi yang Diuji | Varian / Pendekatan | Identitas Karakter | Ketajaman Pixel Art | Kualitas Gerak | Biaya / 8 Frame | Status |
|---|---|---|---|---|---|---:|---|
| **E01** | Baseline Translasi | Perpindahan piksel utuh (`pixel_preserve_motion.py`) | 100% identik | Sempurna | Tidak ada gerak sendi internal | \$0.000 | Ditinggalkan |
| **E02** | Difusi Lokal CPU | SD 1.5 + ControlNet OpenPose + IP-Adapter | Rusak (wajah/baju berubah) | Buruk (blur & artefak) | Parsial, sangat lambat (43–60 dtk/frame) | \$0.000 | Ditinggalkan |
| **E03** | Rigging Prosedural 2D | Mask poligon + Pixel Grid + MLD Pose (`rig.py`, `pixel_grid.py`) | Sangat baik | Sempurna (*nearest-neighbor*) | Kaku, lubang/gap di jubah, gagal tampak samping | \$0.000 | Disimpan sbg baseline |
| **E04** | Video Diffusion Cloud | `One-to-All-Animation 1.3B` (Wan2.1) di Colab T4 | Terdistorsi | Buruk (tepi piksel meleleh) | Gerak ada tapi blur | \$0.000 (Colab) | Ditinggalkan |
| **E05** | Dekomposisi Layer PSD | `See-Through` PSD + 2D Skeletal (`psd_importer.py`, `skeletal.py`) | Bagian gelap hilang (celana) | Baik pada layer tersisa | Terputus akibat segmentasi salah | \$0.000 | Ditinggalkan |
| **E06** | **Multimodal 4×2 Sheet** | **Image-to-Sprite-Sheet 1-call + Local Adaptive Gutter Slicer** | **Sangat konsisten** | **Tajam & bersih** | **Dinamis & alami (8 pose penuh)** | **\$0.039** | **Arsitektur Utama** |
| **E07** | Pemilihan Model AI | Komparasi 10 model di Together AI | Terbaik: Flash 2.5 / 3.1 / GPT-2 | Terbaik: Flash 2.5 / 3.1 / Seedream 4 | Terbaik: Flash 2.5 / 3.1 / GPT-2 | \$0.015–\$0.053 | **Default: `flash-image-2.5`** |
| **E08** | Prompting Anatomi | Tanpa *Anatomy Lock* vs **`body_type="non_humanoid"`** | Mencegah halusinasi kaki manusia | Konsisten | Sesuai siluet non-humanoid (hover/squash) | \$0.000 overhead | **Aktif (Default + Toggle)** |
| **E09** | Kategorisasi Preset | Flat 5 preset vs **3 Kategori (24 Preset: General / Non-humanoid / Weapon)** | Tidak memaksa senjata tak ada | Konsisten | Sesuai tipe karakter & aset | \$0.000 overhead | **Aktif** |
| **E10** | Efisiensi Biaya | Tanpa cache/mirror vs **SHA-256 Cache + Local Mirror + 512px Downscale** | Identik 100% | Identik 100% (*FLIP_LEFT_RIGHT*) | Sama + 2 arah gratis | **\$0.000 (hit/mirror)** | **Aktif** |
| **E11** | Densitas Grid Frame | Tetap 8F (`4×2`) vs **Konfigurabel `8F` (`4×2`) / `12F` (`4×3`) / `16F` (`4×4`)** | Konsisten (8–12F terbaik) | Tajam hingga 16F (~316×212px/sel) | Lebih mulus pada 12F & 16F | **\$0.039 (tetap 1 call)** | **Aktif** |
| **E12** | Isolasi Sel & Bleed | Gutter ±12% polos vs **Cell-Isolation Prompt + Gutter ±18% + Border-Bleed Pruning** | 100% utuh | Bebas artefak tepi | Efek slash tidak bocor ke frame sebelah | **\$0.000 overhead** | Ditingkatkan di E13 |
| **E13** | **Uncut VFX Ownership** | Rigid vertical crop vs **Row-Level Connected-Component Ownership + 65–70% Scale Headroom** | **100% utuh** | **Tajam & bersih** | **Efek slash/trail 100% utuh (tidak terpotong) & 0% bleed** | **\$0.000 overhead** | **Aktif** |
| **E14** | **Character Library & Package** | Upload ulang tiap animasi vs **Persistent Character Library (`characters` SQLite) + 1-Click ZIP Package** | Konsisten 1 referensi | Identik | Multi-animasi terstruktur per karakter | **\$0.000 overhead** | **Aktif** |
| **E15** | **Extra-Character Row Guard** | Fixed `cols` bucket vs **Body-Cluster-First Detection (`area >= 30%`, `height >= 68%`) + Even Sampling** | **1 karakter / frame** | **Tajam & bersih** | **Mencegah 2 karakter gabung di 1 frame + VFX utuh** | **\$0.000 overhead** | **Aktif** |
| **E16** | **In-App Playable Verification** | Preview GIF statis saja vs **2D Pixel Sandbox Arena (Canvas 60fps: Walk/Jump/Attack/Defense + Dummy)** | Verifikasi real-time | `imageSmoothingEnabled=false` | Uji transisi state & *foot-grounding* nyata | **\$0.000** | Ditingkatkan di E17 |
| **E17** | **Player vs Enemy AI Combat** | Training dummy pasif vs **Enemy AI Chasing & Attacking + HP Numerik + Hurt/Victory/Defeat** | Verifikasi multi-karakter | `imageSmoothingEnabled=false` | Uji penuh 8 state Player & 5 state Boss/Golem | **\$0.000** | **Aktif** |
| **E18** | **Fused-Row Seam Pre-Split** | Connected component mentah vs **Pre-split 1px seam di `x_splits` untuk rantai komponen `> 1.35× cell_w`** | **1 karakter / frame** | **Utuh & simetris** | **0 frame kosong & 0 frame gabung saat tangan karakter lebar bersenggolan** | **\$0.000 overhead** | **Aktif** |
| **E19** | **Multi-Enemy & Wave Arena** | 1v1 tunggal vs **Multi-Enemy (1–3 musuh) + Spacing Separation + Cleave Hit + Wave Progression** | Konsisten multi-aktor | `imageSmoothingEnabled=false` | Uji kerumunan musuh, knockback area, dan *Next Wave* | **\$0.000** | **Aktif** |
| **E20** | **Grid-Line Strip & 12F/16F Prompt Scaling** | Corner `(0,0)` bg + hardcoded `8-frame` vs **Median BG + Grid Strip + Dynamic `12F`/`16F` Prompt Scaling** | **0 frame hilang** | **Bersih dari garis grid** | **Seluruh 12/16 sel terisi penuh & terpotong mulus** | **\$0.000** | **Aktif** |

---

## 2. Detail Studi Ablasi per Eksperimen

### E01 — Baseline Translasi Piksel Utuh vs Rigging Internal
- **Hipotesis**: Memindahkan cutout RGBA secara integer mempertahankan identitas piksel 100%.
- **Hasil**: Verifikasi byte-per-byte memang 100% identik, namun gagal memenuhi definisi animasi karakter karena kepala, lengan, dan kaki tidak bergerak relatif terhadap torso.
- **Keputusan**: Ditolak sebagai solusi animasi; menetapkan standar evaluasi bahwa setiap frame wajib menunjukkan perubahan pose internal.

### E02 — Image Diffusion Lokal di CPU (SD 1.5 + ControlNet OpenPose + IP-Adapter)
- **Setup**: `experiments/cpu_pose_transfer.py` pada Apple M4 CPU (384×512, 8 steps & 18 steps).
- **Hasil**: Latensi 43,3 dtk (8 steps) hingga 60,3 dtk (18 steps) **per 1 frame** (~5–8 menit untuk 8 frame), wajah dan pakaian berubah drastis, serta muncul artefak difusi.
- **Keputusan**: Difusi lokal berbasis SD 1.5 di CPU tidak layak untuk produksi sprite konsisten.

### E03 — Rigging Prosedural 2D + Native Pixel Grid + MLD Pose
- **Setup**: `sprite_generator/rig.py`, `pixel_grid.py`, `pose.py` (memotong layer bagian tubuh, menggerakkan via pose MLD, snapping ke native pixel grid).
- **Hasil**: Identitas piksel terjaga tajam dan sangat cepat di CPU, namun muncul dua batas fundamental:
  1. **Oklusi**: area tersembunyi di belakang lengan/jubah menghasilkan piksel kosong/bolong pada pose ekstrem (mis. *defense*).
  2. **Batas sudut pandang**: gambar tampak depan tunggal tidak bisa diubah menjadi *side-view walk* secara setia.
- **Keputusan**: Disimpan sebagai fallback prosedural, namun tidak cukup untuk kebutuhan umum multi-karakter.

### E04 — Pose-Guided Video Diffusion di GPU Cloud (Colab T4)
- **Setup**: `notebooks/colab_pose_to_sprite.ipynb` menjalankan `One-to-All-Animation 1.3B` (`Wan2.1-T2V-1.3B`) pada Tesla T4 (15 GB VRAM, 12,7 GB RAM). Dioptimalkan dengan *2-phase memory unloading* (`UMT5-XXL` di-unload sebelum memuat Transformer+VAE) dan `enable_model_cpu_offload()`.
- **Hasil**: Berhasil berjalan tanpa OOM di Colab gratis, namun output video diffusion secara inheren menghaluskan tepi piksel (*pixel melting*) dan merusak detail karakter pixel art.
- **Keputusan**: Video diffusion generik tidak cocok untuk domain 2D pixel art yang menuntut ketajaman batas piksel.

### E05 — Single-Image Layer Decomposition (See-Through PSD) + 2D Skeletal
- **Setup**: Menggunakan output PSD berlapis dari *See-Through* (`Tactical-Commando.psd`) + `sprite_generator/psd_importer.py` & `skeletal.py`.
- **Hasil**: Segmentasi otomatis *See-Through* gagal mengenali pakaian gelap (celana taktis terpotong/hilang) dan memisahkan layer `face`/`head` secara tidak presisi, sehingga animasi skeletal terlihat patah.
- **Keputusan**: Dekomposisi layer otomatis belum cukup andal untuk berbagai gaya karakter 2D/pixel art.

### E06 — Multimodal Image-to-Sprite-Sheet (4×2 Grid) + Local Adaptive Gutter Slicer
- **Hipotesis**: Model multimodal modern mampu memahami identitas karakter dari 1 gambar referensi dan menyintesis 8 pose konsisten sekaligus dalam 1 kanvas grid 4×2 jika dipasangkan dengan pemotong adaptif lokal.
- **Setup**: `sprite_generator/sheet_generator.py` + `sprite_generator/sheet_slicer.py`.
  - **Komponen kunci slicer**: *Adaptive Gutter Detection* (mencari kolom/baris dengan densitas foreground minimum ±12% di sekitar batas grid), *Auto Alpha Extraction*, dan *Foot-Center Anchoring* (jangkar bawah-tengah agar karakter tetap menapak stabil).
- **Hasil**: Kualitas identitas, gaya pixel art, dan dinamika pose melampaui seluruh pendekatan E01–E05, dengan waktu total ~13–14 detik (API) + < 1 detik (slicing lokal CPU).
- **Keputusan**: Dipilih sebagai **arsitektur inti produksi**.

### E07 — Ablasi Model Generatif di Together AI
- **Variabel**: Mengganti parameter `model` dengan prompt dan referensi karakter yang sama.
- **Hasil**:
  - **Gagal mempertahankan referensi**: `Juggernaut`, `SDXL`, `WAN`, `Qwen-Image`.
  - **Cukup untuk draft murah**: `black-forest-labs/FLUX.2-dev` (\$0.015).
  - **Masalah konsistensi arah/efek**: `ByteDance-Seed/Seedream-3.0` (membalik arah hadap di frame 8 dan menambah efek slash berlebih di frame 4), membaik signifikan di `Seedream-4.0` (\$0.030).
  - **Terbaik (Tier S)**: `google/flash-image-2.5` (\$0.039, 1264×848), `google/flash-image-3.1` (\$0.047), dan `openai/gpt-image-2` (\$0.053).
- **Keputusan**: Menetapkan **`google/flash-image-2.5`** sebagai default karena rasio kualitas/biaya/kecepatan terbaik.

### E08 — Ablasi Prompting: Anatomy Lock untuk Karakter Non-Humanoid
- **Observasi Kegagalan (*Without Anatomy Lock*)**: Saat menguji karakter *hover-bot* (melayang dengan thruster hijau, tanpa kaki) menggunakan preset *Victory* umum, model **menghalusinasikan dua kaki manusia** karena prompt mengandung istilah *"standing stance"*, *"knees"*, dan *"feet"*.
- **Intervensi (*With Anatomy Lock*)**:
  - Menambahkan aturan *anatomy preservation* di semua mode pada `build_sprite_sheet_prompt()`.
  - Menambahkan mode **`body_type = "non_humanoid"`** dengan instruksi **CRITICAL ANATOMY LOCK** (melarang tegas penciptaan kaki, lutut, tangan, jari, leher, torso manusia, atau rambut; memfokuskan animasi pada *squash-and-stretch*, *tilt*, *bounce*, *bobbing*, thruster/hover, dan ekspresi wajah).
  - Menyediakan 8 preset khusus **Non-humanoid** tanpa satu pun kata anatomi manusia.
- **Keputusan**: Fitur *Character anatomy (`Auto` | `Non-humanoid`)* terintegrasi penuh dari UI → FastAPI → SQLite → Prompt Engine.

### E09 — Ablasi Desain Preset: Pemisahan Aset Senjata vs Gerak Umum
- **Observasi**: Menaruh preset *Sword slash* atau *Rifle shoot* sebagai default membuat karakter tanpa senjata tiba-tiba digambarkan memegang senjata asing atau berpose janggal.
- **Intervensi**: Memperluas dan membagi 24 preset menjadi 3 tab eksplisit: **General (12)** (default `Idle`), **Non-humanoid (8)**, dan **Weapon (4)** (dengan indikator `Requires asset: ...`).
- **Keputusan**: Mengurangi error prompt pengguna secara signifikan tanpa mengorbankan fleksibilitas custom prompt.

### E10 — Ablasi Efisiensi Biaya & Komputasi
- **Masalah**: Regenerasi input sama, pembuatan arah hadap kanan+kiri, serta upload gambar 4K memboroskan biaya API.
- **Intervensi & Dampak**:
  1. **1-Call 8-Frames**: \$0.039 vs ~\$0.312 (8 panggilan terpisah) → **hemat ~87,5% (8×)**.
  2. **SHA-256 Deduplication Cache (`sqlite.py`)**: input identik dilayani dari cache lokal → **\$0.00 (hemat 100% pada repeat)**.
  3. **Zero-Cost Local Mirror (`POST /api/history/{job_id}/mirror`)**: arah `Right` ↔ `Left` dibalik di CPU via `FLIP_LEFT_RIGHT` dalam < 0,2 dtk → **\$0.00 (hemat 50% untuk aset 2 arah)**.
  4. **Auto-Downscale Referensi (maks 512px)**: memperkecil payload Base64 & token input sebelum dikirim ke API.
  5. **Real-Time Cost Tracking**: agregasi `total_cost_usd` di SQLite dan `TopBar`.

### E11 — Ablasi Densitas Grid Frame (8 / 12 / 16 Frame dalam 1 Panggilan API)
- **Hipotesis**: Meningkatkan jumlah baris grid dari `4×2` (8 frame) menjadi `4×3` (12 frame) atau `4×4` (16 frame) pada kanvas `1264×848` menghasilkan animasi yang lebih halus tanpa menambah biaya panggilan API.
- **Analisis Trade-off Resolusi per Sel**:
  - **8 frame (`4×2`)**: ~316×424 px/sel — ketajaman detail piksel & konsistensi tertinggi (default).
  - **12 frame (`4×3`)**: ~316×282 px/sel — keseimbangan optimal untuk animasi lebih halus (*smooth*).
  - **16 frame (`4×4`)**: ~316×212 px/sel — batas maksimum praktis dalam 1 panggilan API; di atas 16 frame, ukuran sel turun <170px sehingga detail wajah/piksel terdegradasi dan model rawan salah hitung sel grid.
- **Keputusan**: Mengaktifkan pemilih **Frames (`8F` | `12F` | `16F`)** di backend (`FRAME_GRID_MAP`) dan UI, ikut dimasukkan ke `cache_key` SHA-256, dengan biaya konstan **\$0.039** (1 panggilan API).

### E12 — Ablasi Kebocoran Efek Antar Sel (*Cross-Cell VFX Bleed*)
- **Observasi Kegagalan**: Pada animasi *sword slash* yang efek arc-nya melebar, ujung efek cyan dari Frame 5 melewati garis potong dan muncul sebagai potongan asing di tepi kiri Frame 6 (serta serpihan kecil Frame 6 di tepi kiri Frame 7).
- **Intervensi**:
  1. **Prompt Cell-Isolation**: menambah aturan eksplisit di `build_sprite_sheet_prompt()` agar karakter, senjata, dan efek VFX/slash berada sepenuhnya di dalam sel masing-masing dengan margin putih kosong yang lebar antar frame.
  2. **Widened Adaptive Gutter Search**: memperlebar margin pencarian celah kosong `_find_gutters()` dari `±12%` menjadi `±18%`.
  3. **Border-Bleed Pruning (`_remove_border_bleed`)**: mendeteksi *connected components* pada `cutout` RGBA tiap sel sebelum tight-crop; komponen terpisah yang menyentuh tepi potongan (`x ≤ 1`, `x ≥ w-2`, `y ≤ 1`, `y ≥ h-2`) dengan luas `< 30%` dari tubuh utama otomatis dihapus, sementara tubuh karakter utama dan percikan VFX di dalam sel tetap utuh 100%.
- **Keputusan**: Aktif di setiap proses slicing dengan overhead CPU < 5 ms per frame (`$0.00`).

### E13 — Ablasi Slicing Berbasis Kepemilikan Komponen (*Row-Level Connected-Component Ownership*)
- **Keterbatasan E12**: Pemotongan garis lurus vertikal di `x_splits` + `_remove_border_bleed` membersihkan serpihan di Frame 6, tetapi ujung efek *slash* di Frame 5 tetap **terpotong** jika melewati batas garis vertikal—terlihat janggal saat dimainkan di game engine.
- **Intervensi**:
  1. **Row-Level Component Ownership (`_extract_row_frames_uncut`)**: ekstraksi alpha dan pelabelan *4-connected components* dilakukan pada 1 baris penuh (`row_band`) sebelum pemisahan kolom. Setiap komponen utuh (termasuk busur *slash* / *trail* yang ujungnya melampaui batas nominal) dialokasikan 100% ke kolom pemilik mayoritas pikselnya tanpa dipotong, kecuali jika dua karakter benar-benar menyatu secara fisik lintas kolom.
  2. **Prompt Scale Headroom**: menginstruksikan skala karakter **~65–70% tinggi sel** agar ruang untuk efek *slash*, senjata panjang, dan *motion trail* cukup lega untuk tampil penuh dan tidak terpotong sejak tahap generasi.
- **Hasil**: Diuji secara otomatis pada `test_row_ownership_slicing_keeps_wide_slash_uncut_with_zero_neighbor_bleed` — efek *slash* yang melampaui batas nominal 18px tetap 100% utuh di Frame 0 (lebar ≥ 85px) dengan 0 piksel cyan bocor ke Frame 1.

### E14 — Character Library Persisten & Export Animation Package (ZIP) per Karakter
- **Masalah**: Sebelumnya pengguna harus mengunggah ulang file PNG karakter setiap ingin membuat animasi baru dan mengunduh file satu per satu secara terpisah.
- **Intervensi**:
  1. **Tabel `characters` di SQLite** + relasi `character_id` / `character_name` pada `generation_history` (dengan auto-migrasi skema aman).
  2. **Reuse Tanpa Re-Upload**: `POST /api/generate` menerima `character_id` langsung, otomatis memuat gambar referensi & `body_type` tersimpan dari disk lokal.
  3. **Game-Ready Package Export (`GET /api/characters/{id}/package.zip`)**: mengemas seluruh animasi milik satu karakter ke dalam 1 file `.zip` terstruktur (`manifest.json`, `reference.png`, serta sub-folder per animasi berisi `spritesheet.png`, `spritesheet.json`, `preview.gif`, `contact_sheet.png`, dan `frame_00..NN.png`).
- **Hasil**: Pengguna cukup menyimpan karakter sekali (mis. `HoverBot`), membuat banyak animasi (idle, run, jump, cheer), memfilter riwayat per karakter, dan mengunduh seluruh paket animasi karakter tersebut dalam 1 klik.

### E15 — Ablasi Deteksi Tubuh Karakter per Baris (*Body-Cluster-First Slicing*)
- **Observasi Kegagalan**: Pada generasi `4×4` (16 frame), model AI sesekali menggambar **5 karakter pada 1 baris** (seperti terverifikasi pada job `c19d14519e` baris 0). Slicing berbasis 4 bucket kolom tetap membuat 2 karakter sekaligus masuk ke `frame_01.png` (lebar `387px`).
- **Intervensi**:
  1. **Body-Cluster Detection (`_extract_row_frames_uncut`)**: mengidentifikasi tubuh karakter utama per baris dengan syarat ganda `area >= 0.30 * max_area` dan tinggi vertikal `comp_h >= 0.68 * max_h` (sehingga ledakan sihir/VFX melayang tidak salah dikenali sebagai tubuh karakter terpisah).
  2. **Nearest-Body VFX Attachment**: seluruh partikel, bola energi, dan busur *slash* yang terpisah ditempelkan ke tubuh karakter terdekat secara utuh.
  3. **Evenly-Spaced Single-Character Selection**: jika jumlah karakter terdeteksi `K > cols` (mis. 5 karakter di baris 4-kolom), slicer memilih tepat `cols` frame karakter tunggal secara merata tanpa pernah menggabungkan 2 karakter ke 1 frame.
- **Hasil**: Re-slicing langsung pada `c19d14519e/raw_sheet.png` mengubah `frame_01.png` dari `387px` (2 karakter) menjadi `141px` (1 karakter bersih), seluruh 16 frame memiliki tinggi konsisten `167–194px`, dan ledakan sihir hijau Frame 6–9 tetap 100% utuh.

### E16 — Verifikasi Playable: 2D Pixel Sandbox Arena di dalam Studio
- **Tujuan**: Membuktikan secara langsung bahwa sprite sheet yang dihasilkan benar-benar siap pakai dan mulus saat dimainkan di mesin game 2D (*foot-grounding*, transisi state `idle → walk → jump → attack → defense`, dan auto-mirroring arah kiri/kanan).
- **Implementasi**: Komponen `PixelSandbox.tsx` menggunakan HTML5 Canvas 2D murni (`60fps`, `imageSmoothingEnabled = false`) dengan dunia pixel parallax, 2 platform lompat, *training dummy* interaktif (efek hit-flash, partikel piksel, dan floating damage), kontrol keyboard (`A/D`, `Space`, `J`, `K`) + tombol virtual, serta auto-mapping 5 slot animasi per karakter tersimpan.

### E17 — Dual-Actor Combat System: Player vs Enemy Boss AI (HP Numerik, Hurt, Victory, Defeat)
- **Peningkatan**: Mengubah arena sandbox menjadi arena pertarungan nyata antara karakter **Player** melawan karakter **Enemy / Boss** (mis. *Mossy Rune Rock Golem*):
  1. **Enemy AI State Machine**: Enemy otomatis melacak posisi Player, berjalan mendekat (`walk`), membalik arah otomatis, dan melancarkan serangan (`attack`) saat masuk jangkauan (`96px`) dengan cooldown yang adil.
  2. **Numeric Health & Block Mitigation**: Player (`100/100 HP`) dan Enemy (`150/150 HP`) masing-masing memiliki bar HP mengambang + HUD numerik di atas arena. Menahan `K` (*Defense*) saat Enemy menyerang mengurangi damage dari `-18` menjadi `-3 BLOCKED`.
  3. **Full Combat Lifecycle**: Mendukung 8 slot animasi Player (`Idle`, `Walk`, `Jump`, `Attack`, `Defense`, `Hurt`, `Victory`, `Defeat`) dan 5 slot Enemy (`Idle`, `Walk`, `Attack`, `Hurt`, `Defeat`) dengan banner arcade `VICTORY!` / `DEFEAT!` dan reset instan (`R`).

### E18 — Ablasi Pemisahan Rantai Karakter Lebar (*Fused-Row Seam Pre-Split*)
- **Observasi Kegagalan**: Pada karakter boss bertubuh lebar seperti *Mossy Rune Rock Golem* (`d4e913ac78`, `f1f4fa308c`), ujung tangan antar-Golem pada baris ke-2 saling bersenggolan 1–2 piksel sehingga ke-4 Golem terdeteksi sebagai 1 *connected component* raksasa (`1256px`). Akibatnya, `max_area` terdistorsi oleh komponen gabungan 4× tersebut; 3 frame hanya berisi serpihan batu melayang sementara 1 frame menumpuk 3–4 Golem sekaligus.
- **Intervensi**: Sebelum menghitung `body_candidates` di `_extract_row_frames_uncut()`, setiap komponen yang melebar lintas kolom (`comp_w > cell_w * 1.35`) dipecah terlebih dahulu tepat di garis *gutter* minimum (`x_splits`) dengan menghapus 1 piksel seam vertikal, lalu dilabel ulang.
- **Hasil**: Re-slicing kedua job Golem (`f1f4fa308c` & `d4e913ac78`) menghasilkan 8 frame yang semuanya seragam (`307–324 px` lebar, `310–341 px` tinggi), tanpa frame kosong dan tanpa penumpukan Golem.

### E19 — Multi-Enemy & Wave Combat Arena di Sandbox
- **Peningkatan**: Menambahkan dukungan **1 hingga 3 musuh sekaligus** di arena (`enemies[]`) dengan *horizontal spacing separation* agar musuh tidak saling menumpuk, *cleave attack* Player (bisa mengenai beberapa musuh di depan sekaligus), serta sistem **Wave & Kills** (`W1 · 0 KO`, tombol **`Next Wave →`** setelah menang dengan bonus +35 HP Player dan musuh tambahan).

### E20 — Ablasi Garis Grid AI & Dynamic Prompt Scaling (`8F` / `12F` / `16F`)
- **Observasi Kegagalan (`8066a1f580`, Dash 12F)**:
  1. Model AI menggambar **border hitam di tepi kanvas `(0, 0)`** dan garis grid hitam pemisah sel; `_find_gutters()` yang membaca `rgb[0, 0]` keliru menganggap background-nya hitam sehingga semua 12 frame hasil slicing menjadi kosong.
  2. Prompt preset masih hardcoded `8-frame` (`Frame 1..8`), sehingga saat memilih `12F (4×3)`, AI hanya menggambar 10 frame dan mengosongkan Frame 11–12.
- **Intervensi**:
  1. **Median Background Detection (`_detect_sheet_bg`) & Grid-Line Stripping (`_strip_grid_lines`)**: menggunakan median piksel subsampled sebagai background sejati dan otomatis menghapus garis grid lurus yang membentang `>= 78%` lebar/tinggi kanvas, plus fallback per-sel inset `4px`.
  2. **Dynamic Prompt Frame Scaling**: baik backend (`_adapt_action_for_frame_count` + `CRITICAL GRID COMPLETENESS` di `sheet_generator.py`) maupun UI (`scalePromptToFrames` di `AnimationComposer.tsx`) otomatis menskalakan teks `8-frame` dan `Frame 1..8` menjadi `12-frame` (`Frame 1..12`) atau `16-frame` (`Frame 1..16`).
- **Hasil**: Re-slice pada `8066a1f580` langsung memulihkan `frame_00..09` (`106–257 px`), dan generasi `12F`/`16F` baru menerima instruksi frame lengkap 1–12 / 1–16.
