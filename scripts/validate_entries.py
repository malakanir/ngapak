"""Validasi cepat data/entries.json dan cetak ringkasan kualitas.

Output: laporan teks ke stdout (dipakai untuk docs/parse-report.md).
"""
import json
import re
import collections

E = json.load(open("data/entries.json", encoding="utf-8"))
R = json.load(open("data/parse_report.json", encoding="utf-8"))

print("total entries", len(E))
print("total subentries", sum(len(x["subentries"]) for x in E))
print("entries without senses", sum(1 for x in E if not x["senses"]))
print("entries without pos", sum(1 for x in E if not x["pos"]))
print("entries without text", sum(1 for x in E if not x["text"]))
print("homonyms", sum(1 for x in E if x["homonym"]))
print("entries with alternates", sum(1 for x in E if x["alternates"]))
print("alpha violations", R.get("alpha_violations"))

ids = [x["id"] for x in E]
print("unique ids", len(set(ids)), "of", len(ids))

first = collections.Counter((x["lemma"] or "?")[:1].lower() for x in E)
print("initials", " ".join(f"{k}:{v}" for k, v in sorted(first.items())))

# pos distribution
pc = collections.Counter(x["pos"] for x in E)
print("pos", dict(pc))

# longest / shortest text
lens = sorted(len(x["text"]) for x in E)
print("text len p50/p90/max", lens[len(lens) // 2], lens[int(len(lens) * .9)], lens[-1])

# suspicious lemmas: contain uppercase inside, digits, punctuation odd
sus = [x for x in E if re.search(r"[0-9]", x["lemma"] or "") or re.search(r"[^A-Za-zéêÉÊ\-\s,]", x["lemma"] or "")]
print("suspicious lemmas", len(sus))
for x in sus[:25]:
    print("  ", x["id"], "|", x["lemma"], "|", x["headword_raw"][:50])

# sense markers
withnum = sum(1 for x in E if len(x["senses"]) > 1)
print("entries with >1 sense", withnum)
sub_senses = sum(len(s["senses"]) for x in E for s in x["subentries"])
print("total subsenses", sub_senses)

# examples: text containing '~' or '--'
print("entries with ~ example", sum(1 for x in E if "~" in x["text"]))

# check every page 38..526 covered
pages = sorted({x["pdf_page"] for x in E})
print("pages with entries", len(pages), "first", pages[0], "last", pages[-1])
missing = [p for p in range(38, 527) if p not in pages]
print("pages without entries", missing)
