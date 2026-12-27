"""OCR seluruh halaman kamus (PDF) -> JSON per halaman + teks mentah.

Pipeline per halaman:
  1. Render PDF 300 dpi grayscale (PyMuPDF)
  2. Buang band header/footer (crop vertikal 6.5% - 94.5%)
  3. Deteksi gutter dua kolom (lebar run kosong terpanjang di sekitar tengah)
  4. OCR tiap kolom dengan Tesseract (ind+eng, --psm 6), output TSV
  5. Simpan: teks baris + daftar kata dengan confidence + nomor halaman cetak

Pemakaian:
  python scripts/ocr_pages.py --start 38 --end 526 --workers 6
"""
import argparse
import csv
import io
import json
import multiprocessing as mp
import os
import re
import subprocess
import sys
import time

import numpy as np
from PIL import Image

TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA = os.path.join(os.environ.get("TMPDIR", os.environ.get("TEMP", ".")), "ngapak", "tessdata")
PDF_NAME = "Kamus_Bahasa_Jawa_Banyumasan-Indonesia.pdf"

TOP_FRAC = 0.105
BOT_FRAC = 0.925


def find_gutter(arr):
    """Cari x tengah gutter dari citra grayscale (h, w)."""
    h, w = arr.shape
    band = arr[int(h * 0.08):int(h * 0.92), :]
    ink = (band < 128).sum(axis=0)
    c0, c1 = int(w * 0.42), int(w * 0.58)
    mid = ink[c0:c1]
    thresh = max(2, int(0.004 * h))
    xs = np.where(mid <= thresh)[0] + c0
    if len(xs) == 0:
        return int(w // 2)
    runs = []
    start = prev = xs[0]
    for x in xs[1:]:
        if x == prev + 1:
            prev = x
        else:
            runs.append((start, prev))
            start = prev = x
    runs.append((start, prev))
    runs.sort(key=lambda r: r[1] - r[0], reverse=True)
    return int((runs[0][0] + runs[0][1]) // 2)


def run_tesseract(img_path, outbase, tessdata, psm=6, langs="ind+eng", tess_exe=TESSERACT):
    cmd = [tess_exe, img_path, outbase, "--tessdata-dir", tessdata,
           "-l", langs, "--psm", str(psm), "-c", "tessedit_create_tsv=1"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    with open(outbase + ".tsv", encoding="utf-8", errors="replace") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    lines = {}
    words = []
    for r in rows:
        txt = (r.get("text") or "").strip()
        if not txt:
            continue
        try:
            conf = float(r.get("conf", -1))
        except ValueError:
            conf = -1
        key = (int(r.get("block_num", 0)), int(r.get("par_num", 0)), int(r.get("line_num", 0)))
        lines.setdefault(key, []).append(txt)
        words.append({"t": txt, "c": round(conf, 1), "l": int(r.get("left", 0)),
                      "t_": int(r.get("top", 0)), "w": int(r.get("width", 0)),
                      "h": int(r.get("height", 0))})
    text = "\n".join(" ".join(v) for _, v in sorted(lines.items()))
    return text, words


def ocr_footer_number(doc_page, tmpdir, tessdata, tess_exe=TESSERACT):
    """Baca nomor halaman cetak dari band bawah halaman."""
    import pymupdf
    r = doc_page.rect
    found = []
    for side, (x0, x1) in (("L", (0.0, 0.30)), ("R", (0.70, 1.0))):
        clip = pymupdf.Rect(r.x0 + r.width * x0, r.y0 + r.height * 0.925,
                            r.x0 + r.width * x1, r.y0 + r.height * 0.99)
        pix = doc_page.get_pixmap(dpi=300, clip=clip, colorspace=pymupdf.csRGB)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
        p = os.path.join(tmpdir, f"foot_{side}_{os.getpid()}.png")
        img.save(p)
        try:
            out = subprocess.run([tess_exe, p, "stdout", "--tessdata-dir", tessdata,
                                  "-l", "eng", "--psm", "7"], capture_output=True, text=True,
                                 timeout=60).stdout.strip()
        except Exception:
            out = ""
        if side == "R":
            m = re.search(r"(?:\||\[|\(|!)\s*(\d{1,3})", out)
        else:
            m = re.search(r"(\d{1,3})\s*(?:\||\]|\)|!)", out)
        if m:
            val = int(m.group(1))
            if 1 <= val <= 500:
                found.append(val)
    return found[0] if found else None


def process_page(task):
    pdf_page, pdf_path, out_dir, tmp_dir, tessdata, tess_exe = task
    import pymupdf

    t0 = time.time()
    rotated = False
    mean_conf = 0
    with pymupdf.open(pdf_path) as doc:
        page = doc[pdf_page - 1]
        r = page.rect
        pix = page.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
        w, h = pix.width, pix.height
        gutter = find_gutter(arr)
        top, bot = int(h * TOP_FRAC), int(h * BOT_FRAC)
        im = Image.fromarray(arr)
        # kolom: sedikit overlap keluar supaya huruf tepi tidak terpotong
        left = im.crop((int(w * 0.030), top, gutter + 4, bot))
        right = im.crop((max(gutter - 4, 0), top, int(w * 0.970), bot))
        stamp = str(os.getpid())
        lp = os.path.join(tmp_dir, f"{pdf_page}_L_{stamp}.png")
        rp = os.path.join(tmp_dir, f"{pdf_page}_R_{stamp}.png")
        left.save(lp)
        right.save(rp)
        lt, lw = run_tesseract(lp, lp[:-4], tessdata, tess_exe=tess_exe)
        rt, rw = run_tesseract(rp, rp[:-4], tessdata, tess_exe=tess_exe)
        # deteksi halaman terbalik 180°: jika rata-rata confidence rendah, coba rotasi 180
        confs = [w["c"] for w in lw + rw if w.get("c", -1) >= 0]
        mean_conf = sum(confs) / len(confs) if confs else 0
        if mean_conf < 65:
            left.rotate(180).save(lp)
            right.rotate(180).save(rp)
            lt2, lw2 = run_tesseract(lp, lp[:-4], tessdata, tess_exe=tess_exe)
            rt2, rw2 = run_tesseract(rp, rp[:-4], tessdata, tess_exe=tess_exe)
            confs2 = [w["c"] for w in lw2 + rw2 if w.get("c", -1) >= 0]
            mean2 = sum(confs2) / len(confs2) if confs2 else 0
            if mean2 > mean_conf + 5:
                lt, rt, lw, rw = lt2, rt2, lw2, rw2
                mean_conf = mean2
                rotated = True
        for p in (lp, rp, lp[:-4] + ".tsv", rp[:-4] + ".tsv"):
            try:
                os.remove(p)
            except OSError:
                pass
        printed = ocr_footer_number(page, tmp_dir, tessdata, tess_exe)

    rec = {
        "pdf_page": pdf_page,
        "printed_page": printed,
        "rotated": rotated,
        "mean_conf": round(mean_conf, 1),
        "gutter": gutter,
        "width": w,
        "height": h,
        "left": lt,
        "right": rt,
        "left_words": lw,
        "right_words": rw,
        "seconds": round(time.time() - t0, 2),
    }
    out_path = os.path.join(out_dir, "pages", f"{pdf_page:03d}.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return pdf_page, rec["seconds"], w, h, printed, lt, rt


def worker_init():
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=PDF_NAME)
    ap.add_argument("--out", default="data/ocr")
    ap.add_argument("--start", type=int, default=38)
    ap.add_argument("--end", type=int, default=526)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tessdata", default=TESSDATA)
    ap.add_argument("--tesseract", default=TESSERACT)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    pdf_path = os.path.abspath(args.pdf)
    out_dir = os.path.abspath(args.out)
    os.makedirs(os.path.join(out_dir, "pages"), exist_ok=True)
    tmp_dir = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp_dir, exist_ok=True)

    pages = list(range(args.start, args.end + 1))
    if args.resume:
        pages = [p for p in pages if not os.path.exists(os.path.join(out_dir, "pages", f"{p:03d}.json"))]

    tasks = [(p, pdf_path, out_dir, tmp_dir, args.tessdata, args.tesseract) for p in pages]
    t_start = time.time()
    done = 0
    total = len(tasks)
    with open(os.path.join(out_dir, "progress.log"), "a", encoding="utf-8") as log:
        log.write(f"START {time.strftime('%H:%M:%S')} pages={total} workers={args.workers}\n")
    ctx = mp.get_context("spawn")
    with ctx.Pool(args.workers) as pool:
        for res in pool.imap_unordered(process_page, tasks, chunksize=1):
            done += 1
            if done % 5 == 0 or done == total:
                el = time.time() - t_start
                eta = el / done * (total - done)
                msg = f"{done}/{total} pages, {el:.0f}s elapsed, ETA {eta:.0f}s"
                print(msg, flush=True)
                with open(os.path.join(out_dir, "progress.log"), "a", encoding="utf-8") as log:
                    log.write(msg + "\n")
    print(f"DONE in {time.time()-t_start:.0f}s", flush=True)


if __name__ == "__main__":
    main()
