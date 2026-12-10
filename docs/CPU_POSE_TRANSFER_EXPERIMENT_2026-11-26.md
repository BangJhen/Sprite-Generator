# Uji transfer pose karakter pada CPU

## Tujuan dan input

Menguji apakah gambar karakter di `assets/character_reference.png` dapat mengikuti dua frame dari `output/mld_jump_variations/jump_5.npy` pada laptop Apple M4, RAM 16 GB, tanpa CUDA atau MPS. Pipeline yang diuji adalah Stable Diffusion 1.5 + ControlNet OpenPose + IP-Adapter SD 1.5. Resolusi keluaran 384 × 512 piksel.

## Hasil terukur

| Frame | Kondisi | Langkah | Waktu inferensi | Penilaian visual |
| --- | --- | ---: | ---: | --- |
| 25 | Fase di udara, panduan pose awal | 8 | 43,3 detik | Gerakan hampir diabaikan. Wajah, rambut, dan pakaian berubah. |
| 16 | Fase menekuk lutut, panduan COCO-18/OpenPose | 18 | 60,3 detik | Arah samping dan lutut tertekuk lebih terlihat, tetapi identitas karakter berubah. Ada kain merah besar yang tidak ada pada referensi. |

Lihat [perbandingan hasil](../output/local_cpu_pose/comparison.png) dan [manifest](../output/local_cpu_pose/manifest.json). Kedua hasil adalah frame statis, belum sebuah animasi. Penilaian visual di atas bersifat kualitatif berdasarkan hasil gambar yang disimpan.

## Kesimpulan

Inferensi CPU **berhasil secara teknis**, tetapi pipeline ini **belum cocok sebagai generator sprite final** untuk kebutuhan konsistensi karakter. Menjalankan delapan frame dengan pengaturan yang sama akan mengulang masalah perubahan identitas dan detail, sehingga eksperimen dihentikan setelah dua frame. Kendala terpenting saat ini adalah konsistensi gambar referensi dan kendali pose, bukan sekadar waktu inferensi.

Cache bobot hasil unduhan sekitar 5,7 GB telah dihapus dari `/tmp/sprite-anim-hf` setelah eksperimen; cache MLD sementara sekitar 1,7 GB juga dibersihkan untuk mengembalikan ruang disk. Gambar hasil, panduan pose, skrip, dan data `.npy` di project tetap tersedia. Ruang disk kembali sekitar 7,7 GiB.

## Cara mengulang

Skrip berada di `experiments/cpu_pose_transfer.py`. Dependensi eksperimen: `torch`, `diffusers`, `transformers`, `huggingface_hub`, `safetensors`, `numpy`, dan `Pillow`. Pengujian ini memakai venv sementara `/tmp/sprite-mld-venv` dengan PyTorch 2.14.1, diffusers 0.35.2, transformers 4.57.1, dan huggingface-hub 0.35.3. Cache diunduh ulang hanya bila diperlukan:

```sh
HF_HOME=/tmp/sprite-anim-hf HF_HUB_DISABLE_XET=1 python experiments/cpu_pose_transfer.py --download-only
HF_HOME=/tmp/sprite-anim-hf HF_HUB_OFFLINE=1 python experiments/cpu_pose_transfer.py --frames 16 --steps 18 --control-scale 1.7 --reference-scale 0.8
```

Skrip menggunakan CPU secara eksplisit. Perintah pertama memerlukan ruang disk sekitar 6 GB untuk bobot; sistem mungkin memakai swap tambahan ketika inferensi berjalan.

## Implikasi arsitektur

Konversi koordinat MLD 3D ke panduan OpenPose 2D dapat dilakukan secara ringan di Python. Tahap yang masih perlu solusi berbeda ialah **render identitas karakter ke pose baru**. Untuk prototipe backend berikutnya, jalur yang paling terukur adalah membangun representasi karakter berlapis/rig 2D dari referensi atau memperoleh model pose-guided khusus karakter 2D yang dapat dijalankan pada perangkat ini. Hasil ini tidak membuktikan semua model difusi gagal, hanya konfigurasi yang diuji di sini.

## Referensi teknis

- [Diffusers: IP-Adapter dengan ControlNet](https://huggingface.co/docs/diffusers/main/en/using-diffusers/ip_adapter)
- [ControlNet OpenPose model](https://huggingface.co/lllyasviel/sd-controlnet-openpose)
- [Kode asli pewarnaan dan sambungan OpenPose ControlNet](https://github.com/lllyasviel/ControlNet/blob/main/annotator/openpose/util.py)
