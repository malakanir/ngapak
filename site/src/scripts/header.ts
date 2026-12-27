// Skrip global situs: toggle mode gelap, pencarian instan di header, pintasan "/",
// dan tombol kembali ke atas.
import type MiniSearchType from 'minisearch';
import { posClass } from '../lib/pos';

interface Doc {
  id: string;
  lemma: string;
  hom: string;
  pos: string;
  text: string;
  subs: string;
}

const esc = (s: string): string =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));

const escRe = (s: string): string => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function highlight(text: string, terms: string[]): string {
  let out = esc(text);
  for (const t of terms) {
    if (t.length < 2) continue;
    out = out.replace(new RegExp(`(${escRe(esc(t))})`, 'gi'), '<mark>$1</mark>');
  }
  return out;
}

function snippet(text: string, terms: string[], max = 96): string {
  const t = (text || '').replace(/\s+/g, ' ').trim();
  if (t.length <= max) return t;
  const lower = t.toLowerCase();
  let pos = -1;
  for (const term of terms) {
    const i = lower.indexOf(term.toLowerCase());
    if (i >= 0 && (pos < 0 || i < pos)) pos = i;
  }
  const start = pos < 0 ? 0 : Math.max(0, pos - 30);
  const end = Math.min(t.length, start + max);
  return (start > 0 ? '…' : '') + t.slice(start, end).trim() + (end < t.length ? '…' : '');
}

/* ------------------------------------------------- tinggi header (untuk sticky) */
function initHeaderHeight(): void {
  const header = document.querySelector<HTMLElement>('.site-header');
  if (!header) return;
  const set = (): void => {
    document.documentElement.style.setProperty('--header-h', `${Math.round(header.getBoundingClientRect().height)}px`);
  };
  set();
  if ('ResizeObserver' in window) {
    new ResizeObserver(set).observe(header);
  } else {
    window.addEventListener('resize', set);
  }
}

/* ---------------------------------------------------------------- tema */
function initTheme(): void {
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;
  const mq = window.matchMedia('(prefers-color-scheme: dark)');
  const current = (): 'light' | 'dark' => {
    const dt = document.documentElement.dataset.theme;
    if (dt === 'dark' || dt === 'light') return dt;
    return mq.matches ? 'dark' : 'light';
  };
  const sync = (): void => {
    const dark = current() === 'dark';
    btn.setAttribute('aria-pressed', String(dark));
    btn.setAttribute('aria-label', dark ? 'Ganti ke mode terang' : 'Ganti ke mode gelap');
    btn.setAttribute('title', dark ? 'Mode terang' : 'Mode gelap');
  };
  btn.addEventListener('click', () => {
    const next = current() === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem('ngapak-theme', next);
    } catch {
      /* abaikan */
    }
    sync();
  });
  if (typeof mq.addEventListener === 'function') mq.addEventListener('change', sync);
  sync();
}

