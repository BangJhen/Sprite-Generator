# Analisis Visual & Interpretasi Mendalam — Eksperimen Unarmed (6 Provider × 3 Aksi = 18 Sprite Sheet)

Dokumen ini menyimpan hasil inspeksi visual *frame-by-frame* terhadap seluruh **18 sprite sheet** pada karakter uji **Unarmed (`assets/Chibi-Blue-Unarmed.png`)** di 6 provider *cloud* Together AI (`walk`, `jump`, `punch`) dengan *prompt* 100% identik. Dokumen ini menjadi acuan permanen untuk penulisan **BAB IV (Hasil Eksperimen)** dan **BAB V (Analisis)** pada [paper/main.tex](main.tex).

---

## 1. Taksonomi Pola Kegagalan (*Failure Mode Taxonomy*)

Dari inspeksi visual seluruh 18 *sprite sheet*, teridentifikasi **5 pola kegagalan utama** yang menjelaskan mengapa beberapa model berbiaya menengah justru tidak layak pakai di *game engine*:

| Kode | Pola Kegagalan | Contoh Nyata pada Eksperimen | Dampak ke *Game Engine* |
|---|---|---|---|
| **FM1** | **1-Row Layout Collapse** (mengabaikan *grid* 4×2 dan menggambar 1 baris horizontal panjang) | `Seedream 4.0` (`walk`, `jump`), `Wan 2.6 Image` (`jump`), `Qwen Image 2.0` (`jump`) | Pemotong 2 baris membelah karakter di tengah (kepala di baris atas, kaki di baris bawah) → `0–2/8` *usable* |
| **FM2** | **Comic Border & Cell-Split Failure** (menggambar garis panel hitam tebal + kepala ganda per sel) | `Qwen Image 2.0` (`punch`) | Karakter terpotong batas panel, muncul 2 kepala dalam 1 sel, 1 sel kosong → `1/8` *usable* |
| **FM3** | **Unprompted Prop & Anatomy Hallucination** (memunculkan properti/distorsi yang tidak diminta) | `FLUX.2 Dev` (`walk` #7–#8 muncul pedang; `punch` #3 & #7 tangan jadi sarung tinju/cakar) | Merusak konsistensi karakter *unarmed* → perlu *manual cleanup* |
| **FM4** | **Style/Palette Drift & Cell-Edge Clipping** (pergeseran gaya piksel + anggota tubuh keluar batas sel) | `Seedream 4.0` (`punch` #3 kepalan tangan terpotong tepi kanan, `S_id=0,585`) | Karakter tidak cocok dengan *asset pack* gim dan tangan terputus saat diputar |
| **FM5** | **Motion Collapse & Prompt Rule Violation** (pose hampir statis antar *frame* + bayangan tanah tetap digambar) | `Qwen Image 2.0` (`walk` #1–#7 langkah hampir beku + bayangan abu-abu di bawah sepatu) | Animasi terlihat meluncur (*ice-skating*) dan bayangan mengganggu *ground rendering* |

---

## 2. Analisis Visual & Interpretasi per Provider (18/18 Sprite Sheet)

---

### A. Black Forest Labs — `FLUX.2 Dev` (`$0,015` / sheet)
**Ringkasan:** Batas Pareto termurah (`$0,0024 / usable frame`, **19/24 usable = 79,2%**, rata-rata `S_id=0,910`, `Lat=17,68 s`). Sangat kuat menjaga gaya piksel dan warna, tetapi belum stabil secara semantik (*hallucination*).

1. **`walk`** — `S_id=0,925` | `S_temp=0,888` | **Usable: 6/8** | `Lat=19,85 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/flux2_dev/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/flux2_dev/walk/preview.gif)
   - **Observasi Visual:** Frame #1–#6 menampilkan siluet, wajah, kacamata, dan ayunan langkah yang rapi tanpa bayangan tanah. Namun pada **Frame #7 dan #8**, model tiba-tiba **menghalusinasikan pedang logam besar di pinggang/tangan karakter** padahal referensi dan *prompt* murni *unarmed*.
   - **Interpretasi:** Menunjukkan *prior bias* model difusi terbuka terhadap data latih karakter RPG bersenjata saat merender *sprite sheet* 2D.

2. **`jump`** — `S_id=0,933` | `S_temp=0,937` | **Usable: 8/8** | `Lat=20,13 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/flux2_dev/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/flux2_dev/jump/preview.gif)
   - **Observasi Visual:** Kejutan positif terbesar dari model ekonomis — seluruh 8 *frame* mematuhi *grid* 4×2 secara bersih (berdiri #1 → melompat #2–#3 → meringkuk/mendarat #4–#7 → kembali berdiri tegak #8) dengan konsistensi identitas sangat tinggi (`0,933`). Meski urutan fase jongkok (#4–#7) agak panjang di bawah, tidak ada bagian tubuh terpotong.
   - **Interpretasi:** FLUX.2 Dev memahami tata letak spasial 4×2 jauh lebih baik dibandingkan Seedream 4.0, Wan 2.6, dan Qwen 2.0 pada aksi vertikal.

3. **`punch`** — `S_id=0,873` | `S_temp=0,898` | **Usable: 5/8** | `Lat=13,05 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/flux2_dev/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/flux2_dev/punch/preview.gif)
   - **Observasi Visual:** Frame #3 dan #7 memunculkan **distorsi kepalan tangan membesar menyerupai sarung tinju/cakar** disertai garis angin abu-abu panjang di belakang punggung, serta pola serangan berulang dua kali (#3 dan #7) sehingga alur temporal terputus.
   - **Interpretasi:** Cocok untuk prototipe cepat berbiaya super rendah, tetapi belum aman langsung dipakai di produksi tanpa kurasi manual.

---

### B. ByteDance — `Seedream 4.0` (`$0,030` / sheet)
**Ringkasan:** Performa terlemah di seluruh metrik (**8/24 usable = 33,3%**, rata-rata `S_id=0,563`, `Lat=33,62 s` paling lambat, `$0,0113 / usable frame`).

1. **`walk`** — `S_id=0,349` | `S_temp=0,961` | **Usable: 0/8** | `Lat=33,40 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/seedream4/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/seedream4/walk/preview.gif)
   - **Observasi Visual:** Mengalami **FM1 (1-Row Layout Collapse)** parah — model menggambar deretan karakter raksasa dalam 1 baris tinggi, sehingga saat dipotong 2 baris, Frame #1–#3 hanya berisi kepala/dada, Frame #5 & #7 hanya berisi celana/sepatu, dan Frame #4, #6, #8 kosong total.
   - **Interpretasi:** Model gagal memahami instruksi tata letak 2 baris pada kanvas rasio 2:1.

2. **`jump`** — `S_id=0,755` | `S_temp=0,939` | **Usable: 2/8** | `Lat=37,16 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/seedream4/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/seedream4/jump/preview.gif)
   - **Observasi Visual:** Pola **FM1** terulang — Frame #1 & #4 hanya potongan kepala, Frame #5 & #8 hanya potongan badan tanpa kepala, sementara Frame #2–#3 menyusut ukurannya drastis dengan wajah hilang. Hanya Frame #6–#7 yang mendekati utuh (masih ada serpihan sepatu mengambang di #6).
   - **Interpretasi:** Tidak konsisten menjaga skala antar *frame* saat terjadi perpindahan vertikal.

3. **`punch`** — `S_id=0,585` | `S_temp=0,930` | **Usable: 6/8** | `Lat=30,29 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/seedream4/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/seedream4/punch/preview.gif)
   - **Observasi Visual:** Satu-satunya aksi Seedream yang membentuk *grid* 4×2, tetapi mengalami **FM4** — gaya piksel lebih kasar/kotak, warna kemeja bergeser (`S_id=0,585`), **kepalan tangan Frame #3 terpotong batas kanan sel**, dan Frame #4 serta #8 tiba-tiba kaku berdiri lurus.
   - **Interpretasi:** Rasio biaya-kualitas dan *latency* (30–37 detik) terburuk di antara 6 provider.

---

### C. Wan-AI — `Wan 2.6 Image` (`$0,030` / sheet)
**Ringkasan:** Sangat kontras — **juara tersembunyi untuk aksi horizontal** (`walk` 8/8, `punch` 7/8), tetapi **runtuh total di aksi vertikal `jump` (0/8)** sehingga total **15/24 usable (62,5%)**, `S_id=0,877`, `Lat=17,14 s`, `$0,0060 / usable frame`.

1. **`walk`** — `S_id=0,894` | `S_temp=0,983` | **Usable: 8/8** | `Lat=17,99 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/wan26/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/wan26/walk/preview.gif)
   - **Observasi Visual:** Sangat bersih! Wajah, kacamata, kemeja biru, dan sepatu terkunci akurat di seluruh 8 *frame*, tanpa bayangan tanah, dan siklus langkah kaki terbaca jelas dari posisi berdiri (#1) → melangkah penuh (#2–#7) → kembali berdiri (#8).
   - **Interpretasi:** Bukti bahwa `Wan 2.6 Image` mampu menyaingi model lebih mahal selama pergerakan karakter tetap berada pada bidang horizontal.

2. **`jump`** — `S_id=0,825` | `S_temp=0,894` | **Usable: 0/8** | `Lat=16,52 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/wan26/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/wan26/jump/preview.gif)
   - **Observasi Visual:** Mengalami **FM1 (1-Row Layout Collapse)** — pada kanvas `1792x896`, model merender busur lompatan sebagai 1 baris besar yang terbentang tinggi sehingga baris atas (#1–#4) hanya menangkap kepala/bahu dan baris bawah (#5–#8) memotong badan/kaki secara terpisah.
   - **Interpretasi:** Sensitivitas tinggi terhadap rasio aspek lebar 2:1 saat prompt mengandung pergerakan vertikal (*upward launch / high airborne apex*).

3. **`punch`** — `S_id=0,911` | `S_temp=0,967` | **Usable: 7/8** | `Lat=16,92 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/wan26/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/wan26/punch/preview.gif)
   - **Observasi Visual:** Identitas karakter super tajam (`S_id=0,911`) tanpa artefak tangan aneh dan tanpa pemotongan tepi. Satu-satunya kekurangan minor ada pada Frame #5 yang sempat kembali berdiri santai sebelum memukul lagi di #6–#7.
   - **Interpretasi:** Sangat layak untuk animasi aksi horizontal berbiaya hemat (`$0,030`), tetapi tidak dapat diandalkan sendirian untuk satu set animasi lengkap tanpa perbaikan kontrol tata letak vertikal.

---

### D. Qwen — `Qwen Image 2.0` (`$0,035` / sheet)
**Ringkasan:** Cepat (`15,47 s`) dan menjaga gaya wajah cukup baik (`S_id=0,873`), tetapi lemah dalam kepatuhan tata letak *grid* dan kepatuhan larangan negatif (**10/24 usable = 41,7%**, `$0,0105 / usable frame`).

1. **`walk`** — `S_id=0,888` | `S_temp=0,992` | **Usable: 8/8** | `Lat=15,68 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/qwen_image_20/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/qwen_image_20/walk/preview.gif)
   - **Observasi Visual:** Seluruh 8 *frame* terpotong utuh tanpa cacat anatomi, **tetapi mengalami FM5**: (1) pose kaki pada Frame #1–#7 nyaris identik (*motion collapse* — hanya sedikit bergeser sehingga terlihat meluncur bukan berjalan), dan (2) model **melanggar aturan `no ground shadow`** dengan menambahkan bayangan oval abu-abu di bawah setiap kaki.
   - **Interpretasi:** Metrik `S_temp` yang sangat tinggi (`0,992`) justru menjadi jebakan metrik otomatis (*metric gaming*) karena disebabkan minimnya variasi gerak antar *frame* — hal ini penting dibahas di BAB V!

