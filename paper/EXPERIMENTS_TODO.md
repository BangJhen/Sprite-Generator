# Daftar Eksperimen Lanjutan — Paper Studi Komparatif Sprite Sheet 2D (Together AI Cloud)

Dokumen ini mencatat seluruh eksperimen **100% Cloud API Together AI** (tanpa model lokal / tanpa *Animate Anyone*) yang sudah selesai dan yang masih perlu dijalankan untuk melengkapi **BAB IV (Hasil Eksperimen)** dan **BAB V (Analisis)** pada [paper/main.tex](main.tex).

---

## Ringkasan Status Saat Ini

| Status | Jumlah Run | Sumber Data |
|---|---:|---|
| Selesai (Tersimpan) | 37 run | `output/studio_jobs/history.db` (`FLUX.2 Dev`: 1, `Seedream 4.0`: 1, `Gemini 2.5 Flash`: 35) |
| Belum Dijalankan | 26 run (prioritas utama) | Estimasi total biaya **~$1,06** (~3–5 menit via Together AI Cloud) |

---

## Batch 1 — Lengkapi 5/5 Model pada Aksi `punch` (Tabel IV & Gambar 3–4)
**Target:** Mengganti nilai `tba` pada **Tabel IV** dan melengkapi titik kurva Pareto pada **Gambar 4** serta baris tambahan pada **Gambar 3**.
**Karakter Referensi:** `Chibi Character in Blue Shirt.png` (Humanoid Tanpa Properti, `4x2` / 8 frame).

- [x] `black-forest-labs/FLUX.2-dev` — `punch` (`job_id: edc3550f34`, `$0,015`, 13,05 s, `S_id=0,873`, 5/8 usable)
- [x] `ByteDance-Seed/Seedream-4.0` — `punch` (`job_id: 3b011982da`, `$0,030`, 30,29 s, `S_id=0,585`, 6/8 usable)
- [x] `google/flash-image-2.5` — `punch` (`job_id: ca5e2fba56`, `$0,039`, 11,29 s, `S_id=0,918`, 8/8 usable)
- [ ] `google/flash-image-3.1` — `punch` (est. `$0,047`)
- [ ] `openai/gpt-image-2` — `punch` (est. `$0,053`)

**Subtotal Batch 1:** 2 panggilan API (~**$0,10**)

---

## Batch 2 — Komparasi Kategori Humanoid Bersenjata (`Armed`)
**Target:** Mengukur skor rubrik integritas properti senjata **$S_{\text{prop}}$ (skala 1–5)** lintas seluruh 5 model + gambar perbandingan visual kategori bersenjata untuk **BAB IV.B**.
**Karakter Referensi:** `assets/Tactical-Commando.png` (Humanoid Dengan Senjata, `4x2` / 8 frame).

### Aksi `shoot` (5 model)
- [ ] `black-forest-labs/FLUX.2-dev` — `shoot` (`$0,015`)
- [ ] `ByteDance-Seed/Seedream-4.0` — `shoot` (`$0,030`)
- [ ] `google/flash-image-2.5` — `shoot` (`$0,039`)
- [ ] `google/flash-image-3.1` — `shoot` (`$0,047`)
- [ ] `openai/gpt-image-2` — `shoot` (`$0,053`)

### Aksi `walk` dengan senjata (5 model)
- [ ] `black-forest-labs/FLUX.2-dev` — `walk` (`$0,015`)
- [ ] `ByteDance-Seed/Seedream-4.0` — `walk` (`$0,030`)
- [ ] `google/flash-image-2.5` — `walk` (`$0,039`)
- [ ] `google/flash-image-3.1` — `walk` (`$0,047`)
- [ ] `openai/gpt-image-2` — `walk` (`$0,053`)

*(Opsional jika anggaran masih longgar: tambahkan `idle` & `guard` pada `Tactical-Commando.png` untuk 5 model = +10 run / `~$0,37`.)*

**Subtotal Batch 2:** 10 panggilan API (~**$0,37**)

---

## Batch 3 — Uji Generalisasi Karakter Tanpa Properti Kedua (`Unarmed`)
**Target:** Membuktikan temuan konsisten di lebih dari 1 karakter (tidak bias ke 1 gaya *chibi* saja).
**Karakter Referensi:** `assets/Adventurer-with-Backpack.png` (`4x2` / 8 frame).

