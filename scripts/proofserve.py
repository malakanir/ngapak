"""Server lokal untuk proofreader kamus (alat bantu koreksi manual).

Jalankan:  python scripts/proofserve.py [--port 8765]
Lalu buka   http://127.0.0.1:8765/

Endpoint:
  GET  /                         -> proofreader/index.html + aset
  GET  /api/entries.json         -> data/entries.json
  GET  /api/proof_queue.json     -> data/proof_queue.json
  GET  /api/corrections.json     -> data/corrections.json (atau {})
  POST /api/corrections.json     -> simpan koreksi (merge by id)
  GET  /api/page/<pdf>.png       -> render halaman PDF (cache di data/scan_cache/)
  POST /api/apply                -> terapkan koreksi ke entries.json (via apply_corrections.py)
"""
import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = os.path.join(ROOT, "Kamus_Bahasa_Jawa_Banyumasan-Indonesia.pdf")
DATA = os.path.join(ROOT, "data")
UI = os.path.join(ROOT, "proofreader")
CACHE = os.path.join(DATA, "scan_cache")
CORR = os.path.join(DATA, "corrections.json")

_lock = threading.Lock()
_doc = None


def doc():
    global _doc
    if _doc is None:
        _doc = pymupdf.open(PDF)
    return _doc


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def render_page(pdf_page, dpi=150):
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, f"page_{pdf_page:03d}_{dpi}.png")
    if not os.path.exists(out):
        page = doc()[pdf_page - 1]
        page.get_pixmap(dpi=dpi).save(out)
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, ctype):
        try:
            with open(path, "rb") as f:
                self._send(200, f.read(), ctype)
        except FileNotFoundError:
            self._send(404, "not found", "text/plain")

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        try:
            if p == "/" or p == "/index.html":
                return self._file(os.path.join(UI, "index.html"), "text/html; charset=utf-8")
            if p == "/app.js":
                return self._file(os.path.join(UI, "app.js"), "application/javascript; charset=utf-8")
            if p == "/style.css":
                return self._file(os.path.join(UI, "style.css"), "text/css; charset=utf-8")
            if p == "/api/entries.json":
                return self._send(200, json.dumps(read_json(os.path.join(DATA, "entries.json"), []), ensure_ascii=False))
            if p == "/api/proof_queue.json":
                return self._send(200, json.dumps(read_json(os.path.join(DATA, "proof_queue.json"), {}), ensure_ascii=False))
            if p == "/api/corrections.json":
                return self._send(200, json.dumps(read_json(CORR, {}), ensure_ascii=False))
            if p.startswith("/api/page/") and p.endswith(".png"):
                num = int(p[len("/api/page/"):-4])
                with _lock:
                    img = render_page(num)
                return self._file(img, "image/png")
            self._send(404, "not found", "text/plain")
        except Exception as e:  # noqa: BLE001
            self._send(500, f"error: {e}", "text/plain")

    def do_POST(self):
        u = urlparse(self.path)
        p = u.path
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if p == "/api/corrections.json":
                with _lock:
                    corr = read_json(CORR, {}) or {}
                    for eid, rec in body.items():
                        if rec is None:
                            corr.pop(eid, None)
                        else:
                            corr[eid] = rec
                    write_json(CORR, corr)
                return self._send(200, json.dumps({"saved": True, "count": len(corr)}))
            if p == "/api/apply":
                sys.path.insert(0, os.path.join(ROOT, "scripts"))
                import apply_corrections
                res = apply_corrections.apply()
                return self._send(200, json.dumps(res, ensure_ascii=False))
            self._send(404, "not found", "text/plain")
        except Exception as e:  # noqa: BLE001
            self._send(500, f"error: {e}", "text/plain")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Proofreader kamus berjalan di http://127.0.0.1:{args.port}/  (Ctrl+C untuk berhenti)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