2. **`jump`** — `S_id=0,865` | `S_temp=0,937` | **Usable: 1/8** | `Lat=15,32 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/qwen_image_20/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/qwen_image_20/jump/preview.gif)
   - **Observasi Visual:** Mengalami **FM1** (kepala terpotong di #1 & #4, badan tanpa kepala di #5 & #8, kaki melayang terpisah di #6 & #7) disertai bayangan oval abu-abu di tanah. Hanya Frame #3 yang utuh.
   - **Interpretasi:** Sama seperti Seedream dan Wan 2.6, gagal mempertahankan isolasi 2 baris pada aksi vertikal.

3. **`punch`** — `S_id=0,865` | `S_temp=0,965` | **Usable: 1/8** | `Lat=15,40 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/qwen_image_20/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/qwen_image_20/punch/preview.gif)
   - **Observasi Visual:** Mengalami **FM2** paling ekstrem — model menggambar garis batas komik hitam tebal yang melanggar `no grid lines`, menempatkan 2 karakter sekaligus dalam Frame #1 dan #4, menyisakan Frame #2 kosong bergaris, memotong lengan menembus panel di #6–#7, dan memenggal kepala di #8. Hanya Frame #5 yang utuh.
   - **Interpretasi:** Qwen Image 2.0 cenderung menginterpretasikan deskripsi aksi bertahap sebagai *comic strip* bukan *game sprite sheet*.

