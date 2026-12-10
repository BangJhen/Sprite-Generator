# Model gambar referensi + pose sequence → animasi karakter

Pemeriksaan 26 November 2026. Koreksi terhadap rancangan rig sebelumnya:
ada model pralatih yang menerima satu gambar karakter dan video pose sebagai
masukan, lalu menghasilkan frame karakter yang bergerak. Rig manual bukan
prasyarat untuk melakukan uji model ini.

| Model | Masukan inferensi | Kelebihan untuk proyek | Batas praktis |
| --- | --- | --- | --- |
| [Moore-AnimateAnyone](https://github.com/MooreThreads/Moore-AnimateAnyone) | PNG referensi + MP4 pose skeleton dalam `animation.yaml` | Implementasi paling langsung untuk membuktikan jembatan MLD → pose video → karakter | Reproduksi Animate Anyone, bukan bobot resmi paper; kode inferensi memakai `cuda` eksplisit dan demo lokal menyebut ≥16 GB VRAM. |
| [One-to-All Animation](https://github.com/ssj9596/One-to-All-Animation) | Gambar referensi + video gerak yang diproses menjadi pose, atau cache `pose.mp4` + pose referensi | Checkpoint 1.3B/14B, data kartun, dan alignment pose ke referensi; kandidat mutu visual untuk ilustrasi | Skrip resmi memakai CUDA dan preprocess ekstraksi pose dari video. Untuk pose MLD sintetis diperlukan adapter yang membuat pose video/cache yang cocok. Repo melaporkan uji 1.3B pada T4 16 GB di Kaggle. |
| [StableAnimator](https://github.com/Francis-Rings/StableAnimator) | Gambar referensi + urutan pose | Kode/bobot inferensi tersedia dan berfokus pada konsistensi identitas | GPU CUDA; model dasar 16 frame membutuhkan 8 GB VRAM menurut repo. Lebih berorientasi manusia realistis. |
| [MimicMotion](https://github.com/Tencent/MimicMotion) | Gambar referensi + driving video yang diubah menjadi DWPose | Kontrol pose dan stabilitas waktu | Repo memvalidasi pada NVIDIA; VAE decode 16 GB VRAM atau CPU. Memerlukan adapter video untuk pose MLD. |

Paper asli [Animate Anyone](https://openaccess.thecvf.com/content/CVPR2024/papers/Hu_Animate_Anyone_Consistent_and_Controllable_Image-to-Video_Synthesis_for_Character_Animation_CVPR_2024_paper.pdf)
secara eksplisit mendefinisikan tugas ini sebagai `reference image + pose
sequence → animated video`. Ia memakai DWPose untuk kerangka badan dan tangan.
Moore-AnimateAnyone adalah reproduksi terbuka yang menyediakan checkpoint dan
skrip inferensi, dengan format pasangan gambar referensi/pose MP4 yang jelas.

## Adapter dari keluaran MLD saat ini

1. Baca tensor MLD `(T, 22, 3)`; pertahankan semua frame untuk fase dan timing.
2. Proyeksikan setiap sendi 3D ke kamera 2D yang tetap. Peta sendi HumanML3D
   ke badan OpenPose/DWPose, lalu skala dan pusatkan terhadap pose karakter.
3. Gambar video pose berwarna sesuai format model target. Pratinjau kerangka
   proyek saat ini **belum** dalam format OpenPose/DWPose yang tepat; MLD juga
   tidak memberikan landmark wajah dan jari.
4. Berikan PNG karakter dan pose video itu ke model image animation.
5. Periksa konsistensi wajah/pakaian, sudut pandang, kontak kaki, dan latar.
   Ambil sekitar 8 frame yang mewakili fase aksi, buang latar jika perlu,
   lalu kemas sebagai spritesheet RGBA.

Satu referensi tampak depan dapat menjadi masukan model. Model mungkin
menghasilkan sisi tubuh yang tidak terlihat pada referensi, tetapi
ketepatannya perlu diuji; pose samping tidak otomatis pasti konsisten.
Video keluaran juga bukan sprite transparan atau loop game secara langsung.

## Pilihan eksperimen berikutnya

Untuk integrasi format tercepat, Moore-AnimateAnyone dapat dipakai sebagai
baseline dengan satu karakter dan satu klip pose MLD. Untuk kebutuhan
**karakter 2D/kartun** proyek ini, prioritas kualitas lebih tepat dimulai dari
One-to-All 1.3B, lalu CharacterShot Character2D dan Animate-X sebagai
pembanding; detailnya di bawah. Implementasi video resmi menggunakan CUDA.
Mac M4 16 GB yang menjalankan MLD belum terverifikasi untuk inferensi model
video tersebut. Ruang kosong volume proyek pada pemeriksaan terakhir sekitar
7,8 GiB, sehingga bobot besar tidak diunduh pada tahap riset ini.

### Pemilihan khusus ilustrasi karakter game

| Prioritas | Model dan checkpoint | Kesesuaian pose MLD | Alasan dan batas |
| --- | --- | --- | --- |
| 1 | [One-to-All Animation 1.3B v2](https://huggingface.co/MochunniaN1/One-to-All-1.3b_2) | Perlu gambar/video skeleton 2D dan pose referensi; skrip demo memproses driving video, sehingga adapter MLD harus mengisi cache pose yang setara | [Paper CVPR 2026](https://openaccess.thecvf.com/content/CVPR2026/papers/Shi_One-to-All_Animation_Alignment-Free_Character_Animation_and_Image_Pose_Transfer_CVPR_2026_paper.pdf) melaporkan pelatihan tambahan sekitar 200 gambar karakter kartun dan evaluasi pada 12 pasangan kartun. Checkpoint dan kode inferensi tersedia. Skrip 1.3B resmi memakai CUDA dan secara default memproses potongan panjang; hasil akhir 8 sprite dipilih sesudah generasi. |
| 2 | [CharacterShot Character2D](https://huggingface.co/Gaojunyao/Character2D) | Paling langsung: repo menyediakan struktur satu gambar karakter dan folder frame gambar pose 2D | [Repo resmi](https://github.com/Jeoyal/CharacterShot) merilis bobot dan inferensi 2D. Model card menyebut sekitar 6B parameter; implementasi diuji pada CUDA 12.4. Lebih berat untuk percobaan pertama. |
| 3 | [Animate-X](https://github.com/antgroup/animate-x) | Keluaran MLD tidak cukup langsung: kode mengharapkan gambar pose, metadata DWPose, dan frame driving video untuk fitur gerak implisit | [Paper ICLR 2025](https://openreview.net/pdf/e2c5501e5e1992ce06d4e6a527edecffca861256.pdf) secara eksplisit menguji karakter antropomorfik dari game/animasi. Checkpoint tersedia, tetapi adapter dari pose MLD saja lebih rumit. |
| Pembanding sprite terpisah | [CharacterPose + FLUX.2 Klein](https://github.com/Spit8/_ComfyUI_CharacterPose) | Delapan pose bisa digambar sebagai panduan satu per satu | Workflow khusus sprite 2D, tetapi repositorinya menyatakan kendali pose pada jalur Klein bersifat lunak dan pandangan samping tidak otomatis menjadi sudut depan/belakang yang benar. Bukan model video temporal. |

Rekomendasi: siapkan adapter `MLD (T,22,3) → skeleton 2D` terlebih dahulu.
Uji satu klip `jump` atau `walk` dengan One-to-All 1.3B pada GPU CUDA yang
memadai. Bandingkan delapan frame akhir terhadap referensi hoodie merah
(wajah, rambut, warna, tas, sepatu, siluet samping, kontak kaki). Jika model
gagal mempertahankan identitas atau pose, Character2D menjadi pembanding
langsung karena menerima folder gambar pose. Tidak satu pun kandidat ini
secara otomatis menjamin loop sprite atau kanal alfa transparan.
