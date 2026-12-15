# Analisis Visual & Interpretasi Mendalam — Eksperimen Armed (6 Provider × 3 Aksi = 18 Sprite Sheet)

Dokumen ini menyimpan hasil inspeksi visual *frame-by-frame* serta skor rubrik integritas senjata ($S_{\text{prop}}$, skala 1–5) terhadap seluruh **18 sprite sheet** pada karakter uji **Armed (`assets/Green-Scarf-Swordsman.png`)** di 6 provider *cloud* Together AI (`walk`, `jump`, `sword_slash`).

---

## 1. Ringkasan Kuantitatif Kategori Armed (18 Sheet / 144 Frame)

| Provider & Model | Tarif / Sheet | Rata-rata $S_{\text{id}}$ | Rata-rata $S_{\text{prop}}$ | Usable (`walk` / `jump` / `slash`) | Total Usable | Rata-rata Lat. | $C_{\text{eff}}$ / Usable |
|---|---:|---:|---:|---|---:|---:|---:|
| **FLUX.2 Dev** (BFL) | `$0,015` | `0,883` | `3,5/5` | 8/8 · 5/8 · 6/8 | 19/24 (79,2%) | `21,01 s` | **`$0,0024`** |
| **Seedream 4.0** (ByteDance) | `$0,030` | `0,729` | `2,2/5` | 6/8 · 4/8 · 4/8 | 14/24 (58,3%) | `36,15 s` | `$0,0064` |
| **Wan 2.6 Image** (Wan-AI) | `$0,030` | `0,889` | `4,5/5` | **8/8 · 8/8** · 7/8 | **23/24 (95,8%)** | `19,74 s` | `$0,0039` |
| **Qwen Image 2.0** (Qwen) | `$0,035` | `0,892` | `4,0/5` | 8/8 · 4/8 · **8/8** | 20/24 (83,3%) | `15,53 s` | `$0,0053` |
| **Gemini 2.5 Flash** (Google) | `$0,039` | **`0,961`** | **`4,8/5`** | **8/8 · 8/8 · 8/8** | **24/24 (100%)** | **`12,69 s`** | `$0,0049` |
| **GPT Image 2** (OpenAI) | `$0,053` | `0,925` | `4,7/5` | **8/8** · 7/8 · **8/8** | 23/24 (95,8%) | `34,94 s` | `$0,0069` |

---

## 2. Tabel Tautan Langsung Seluruh 18 Aset Armed