---

### E. Google — `Gemini 2.5 Flash` (`$0,039` / sheet)
**Ringkasan:** **Pemenang Pareto Optimal (Sweet-Spot Produksi)** — **24/24 usable (100%)**, **tercepat dari semua provider (`11,88 s`)**, `S_id=0,918`, `S_temp=0,978`, dan `$0,0049 / usable frame`.

1. **`walk`** — `S_id=0,913` | `S_temp=0,989` | **Usable: 8/8** | `Lat=11,47 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gemini25_flash/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gemini25_flash/walk/preview.gif)
   - **Observasi Visual:** Siklus berjalan *side-view* yang sangat alami — kedua lengan dan kedua kaki berayun berlawanan fase secara konsisten dari #1 hingga #8, proporsi kepala/kacamata/kemeja identik, latar bersih tanpa bayangan tanah, dan *loop* mulus.

2. **`jump`** — `S_id=0,923` | `S_temp=0,972` | **Usable: 8/8** | `Lat=12,88 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gemini25_flash/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gemini25_flash/jump/preview.gif)
   - **Observasi Visual:** Mengikuti prinsip animasi klasik secara presisi: berdiri (#1) → ancang-ancang jongkok (#2) → tolakan lengan terangkat penuh (#3) → puncak melayang lutut tertekuk (#4–#5) → meluncur turun (#6) → redaman pendaratan (#7) → kembali berdiri (#8). Seluruh 8 *frame* terisolasi rapi dalam *grid* 4×2.

3. **`punch`** — `S_id=0,918` | `S_temp=0,972` | **Usable: 8/8** | `Lat=11,29 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gemini25_flash/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gemini25_flash/punch/preview.gif)
   - **Observasi Visual:** Siklus pukulan paling ekspresif dengan efek percikan angin biru bergaya *pixel art* pada puncak pukulan (#4–#6) yang seluruhnya berhasil diikat bersih oleh *2D VFX chaining* tanpa bocor ke sel tetangga, dan kembali sempurna ke kuda-kuda pada #8.

---

### F. OpenAI — `GPT Image 2` (`$0,053` / sheet)
**Ringkasan:** **Pemenang Pareto Flagship (Fidelitas Tertinggi)** — **24/24 usable (100%)**, **`S_id` tertinggi (`0,919`)**, `S_temp=0,968`, `Lat=20,33 s`, dan `$0,0066 / usable frame`.

1. **`walk`** — `S_id=0,937` | `S_temp=0,973` | **Usable: 8/8** | `Lat=17,97 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gpt_image_2/walk/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gpt_image_2/walk/preview.gif)
   - **Observasi Visual:** Mencatat skor konsistensi identitas tertinggi di seluruh eksperimen (`S_id=0,937`). Detail piksel rambut, bingkai kacamata, lipatan lengan kemeja, dan sepatu nyaris identik 1:1 dengan citra referensi di seluruh 8 *frame*, tanpa bayangan tanah, dengan fase langkah kaki yang jelas.

