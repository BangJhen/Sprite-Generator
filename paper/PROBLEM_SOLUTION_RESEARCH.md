# Problem–Solution Research Dossier: Comparative Study of 2D Humanoid Pixel-Art Sprite Sheet Generation

Dokumen riset pra-penulisan paper untuk **Comparative Study Paper** (`paper/main.tex`, format IEEE Conference). Fokus lingkup karakter dibatasi pada **2D pixel-art humanoid tanpa properti** dan **2D pixel-art humanoid dengan properti (senjata)**.

---

## 1. Urgensi & Permasalahan Nyata Game Developer 2D Pixel Art

### 1.1 Dominasi Pasar Indie & Ketatnya Kompetisi 2D Pixel Art
- **Pangsa Pasar Indie di Steam (VG Insights / Sensor Tower, 2024–2025)**:
  - Dalam 9 bulan pertama 2024, game indie di Steam menghasilkan **$4 miliar** (~**48%** dari total pendapatan full-game Steam, naik tajam dari **$2,7 miliar** sepanjang tahun 2023).
  - Sekitar **98,9%** dari ~13.000 rilis game baru di Steam adalah judul indie, dan game indie menyumbang **58%** dari total kopi game yang terjual di Steam.
  - Meski volume rilis sangat tinggi, pendapatan median game indie kelas bawah tetap rendah (sering berada di bawah **$1.000–$10.000** seumur hidup), sehingga developer indie tidak dapat menghabiskan anggaran art puluhan ribu dolar namun tetap dituntut menyajikan animasi karakter yang mulus dan tajam (*Sensor Tower / VG Insights*).

### 1.2 Bottleneck Biaya & Waktu Produksi Animasi Sprite Manual (Frame-by-Frame)
Berbeda dari 3D atau animasi *skeletal/puppet* vektor (Spine 2D), **pixel art 2D tradisional harus digambar frame-by-frame** agar grid piksel, siluet, dan *anti-aliasing* tetap tajam:
- **Alokasi Anggaran & Waktu Studio Indie** (*GDC / IGDA / Postmortem Surveys*):
  - Produksi *Art & Animation* menyedot **25%–40%** anggaran tunai tim indie (bahkan menembus **45%–50%** pada game *art-heavy*).
  - Dari sisi jam kerja internal (*sweat equity*), developer tanpa *technical artist* penuh waktu melaporkan **50%–70%** jam produksi aktif habis pada pipeline visual (konsep, sprite, rigging, animasi, UI).
- **Tarif Pasar Freelance Pixel Artist** (*Upwork / Fiverr / komunitas r/pixelart*):
  - Junior / hobiis: **$15–$25/jam**.
  - Mid-level indie profesional: **$25–$50/jam** (**$150–$300/hari**).
  - Senior spesialis animasi aksi/pertarungan: **$50–$100+/jam**.
- **Biaya per Frame & per Klip Animasi Karakter (48×48 hingga 64×64 px)**:
  - Per frame sederhana (16×16–32×32): **$5–$15/frame**.
  - Per frame karakter (48×48–64×64): **$15–$40/frame**.
  - Loop dasar (Idle/Walk/Run, 4–8 frame): **$50–$150/klip**.
  - Aksi menengah (Jump/Basic Attack, 8–16 frame): **$150–$400/klip**.
  - Aksi tempur kompleks / senjata (16+ frame): **$400–$1.000+/klip**.
- **Total Kebutuhan 1 Karakter Protagonis**:
  - 1 karakter playable membutuhkan rata-rata **60–200+ frame** (Idle, Walk, Run, Jump, Fall, Block, Hurt, Death, dan 2–3 variasi serangan).
  - Total biaya custom sprite & animasi untuk game indie standar (protagonis + beberapa musuh): **$3.000–$10.000**, dan bisa mencapai **$15.000–$40.000+** untuk RPG/aksi pixel art kelas atas.
  - **Risiko Revisi**: Mengubah desain karakter (mis. mengganti senjata/kostum) di tengah produksi memaksa seniman menggambar ulang seluruh frame dari nol, melipatgandakan biaya.

