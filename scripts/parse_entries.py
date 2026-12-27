"""Parse hasil OCR kamus menjadi JSON terstruktur.

Input : data/ocr/pages/NNN.json (kata + koordinat + confidence)
Output: data/entries.json, data/parse_report.json

Struktur per entri:
  id, lemma, homonym, alternates, pos, headword, pdf_page, printed_page, column,
  text (definisi mentah setelah tag kelas kata), senses (list),
  subentries (turunan langsung / sublema), raw_lines (baris asli)

Strategi:
  - Baris dikelompokkan dari kata berdasarkan pusat-y.
  - base_x = indentasi kiri kolom; baris yang mulai <= base_x+14 = lema kepala.
  - Baris menjorok yang token keduanya tag kelas kata = sublema.
  - Baris lain = sambungan (wrap) dari item sebelumnya.
  - Dehyphenation: baris berakhir '-' + awalan huruf kecil disambung.
  - Kelas kata dinormalkan dari daftar singkatan buku + varian OCR umum.
"""
import json
import os
import re
import statistics
import sys

PAGES_DIR = "data/ocr/pages"
OUT_ENTRIES = "data/entries.json"
OUT_REPORT = "data/parse_report.json"

# Singkatan kelas kata (lihat "Petunjuk Pemakaian Kamus"):
TAGS = {"n", "v", "a", "adv", "p", "pron", "num", "konj", "ket", "ew",
        "krm", "pb", "pt", "akr", "ark", "kn", "sn"}
# Varian OCR yang sering muncul untuk tag
TAG_VARIANTS = {
    "y": "v", "vy": "v", "ov": "v", "vv": "v", "uv": "v", "fv": "v",
    "d": "a", "ad": "a", "aa": "a", "ia": "a",
    "in": "n", "il": "n", "ll": "n", "nn": "n", "mn": "n", "rn": "n",
    "nr": "n", "nm": "num", "nm": "num",
    "krm": "krm", "km": "krm", "arm": "krm",
    "ady": "adv", "adv": "adv", "av": "adv", "ady": "adv",
    "pron": "pron", "prn": "pron", "pren": "pron",
    "akr": "akr", "ark": "ark",
    "a@": "a", "p": "p", "f": "p",
}
ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x",
         "ll", "ill", "li", "il", "1l", "11", "111"}
ROMAN_NORM = {"i": "I", "ii": "II", "iii": "III", "iv": "IV", "ll": "II",
              "ill": "III", "li": "II", "il": "II", "1l": "II",
              "11": "II", "111": "III", "iii": "III"}


def norm_tag(tok):
    t = tok.lower().strip(".,;:()[]{}<>|~-")
    if t in TAGS:
        return t
    if t in TAG_VARIANTS:
        return TAG_VARIANTS[t]
    return None


def is_word_start(tok):
    return bool(tok) and tok[0].isalpha()


def lines_of(words):
    ws = sorted(words, key=lambda w: (w["l"], w["t_"]))
    lines = []  # [center, [words]]
    for w in ws:
        c = w["t_"] + w["h"] / 2
        best = None
        for ln in lines:
            tol = max(10, 0.45 * w["h"])
            if abs(c - ln[0]) <= tol and (best is None or abs(c - ln[0]) < abs(c - best[0])):
                best = ln
        if best is None:
            lines.append([c, [w]])
        else:
            best[1].append(w)
            best[0] = statistics.mean(x["t_"] + x["h"] / 2 for x in best[1])
    for ln in lines:
        ln[1].sort(key=lambda w: w["l"])
    lines.sort(key=lambda ln: ln[0])
    return [(ln[0], [w["t"] for w in ln[1]], ln[1]) for ln in lines]


def estimate_base(lines):
    """Posisi x paling kiri teks kolom (lema kepala ada di sini)."""
    xs = sorted(l[2][0]["l"] for l in lines
                if l[2] and len(l[2]) > 1 and is_word_start(l[2][0]["t"])
                and l[2][0]["l"] > 5)
    return xs[0] if xs else 0