2. **`jump`** — `S_id=0,889` | `S_temp=0,955` | **Usable: 8/8** | `Lat=21,79 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gpt_image_2/jump/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gpt_image_2/jump/preview.gif)
   - **Observasi Visual:** Kepatuhan *prompt* sangat tinggi di setiap *frame* (#1 siap → #2 jongkok ancang-ancang → #3 lonjakan vertikal → #4 puncak lutut ditekuk → #5 turun → #6 mendarat → #7 bangkit → #8 berdiri tegak). Seluruh siluet terpusat rapi dalam *grid* 4×2.

3. **`punch`** — `S_id=0,933` | `S_temp=0,975` | **Usable: 8/8** | `Lat=21,22 s`
   - Aset: [contact_sheet.png](../output/paper_benchmark/unarmed/gpt_image_2/punch/contact_sheet.png) · [preview.gif](../output/paper_benchmark/unarmed/gpt_image_2/punch/preview.gif)
   - **Observasi Visual:** Anatomi pukulan paling bersih dan realistis tanpa efek VFX tambahan — kuda-kuda (#1) → ayun bahu (#2) → juluran pukulan penuh (#3–#5) → tarik mundur (#6) → kembali posisi netral (#7–#8), dengan `S_id=0,933` dan `S_temp=0,975`.

---

## 3. Kesimpulan Sementara untuk Penulisan Paper (Unarmed)

1. **Tarif Nominal Menipu Tanpa *Usable Frame Yield*:** `Seedream 4.0` (`$0,030`) dan `Qwen Image 2.0` (`$0,035`) terlihat lebih murah daripada `Gemini 2.5 Flash` (`$0,039`) dan `GPT Image 2` (`$0,053`), tetapi setelah memperhitungkan kegagalan *grid* (*FM1* & *FM2*), biaya efektif per *usable frame* keduanya melonjak hingga **`$0,0105 – $0,0113`** — lebih dari **2× lebih mahal** daripada `Gemini 2.5 Flash` (`$0,0049`) dan bahkan lebih mahal daripada `GPT Image 2` (`$0,0066`).
2. **Temuan Metodologis Penting (*Metric Trap* pada `Qwen Image 2.0 walk`):** Metrik otomatis `S_temp` saja dapat memberi skor tinggi (`0,992`) pada animasi yang sebenarnya mengalami *motion collapse* (hampir diam), sehingga evaluasi visual manusia atau metrik amplitudo gerak wajib mendampingi metrik stabilitas *pivot*.
3. **Tiga Titik Batas Pareto yang Jelas:**
   - **Budget Draft:** `FLUX.2 Dev` (`$0,0024 / usable frame`)
   - **Production Sweet Spot:** `Gemini 2.5 Flash` (`$0,0049 / usable frame`, 100% *usable*, tercepat `11,88 s`)
   - **Maximum Fidelity:** `GPT Image 2` (`$0,0066 / usable frame`, 100% *usable*, `S_id` tertinggi `0,919`)
