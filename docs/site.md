# Situs GitHub Pages — Kamus Ngapak–Indonesia

Situs statis dibangun dengan **Astro** dan pencarian sisi klien **MiniSearch**.
Sumber data: `data/entries.json` (hasil OCR + parsing).

## Halaman

| Rute | Isi |
|---|---|
| `/` | beranda: kotak cari, kartu huruf A–Y (termasuk É), contoh lema |
| `/cari/` | pencarian MiniSearch: mode **Ngapak → Indonesia** (lema + sublema) dan **Indonesia → Ngapak** (isi definisi), filter kelas kata, spotlight, URL `?q=&mode=` |
| `/kamus/<huruf>/` | daftar lema per huruf awal (24 halaman) |
| `/lema/<id>/` | halaman per lema (10.694): definisi bernomor, sublema, varian, kelas kata, nomor halaman cetak & PDF, tautan sebelumnya/berikutnya |
| `/tentang/` | sumber, lisensi domain publik, catatan kualitas data |
| `/404.html` | halaman tidak ditemukan |

Total hasil build: **10.722 halaman**, ±57 detik, ±30 MB (termasuk indeks pencarian 1,4 MB).

## Cara data mengalir

```
data/entries.json (repo root)
   └─ site/scripts/prepare-data.mjs  (npm run prepare-data)
        ├─ site/src/data/entries.json   (tidak di-commit; dipakai saat build)
        ├─ site/src/data/meta.json      (jumlah/huruf/statistik koreksi)
        └─ site/public/data/search.json (indeks MiniSearch, 10.692 dokumen)
```

`site/astro.config.mjs` menentukan `site` dan `base`:

| Lingkungan | site | base |
|---|---|---|
| ada `site/public/CNAME` (kini `ngapak.malakanir.my.id`) | `https://ngapak.malakanir.my.id` | `/` |
| GitHub Actions, repo `user/ngapak` (tanpa CNAME) | `https://user.github.io` | `/ngapak/` |
| GitHub Actions, repo `user/user.github.io` | `https://user.github.io` | `/` |
| lokal tanpa CNAME | `https://malakanir.github.io` | `/ngapak/` |
| env `SITE_URL` / `BASE_PATH` | ditimpa manual | ditimpa manual |

Karena domain kustom disajikan di akar domain, semua aset, tautan internal, dan
kanonik memakai `/` (bukan `/ngapak/`). `public/CNAME` ikut tersalin ke `dist/`
sehingga GitHub Pages mengikat domain kustom ke artefak deploy.
Syarat sekali di repo: DNS `CNAME ngapak.malakanir.my.id → malakanir.github.io`,
Settings → Pages → Custom domain, dan Enforce HTTPS.

## Deploy

`.github/workflows/pages.yml`:

1. `withastro/action@v4` (path `site`, Node 24, npm) → menjalankan `npm run build`
   (otomatis `prepare-data` lalu `astro build`) dan meng-upload artefak Pages.
2. `actions/deploy-pages@v4` → menerbitkan ke GitHub Pages.

Syarat sekali di repo GitHub: **Settings → Pages → Source = GitHub Actions**.

## Pengembangan lokal

```powershell
cd site
npm install
npm run dev      # http://localhost:4321/ (base / karena CNAME)
npm run build    # dist/
npm run preview
```

## Catatan kualitas

- Semua halaman lema memuat kalimat peringatan bahwa data berasal dari OCR dan
  dapat mengandung salah baca, dengan tautan ke `/tentang/`.
- Statistik koreksi manual (`meta.correctionsApplied`) berasal dari
  `data/proof_stats.json` yang diperbarui `scripts/apply_corrections.py`
  setiap kali koreksi proofreading diterapkan.
- Halaman PDF 284 (cetak ±246) rusak sehingga lema di dalamnya belum ada.
