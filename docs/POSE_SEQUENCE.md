# Pose sequence karakter referensi

Generator ini menghasilkan koordinat 18 sendi untuk karakter pada `assets/character_reference.png`. Rig perkiraan ada di `assets/character_rig.json`. Sumbu X mengarah ke kanan, sumbu Y ke bawah. Nama sendi `left`/`right` tetap merujuk pada sisi rig sumber, sedangkan `facing` memilih arah pandang animasi (`front`, `right`, atau `left`). Tampak samping adalah proyeksi perkiraan dari gambar depan. Hasilnya adalah **pose kerangka**, belum frame karakter berwarna.

## Aturan gerak yang dipakai

| Animasi | Pose dan waktu | Kontak kaki | Gerak tubuh dan lengan |
| --- | --- | --- | --- |
| `idle` | Napas masuk dan keluar dalam satu loop | Kedua kaki tetap di tempat | Dada berubah sedikit, kepala mengikuti dengan selisih fase. Profil samping tersedia untuk kanan dan kiri. |
| `walk` | Delapan pose: kontak, turun, passing, naik, lalu sisi kaki lain | Kaki tumpu bergerak mundur relatif terhadap tubuh saat tubuh maju; kaki ayun terangkat dan maju | Tampak samping kanan/kiri; tangan berayun berlawanan dengan kaki, pelvis sedikit naik dan turun. |
| `jump` | Delapan pose: netral, ancang-ancang, dorongan, naik, puncak, turun, mendarat, pulih | Kaki lepas bergantian sedikit; kaki kiri menyentuh lantai sebelum kanan | Pusat tubuh mengikuti busur parabola saat di udara; pada tampak samping kedua lengan mengayun ke depan dan atas. |

`idle` dan `walk` berulang tanpa menggandakan pose pertama sebagai frame terakhir. `jump` sekali jalan, dengan pose awal dan akhir yang sama serta metadata `loop: false`. Setiap frame mempunyai `pose_name`, `progress`, koordinat sendi, dan status `foot_contact`. `walk` tampak samping juga mempunyai `root_motion_x`, yaitu perpindahan karakter yang dapat dipakai game untuk menjaga kaki tumpu tetap pada koordinat dunia. Saat loop baru dimulai, game perlu mengakumulasi perpindahan satu siklus. Panjang tulang dipertahankan oleh inverse kinematics atau rotasi tulang. Koordinat ini belum merupakan gambar karakter yang dapat langsung digerakkan.

## Menjalankan

```bash
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation idle --facing right --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/idle_right
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation walk --facing right --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/walk_right
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation walk --facing left --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/walk_left
python -m sprite_generator.pose_cli --rig assets/character_rig.json --animation jump --facing right --frames 8 --fps 8 --intensity 0.7 --output output/character_reference/poses/jump_right
```

Setiap folder keluaran berisi `pose_sequence.json`, `pose_preview.gif`, dan `pose_contact_sheet.png`.

## Referensi gerak

- [Animation Mentor, *How to Animate a Jump and Land*](https://www.animationmentor.com/blog/tutorial-animate-a-jump-and-land/): ancang-ancang, dorongan lengan dan kaki, lintasan pusat tubuh, urutan kaki yang sedikit berbeda, kompresi saat mendarat, dan follow-through.
- [Thorne dkk., *Motion Doodles: An Interface for Sketching Character Motion*](https://www.cs.ucf.edu/courses/cap6938/fall2008/penui/readings/p424-thorne.pdf): tahap gerak lompat, lintasan parabola pusat massa, dan IK saat kaki menyentuh tanah.
- [Adobe, *What Is an Animated Walk Cycle?*](https://www.adobe.com/creativecloud/animation/discover/animation-walk-cycle.html): pose kontak dan passing, naik/turun tubuh, serta pentingnya kaki tumpu yang tidak meluncur.
- [Adobe Character Animator, *Body: auto-animating*](https://helpx.adobe.com/adobe-character-animator/desktop/behaviors/learn-more-about-behaviors/body--auto-animating-.html): napas sebagai perubahan dada dengan gerak kecil pada bahu.

Rumus dan angka piksel di kode adalah **adaptasi untuk rig karakter ini**, bukan koordinat yang disalin dari referensi. Kami belum mengekstrak landmark dari video gerakan nyata. Gambar depan tidak memuat sisi wajah, rambut, pakaian, atau anggota tubuh yang tertutup. Proyeksi samping hanya membantu merancang gerak. Untuk menghasilkan sprite samping yang menyerupai karakter asli, diperlukan gambar karakter tampak samping dan pemisahan bagian tubuh atau frame yang digambar ulang. Tangan pada gambar sumber juga tersembunyi di saku, sehingga ayunan lengan dan pose lompat tetap perkiraan.
