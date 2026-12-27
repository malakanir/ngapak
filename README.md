# Kamus Bahasa Jawa Banyumasan (Ngapak) – Indonesia

Situs kamus daring dua arah (Ngapak ↔ Indonesia) yang dibangun dari hasil OCR
*Kamus Bahasa Jawa Banyumasan–Indonesia* (Balai Bahasa Provinsi Jawa Tengah, 2015),
karya berstatus domain publik.

- **Situs**: https://ngapak.malakanir.my.id/ (domain kustom GitHub Pages, Astro statis; `malakanir.github.io/ngapak/` dialihkan ke sana)
- **Data**: 10.692 lema + 4.012 sublema → `data/entries.json` (hasil OCR + parsing)

## Struktur

```
Kamus_Bahasa_Jawa_Banyumasan-Indonesia.pdf   scan asli (tidak diubah)
scripts/                                      pipeline OCR → normalisasi → parse
  ocr_pages.py        OCR per halaman (Tesseract, 2 kolom)
  ocr_combine.py      gabung halaman → full.txt, lowconf.csv, stats.json
  fix_page_numbers.py peta halaman PDF ↔ halaman cetak
  ocr_normalize.py    normalisasi artefak OCR
  parse_entries.py    parsing entri → data/entries.json
  validate_entries.py metrik kesehatan data
  build_proof_queue.py antrean proofreading → data/proof_queue.json
  proofserve.py       server proofreader lokal (lihat docs/proofreader.md)
  apply_corrections.py terapkan koreksi proofreading ke entries.json
data/                                         data bersama (OCR, entri, antrean)
docs/                                         laporan OCR, parsing, proofreader
proofreader/                                  UI proofreader (alat lokal, tidak di-deploy)
site/                                         situs Astro → GitHub Pages
  scripts/prepare-data.mjs  entries.json → data situs + indeks pencarian
  src/pages/                beranda, cari, kamus/[huruf], lema/[id], tentang
  src/scripts/search.ts     pencarian MiniSearch di browser
.github/workflows/pages.yml   build + deploy ke GitHub Pages
```

## Mengembangkan situs secara lokal

Butuh Node.js ≥ 22 dan Python 3 (hanya jika ingin membangun ulang data OCR).

```powershell
cd site
npm install
npm run dev      # http://localhost:4321/ (domain kustom → base /)
npm run build    # hasil statis di site/dist/
```

`npm run dev`/`npm run build` menjalankan `node scripts/prepare-data.mjs` lebih dulu:
membaca `../data/entries.json` lalu menulis `src/data/entries.json`,
`src/data/meta.json`, dan `public/data/search.json` (semua hasil generate, di-.gitignore).

Base path dan URL situs diatur otomatis di `astro.config.mjs`:
- bila ada `site/public/CNAME` (sekarang `ngapak.malakanir.my.id`) → `site=https://<domain>`, `base=/`
- di GitHub Actions tanpa CNAME (`GITHUB_REPOSITORY=user/ngapak`) → `site=https://user.github.io`, `base=/ngapak/`
- lokal tanpa CNAME → default `https://malakanir.github.io`, `base=/ngapak/`
- bisa ditimpa lewat env `SITE_URL` dan `BASE_PATH`

## Pipeline data

```powershell
python scripts/ocr_pages.py --start 38 --end 526 --workers 6   # ~9 menit, 489 halaman
python scripts/ocr_combine.py
python scripts/fix_page_numbers.py
python scripts/ocr_normalize.py
python scripts/parse_entries.py
python scripts/validate_entries.py
python scripts/build_proof_queue.py
```

Laporan: [docs/ocr-report.md](docs/ocr-report.md), [docs/parse-report.md](docs/parse-report.md),
[docs/proofreader.md](docs/proofreader.md).

## Proofreading

```powershell
python scripts/proofserve.py     # buka http://127.0.0.1:8765/
```

Koreksi tersimpan di `data/corrections.json`; setelah selesai klik
**Terapkan ke entries.json** (atau `python scripts/apply_corrections.py`).
Jalankan ulang build situs agar data terbarui.

## Deploy

Push ke branch `main` → workflow `.github/workflows/pages.yml` membangun situs
dan men-deploy ke GitHub Pages. Di pengaturan repo, pastikan
*Settings → Pages → Source* = **GitHub Actions**.

## Sumber & lisensi

- Naskah sumber: [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Kamus_Bahasa_Jawa_Banyumasan-Indonesia.pdf),
  domain publik (karya Pemerintah Indonesia).
- Teks situs berasal dari OCR sehingga masih mungkin mengandung salah baca.
  Halaman PDF 284 (cetak ±246) rusak/hitam total sehingga belum ada datanya.