| Provider / Model | Aksi | $S_{\text{id}}$ | $S_{\text{prop}}$ | Usable | Lat. | GIF | Contact Sheet | Sprite Sheet |
|---|---|---:|---:|---:|---:|---|---|---|
| **FLUX.2 Dev** | `walk` | 0,925 | 4,5/5 | 8/8 | 21,80 s | [GIF](../output/paper_benchmark/armed/flux2_dev/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/flux2_dev/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/flux2_dev/walk/spritesheet.png) |
| **FLUX.2 Dev** | `jump` | 0,931 | 2,5/5 | 5/8 | 21,61 s | [GIF](../output/paper_benchmark/armed/flux2_dev/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/flux2_dev/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/flux2_dev/jump/spritesheet.png) |
| **FLUX.2 Dev** | `sword_slash` | 0,794 | 3,5/5 | 6/8 | 19,62 s | [GIF](../output/paper_benchmark/armed/flux2_dev/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/flux2_dev/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/flux2_dev/sword_slash/spritesheet.png) |
| **Seedream 4.0** | `walk` | 0,790 | 2,5/5 | 6/8 | 39,92 s | [GIF](../output/paper_benchmark/armed/seedream4/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/seedream4/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/seedream4/walk/spritesheet.png) |
| **Seedream 4.0** | `jump` | 0,675 | 2,0/5 | 4/8 | 35,39 s | [GIF](../output/paper_benchmark/armed/seedream4/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/seedream4/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/seedream4/jump/spritesheet.png) |
| **Seedream 4.0** | `sword_slash` | 0,722 | 2,0/5 | 4/8 | 33,13 s | [GIF](../output/paper_benchmark/armed/seedream4/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/seedream4/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/seedream4/sword_slash/spritesheet.png) |
| **Wan 2.6 Image** | `walk` | 0,922 | 5,0/5 | 8/8 | 20,50 s | [GIF](../output/paper_benchmark/armed/wan26/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/wan26/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/wan26/walk/spritesheet.png) |
| **Wan 2.6 Image** | `jump` | 0,866 | 4,5/5 | 8/8 | 20,30 s | [GIF](../output/paper_benchmark/armed/wan26/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/wan26/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/wan26/jump/spritesheet.png) |
| **Wan 2.6 Image** | `sword_slash` | 0,880 | 4,0/5 | 7/8 | 18,43 s | [GIF](../output/paper_benchmark/armed/wan26/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/wan26/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/wan26/sword_slash/spritesheet.png) |
| **Qwen Image 2.0** | `walk` | 0,933 | 4,5/5 | 8/8 | 15,80 s | [GIF](../output/paper_benchmark/armed/qwen_image_20/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/qwen_image_20/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/qwen_image_20/walk/spritesheet.png) |
| **Qwen Image 2.0** | `jump` | 0,834 | 3,0/5 | 4/8 | 15,98 s | [GIF](../output/paper_benchmark/armed/qwen_image_20/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/qwen_image_20/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/qwen_image_20/jump/spritesheet.png) |
| **Qwen Image 2.0** | `sword_slash` | 0,908 | 4,5/5 | 8/8 | 14,80 s | [GIF](../output/paper_benchmark/armed/qwen_image_20/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/qwen_image_20/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/qwen_image_20/sword_slash/spritesheet.png) |
| **Gemini 2.5 Flash** | `walk` | 0,978 | 5,0/5 | 8/8 | 13,47 s | [GIF](../output/paper_benchmark/armed/gemini25_flash/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/gemini25_flash/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gemini25_flash/walk/spritesheet.png) |
| **Gemini 2.5 Flash** | `jump` | 0,971 | 4,5/5 | 8/8 | 11,39 s | [GIF](../output/paper_benchmark/armed/gemini25_flash/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/gemini25_flash/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gemini25_flash/jump/spritesheet.png) |
| **Gemini 2.5 Flash** | `sword_slash` | 0,934 | 5,0/5 | 8/8 | 13,20 s | [GIF](../output/paper_benchmark/armed/gemini25_flash/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/gemini25_flash/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gemini25_flash/sword_slash/spritesheet.png) |
| **GPT Image 2** | `walk` | 0,933 | 5,0/5 | 8/8 | 33,39 s | [GIF](../output/paper_benchmark/armed/gpt_image_2/walk/preview.gif) | [Contact](../output/paper_benchmark/armed/gpt_image_2/walk/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gpt_image_2/walk/spritesheet.png) |
| **GPT Image 2** | `jump` | 0,893 | 4,5/5 | 7/8 | 36,90 s | [GIF](../output/paper_benchmark/armed/gpt_image_2/jump/preview.gif) | [Contact](../output/paper_benchmark/armed/gpt_image_2/jump/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gpt_image_2/jump/spritesheet.png) |
| **GPT Image 2** | `sword_slash` | 0,949 | 4,5/5 | 8/8 | 34,54 s | [GIF](../output/paper_benchmark/armed/gpt_image_2/sword_slash/preview.gif) | [Contact](../output/paper_benchmark/armed/gpt_image_2/sword_slash/contact_sheet.png) | [Sheet](../output/paper_benchmark/armed/gpt_image_2/sword_slash/spritesheet.png) |

---

## 3. Temuan Kunci Kategori Armed
1. **Gemini 2.5 Flash Tak Terkalahkan (48/48 Total Unarmed + Armed = 100%)**: Mencapai `S_id=0,961`, `S_prop=4,8/5`, dan tercepat (`12,69 s`) dengan busur tebasan kuning-putih bersih tanpa bocor sel.
2. **Kebangkitan Wan 2.6 Image pada Armed (95,8% Usable, `$0,0039 / usable`)**: Tidak mengalami *1-row collapse* pada `jump` (8/8) dan menjaga pedang + syal hijau sangat tajam (`S_prop=4,5/5`), melampaui efisiensi biaya Gemini 2.5 Flash pada kategori bersenjata.
3. **Pola Kegagalan Baru — *Prop Vanishing* (FM6) pada Seedream 4.0**: Pedang menghilang di separuh *frame* `walk`/`jump`, dan jaket hijau + syal berubah menjadi siluet ninja hitam polos pada `sword_slash` (`S_prop=2,2/5`).
4. **GPT Image 2**: Kualitas visual tetap papan atas (`S_id=0,925`, `S_prop=4,7/5`, `23/24`), tetapi `jump` #4 menumpuk 2 karakter jongkok dalam 1 sel dan waktu respons meningkat drastis ke `34,94 s`.
