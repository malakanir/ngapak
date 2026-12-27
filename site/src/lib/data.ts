import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// Saat build, Astro membundel modul ini ke dist/.prerender sehingga URL relatif
// terhadap file ini tidak berlaku lagi; baca data dari direktori kerja (site/).
const DATA_DIR = process.env.SITE_DATA_DIR || resolve(process.cwd(), 'src/data');

export interface SubEntry {
  lemma: string;
  pos: string | null;
  text: string;
}

export interface Entry {
  id: string;
  lemma: string;
  homonym: string | null;
  alternates: string[];
  pos: string | null;
  text: string;
  senses: { n: number; text: string }[];
  subentries: SubEntry[];
  printed_page: number | null;
  pdf_page: number | null;
  column: string | null;
}

export interface Meta {
  totalEntries: number;
  totalSubentries: number;
  letters: { ch: string; count: number }[];
  posCounts: Record<string, number>;
  builtAt: string;
  correctionsApplied?: number;
  correctionsUpdatedAt?: string | null;
}

let entryCache: Entry[] | null = null;
let metaCache: Meta | null = null;

export function getEntries(): Entry[] {
  if (!entryCache) {
    entryCache = JSON.parse(readFileSync(resolve(DATA_DIR, 'entries.json'), 'utf8')) as Entry[];
  }
  return entryCache;
}

export function getMeta(): Meta {
  if (!metaCache) {
    metaCache = JSON.parse(readFileSync(resolve(DATA_DIR, 'meta.json'), 'utf8')) as Meta;
  }
  return metaCache;
}

export function letterOf(e: Entry): string {
  return (e.lemma || '').trim().charAt(0).toUpperCase();
}

/** Potong teks definisi untuk daftar/hasil pencarian. */
export function truncate(text: string, max = 120): string {
  const t = (text || '').replace(/\s+/g, ' ').trim();
  if (t.length <= max) return t;
  const cut = t.slice(0, max - 1);
  const sp = cut.lastIndexOf(' ');
  return (sp > max * 0.5 ? cut.slice(0, sp) : cut).trimEnd() + '…';
}
