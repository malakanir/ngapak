# Proofreader kamus Ngapak (alat lokal)

Alat bantu koreksi manual hasil OCR. Menampilkan **scan halaman PDF** di sebelah
form entri, jadi verifikator cukup membandingkan visual lalu mengetik koreksi.

## Cara menjalankan

```powershell
python scripts/proofserve.py            # default http://127.0.0.1:8765/
python scripts/proofserve.py --port 9000
```

Lalu buka URL-nya di browser. Server hanya mendengarkan 127.0.0.1 (lokal).

## Alur kerja

1. Di kiri ada **antrean** 1.666 entri yang perlu dicek, dengan tab filter:
   - **Alfabet** (160) — lema yang melanggar urutan alfabet → kemungkinan salah baca
   - **Tanpa kelas kata** (524) — pos tidak terdeteksi
   - **Mencurigakan** (10) — lema mengandung angka/simbol
   - **Kosong** (2) — definisi kosong
   - **Conf. rendah** (1.146) — entri memuat kata dengan confidence Tesseract < 50
   - **Belum dicek** / **Semua**
2. Pilih entri → kanan menampilkan scan halaman (klik "zoom 100%" untuk resolusi penuh),
   di kiri form: lemma, homonim, kelas kata, varian, teks definisi, catatan.
   Konteks lema sebelum/sesudah dan baris OCR mentah + sublema ikut tampil.
3. Tombol:
   - **Simpan & Lanjut** (Ctrl+Enter) — simpan perubahan field (status `fixed`) lalu ke entri berikutnya yang belum selesai
   - **Tandai OK & Lanjut** — tanpa perubahan (status `ok`)
   - **Lewati** — status `skip` (tidak dihitung selesai di tab "Belum dicek")
   - **Hapus status** — batalkan status entri ini
   - Navigasi ◀ ▶ (Alt+← / Alt+→)
4. Koreksi langsung tersimpan ke `data/corrections.json` lewat POST tiap klik —
   aman bila browser ditutup; progress tersimpan.
5. Setelah selesai sesi, tombol **Terapkan ke entries.json** (atau manual
   `python scripts/apply_corrections.py`) menulis koreksi ke `data/entries.json`:
   field `lemma/homonym/pos/alternates/text` diperbarui, `senses` dihitung ulang
   dari `text`, lalu antrean dibangun ulang (entri yang sudah beres hilang dari antrean).

## Berkas

| Berkas | Isi |
|---|---|
| `scripts/proofserve.py` | server HTTP lokal (render halaman PDF on-demand ke `data/scan_cache/`) |
| `scripts/build_proof_queue.py` | bangun `data/proof_queue.json` dari `entries.json` + `lowconf.csv` |
| `scripts/apply_corrections.py` | terapkan `data/corrections.json` ke `data/entries.json` |
| `proofreader/index.html`, `app.js`, `style.css` | antarmuka (tanpa build step / dependensi) |
| `data/proof_queue.json` | antrean + flag per entri |
| `data/corrections.json` | dibuat saat koreksi pertama disimpan |
| `data/scan_cache/` | cache PNG halaman (boleh dihapus, dibuat ulang otomatis) |

## Endpoint server

| Metode | Path | Fungsi |
|---|---|---|
| GET | `/` | UI proofreader |
| GET | `/api/entries.json` | seluruh entri |
| GET | `/api/proof_queue.json` | antrean + counts |
| GET | `/api/corrections.json` | koreksi tersimpan |
| POST | `/api/corrections.json` | merge koreksi by id (`{id: rec}`; `null` = hapus) |
| GET | `/api/page/<pdf>.png` | render halaman PDF (150 dpi, di-cache) |
| POST | `/api/apply` | jalankan `apply_corrections.apply()` |

## Catatan

- `data/scan_cache/` dan `data/corrections.json` sebaiknya masuk `.gitignore`
  saat repo dibuat nanti.
- Entri yang sudah berstatus selesai tetap bisa dilihat dengan mematikan centang
  "sembunyikan yang sudah OK".
- Halaman PDF 284 (cetak ±246) pindaian hitam total — tidak ada entri, perlu
  sumber lain bila mau dilengkapi.
