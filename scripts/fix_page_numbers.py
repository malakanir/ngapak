"""Bangun peta PDF page -> halaman cetak yang robust.

Footer OCR (data/ocr/stats.json printed_map) memberi offset `pdf - cetak`
di sekitar 37-41 dan hanya boleh naik (halaman sisipan). Algoritme:
  1. hitung kandidat offset tiap halaman (abaikan yang di luar 34..44)
  2. median filter jendela 9 halaman untuk meredam salah baca nomor
  3. paksa monoton naik (running max) lalu bulatkan
  4. isi halaman tanpa data dengan interpolasi/urutan
Output: data/pages_map.json
"""
import json
import statistics

stats = json.load(open("data/ocr/stats.json", encoding="utf-8"))
raw = {int(k): v for k, v in stats["printed_map"].items()}
PDF_MIN, PDF_MAX = 38, 526

cand = {}
for pdf, pr in raw.items():
    if pr is None:
        continue
    o = pdf - pr
    if 34 <= o <= 44:
        cand[pdf] = o

pages = list(range(PDF_MIN, PDF_MAX + 1))
smooth = {}
for i, pdf in enumerate(pages):
    window = [cand[p] for p in pages[max(0, i - 4): i + 5] if p in cand]
    if window:
        smooth[pdf] = statistics.median(window)

# running max (offset hanya naik), dibulatkan
offset = None
final = {}
for pdf in pages:
    if pdf in smooth:
        val = round(smooth[pdf])
        if offset is None:
            offset = val
        elif val > offset:
            offset = val
    if offset is not None:
        final[pdf] = pdf - offset

# awal dokumen: sebelum titik pertama yang diketahui
first = min(final)
for p in range(PDF_MIN, first):
    final[p] = final[first] - (first - p)

# isi lubang: interpolasi linear; di ujung ekstrapolasi linear
known = sorted(final.items())
for pdf in pages:
    if pdf in final:
        continue
    prev_pt = max([k for k in known if k[0] < pdf], default=None)
    next_pt = min([k for k in known if k[0] > pdf], default=None)
    if prev_pt and next_pt:
        p0, n0 = prev_pt
        p1, n1 = next_pt
        final[pdf] = round(n0 + (n1 - n0) * (pdf - p0) / (p1 - p0))
    elif prev_pt:
        final[pdf] = prev_pt[1] + (pdf - prev_pt[0])
    else:
        final[pdf] = next_pt[1] - (next_pt[0] - pdf)

# biarkan duplikat (di buku ada halaman pindaian ganda/tertukar); cukup tidak menurun
order = sorted(final)
for i in range(1, len(order)):
    if final[order[i]] < final[order[i - 1]]:
        final[order[i]] = final[order[i - 1]]

json.dump({str(k): v for k, v in final.items()}, open("data/pages_map.json", "w"), indent=0)
print("first 12", [(p, final[p]) for p in range(38, 50)])
print("around 283-292", [(p, final[p]) for p in range(283, 293)])
print("last", [(p, final[p]) for p in range(520, 527)])
print("total pages", len(final), "last printed", final[PDF_MAX])
