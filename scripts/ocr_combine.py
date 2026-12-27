"""Gabungkan hasil OCR per halaman menjadi teks penuh, daftar kata berkeyakinan rendah, dan statistik."""
import json
import os
import statistics
from collections import Counter

OUT = "data/ocr"
PAGES = os.path.join(OUT, "pages")


def main():
    files = sorted(os.listdir(PAGES))
    full = []
    low = []
    stats = {"pages": 0, "chars": 0, "words": 0, "median_conf": None,
             "low50": 0, "low70": 0, "missing_printed": [], "gutter_outliers": [],
             "short_pages": [], "dupe_printed": {}, "printed_map": {}}
    confs = []
    printed_seen = Counter()
    for fn in files:
        with open(os.path.join(PAGES, fn), encoding="utf-8") as f:
            d = json.load(f)
        stats["pages"] += 1
        pdf = d["pdf_page"]
        pr = d.get("printed_page")
        if pr is None:
            stats["missing_printed"].append(pdf)
        else:
            printed_seen[pr] += 1
            stats["printed_map"][str(pdf)] = pr
        g = d["gutter"] / d["width"] if d.get("width") else 0
        if not (0.40 <= g <= 0.60):
            stats["gutter_outliers"].append({"pdf": pdf, "gutter_frac": round(g, 3)})
        text = d["left"] + "\n" + d["right"]
        stats["chars"] += len(d["left"]) + len(d["right"])
        if len(d["left"]) + len(d["right"]) < 300:
            stats["short_pages"].append({"pdf": pdf, "chars": len(d["left"]) + len(d["right"]), "printed": pr})
        for col, ws in (("L", d.get("left_words", [])), ("R", d.get("right_words", []))):
            for w in ws:
                c = w.get("c", -1)
                if c >= 0:
                    confs.append(c)
                    stats["words"] += 1
                    if c < 50:
                        stats["low50"] += 1
                    if c < 70:
                        stats["low70"] += 1
                    if c < 60:
                        low.append({"pdf": pdf, "printed": pr, "col": col, "word": w["t"], "conf": c,
                                    "x": w["l"], "y": w["t_"]})
        full.append(f"===== PDF {pdf} | cetak {pr if pr is not None else '?'} =====\n{d['left']}\n--- kolom kanan ---\n{d['right']}\n")
    with open(os.path.join(OUT, "full.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(full))
    import csv
    with open(os.path.join(OUT, "lowconf.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["pdf", "printed", "col", "word", "conf", "x", "y"])
        wr.writeheader()
        wr.writerows(low)
    if confs:
        stats["median_conf"] = round(statistics.median(confs), 1)
        stats["mean_conf"] = round(statistics.mean(confs), 1)
    stats["dupe_printed"] = {str(k): v for k, v in printed_seen.items() if v > 1}
    with open(os.path.join(OUT, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k not in ("printed_map", "gutter_outliers")}, ensure_ascii=False)[:1500])
    print("gutter_outliers", len(stats["gutter_outliers"]), stats["gutter_outliers"][:10])
    print("short_pages", len(stats["short_pages"]), stats["short_pages"][:10])
    print("dupe_printed", list(stats["dupe_printed"].items())[:10])


if __name__ == "__main__":
    main()