def join_text(parts):
    """Gabungkan potongan baris: hyphen di akhir + huruf kecil = sambung tanpa spasi."""
    out = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if not out:
            out = p
        elif out.endswith("-") and p[:1].isalpha() and p[:1].islower():
            out = out[:-1] + p
        else:
            out = out + " " + p
    return re.sub(r"\s+", " ", out).strip()


def clean_text(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("»", "→").replace("€", "é")
    return s


def parse_lemma_tokens(tokens):
    """tokens = kata sebelum tag POS. Kembalikan (lemma, homonym, alternates, leading_num)."""
    hom = None
    alt = []
    lead_num = None
    lemma_parts = []
    for i, raw in enumerate(tokens):
        t = raw.strip(".,;:")
        trailing_comma = raw.endswith(",")
        low = t.lower()
        if low in ROMAN or t in ROMAN:
            if hom is None:
                hom = ROMAN_NORM.get(low, t.upper())
            continue
        if re.fullmatch(r"\d{1,2}", t):
            if i == len(tokens) - 1 or len(tokens) == 1:
                lead_num = int(t)
            else:
                lead_num = int(t)
            continue
        if not t:
            continue
        lemma_parts.append(t)
        if trailing_comma and i < len(tokens) - 1:
            pass
    if not lemma_parts:
        return None, hom, alt, lead_num
    # pisahkan alternatif setelah koma
    lemma = lemma_parts[0]
    # pulihkan angka yang menempel di ekor lema: 'adon1' -> lemma 'adon', lead 1
    m = re.fullmatch(r"([A-Za-zÀ-ÿ€]+)([12])", lemma)
    if m and lead_num is None:
        lemma = m.group(1)
        lead_num = int(m.group(2))
    lemma = clean_text(lemma).replace("€", "é").strip(",")
    # 'abur,' 'mabur' -> alternates: lemma_parts[0] tanpa koma sudah; sisanya alternatif
    alts = [clean_text(a).replace("€", "é").strip(",") for a in lemma_parts[1:]]
    return lemma, hom, alts, lead_num


def parse_tagged(tokens):
    """Cari (idx_tag, tag_norm) pertama dari token 1..4; None jika tidak ada."""
    for i in range(1, min(5, len(tokens))):
        tg = norm_tag(tokens[i])
        if tg:
            return i, tg
    return None, None


def parse_head_line(tokens):
    idx, tag = parse_tagged(tokens)
    glued = False
    if idx is None:
        # coba pulihkan tag yang menempel pada kata berikutnya: 'alap vambil' -> 'alap', 'v', 'ambil'
        split = try_glue_split(tokens)
        if split is not None:
            tokens = split
            idx, tag = parse_tagged(tokens)
    if idx is None:
        split = try_suffix_tag(tokens)
        if split is not None:
            tokens = split
            idx, tag = parse_tagged(tokens)
    if idx is None:
        idx = 1
        tag = None
    lemma, hom, alts, lead = parse_lemma_tokens(tokens[:idx])
    rest = " ".join(tokens[idx + 1:]) if tag else " ".join(tokens[idx:])
    return {"lemma": lemma, "homonym": hom, "alternates": alts, "pos": tag,
            "leading_num": lead, "rest": rest}


GLUE_SUFFIX = ("adv", "krm", "pron", "num", "konj", "ket", "p", "v", "n", "a")


def build_vocab(pages_dir=PAGES_DIR, min_count=4):
    """Kosakata kata yang sering muncul di OCR (untuk validasi pecahan tag menempel)."""
    cache = os.path.join(os.path.dirname(pages_dir), "vocab.json")
    if os.path.exists(cache):
        return set(json.load(open(cache, encoding="utf-8")))
    freq = {}
    for fn in os.listdir(pages_dir):
        d = json.load(open(os.path.join(pages_dir, fn), encoding="utf-8"))
        for k in ("left_words", "right_words"):
            for w in d.get(k, []):
                for tok in w["t"].lower().strip(".,;:()[]'\"").split("-"):
                    if tok.isalpha() and len(tok) >= 2:
                        freq[tok] = freq.get(tok, 0) + 1
    vocab = sorted(k for k, v in freq.items() if v >= min_count)
    json.dump(vocab, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    return set(vocab)


VOCAB = set()


def try_glue_split(tokens):
    """Deteksi token `tag+awalan` yang menempel (mis. 'vambil', 'pé vjemur').

    Hanya diterima jika sisa katanya dikenal di kosakata dan token asli tidak.
    """
    for i in range(1, min(4, len(tokens))):
        raw = tokens[i]
        low = raw.lower()
        core = low.strip(".,;:()[]")
        if core in VOCAB:
            continue
        for suf in GLUE_SUFFIX:
            if len(core) > len(suf) + 2 and core.startswith(suf):
                rest = raw[len(suf):]
                if rest.strip(".,;:()[]").lower() in VOCAB and any(c.isalpha() for c in rest):
                    return tokens[:i] + [suf, rest] + tokens[i + 1:]
    return None


def try_suffix_tag(tokens):
    """Deteksi tag yang menempel di ekor lema: 'apet-agetv > ogat' -> 'apet-aget', 'v', '> ogat'."""
    if len(tokens) < 2:
        return None
    raw = tokens[1]
    low = raw.lower().strip(".,;:")
    for suf in GLUE_SUFFIX:
        if len(low) > len(suf) + 2 and low.endswith(suf):
            head = raw[:len(raw.rstrip(".,;:")) - len(suf)]
            if head and head[-1].isalpha() and head.lower().strip("-") in VOCAB:
                return [tokens[0] + head, suf] + tokens[2:]
    return None


def valid_lemma_tokens(ts):
    if not ts:
        return False
    for t in ts:
        t = t.rstrip(",")
        if not re.fullmatch(r"[A-Za-zéêÉÊ]+(?:-[A-Za-zéê]+)*", t):
            return False
    return True


def parse_sub_line(tokens):
    idx, tag = parse_tagged(tokens)
    if idx is None or idx > 3:
        return None
    lemma_toks = tokens[:idx]
    if not valid_lemma_tokens(lemma_toks):
        return None
    # buang angka di depan (jarang)
    lead = None
    while lemma_toks and re.fullmatch(r"\d{1,2}", lemma_toks[-1]):
        lead = int(lemma_toks.pop())
    lemma = " ".join(lemma_toks).strip(".,;:")
    lemma = clean_text(lemma).replace("€", "é").strip(",")
    rest = " ".join(tokens[idx + 1:])
    return {"lemma": lemma, "pos": tag, "leading_num": lead, "rest": rest}


def split_senses(text, first_num=None):
    """Pecah definisi bernomor '1 ... 2 ...' jadi daftar sense; fallback satu sense."""
    text = text.strip()
    if not text:
        return []
    # hanya split bila ada penanda angka di awal atau setelah ; / , / . / spasi
    pat = re.compile(r"(?:^|[;:,.\s])\s*([1-9])\s+(?=[A-Za-zé(])")
    marks = [(m.start(1), int(m.group(1))) for m in pat.finditer(text)]
    if not marks:
        return [{"n": first_num or 1, "text": text}]
    senses = []
    # prefix sebelum marker pertama
    if marks[0][0] > 0 and text[:marks[0][0]].strip(" ;:,."):
        senses.append({"n": None, "text": text[:marks[0][0]].strip(" ;:,.")})
    for i, (pos, num) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        senses.append({"n": num, "text": text[pos:end].strip(" ;:,.")})
    return senses


def slugify(s):
    s = s.lower()
    s = s.replace("é", "e").replace("ê", "e")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


DERIV_PREFIXES = ("ng", "m", "n", "ny", "di", "de", "k", "ka", "ke", "sa", "pa", "pi", "dak", "tak", "kok", "mb", "ngl", "ngr", "ngw", "ngs", "ngg", "ndh", "ngh", "nj", "ngên", "kum", "dadi", "di", "sandhi",)


def is_derivative(lemma, base):
    """Apakah `lemma` turunan morfologis langsung dari `base` (mis. ngangkah <- angkah)."""
    if not lemma or not base or lemma == base:
        return False
    a = lemma.lower().lstrip("-")
    b = base.lower().lstrip("-")
    if len(b) < 3 or not a.endswith(b) or len(a) == len(b):
        return False
    prefix = a[: len(a) - len(b)]
    if len(prefix) > 4 or not prefix.isalpha():
        return False
    return any(prefix.startswith(p) for p in DERIV_PREFIXES)


def main():
    global VOCAB
    VOCAB = build_vocab()
    files = sorted(os.listdir(PAGES_DIR))
    page_map = {}
    if os.path.exists("data/pages_map.json"):
        page_map = json.load(open("data/pages_map.json", encoding="utf-8"))
    entries = []
    report = {"pages": 0, "columns": 0, "heads": 0, "subs": 0, "cont_lines": 0,
              "head_without_pos": [], "orphan_lines": 0, "empty_text_heads": [],
              "pos_counts": {}, "pages_no_head": [], "suspect_head_words": [],
              "column_bases": []}
    current = None
    target = None  # ('text', entry) atau ('sub', subdict)
    for fn in files:
        d = json.load(open(os.path.join(PAGES_DIR, fn), encoding="utf-8"))
        report["pages"] += 1
        pdf = d["pdf_page"]
        printed = page_map.get(str(pdf), d.get("printed_page"))
        for column, key in (("L", "left_words"), ("R", "right_words")):
            lines = lines_of(d.get(key, []))
            if not lines:
                continue
            report["columns"] += 1
            base = estimate_base(lines)
            report["column_bases"].append({"pdf": pdf, "col": column, "base": base})
            heads_here = 0
            for center, toks, ws in lines:
                if len(toks) == 0:
                    continue
                x0 = ws[0]["l"]
                joined = " ".join(toks)
                # filter potongan header halaman berlari (mis. "Jawa Banyumasan - Indon")
                # yang tidak punya tag kelas kata dan sering terbaca sebagai lema.
                if (not any(norm_tag(t) for t in toks[1:])) and re.search(
                    r"(Kamus|Rahasa|Bahasa)\b.*\bBanyumasan\b|\bBanyumasan\s*[-\u2013]\s*Indon\b|\bIndon\s*:?\s*tangan\b|\bIndon\s*$",
                    joined, re.I,
                ):
                    continue
                is_head = x0 <= base + 14 and is_word_start(toks[0]) and len(toks) >= 2
                if is_head:
                    # filter judul halaman (baris besar di atas, mis. KAMUS BAHASA ...)
                    if len(toks) <= 3 and toks[0].upper() == toks[0] and len(toks[0]) > 1:
                        # kemungkinan judul, lewati
                        continue
                    parsed = parse_head_line(toks)
                    if parsed["lemma"] is None:
                        report["orphan_lines"] += 1
                        continue
                    if current is not None and is_derivative(parsed["lemma"], current["lemma"]):
                        # baris turunan yang tidak menjorok -> sublema
                        report["subs"] += 1
                        sd = {"lemma": parsed["lemma"], "pos": parsed["pos"], "text": "",
                              "_parts": [clean_text(parsed["rest"])]}
                        if parsed["leading_num"] is not None:
                            sd["_lead"] = parsed["leading_num"]
                        current["subentries"].append(sd)
                        current["raw_lines"].append(" ".join(toks))
                        target = ("sub", sd)
                        continue
                    heads_here += 1
                    report["heads"] += 1
                    current = {
                        "id": None,
                        "lemma": parsed["lemma"],
                        "homonym": parsed["homonym"],
                        "alternates": parsed["alternates"],
                        "pos": parsed["pos"],
                        "headword_raw": " ".join(toks),
                        "pdf_page": pdf,
                        "printed_page": printed,
                        "column": column,
                        "text": "",
                        "senses": [],
                        "subentries": [],
                        "raw_lines": [" ".join(toks)],
                    }
                    if parsed["pos"] is None:
                        report["head_without_pos"].append({"pdf": pdf, "col": column, "line": " ".join(toks)})
                    else:
                        report["pos_counts"][parsed["pos"]] = report["pos_counts"].get(parsed["pos"], 0) + 1
                    current["_parts"] = [clean_text(parsed["rest"])]
                    if parsed["leading_num"] is not None:
                        current["_lead"] = parsed["leading_num"]
                    entries.append(current)
                    target = ("text", current)
                else:
                    # indentasi: sublema atau sambungan
                    sub = None
                    if x0 > base + 14 or not is_word_start(toks[0]):
                        # cek pola sublema: token kedua adalah tag
                        if len(toks) >= 3 and is_word_start(toks[0]):
                            sub = parse_sub_line(toks)
                    elif x0 <= base + 14 and not is_word_start(toks[0]):
                        sub = parse_sub_line(toks)
                    if sub and current is not None:
                        report["subs"] += 1
                        sd = {"lemma": sub["lemma"], "pos": sub["pos"], "text": "",
                              "_parts": [clean_text(sub["rest"])]}
                        if sub["leading_num"] is not None:
                            sd["_lead"] = sub["leading_num"]
                        current["subentries"].append(sd)
                        current["raw_lines"].append(" ".join(toks))
                        target = ("sub", sd)
                    else:
                        report["cont_lines"] += 1
                        if current is None or target is None:
                            report["orphan_lines"] += 1
                            continue
                        target[1]["_parts"].append(clean_text(" ".join(toks)))
                        current["raw_lines"].append(" ".join(toks))
            if heads_here == 0:
                report["pages_no_head"].append({"pdf": pdf, "col": column})
    # finalisasi
    for e in entries:
        e["text"] = join_text(e.pop("_parts"))
        lead = e.pop("_lead", None)
        e["senses"] = split_senses(e["text"], lead)
        for s in e["subentries"]:
            s["text"] = join_text(s.pop("_parts"))
            sl = s.pop("_lead", None)
            s["senses"] = split_senses(s["text"], sl)
        e["text"] = clean_text(e["text"])
    # koreksi sistematis OCR: 'bl' sering terbaca 'bi' (mis. biethak -> blethak)
    fixed_bl = 0
    for i, e in enumerate(entries):
        lm = e["lemma"] or ""
        if re.match(r"^bi[a-zéê]", lm):
            prev = (entries[i - 1]["lemma"] or "").lower() if i > 0 else ""
            nxt = (entries[i + 1]["lemma"] or "").lower() if i + 1 < len(entries) else ""
            if prev.startswith("bl") and nxt.startswith("bl"):
                e["lemma"] = "bl" + lm[2:]
                fixed_bl += 1
    report["bl_fixes"] = fixed_bl
    # buang lema palsu hasil OCR header halaman berlari (tanpa kelas kata,
    # mis. "Kamus Rahasa Jawa Banvumasan - Indon: tangan")
    hdr_re = re.compile(
        r"\b(Banyumasan|Banvumasan)\s*[-\u2013]\s*Indon\b|\bIndon\s*:?\s*tangan\b", re.I
    )
    before = len(entries)
    entries = [
        e for e in entries
        if e.get("pos") or not hdr_re.search((e.get("headword_raw") or "") + " " + (e.get("text") or ""))
    ]
    report["header_artifacts_removed"] = before - len(entries)
    # id unik: lemma + homonym
    seen = {}
    for e in entries:
        base = slugify(e["lemma"] or "x")
        if e.get("homonym"):
            base = base + "-" + e["homonym"].lower()
        n = seen.get(base, 0) + 1
        seen[base] = n
        e["id"] = base if n == 1 else f"{base}-{n}"
    # urutan alfabet: cek penurunan
    violations = []
    prev = ""
    for i, e in enumerate(entries):
        key = (e["lemma"] or "").lower().lstrip("-")
        if key and prev and key < prev and not key.startswith(prev[:1]):
            violations.append({"idx": i, "prev": prev, "cur": key, "pdf": e["pdf_page"]})
        if key:
            prev = key
    report["alpha_violations"] = len(violations)
    report["alpha_violation_sample"] = violations[:15]
    report["total_entries"] = len(entries)
    report["total_subentries"] = sum(len(e["subentries"]) for e in entries)
    report["lemmas_with_alt"] = sum(1 for e in entries if e["alternates"])
    report["entries_without_senses"] = sum(1 for e in entries if not e["senses"])
    report["homonym_count"] = sum(1 for e in entries if e["homonym"])
    report["neck"] = len(report["column_bases"])
    rep = {k: v for k, v in report.items() if k not in ("column_bases",)}
    json.dump(entries, open(OUT_ENTRIES, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(rep, open(OUT_REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
