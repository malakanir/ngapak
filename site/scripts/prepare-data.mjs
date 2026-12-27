// Ubah data/entries.json (hasil parse OCR) menjadi data siap bangun untuk situs Astro.
//   - src/data/entries.json : entri lengkap untuk halaman lema, huruf, dsb.
//   - src/data/meta.json    : ringkasan (jumlah, daftar huruf)
//   - public/data/search.json : dokumen ringkas untuk indeks MiniSearch di browser
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const siteRoot = resolve(here, '..');
const repoRoot = resolve(siteRoot, '..');

const raw = JSON.parse(await readFile(resolve(repoRoot, 'data/entries.json'), 'utf8'));

const entries = raw.map((e) => ({
  id: e.id,
  lemma: e.lemma || '',
  homonym: e.homonym || null,
  alternates: e.alternates || [],
  pos: e.pos || null,
  text: e.text || '',
  senses: (e.senses || []).map((s) => ({ n: s.n, text: s.text })),
  subentries: (e.subentries || []).map((s) => ({
    lemma: s.lemma || '',
    pos: s.pos || null,
    text: s.text || '',
  })),
  printed_page: e.printed_page ?? null,
  pdf_page: e.pdf_page ?? null,
  column: e.column || null,
}));

// --- meta
const letterCounts = {};
for (const e of entries) {
  const ch = (e.lemma || '').trim().charAt(0).toUpperCase();
  if (!ch) continue;
  letterCounts[ch] = (letterCounts[ch] || 0) + 1;
}
const letters = Object.keys(letterCounts).sort((a, b) => a.localeCompare(b, 'id'));
const posCounts = {};
for (const e of entries) {
  const p = e.pos || '(tanpa kelas kata)';
  posCounts[p] = (posCounts[p] || 0) + 1;
}
const meta = {
  totalEntries: entries.length,
  totalSubentries: entries.reduce((n, e) => n + e.subentries.length, 0),
  letters: letters.map((ch) => ({ ch, count: letterCounts[ch] })),
  posCounts,
  builtAt: new Date().toISOString(),
};

// statistik proofreading kumulatif (ditulis oleh scripts/apply_corrections.py)
try {
  const ps = JSON.parse(await readFile(resolve(repoRoot, 'data/proof_stats.json'), 'utf8'));
  meta.correctionsApplied = Number(ps.applied_total) || 0;
  meta.correctionsUpdatedAt = ps.updated_at || null;
} catch {
  meta.correctionsApplied = 0;
  meta.correctionsUpdatedAt = null;
}

// --- dokumen pencarian
const search = entries.map((e) => ({
  id: e.id,
  lemma: e.lemma,
  hom: e.homonym || '',
  pos: e.pos || '',
  // definisi + contoh + definisi sublema: dipakai untuk pencarian Indonesia -> Ngapak
  text: [e.text, ...e.subentries.map((s) => `${s.lemma} ${s.text}`)].join(' ').replace(/\s+/g, ' ').trim(),
  // lema sublema: dipakai untuk pencarian Ngapak -> Indonesia
  subs: e.subentries.map((s) => s.lemma).join(' '),
}));

const srcData = resolve(siteRoot, 'src/data');
const pubData = resolve(siteRoot, 'public/data');
await mkdir(srcData, { recursive: true });
await mkdir(pubData, { recursive: true });
await writeFile(resolve(srcData, 'entries.json'), JSON.stringify(entries));
await writeFile(resolve(srcData, 'meta.json'), JSON.stringify(meta, null, 1));
await writeFile(resolve(pubData, 'search.json'), JSON.stringify(search));

console.log(
  `prepare-data: ${entries.length} entri, ${meta.totalSubentries} sublema, ${letters.length} huruf; ` +
    `search.json ${(JSON.stringify(search).length / 1024).toFixed(0)} KB`
);
