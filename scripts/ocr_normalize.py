"""Normalisasi ringan hasil OCR (tanpa mengubah data mentah di pages/*.json).

Aturan:
  - '»' di antara kata -> '→' (rujukan silang)
  - '€' yang menempel pada huruf -> 'é' (mis. aj€ni -> ajéni, kiy€ -> kiyé)
  - '©' yang berdiri sendiri dihapus (noise tanda baca)
  - '§' dibiarkan dan ditandai (bisa jadi '~' atau pembatas)
Output: data/ocr/normalized.txt + data/ocr/normalize_report.json
"""
import json
import re

SRC = "data/ocr/full.txt"
DST = "data/ocr/normalized.txt"


def normalize(text: str):
    report = {"arrow": 0, "e_acute": 0, "copyright_noise": 0, "section_marked": 0}
    def arrow(m):
        report["arrow"] += 1
        return " → "
    text = re.sub(r"\s*»\s*", arrow, text)
    def euro(m):
        report["e_acute"] += 1
        return m.group(1) + "é" + m.group(2)
    def euro_after(m):
        report["e_acute"] += 1
        return "é"
    text = re.sub(r"(?<=[A-Za-zÀ-ÿ])€", euro_after, text)
    text = re.sub(r"€(?=[A-Za-zÀ-ÿ])", euro_after, text)
    # standalone © noise
    text = re.sub(r"\s+©\s+", " ", text)
    text = re.sub(r"©", "", text)
    report["section_marked"] = text.count("§")
    return text, report


def main():
    text = open(SRC, encoding="utf-8").read()
    out, report = normalize(text)
    open(DST, "w", encoding="utf-8").write(out)
    json.dump(report, open("data/ocr/normalize_report.json", "w", encoding="utf-8"), indent=1)
    print(report)


if __name__ == "__main__":
    main()
