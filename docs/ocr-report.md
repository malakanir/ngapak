# Laporan OCR Kamus Bahasa Jawa Banyumasan–Indonesia

Sumber: `Kamus_Bahasa_Jawa_Banyumasan-Indonesia.pdf` (528 hal., pindaian, lisensi public domain — Wikimedia Commons / repositori.kemdikbud.go.id, SHA-1 `7e37b50e...e21e7d` sama).

## Pipeline
`scripts/ocr_pages.py` — render 300 dpi grayscale → buang band header/footer (y 10,5%–92,5%) → deteksi gutter dua kolom dari run kosong terpanjang di sekitar tengah → OCR tiap kolom (Tesseract 5.4, `ind+eng`, `--psm 6`) → simpan `data/ocr/pages/NNN.json` (teks kiri/kanan + kata beserta confidence, koordinat) → `scripts/ocr_combine.py` menggabungkan jadi `data/ocr/full.txt`, `lowconf.csv`, `stats.json`.

Perintah: `python scripts/ocr_pages.py --start 38 --end 526 --workers 6` lalu `python scripts/ocr_combine.py`.

## Hasil
- Halaman PDF 38–526 di-OCR (489 halaman), waktu 552 dtk (9,2 menit) dengan 6 worker.
- 754.776 karakter, ±122.186 kata ber-confidence.
- Confidence kata: median 92,9; mean 91,0. Kata <50: 1.763; <70: 4.664 (≈3,8%).
- Aksara é terbaca benar (6.377 kemunculan), tidak ada karakter rusak U+FFFD pada hasil penuh.
- Deteksi gutter: 0 halaman outlier.
- Estimasi lema (baris yang token keduanya tag kelas kata): ±11.400 baris termasuk sublema/turunan — selaras dengan klaim buku 9.903 lema utama.

## Cacat yang perlu diketahui
- **Halaman PDF 284 (halaman cetak 246) pindaian hitam total, tidak bisa di-OCR** — perlu salinan lain atau foto fisik.
- Nomor halaman cetak (footer) terbaca benar di ±75% halaman; 116 halaman `printed_page = null`, dan beberapa duplikat karena salah baca digit. Peta halaman bisa diperbaiki nanti dengan interpolasi/validasi urutan.
- Belum dikoreksi: tanda baca `;` kadang jadi `,`/`:`, spasi tergabung dalam beberapa entri, `~` kadang jadi `-`. `lowconf.csv` menandai kata yang perlu dicek manusia.
- File mentah ada di `data/ocr/` (pages/*.json 9 MB, full.txt 0,82 MB).

## Normalisasi ringan
`scripts/ocr_normalize.py` (tidak mengubah data mentah) → `data/ocr/normalized.txt`:
- 119 `»` (rujukan silang) → `→`
- 164 `€` yang menempel/ mengawali huruf → `é`; sisa `€` berdiri sendiri 12 di `normalized.txt`
- Total `é` 6.541; sisa noise: `—` 597, `«` 28, `‘` 49, `“` 45, `§` 4 (ditandai).

## Langkah berikut (belum dikerjakan)
- Parse entri (lema, kelas kata, makna, contoh) ke JSON terstruktur; validasi jumlah lema ≈ 9.903.
- Perbaiki peta nomor halaman cetak (interpolasi/urutan).
- OCR ulang halaman PDF 284 dari salinan lain.