### 1.3 Sikap Industri Terhadap Generative AI (GDC State of the Game Industry 2025/2026)
- **Adopsi**: **40%** developer game melaporkan memakai alat Generative AI (naik 4% YoY).
- **Kesenjangan Indie vs. AAA**: Hanya **9%** developer indie yang merasa didorong/ditekan memakai GenAI (vs. **27%** di studio AAA).
- **Hambatan Kualitas**: Mayoritas penggunaan saat ini masih sebatas teks, riset, coding, dan prototipe awal—**bukan aset animasi final**—karena **55%** developer masih memandang negatif dampak/kualitas GenAI, terutama pada *visual consistency*, blur piksel, dan tidak siap langsung masuk ke game engine.

---

## 2. Solusi Eksisting & Keterbatasannya (Literature & Tool Landscape)

### 2.1 Pendekatan Akademik / Riset (2023–2026)
1. **Pose-Guided Video Diffusion**
   - *Animate Anyone* (Hu et al., 2023/2024, `arXiv:2311.17117`) & *Animate Anyone 2* (2025, `arXiv:2502.06145`): ReferenceNet + Pose Guider + Motion Module untuk animasi karakter dari 1 gambar referensi + urutan pose.
   - *Sprite Sheet Diffusion: Generate Game Character for Animation* (Hsieh, Zhang, & Yan, 2024, `arXiv:2412.03685`): Adaptasi *Animate Anyone* khusus domain sprite sheet game dengan dataset terkurasi.
   - *One-to-All Animation: Alignment-Free Character Animation and Image Pose Transfer* (Shi et al., CVPR / 2025, `arXiv:2511.22940`): Menangani ketidaksejajaran pose dan referensi.
   - **Keterbatasan untuk 2D Pixel Art**: Butuh GPU VRAM besar (≥15–24 GB VRAM untuk inference/training), cenderung menghasilkan blur difusi (*pixel melting*), merusak ketajaman garis piksel, dan sering mendistorsi proporsi senjata/wajah saat pose ekstrem.
2. **Single-Image Layer Decomposition + 2D Skeletal Rigging**
   - *See-through: Single-image Layer Decomposition for Anime Characters* (Lin et al., 2026, `arXiv:2602.03749`): Memecah 1 ilustrasi menjadi layer RGBA ter-inpaint untuk rigging 2.5D/Live2D.
   - **Keterbatasan**: Pada sprite pixel art resolusi rendah dan kostum gelap/senjata, dekomposisi otomatis rentan meninggalkan lubang oklusi (*missing limbs/armor*), pemisahan wajah-kepala tidak konsisten, dan tidak mampu menyintesis perubahan sudut pandang (*3D rotation/foreshortening*) saat menebas atau berlari menyamping.

### 2.2 Alat Komersial / SaaS AI Pixel Art Eksisting (Terverifikasi Open Access)
| Platform / Tool | Model Harga | Batasan Utama |
|---|---|---|
| **PixelLab** | Freemium; berbayar **$12–$50/bulan** (~$99/tahun untuk ~2.000 img/bln) | Free tier dibatasi 200×200 px & tanpa skeleton rigging; berlangganan bulanan (*lock-in*). |
| **Retro Diffusion** | Ekstensi Aseprite **~$65** sekali beli + kredit cloud (top-up min **$5**; animasi mulai **~$0,10/run**) atau sub **$10/bln** | Biaya per animasi lebih tinggi dibanding API langsung; resolusi & variasi pose bergantung gaya preset. |
| **Ludo.ai** | **$20–$50/bulan** (Indie 400 kredit; Pro unlimited web / 1.000 API kredit) | Biaya tetap bulanan tinggi untuk solo developer; akses API/CLI tetap dibatasi kredit. |

---

## 3. Perkembangan Generative Image AI & Analisis Biaya API (Provider & Model)

Model generasi gambar multimodal generasi terbaru (2025–2026) mampu menerima **reference image + instruksi spasial terstruktur** dalam satu panggilan API, dengan biaya per gambar **2 hingga 3 orde besaran lebih murah** dibanding pembuatan manual:

### 3.1 Perbandingan Provider & Model Generative Image (Harga per 1 Gambar ~1K / 1MP)
| Provider / Router | Model | Biaya / 1 Gambar (USD) | Catatan Teknis |
|---|---|---:|---|
| **Google AI / Together AI** | `gemini-2.5-flash-image` (`google/flash-image-2.5`) | **$0.039** | 1.290 output token × $30/1M token (resmi Google AI). Sangat kuat mempertahankan identitas referensi & tata letak grid. |
| **Google / Together AI** | `google/flash-image-3.1` | **$0.047** | Detail visual & efek gerakan (mis. slash arc) lebih tinggi. |
| **OpenAI** | `gpt-image-1` / `gpt-image-2` (Medium–High 1024×1024) | **$0.042 – $0.084** (*Low:* $0.006–$0.025; *Batch:* -50%) | Kepatuhan pose per-frame tinggi; biaya per gambar lebih mahal di kualitas tinggi (hingga $0.167–$0.211 pada 4K). |
| **ByteDance (BytePlus / Together / fal)** | `Seedream 3.0 / 4.0 / 4.5 / 5.0 Lite` | **$0.018 – $0.035** (*5.0 Pro:* $0.040–$0.135) | Gaya piksel tajam & ekonomis; versi lama (3.0) rentan membalik arah hadap di tengah grid. |
| **Black Forest Labs (BFL / Together / fal)** | `FLUX.1 Schnell` / `FLUX.2 Dev` / `FLUX.1 Pro & Kontext` | **$0.003–$0.009** (Schnell), **$0.012–$0.025** (Dev), **$0.030–$0.048** (Pro/Kontext) | Sangat murah untuk draft cepat; varian Dev/Schnell memiliki konsistensi identitas referensi lebih rendah pada grid multi-pose. |
| **Stability AI / Open-Weight Hosts** | `SDXL` / `Juggernaut` / `WAN` / `Qwen-Image` | **$0.003 – $0.015** | Termurah secara per-call, namun tanpa adapter khusus sering mengabaikan gambar referensi karakter. |

### 3.2 Dampak Ekonomis: Pendekatan *1-Call Multi-Frame Grid* vs. *Per-Frame Generation* vs. *Manual*
Jika developer membutuhkan **1 paket animasi lengkap 1 karakter (8 aksi × 8 frame = 64 frame)** (mis. Idle, Walk, Run, Jump, Block, Hurt, Attack/Weapon, Defeat):
1. **Manual Freelance Pixel Artist** ($15–$40/frame atau $50–$400/klip): **$960 – $2.560** (waktu: hari hingga minggu).
2. **AI SaaS Berlangganan** (PixelLab/Scenario/Ludo): **$12 – $50/bulan** (atau ~$0,10/run di Retro Diffusion = **$0,80** untuk 8 aksi + biaya awal plugin $65).
3. **Naif API Per-Frame (64 API calls @ $0.039)**: **$2.496** — namun gagal konsistensi temporal karena setiap frame di-generate terpisah.
4. **One-Call Multimodal Sprite Sheet Grid (8 API calls × 8–16 frame @ $0.039)**:
   - Biaya per animasi (8 frame): **$0.039** (**$0.0049/frame**).
   - Biaya per animasi (12–16 frame dalam 1 sheet): tetap **$0.039** (**$0.0024–$0.0033/frame**).
   - Total 1 paket karakter lengkap (8 animasi): **~$0.31** (penghematan **>99,9%** dibanding manual, dengan waktu ~13–15 detik/animasi di perangkat CPU-only, ditambah **$0.00** untuk mirror kiri/kanan dan retiming FPS lokal).

---

## 4. Perumusan Problem–Solution & Hipotesis Comparative Study Paper

### Research Gap (Mengapa Comparative Study Ini Dibutuhkan?)
Meskipun harga API gambar generatif telah turun ke kisaran **$0.015–$0.053 per sheet**, **belum ada studi komparatif sistematis** yang mengevaluasi trade-off nyata antara:
1. **Lintas Paradigma Pipeline** (Procedural 2D Rigging vs. Pose-Guided Video Diffusion vs. PSD Layer Decomposition vs. One-Call Multimodal Sprite-Sheet Synthesis), dan
2. **Lintas Model Generative Image Murah hingga Flagship** (`FLUX.2-dev`, `Seedream 3.0/4.0`, `Gemini Flash Image 2.5/3.1`, `GPT Image`, `SDXL/WAN/Qwen`),

