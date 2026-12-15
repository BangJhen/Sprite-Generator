# Rencana Eksperimen Final — Opsi B (6 Provider Together AI Cloud)

Dokumen ini merinci **daftar 6 model (1 model per provider)**, **gambar referensi**, **teks prompt terkunci**, serta **matriks 36 run** (5 sudah tersimpan + 31 sisa) sebelum eksekusi API dijalankan.

---

## 1. Daftar 6 Model Cloud Together AI (1 Wakil per Provider)

| No | Provider | Model ID Together AI | Kelas | Biaya / Sheet | Sudah Ada | Sisa Run | Est. Biaya |
|---|---|---|---|---:|---:|---:|---:|
| 1 | Black Forest Labs | `black-forest-labs/FLUX.2-dev` | Ekonomis | `$0,015` | 1 | 5 | `$0,075` |
| 2 | ByteDance | `ByteDance-Seed/Seedream-4.0` | Menengah | `$0,030` | 1 | 5 | `$0,150` |
| 3 | Wan-AI | `Wan-AI/Wan2.6-image` | Menengah | `$0,030` | 0 | 6 | `$0,180` |
| 4 | OpenAI | `openai/gpt-image-1.5` | Menengah Atas | `$0,034` | 0 | 6 | `$0,204` |
| 5 | Qwen | `Qwen/Qwen-Image-2.0` | Menengah Atas | `$0,035` | 0 | 6 | `$0,210` |
| 6 | Google | `google/flash-image-2.5` | Seimbang | `$0,039` | 3 | 3 | `$0,117` |
| | **Total Matriks (36 Run)** | | | | **5** | **31** | **`$0,936`** |

*(Catatan: Ablasi Naive Slicing vs. Deterministic Local Slicing pada seluruh 36 `raw_sheet.png` dijalankan di CPU lokal = `$0,00` gratis.)*

---

## 2. Daftar Gambar Referensi Karakter Uji (2 Karakter Kontras)

1. **Karakter A — Humanoid Tanpa Properti (`Unarmed`)**:
   - File: `output/studio_jobs/ca5e2fba56/reference.png` (*Chibi Character in Blue Shirt*)
   - Ciri: Gaya *pixel art* 3/4 samping, kemeja biru, celana gelap, kacamata, tangan kosong (tanpa senjata/properti).
   - Aksi uji: `walk`, `jump`, `punch` (`4x2` = 8 frame, `facing=right`).

2. **Karakter B — Humanoid Dengan Properti / Senjata (`Armed / With Props`)**:
   - **Catatan Penting:** `assets/Tactical-Commando.png` setelah dicek visual ternyata **tangan kosong tanpa senapan** dan menghadap depan (*front-facing*).
   - **Pilihan Karakter B yang sudah tersedia di repo:**
     - **Pilihan B1 (Rekomendasi — gaya 100% setara Chibi Blue):** `output/studio_jobs/characters/21e17f3c2a/reference.png` (*Pixel Tech Adventurer with Leaf Cloak*) — memegang **buku sihir/grimoire + lentera gantung + jubah & ransel**, aksi serangan: `magic_cast` (atau `sword_slash`).
     - **Pilihan B2:** `assets/pixel_character_reference.png` (*Red-Cloak Pixel Swordsman*) — membawa **pedang di punggung**, aksi serangan: `sword_slash`.
     - **Pilihan B3:** Gunakan gambar karakter bersenjata baru pilihan Anda (misal karakter memegang pedang/senapan di tangan) sebelum eksekusi dimulai.

---

## 3. Prompt Terkunci (Identik untuk Seluruh 6 Model)

Seluruh model menerima *wrapper* `Structured Grid Prompting` `4x2` (8 frame, latar putih polos, isolasi margin sel, kunci konsistensi identitas) dari `backend/services/cloud_generator.py` dengan deskripsi aksi terkunci berikut:

### Aksi 1 — `walk` (Berjalan, 8 frame)
```text
smooth 8-frame casual side-view walking cycle: Frame 1 right foot forward heel strike, Frame 2 down weight shift, Frame 3 passing leg stride, Frame 4 push-off high point, Frame 5 left foot forward heel strike, Frame 6 down weight shift, Frame 7 passing leg stride, Frame 8 push-off back to loop
```

