// Pencarian sisi klien dengan MiniSearch (indeks dibangun sekali saat halaman dibuka).
import MiniSearch, { type SearchResult } from 'minisearch';
import { posClass } from '../lib/pos';

interface Doc {
  id: string;
  lemma: string;
  hom: string;
  pos: string;
  text: string;
  subs: string;
}

type Mode = 'lema' | 'arti';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

function esc(s: string): string {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

// Stabilkan urutan: skor dulu, lalu lemma
function sortStable(results: SearchResult[]): SearchResult[] {
  return results.slice().sort((a, b) => (b.score ?? 0) - (a.score ?? 0));
}

export async function initSearch(): Promise<void> {
  const root = $('search-app');
  if (!root) return;
  const dataUrl = root.dataset.searchUrl!;
  const detailBase = root.dataset.base!; // mis. /ngapak/lema/

  const input = $<HTMLInputElement>('q');
  const modeBtns = Array.from(document.querySelectorAll<HTMLButtonElement>('[data-mode]'));
  const posSel = $<HTMLSelectElement>('pos');
  const resultsUl = $<HTMLUListElement>('results');
  const metaEl = $('result-meta');
  const clearBtn = $<HTMLButtonElement>('clear');

  let mode: Mode = 'lema';
  let docs: Doc[] = [];
  let index: MiniSearch<Doc>;
  let ready: Promise<void> | null = null;

  function build(): Promise<void> {
    if (ready) return ready;
    ready = (async () => {
      const res = await fetch(dataUrl);
      docs = (await res.json()) as Doc[];
      index = new MiniSearch<Doc>({
        idField: 'id',
        fields: ['lemma', 'subs', 'text'],
        storeFields: ['id', 'lemma', 'hom', 'pos', 'text'],
        tokenize: (s) => s.toLowerCase().normalize('NFC').split(/[^a-z0-9éèëê]+/u).filter(Boolean),
        searchOptions: {
          boost: { lemma: 4, subs: 2, text: 1 },
          prefix: true,
          fuzzy: (term) => (term.length >= 5 ? 0.2 : false),
          combineWith: 'AND',
        },
      });
      index.addAll(docs);
      // isi filter kelas kata
      const counts = new Map<string, number>();
      for (const d of docs) counts.set(d.pos || '-', (counts.get(d.pos || '-') || 0) + 1);
      const opts = [...counts.entries()].sort((a, b) => b[1] - a[1]);
      for (const [p, n] of opts) {
        const o = document.createElement('option');
        o.value = p;
        o.textContent = `${p === '-' ? '(tanpa kelas kata)' : p} (${n})`;
        posSel.appendChild(o);
      }
    })();
    return ready;
  }

  function highlight(text: string, terms: string[]): string {
    let out = esc(text);
    for (const t of terms) {
      if (!t) continue;
      out = out.replace(new RegExp(`(${escapeRe(esc(t))})`, 'gi'), '<mark>$1</mark>');
    }
    return out;
  }

  function snippet(text: string, terms: string[], maxLen = 220): string {
    const t = (text || '').replace(/\s+/g, ' ').trim();
    if (!t) return '';
    if (t.length <= maxLen) return t;
    // cari posisi term pertama
    let pos = -1;
    const lower = t.toLowerCase();
    for (const term of terms) {
      const i = lower.indexOf(term.toLowerCase());
      if (i >= 0 && (pos < 0 || i < pos)) pos = i;
    }
    if (pos < 0) return t.slice(0, maxLen).trimEnd() + '…';
    const start = Math.max(0, pos - 70);
    const end = Math.min(t.length, start + maxLen);
    return (start > 0 ? '…' : '') + t.slice(start, end).trim() + (end < t.length ? '…' : '');
  }

  function render(results: SearchResult[], q: string, modeNow: Mode, total: number): void {
    const terms = q.toLowerCase().split(/\s+/).filter((w) => w.length >= 2);
    resultsUl.innerHTML = '';
    if (!results.length) {
      metaEl.textContent = q
        ? `Tidak ada hasil untuk “${q}”. Coba ejaan lain, atau ganti mode pencarian.`
        : '';
      return;
    }
    metaEl.textContent = `${results.length} hasil${results.length < total ? ` dari ${total}` : ''} · ${q ? 'kata kunci: ' + q : 'semua lema'}${modeNow === 'lema' ? ' · Ngapak → Indonesia' : ' · Indonesia → Ngapak'}`;
    const frag = document.createDocumentFragment();
    for (const r of results) {
      const li = document.createElement('li');
      const lemmaShown = r.lemma + (r.hom ? ` ${r.hom}` : '');
      const def = snippet(r.text, terms, modeNow === 'arti' ? 260 : 170);
      li.innerHTML =
        `<div class="r-head">` +
        `<a class="r-lemma" href="${detailBase}${encodeURIComponent(r.id)}/">${highlight(lemmaShown, modeNow === 'lema' ? terms : [])}</a>` +
        (r.pos ? `<span class="pos-tag pos-${posClass(String(r.pos))}">${esc(r.pos)}</span>` : '') +
        `</div>` +
        (def ? `<div class="r-def">${highlight(def, modeNow === 'arti' ? terms : [])}</div>` : '');
      frag.appendChild(li);
    }
    resultsUl.appendChild(frag);
  }

  function run(): void {
    if (!index) return;
    const q = input.value.trim();
    const posVal = posSel.value;
    const filter = posVal ? (r: { pos: string }) => (r.pos || '-') === posVal : undefined;

    let results: SearchResult[];
    const total = docs.length;
    if (!q) {
      // tanpa kata kunci: daftar semua (atau filter kelas kata)
      if (filter) {
        const filtered = docs.filter((d) => (d.pos || '-') === posVal);
        results = filtered.slice(0, 500).map((d) => ({ id: d.id, lemma: d.lemma, hom: d.hom, pos: d.pos, text: d.text } as unknown as SearchResult));
        metaEl.textContent = `${filtered.length} lema${filtered.length > 500 ? ' (menampilkan 500 pertama)' : ''} · kelas kata ${posVal}`;
        render(results, '', mode, filtered.length);
        return;
      }
      results = [];
      metaEl.innerHTML = `${total.toLocaleString('id-ID')} lema tersedia. Ketik untuk mencari, atau pilih huruf di <a href="../../">beranda</a>.`;
      resultsUl.innerHTML = '';
      return;
    }

    if (mode === 'lema') {
      // Ngapak -> Indonesia: cari di lema + sublema
      results = index.search(q, { fields: ['lemma', 'subs'], filter });
    } else {
      // Indonesia -> Ngapak: cari di definisi
      results = index.search(q, { fields: ['text'], filter });
    }
    render(sortStable(results), q, mode, total);
  }

  // debounce
  let timer: number | undefined;
  function schedule(): void {
    window.clearTimeout(timer);
    timer = window.setTimeout(run, 120);
  }

  input.addEventListener('input', schedule);
  posSel.addEventListener('change', () => run());
  clearBtn.addEventListener('click', () => {
    input.value = '';
    input.focus();
    run();
  });
  for (const b of modeBtns) {
    b.addEventListener('click', () => {
      mode = b.dataset.mode as Mode;
      for (const x of modeBtns) x.setAttribute('aria-pressed', String(x === b));
      run();
    });
  }

  // muat indeks saat fokus/pertama kali mengetik atau langsung bila ada ?q=
  const params = new URLSearchParams(location.search);
  const initialQ = params.get('q') || '';
  if (initialQ) input.value = initialQ;
  const modeParam = params.get('mode');
  if (modeParam === 'arti' || modeParam === 'lema') {
    mode = modeParam;
    for (const x of modeBtns) x.setAttribute('aria-pressed', String(x.dataset.mode === mode));
  }

  await build();
  run();

  input.addEventListener('focus', () => { void build(); }, { once: true });
  // sinkronkan url
  input.addEventListener('input', () => {
    const p = new URLSearchParams(location.search);
    if (input.value.trim()) p.set('q', input.value.trim());
    else p.delete('q');
    if (mode === 'arti') p.set('mode', 'arti');
    else p.delete('mode');
    history.replaceState(null, '', `${location.pathname}${p.toString() ? '?' + p.toString() : ''}`);
  });
}