khususnya pada **2 kategori krusial game 2D pixel art**:
- **Kategori A — Humanoid Tanpa Properti** (*unarmed*: idle, walk, run, jump, punch, kick, block, hurt).
- **Kategori B — Humanoid Dengan Properti / Senjata** (*armed*: sword slash, rifle shoot, bow shot, magic cast — yang menguji konsistensi bentuk senjata, *hand-weapon attachment*, dan *wide VFX/slash arcs* tanpa kebocoran antar-sel).

### Hipotesis yang Akan Dibuktikan dalam Paper
> **H1 (Paradigma)**: Pendekatan *One-Call Multimodal Grid + Structured Prompting + Local Deterministic Slicing* secara signifikan mengungguli *pose-guided video diffusion*, *procedural 2D rigging*, dan *PSD layer decomposition* dalam ketajaman piksel (*pixel crispness*), preservasi identitas, dan efisiensi komputasi (berjalan di CPU-only).
>
> **H2 (Trade-off Cost vs. Quality)**: Model berbiaya paling rendah ($0.003–$0.015/sheet seperti SDXL/FLUX.2-dev) gagal mempertahankan konsistensi identitas dan proporsi senjata across-frame, sedangkan model multimodal berbiaya menengah-rendah (**~$0.030–$0.039/sheet**, mis. `Gemini 2.5 Flash Image` dan `Seedream 4.0`) mencapai **titik optimal Pareto (cost–quality sweet spot)** yang menyamai atau mendekati model mahal ($0.047–$0.053+) apabila dipadukan dengan *structured grid prompting* dan algoritma *post-processing* lokal (anti-bleed 2D chaining, color-uniformity grid stripping, dan foot-anchoring).

---

## 5. Daftar Sumber Terverifikasi Open-Access (`HTTP 200`, Tanpa Paywall)

Seluruh tautan di bawah ini telah diverifikasi langsung melalui HTTP request (`200 OK`, dapat dibuka publik tanpa paywall). Sumber yang terblokir (`403`/`429`) atau tidak memiliki tautan terbuka langsung (seperti *SteamDB*, *Scenario.gg pricing*, dan preprint tanpa arXiv ID) telah **dihapus**.

### A. Paper Akademik (Open-Access arXiv)
1. Hu et al. (2023/2024), *Animate Anyone: Consistent and Controllable Image-to-Video Synthesis for Character Animation* — https://arxiv.org/abs/2311.17117
2. Hsieh, Zhang, & Yan (2024), *Sprite Sheet Diffusion: Generate Game Character for Animation* — https://arxiv.org/abs/2412.03685
3. Hu et al. (2025), *Animate Anyone 2: High-Fidelity Character Image Animation with Environment Affordance* — https://arxiv.org/abs/2502.06145
4. Shi et al. (2025), *One-to-All Animation: Alignment-Free Character Animation and Image Pose Transfer* — https://arxiv.org/abs/2511.22940
5. Lin et al. (2026), *See-through: Single-image Layer Decomposition for Anime Characters* — https://arxiv.org/abs/2602.03749

### B. Laporan Industri Game (Open-Access)
6. GamesIndustry.biz (2026), *GDC State of the Game Industry report: 40% of developers are using generative AI for work* — https://www.gamesindustry.biz/gdc-state-of-the-game-industry-report-40-of-developers-are-using-generative-ai-for-work
7. Game Developer (2025), *GDC 2025 State of the Game Industry: Devs weigh in on layoffs, AI, and more* — https://www.gamedeveloper.com/business/gdc-2025-state-of-the-game-industry-devs-weigh-in-on-layoffs-ai-and-more
8. Game Developer (2025), *Developers still aren't warming up to generative AI* — https://www.gamedeveloper.com/business/developers-still-aren-t-warming-up-to-generative-ai
9. Sensor Tower / VG Insights (2024), *Global Indie Games Market Report 2024* — https://sensortower.com/blog/global-indie-games-market-report-2024

### C. Dokumentasi Harga Resmi Provider AI & Tool Pixel Art (Open-Access)
10. Google AI Studio / Gemini API Pricing — https://aistudio.google.com/docs/pricing
11. Together AI Official Pricing — https://www.together.ai/pricing
12. OpenAI API Pricing — https://openai.com/business/pricing/#api
13. fal.ai Official Pricing — https://fal.ai/pricing
14. PixelLab — https://www.pixellab.ai/
15. Retro Diffusion — https://retrodiffusion.ai/
16. Ludo.ai Pricing — https://ludo.ai/pricing
