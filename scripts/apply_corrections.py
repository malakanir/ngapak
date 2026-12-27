"""Terapkan koreksi proofreading (data/corrections.json) ke data/entries.json.

Format data/corrections.json:
{
  "<entry id>": {
    "status": "fixed" | "ok" | "skip",
    "fields": {"lemma": "...", "pos": "...", "homonym": "...", "alternates": [...], "text": "..."},
    "note": "...",
    "at": "2026-..."
  }
}

-Koreksi dengan `fields` di-apply ke entri dengan id tersebut; `senses` dihitung
 ulang dari `text` (split_senses). `status`/`note` hanya metadata.
- Setelah apply, antrean proofreading dibangun ulang (opsional).

Jalankan manual:  python scripts/apply_corrections.py
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def _split_senses(text, first_num=None):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import parse_entries
    return parse_entries.split_senses(text, first_num)


def apply(entries_path=None, corr_path=None, rebuild_queue=True):
    entries_path = entries_path or os.path.join(DATA, "entries.json")
    corr_path = corr_path or os.path.join(DATA, "corrections.json")
    if not os.path.exists(corr_path):
        return {"applied": 0, "skipped": 0, "message": "data/corrections.json belum ada"}
    entries = json.load(open(entries_path, encoding="utf-8"))
    corr = json.load(open(corr_path, encoding="utf-8"))
    by_id = {}
    for i, e in enumerate(entries):
        by_id.setdefault(e["id"], i)

    applied = 0
    changed_fields = {}
    for eid, rec in corr.items():
        if eid not in by_id:
            continue
        if not isinstance(rec, dict):
            continue
        fields = rec.get("fields") or {}
        if not fields or rec.get("status") == "skip":
            continue
        i = by_id[eid]
        e = entries[i]
        changed = False
        for k in ("lemma", "pos", "homonym", "text"):
            if k in fields and fields[k] != e.get(k):
                e[k] = fields[k]
                changed = True
                changed_fields[k] = changed_fields.get(k, 0) + 1
        if "alternates" in fields and fields["alternates"] != e.get("alternates"):
            e["alternates"] = fields["alternates"]
            changed = True
            changed_fields["alternates"] = changed_fields.get("alternates", 0) + 1
        if changed:
            # senses dihitung ulang dari text; pertahankan nomor makna pertama bila ada
            first_num = None
            old = e.get("senses") or []
            if old and isinstance(old[0].get("n"), int):
                first_num = old[0]["n"]
            e["text"] = (e.get("text") or "").strip()
            e["senses"] = _split_senses(e["text"], first_num)
            applied += 1

    if applied:
        json.dump(entries, open(entries_path, "w", encoding="utf-8"), ensure_ascii=False)
        stats_path = os.path.join(DATA, "proof_stats.json")
        try:
            stats = json.load(open(stats_path, encoding="utf-8")) if os.path.exists(stats_path) else {}
        except Exception:  # noqa: BLE001
            stats = {}
        stats["applied_total"] = int(stats.get("applied_total", 0)) + applied
        stats["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        json.dump(stats, open(stats_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if rebuild_queue and applied or rebuild_queue:
        try:
            import subprocess
            subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_proof_queue.py")],
                           cwd=ROOT, check=False, capture_output=True)
        except Exception:  # noqa: BLE001
            pass
    return {"applied": applied, "skipped": len(corr) - applied, "changed_fields": changed_fields}


if __name__ == "__main__":
    print(json.dumps(apply(), ensure_ascii=False))
