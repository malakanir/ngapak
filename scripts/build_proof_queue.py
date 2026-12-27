"""Bangun antrean proofreading untuk aplikasi proofreader lokal.

Input : data/entries.json, data/ocr/lowconf.csv
Output: data/proof_queue.json

Setiap entri diberi daftar `flags` (satu atau lebih):
  alpha      - melanggar urutan alfabet (kemungkinan salah baca lema)
  nopos      - kelas kata tidak terdeteksi
  suspicious - lema mengandung angka/simbol aneh
  lowconf    - entri memuat kata dengan confidence Tesseract < 50
  empty      - teks definisi kosong
"""
import csv
import json
import re

entries = json.load(open("data/entries.json", encoding="utf-8"))

# --- 1. alpha violation: sama dengan pengecekan di parse_entries.py
alpha_idx = set()
prev = ""
for i, e in enumerate(entries):
    key = (e["lemma"] or "").lower().lstrip("-")
    if key and prev and key < prev and not key.startswith(prev[:1]):
        alpha_idx.add(i)
    if key:
        prev = key

# --- 2. lowconf: kata confidence < 50 per (pdf, kolom) -> entri yang memuatnya
low_tokens = {}
with open("data/ocr/lowconf.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        try:
            conf = float(row["conf"])
        except (TypeError, ValueError):
            continue
        if conf >= 50:
            continue
        w = (row["word"] or "").strip().lower()
        if not w or len(w) < 2:
            continue
        key = (int(row["pdf"]), row["col"])
        low_tokens.setdefault(key, set()).add(w)

# peta (pdf, col) -> [indeks entri]
by_page_col = {}
for i, e in enumerate(entries):
    by_page_col.setdefault((e["pdf_page"], e["column"]), []).append(i)


def entry_text(e):
    parts = [e.get("headword_raw", ""), e.get("text", "")]
    for s in e.get("subentries", []):
        parts.append(s.get("lemma", "") + " " + s.get("text", ""))
    return " ".join(parts).lower()


for (pdf, col), toks in low_tokens.items():
    for i in by_page_col.get((pdf, col), []):
        txt = entry_text(entries[i])
        if any(t in txt for t in toks):
            entries[i].setdefault("flags", []).append("lowconf")

# --- 3. flag lainnya
for i, e in enumerate(entries):
    flags = e.pop("flags", [])
    if i in alpha_idx:
        flags.append("alpha")
    if e.get("pos") is None:
        flags.append("nopos")
    lemma = e.get("lemma") or ""
    if re.search(r"[0-9]", lemma) or re.search(r"[^A-Za-zéêÉÊ\-\s,]", lemma):
        flags.append("suspicious")
    if not (e.get("text") or "").strip():
        flags.append("empty")
    e["_flags"] = sorted(set(flags))

# --- ringkasan per flag
from collections import Counter, defaultdict

counts = Counter()
for e in entries:
    for f in e["_flags"]:
        if f:
            counts[f] += 1

order = {"alpha": 0, "suspicious": 1, "nopos": 2, "empty": 3, "lowconf": 4}
queue = []
for idx, e in enumerate(entries):
    if not e["_flags"]:
        continue
    queue.append({
        "idx": idx,
        "id": e["id"],
        "flags": e["_flags"],
        "pdf_page": e["pdf_page"],
        "printed_page": e.get("printed_page"),
        "column": e["column"],
        "prev_lemma": entries[idx - 1]["lemma"] if idx > 0 else None,
        "next_lemma": entries[idx + 1]["lemma"] if idx + 1 < len(entries) else None,
    })

out = {
    "generated_from": "data/entries.json",
    "counts": dict(counts),
    "entries": queue,
    "missing_pdf_pages": [284],
}
json.dump(out, open("data/proof_queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("queued", len(queue), "of", len(entries), "entries;", dict(counts))
