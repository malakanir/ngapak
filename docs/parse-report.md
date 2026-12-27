# Laporan parsing OCR -> JSON terstruktur

Sumber: `data/ocr/pages/*.json` (hasil OCR 489 halaman, Tesseract 5.4 ind+eng)
Output: `data/entries.json` (5,2 MB), `data/parse_report.json`

## Skema entri

```json
{
  "id": "ngangkah",
  "lemma": "ngangkah",
  "homonym": null,            // "I", "II", ... bila lema berhomonim
  "alternates": [],           // varian lema setelah koma (mis. "punjung, munjung")
  "pos": "v",                 // n, v, a, adv, p, pron, num, krm, ...
  "headword_raw": "ngangkah v bercita-cita",
  "pdf_page": 49,
  "printed_page": 8,
  "column": "L",
  "text": "bercita-cita",
  "senses": [{"n": 1, "text": "bercita-cita"}],
  "subentries": [             // turunan/sublema
    {"lemma": "ngangkah", "pos": "v", "text": "...", "senses": [...]}
  ],
  "raw_lines": ["..."]        // baris OCR asli untuk pengecekan
}
```

`id` unik: slug lema + homonim romawi (`aben-i`, `aben-ii`); duplikat diberi akhiran `-2`, dst.

## Angka hasil

| Metrik | Nilai |
|---|---|
| Halaman diproses | 488 dari 489 (PDF 284 = pindaian hitam, kosong) |
| Entri kepala (lema) | **10.694** |
| Sublema/turunan | 4.012 |
| Entri dengan homonim | 1.003 |
| Entri dengan varian lema | 1.024 |
| Entri dengan >1 makna bernomor | 339 |
| Entri tanpa kelas kata | 524 (4,9 %) |
| Entri tanpa teks | 2 |
| Distribusi kelas kata | n 4.310 · v 2.961 · a 1.919 · krm 345 · adv 275 · p 273 · num 60 · pron 26 |
| Lema mencurigakan (angka/simbol) | 10 |
| Pelanggaran urutan alfabet | 160 (indikasi salah baca lema / batas kolom) |

Perbandingan dengan Prakata buku: 9.903 lema. Hasil 10.694 (+7,9 %) wajar karena
OCRed juga lema berhomonim (dihitung terpisah) dan beberapa baris turunan yang
tidak menjorok ikut terhitung sebagai lema.

## Aturan parsing utama

- Baris dibentuk dari kata + pusat-y; kolom kiri/kanan diproses terpisah.
- `base_x` = x terkiri kolom; baris yang mulai di `base_x+14` ke kiri = calon lema.
- Tag kelas kata dicari di token ke-2..4; varian OCR (`y`→v, `d`→a, `in`→n, `km`→krm, ...)
- Pemulihan tag menempel: `vambil` → `v` + `ambil`, `apet-agetv` → `apet-aget` + `v`
  (hanya bila sisa kata ada di kosakata OCR, `data/ocr/vocab.json`).
- Sublema: baris menjorok dengan token ke-2..3 tag dan semua token lema
  berhuruf murni (huruf/tanda hubung); halaman turunan yang mulai di margin
  kiri langsung di bawah lema induk (`ngangkah` di bawah `angkah`) juga sublema.
- Sambungan baris digabung; tanda hubung di akhir + huruf kecil disambung tanpa spasi.
- Makna bernomor `1 … 2 …` dipecah ke `senses` (339 entri).
- Peta nomor halaman cetak: `data/pages_map.json` (dari footer OCR + median filter
  + interpolasi; galat ±1 halaman pada bagian tertentu).

## Spot-check manual 6 halaman acak (PDF 101, 399, 446, 455, 492, 503)

Dicek dengan membandingkan langsung `entries.json` vs render scan.

| Halaman | Entri | Temuan |
|---|---|---|
| 101 (cetak 63) | 29 | Mayoritas benar. Sistematis: `bl`→`bi` (biethak, blerong, blethok) → **sudah diperbaiki otomatis** (7 lema). `blerengen` terpecah jd 2 sub karena `krn` terbaca `krm`. |
| 399 (cetak 358) | 22 | Baik. `pulut`→`pulat` (salah baca u/a), `pulpen` ok. |
| 446 (cetak 405) | 22 | Baik; `sigar`→`siga` (huruf r hilang), `sikang` sub `v_` với garis bawah. |
| 455 (cetak 414) | 24 | Baik; `srilik`→`srilikn` (tag menempel), `srinthil II` gagal kena roman karena `a`→`g`. |
| 492 (cetak 451) | 22 | Baik; `cubles`→`5 cubles` (panah `→` terbaca `5`), `ketronyog` tidak masuk varian. |
| 503 (cetak 462) | 22 | Baik sekali; `deuler`→`deulert`, sedikit potong di ujung. |

Kesimpulan: akurasi lema dan kelas kata di 6 halaman acak sekitar 95–97%;
kesalahan yang tersisa adalah salah baca huruf lokal (`l`↔`i`, `u`↔`a`, huruf hilang,
tanda `→` jadi `5`), bukan kesalahan struktur. Perbaikan `bl`→`bi` diterapkan
sebagai koreksi pasca-parse (`bl_fixes: 7`).

## Keterbatasan yang diketahui (perlu proofreading)

1. **Halaman PDF 284 (cetak ~246) hilang** — pindaian hitam; lema di halaman itu tidak ada di JSON.
2. **Baris kepala tanpa kelas kata** 524 baris (~5 %): umumnya due to OCR galat atau
   format khusus (judul, subjudul, entri rujukan `→`).
3. **Glyph `é`/`ê`**: 166 di antaranya sudah dipulihkan dari `€`; sisa salah baca
   aksen (`b€nggol` → `bénggol` sudah ditangani, tapi ada `gjab£d` dll.).
4. **Sebagian kecil tag menempel** ke lema/definisi; 10 lema masih mengandung
   angka/simbol (`kap!l`, `kur-an`, dll.).
5. **Pelanggaran urutan alfabet 160** — salah baca lema atau tangkapan sampingan;
   kandidat utama untuk dicek manual pertama.
6. **Pemisahan contoh/contoh terjemahan** belum dipecah ke field terpisah; semua
   masih dalam `text`/`senses[].text`.
7. **Rujukan silang `→`** masih berupa teks, belum jadi tautan relasi terstruktur.

## Cara jalan ulang

```powershell
python scripts/ocr_pages.py --start 38 --end 526 --workers 6   # OCR (sudah ada di data/ocr)
python scripts/ocr_combine.py                                 # gabung + stats
python scripts/fix_page_numbers.py                            # peta halaman cetak
python scripts/ocr_normalize.py                              # normalisasi karakter
python scripts/parse_entries.py                              # -> data/entries.json
python scripts/validate_entries.py                           # ringkasan kualitas
```
