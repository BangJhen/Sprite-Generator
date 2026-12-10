# Uji inferensi MLD: variasi berjalan dan loncat

Tanggal: 26 November 2026. Uji ini menjalankan checkpoint Motion Latent Diffusion
(MLD) yang sudah dilatih, melalui wrapper
[`minimal-motion-generation`](https://github.com/julien-blanchon/minimal-motion-generation)
pada commit `33192ac1b86149a521b636ab8e5e26e3851f079e`.
Model asli dan papernya ada di
[`motion-latent-diffusion`](https://github.com/ChenFengYe/motion-latent-diffusion)
dan [arXiv:2212.04048](https://arxiv.org/abs/2212.04048).

## Setup dan keluaran

- MacBook Air M4, RAM 16 GB; inferensi pada CPU dengan PyTorch 2.14.1.
- Encoder teks: `openai/clip-vit-large-patch14`; VAE dan denoiser:
  `blanchon/motion-latent-diffusion-standalone-vae` dan
  `blanchon/motion-latent-diffusion-standalone-denoiser`.
- Tiap generasi menghasilkan `(60, 22, 3)` koordinat sendi 3D, 3 detik pada
  asumsi 20 fps. Keluaran mentah ada pada `output/*/*.npy`.
- `*.gif` menampilkan seluruh 60 frame kerangka dari samping. Gambar
  `comparison_8_samples.png` memuat delapan cuplikan berurutan dari rentang
  gerak aktif tiap hasil, bukan animasi loop delapan frame.
- Waktu pemuatan pertama sekitar 508 detik, terutama untuk mengunduh
  checkpoint CLIP sekitar 1,7 GB. Dari cache lokal, model termuat sekitar
  0,5 detik. Inferensi per gerak setelah warmup sekitar 0,14–0,16 detik pada
  mesin ini; angka pertama 1,73 detik mencakup warmup.

## Hasil

Studi prompt mengubah prompt dan seed sekaligus. Ini berguna untuk melihat
contoh keluaran, tetapi tidak memisahkan pengaruh keduanya.

| Hasil | Prompt ringkas | Seed | Perpindahan root 3D | Rentang cuplikan aktif |
| --- | --- | ---: | ---: | --- |
| relaxed | berjalan santai | 11 | 3,744 | frame 1–60 |
| brisk | berjalan cepat/enerjik | 23 | 2,180 | frame 14–58 |
| cautious | berjalan hati-hati/langkah pendek | 41 | 1,808 | frame 26–59 |

Studi seed memakai prompt identik, `A person walks forward steadily.`

| Seed | Perpindahan root 3D | Rentang cuplikan aktif |
| ---: | ---: | --- |
| 11 | 2,075 | frame 9–60 |
| 23 | 1,188 | frame 18–56 |
| 41 | 1,900 | frame 18–60 |

Studi loncat memakai prompt identik,
`A person jumps straight up and lands on both feet.` Tinggi di bawah
diukur dari sendi kaki yang lebih rendah terhadap lantai hasil estimasi,
sehingga hanya indikator relatif untuk membandingkan keluaran.

| Seed | Tinggi puncak kedua kaki | Frame puncak | Rentang cuplikan aktif |
| ---: | ---: | ---: | --- |
| 5 | 0,422 | 25 | frame 9–38 |
| 17 | 0,375 | 21 | frame 5–33 |
| 29 | 0,247 | 20 | frame 6–34 |

Interpretasi visual: seed berbeda memang mengubah langkah dan perpindahan.
Namun label gaya tidak sepenuhnya dipatuhi: hasil `brisk` menempuh jarak lebih
pendek daripada `relaxed`, sedangkan `cautious` hampir diam pada awal klip.
Ketiga seed loncat menunjukkan tinggi dan timing lepas landas yang berbeda.
Jadi satu prompt/seed belum bisa langsung dianggap gerakan siap pakai. Perlu
beberapa kandidat dan seleksi kualitas berdasarkan kontinuitas, fase gerak,
serta kecocokan dengan gaya yang diminta.

## Menjalankan ulang

Wrapper di-clone terpisah pada `/tmp/sprite-mld-upstream`; venv dan cache
checkpoint ada di `/tmp/sprite-mld-venv` serta `/tmp/sprite-mld-hf`.
Lokasi `/tmp` bersifat sementara. Setelah clone wrapper pada commit di atas,
instal `diffusers==0.35.2`, `transformers==4.57.1`,
`huggingface-hub==0.35.3`, dan `safetensors` ke venv Python dengan PyTorch.

```bash
git clone https://github.com/julien-blanchon/minimal-motion-generation.git /tmp/sprite-mld-upstream
git -C /tmp/sprite-mld-upstream checkout 33192ac1b86149a521b636ab8e5e26e3851f079e
uv venv --system-site-packages --python python3 /tmp/sprite-mld-venv
uv pip install --python /tmp/sprite-mld-venv/bin/python \
  diffusers==0.35.2 transformers==4.57.1 huggingface-hub==0.35.3 safetensors

PYTHONPATH=/tmp/sprite-mld-upstream/src HF_HOME=/tmp/sprite-mld-hf HF_HUB_DISABLE_XET=1 \
  /tmp/sprite-mld-venv/bin/python experiments/mld_variations.py \
  --study prompts --length 60 --device cpu --output output/mld_variations
python3 experiments/render_mld_variations.py output/mld_variations

PYTHONPATH=/tmp/sprite-mld-upstream/src HF_HOME=/tmp/sprite-mld-hf HF_HUB_OFFLINE=1 \
  /tmp/sprite-mld-venv/bin/python experiments/mld_variations.py \
  --study seeds --length 60 --device cpu --output output/mld_seed_variations
python3 experiments/render_mld_variations.py output/mld_seed_variations

PYTHONPATH=/tmp/sprite-mld-upstream/src HF_HOME=/tmp/sprite-mld-hf HF_HUB_OFFLINE=1 \
  /tmp/sprite-mld-venv/bin/python experiments/mld_variations.py \
  --study jump-seeds --length 60 --device cpu --output output/mld_jump_variations
python3 experiments/render_mld_variations.py output/mld_jump_variations
```

## Implikasi untuk sprite 2D

MLD menyediakan **urutan gerak kerangka 3D**, belum frame karakter dari
gambar referensi. Pratinjau samping di sini hanyalah proyeksi diagnostik.
Tahap berikutnya perlu memilih siklus gerak yang baik, mereduksi ke delapan
pose 2D dengan timing yang tetap masuk akal, lalu melakukan retargeting dan
render pada karakter. Kedalaman, orientasi, occlusion, serta gaya gambar perlu
ditangani pada tahap itu.

## Demo satu prompt baru

Prompt: `A person crouches, jumps forward, and lands on both feet.`
Seed: `73`. Panjang: `60` frame. Hasil ada di `output/mld_prompt_demo/`.
Data mentah berbentuk `(60, 22, 3)` dan GIF berisi 60 frame. Delapan cuplikan
aktif dipilih pada frame 14, 19, 24, 29, 33, 38, 43, dan 48. Pada pratinjau
terlihat fase merendah, lepas landas, serta turun kembali, walaupun sikap badan
dan pendaratannya masih memerlukan penilaian sebelum menjadi animasi game.

```bash
PYTHONPATH=/tmp/sprite-mld-upstream/src HF_HOME=/tmp/sprite-mld-hf HF_HUB_OFFLINE=1 \
  /tmp/sprite-mld-venv/bin/python experiments/mld_variations.py \
  --prompt 'A person crouches, jumps forward, and lands on both feet.' \
  --seed 73 --name crouch_jump --length 60 --device cpu \
  --output output/mld_prompt_demo
python3 experiments/render_mld_variations.py output/mld_prompt_demo
```

Alur implementasi wrapper: tokenizer CLIP mengubah kalimat menjadi token,
encoder CLIP menghasilkan embedding teks, lalu denoiser latent diffusion
melakukan 50 langkah DDIM pada noise yang ditentukan seed. Motion VAE
men-decode latent menjadi fitur gerak dan mengonversinya menjadi 22 posisi
sendi 3D per frame. Skrip pratinjau memproyeksikan posisi horizontal gerak
dan tinggi ke bidang 2D, menggambar sambungan sendi, lalu mengambil delapan
frame dari interval dengan pergerakan root yang berarti. Ini adalah delapan
**cuplikan**, belum delapan frame hasil optimasi timing atau loop.