### Aksi 2 — `jump` (Melompat, 8 frame)
```text
8-frame side-view jump sequence: Frame 1 standing ready, Frame 2 deep crouch anticipation, Frame 3 upward launch stretch, Frame 4-5 high airborne jump apex with knees tucked, Frame 6 descending pose, Frame 7 landing squash absorb, Frame 8 recover standing
```

### Aksi 3A — `punch` (Attack untuk Karakter A `Unarmed`, 8 frame)
```text
8-frame unarmed melee punch attack: Frame 1 fighting stance, Frame 2 rear fist wind-up twist, Frame 3-5 explosive forward lunge punch with full arm extension, Frame 6 follow-through, Frame 7-8 pull back to fighting stance
```

### Aksi 3B — `attack` (untuk Karakter B `Armed / With Props`, 8 frame)
- Jika **pedang (`sword_slash`)**:
```text
Frame 1 ready stance with sword, Frame 2-3 draw sword overhead wind-up, Frame 4-6 dynamic forward lunge sword slash with bright pixel slash arc, Frame 7-8 recovery back to ready stance
```
- Jika **buku sihir (`magic_cast`)**:
```text
8-frame side-view magic spell cast holding the grimoire book: Frame 1 ready stance holding book open, Frame 2-3 raise hand and channel glowing green pixel magic energy from book, Frame 4-6 unleash bright forward magic energy burst while gripping book steadily, Frame 7-8 lower hand and return to ready stance
```

---

## 4. Matriks Eksekusi 36 Run (5 Selesai + 31 Sisa)

### Karakter A — Chibi Blue (`Unarmed`)
| Model | `walk` | `jump` | `punch` |
|---|---|---|---|
| `black-forest-labs/FLUX.2-dev` | [ ] Run | [ ] Run | [x] `edc3550f34` |
| `ByteDance-Seed/Seedream-4.0` | [ ] Run | [ ] Run | [x] `3b011982da` |
| `Wan-AI/Wan2.6-image` | [ ] Run | [ ] Run | [ ] Run |
| `openai/gpt-image-1.5` | [ ] Run | [ ] Run | [ ] Run |
| `Qwen/Qwen-Image-2.0` | [ ] Run | [ ] Run | [ ] Run |
| `google/flash-image-2.5` | [x] `fa0652401b` | [x] `4de673397d` | [x] `ca5e2fba56` |

### Karakter B — Karakter Bersenjata / Properti (`Armed / Props`)
| Model | `walk` | `jump` | `attack` (`sword_slash` / `magic_cast`) |
|---|---|---|---|
| `black-forest-labs/FLUX.2-dev` | [ ] Run | [ ] Run | [ ] Run |
| `ByteDance-Seed/Seedream-4.0` | [ ] Run | [ ] Run | [ ] Run |
| `Wan-AI/Wan2.6-image` | [ ] Run | [ ] Run | [ ] Run |
| `openai/gpt-image-1.5` | [ ] Run | [ ] Run | [ ] Run |
| `Qwen/Qwen-Image-2.0` | [ ] Run | [ ] Run | [ ] Run |
| `google/flash-image-2.5` | [ ] Run | [ ] Run | [ ] Run |

---

## 5. Ablasi CPU Lokal (Gratis — `$0,00`)
Setelah 36 `raw_sheet.png` terkumpul:
- [ ] Jalankan pemotongan *Naive Equal-Split* vs. *Deterministic Local Slicing* (Persamaan 2 & Persamaan 3) pada seluruh 36 lembar mentah.
- [ ] Hitung otomatis `S_id`, `S_sharp`, `S_temp`, `N_usable`, `C_eff`, `Latency`, serta rubrik `S_prop` (1–5) untuk Karakter B.
- [ ] Ekspor otomatis Tabel IV, Tabel V, Tabel VI, Gambar 3 (perbandingan visual 6 model), dan Gambar 4 (kurva Pareto 6 provider).