/* ------------------------------------------------- pencarian instan header */
function initHeaderSearch(): void {
  const form = document.querySelector<HTMLFormElement>('.header-search');
  const input = document.getElementById('hsearch') as HTMLInputElement | null;
  const list = document.getElementById('hsearch-list');
  if (!form || !input || !list) return;
  const detailBase = form.dataset.base || '/lema/';
  const dataUrl = form.dataset.searchUrl || '/data/search.json';

  let index: MiniSearchType<Doc> | null = null;
  let loading: Promise<void> | null = null;
  let active = -1;
  let items: string[] = [];
  let seq = 0;

  async function ensure(): Promise<void> {
    if (index) return;
    if (!loading) {
      loading = (async () => {
        try {
          const [res, mod] = await Promise.all([fetch(dataUrl), import('minisearch')]);
          const docs = (await res.json()) as Doc[];
          const MiniSearch = mod.default;
          index = new MiniSearch<Doc>({
            idField: 'id',
            fields: ['lemma', 'subs', 'text'],
            storeFields: ['id', 'lemma', 'hom', 'pos', 'text'],
            tokenize: (s) => s.toLowerCase().normalize('NFC').split(/[^a-z0-9éèëê]+/u).filter(Boolean),
            searchOptions: {
              boost: { lemma: 5, subs: 2, text: 1 },
              prefix: true,
              fuzzy: (term) => (term.length >= 5 ? 0.2 : false),
              combineWith: 'AND',
            },
          });
          index.addAll(docs);
        } catch {
          loading = null;
          index = null;
        }
      })();
    }
    await loading;
  }

  function close(): void {
    list!.hidden = true;
    input!.setAttribute('aria-expanded', 'false');
    input!.removeAttribute('aria-activedescendant');
    active = -1;
  }

  function setActive(i: number): void {
    active = i;
    const opts = list!.querySelectorAll<HTMLAnchorElement>('a[role="option"]');
    opts.forEach((o, n) => o.classList.toggle('active', n === i));
    if (i >= 0 && opts[i]) {
      input!.setAttribute('aria-activedescendant', opts[i].id);
      opts[i].scrollIntoView({ block: 'nearest' });
    } else {
      input!.removeAttribute('aria-activedescendant');
    }
  }

  function move(delta: number): void {
    if (list!.hidden || !items.length) return;
    setActive((active + delta + items.length) % items.length);
  }

  function render(q: string): void {
    if (!index) return;
    const results = index.search(q, { fields: ['lemma', 'subs', 'text'] }).slice(0, 8);
    items = [];
    active = -1;
    input!.removeAttribute('aria-activedescendant');
    if (!results.length) {
      list!.innerHTML = `<li class="hs-status" role="presentation">Tidak ada hasil untuk “${esc(q)}”. Tekan Enter untuk pencarian lengkap.</li>`;
      list!.hidden = false;
      input!.setAttribute('aria-expanded', 'true');
      return;
    }
    const terms = q.toLowerCase().split(/\s+/).filter((w) => w.length >= 2);
    const frag = document.createDocumentFragment();
    results.forEach((r, i) => {
      const li = document.createElement('li');
      li.setAttribute('role', 'presentation');
      const a = document.createElement('a');
      a.id = `hsearch-opt-${i}`;
      a.setAttribute('role', 'option');
      a.href = `${detailBase}${encodeURIComponent(String(r.id))}/`;
      const lemma = String(r.lemma) + (r.hom ? ` ${r.hom}` : '');
      const pos = r.pos ? `<span class="pos-tag pos-${posClass(String(r.pos))}">${esc(String(r.pos))}</span>` : '';
      a.innerHTML =
        `<span class="hs-head"><span class="hs-lemma">${highlight(lemma, terms)}</span>${pos}</span>` +
        `<span class="hs-def">${highlight(snippet(String(r.text || ''), terms), terms)}</span>`;
      li.appendChild(a);
      frag.appendChild(li);
      items.push(a.href);
    });
    list!.appendChild(frag);
    list!.hidden = false;
    input!.setAttribute('aria-expanded', 'true');
  }

  let timer: number | undefined;
  input.addEventListener('input', () => {
    const q = input.value.trim();
    window.clearTimeout(timer);
    if (!q) {
      close();
      return;
    }
    const mySeq = ++seq;
    timer = window.setTimeout(async () => {
      list.innerHTML = '<li class="hs-status" role="presentation">Mencari…</li>';
      list.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      await ensure();
      if (mySeq !== seq || input.value.trim() !== q) return;
      if (!index) {
        list.innerHTML = '<li class="hs-status" role="presentation">Indeks belum bisa dimuat. Tekan Enter untuk membuka halaman pencarian.</li>';
        return;
      }
      render(q);
    }, 110);
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') {
      if (list.hidden || !items.length) {
        const q = input.value.trim();
        if (q) {
          e.preventDefault();
          void ensure().then(() => {
            if (index && input.value.trim() === q) render(q);
            move(1);
          });
        }
        return;
      }
      e.preventDefault();
      move(1);
    } else if (e.key === 'ArrowUp') {
      if (!list.hidden) {
        e.preventDefault();
        move(-1);
      }
    } else if (e.key === 'Enter') {
      if (!list.hidden && active >= 0 && items[active]) {
        e.preventDefault();
        window.location.href = items[active];
      }
    } else if (e.key === 'Escape') {
      close();
    }
  });

  input.addEventListener('focus', () => {
    if (input.value.trim()) {
      const q = input.value.trim();
      void ensure().then(() => {
        if (index && input.value.trim() === q) render(q);
      });
    }
  });

  document.addEventListener('click', (e) => {
    if (!form.contains(e.target as Node)) close();
  });
}

/* ------------------------------------------------------- pintasan "/" */
function initSlash(): void {
  document.addEventListener('keydown', (e) => {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target as HTMLElement | null;
    if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return;
    e.preventDefault();
    const headerInput = document.getElementById('hsearch') as HTMLInputElement | null;
    if (headerInput && headerInput.offsetParent !== null) {
      headerInput.focus();
      headerInput.select();
      return;
    }
    const pageInput = document.getElementById('q') as HTMLInputElement | null;
    if (pageInput && pageInput.offsetParent !== null) {
      pageInput.focus();
      pageInput.select();
      return;
    }
    const heroInput = document.querySelector<HTMLInputElement>('.search-hero input[type="search"]');
    if (heroInput && heroInput.offsetParent !== null) {
      heroInput.focus();
      heroInput.select();
      return;
    }
    const link = document.querySelector<HTMLAnchorElement>('.main-nav a[href*="cari"]');
    if (link) window.location.href = link.href;
  });
}

/* ------------------------------------------------------ kembali ke atas */
function initToTop(): void {
  const btn = document.getElementById('to-top');
  if (!btn) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const update = (): void => {
    btn.hidden = window.scrollY < 600;
  };
  window.addEventListener('scroll', update, { passive: true });
  btn.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: reduce.matches ? 'auto' : 'smooth' });
  });
  update();
}

initHeaderHeight();
initTheme();
initHeaderSearch();
initSlash();
initToTop();