### Aksi `walk` (5 model)
- [ ] `black-forest-labs/FLUX.2-dev` — `walk` (`$0,015`)
- [ ] `ByteDance-Seed/Seedream-4.0` — `walk` (`$0,030`)
- [ ] `google/flash-image-2.5` — `walk` (`$0,039`)
- [ ] `google/flash-image-3.1` — `walk` (`$0,047`)
- [ ] `openai/gpt-image-2` — `walk` (`$0,053`)

### Aksi `jump` (5 model)
- [ ] `black-forest-labs/FLUX.2-dev` — `jump` (`$0,015`)
- [ ] `ByteDance-Seed/Seedream-4.0` — `jump` (`$0,030`)
- [ ] `google/flash-image-2.5` — `jump` (`$0,039`)
- [ ] `google/flash-image-3.1` — `jump` (`$0,047`)
- [ ] `openai/gpt-image-2` — `jump` (`$0,053`)

**Subtotal Batch 3:** 10 panggilan API (~**$0,37**)

---

## Batch 4 — Studi Ablasi Kuantitatif Terkontrol (Tabel VI / BAB IV.C)
**Target:** Angka kuantitatif sebelum vs. sesudah untuk membuktikan kontribusi **Structured Grid Prompting** dan **Local CPU Slicing Pipeline**.

### Ablasi A: *Naive Prompt* vs. *Structured Grid Prompting* (4 panggilan API)
- [ ] `FLUX.2 Dev` — *naive prompt* (tanpa aturan isolasi margin & *loop*) pada `punch` (`$0,015`)
- [ ] `Gemini 2.5 Flash` — *naive prompt* pada `punch` (`$0,039`)
- [ ] `FLUX.2 Dev` — *naive prompt* pada `Tactical-Commando.png` (`shoot`, `$0,015`)
- [ ] `Gemini 2.5 Flash` — *naive prompt* pada `Tactical-Commando.png` (`shoot`, `$0,039`)

### Ablasi B: *Naive Grid Slicing* vs. *Deterministic Local Slicing* (CPU lokal — **$0,00**)
- [ ] Jalankan ulang pemotongan *naive equal-split* (tanpa Persamaan 2 *Strip Grid Lines* dan tanpa Persamaan 3 *2D VFX Chaining*) pada seluruh `raw_sheet.png` yang sudah tersimpan (`idle`, `punch`, `sword_slash`, `shoot`).
- [ ] Bandingkan selisih `Usable Frame`, `S_temp`, dan `C_eff` lalu rangkum ke **Tabel VI**.

**Subtotal Batch 4:** 4 panggilan API (~**$0,11**) + evaluasi CPU lokal gratis

---

## Ringkasan Total Estimasi Biaya Eksperimen Lanjutan

| Batch | Jumlah Panggilan API | Estimasi Biaya | Luaran di Paper |
|---|---:|---:|---|
| Batch 1 (Lengkapi `punch` 5/5) | 2 | ~$0,10 | Tabel IV, Gambar 3, Gambar 4 |
| Batch 2 (Humanoid Bersenjata) | 10 | ~$0,37 | Skor $S_{\text{prop}}$ & Gambar visual senjata |
| Batch 3 (Generalisasi Karakter ke-2) | 10 | ~$0,37 | Validasi lintas karakter tanpa properti |
| Batch 4 (Ablasi Prompt & Slicer) | 4 | ~$0,11 | Tabel VI ablasi kuantitatif BAB IV.C |
| **Total Prioritas Utama** | **26** | **~$0,95** | **Data 100% lengkap BAB IV & BAB V** |

---

## Catatan Metrik yang Wajib Dicatat Setiap Run
Setiap kali menjalankan batch di atas, skrip evaluasi otomatis menyimpan:
1. `S_id` (*Identity Consistency Score*, Persamaan 4)
2. `S_sharp` (*Pixel Sharpness Ratio*)
3. `S_temp` (*Temporal Smoothness & Foot Pivot Stability*)
4. `S_prop` (*Weapon / Prop Integrity*, skala 1–5 khusus kategori `Armed`)
5. `N_usable` (*Usable Frame Yield* dari 8 frame) & `C_eff` (Persamaan 5)
6. `elapsed_seconds` (*Cloud API Latency*) & `cost_usd`
