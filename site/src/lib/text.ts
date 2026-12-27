// Pembantu teks definisi: memisahkan definisi dari kalimat contoh pemakaian.
// Di kamus aslinya, contoh memakai tanda tempat lema: --, ~, —, atau -.

/** Tanda tempat lema di dalam kalimat contoh. */
export const PLACEHOLDER = /(^|\s)(--+|~|—|–|-)(?=\s|[.,?!;:]|$)/;

export function escHtml(s: string): string {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));
}

export interface DefParts {
  /** Definisi (kalimat awal tanpa contoh). */
  def: string;
  /** Kalimat contoh pemakaian, atau string kosong. */
  ex: string;
}

/**
 * Pisahkan teks entri menjadi definisi dan contoh pemakaian.
 * Contoh = mulai dari kalimat pertama yang memuat tanda tempat lema.
 * Bila tanda tempat sudah ada di kalimat pertama (tidak ada definisi
 * yang berdiri sendiri), seluruh teks dianggap definisi.
 */
export function splitExample(text: string): DefParts {
  const t = (text || '').replace(/\s+/g, ' ').trim();
  if (!t) return { def: '', ex: '' };
  const sentences = t.split(/(?<=[.!?])\s+(?=[A-ZÀ-ÝÉ“"'—–(])/);
  const i = sentences.findIndex((s) => PLACEHOLDER.test(s));
  if (i <= 0) return { def: t, ex: '' };
  return {
    def: sentences.slice(0, i).join(' ').trim(),
    ex: sentences.slice(i).join(' ').trim(),
  };
}

/** HTML kalimat contoh: tanda tempat lema diganti lema (tebal), teks di-escape. */
export function exampleHtml(ex: string, lemma: string): string {
  const safe = escHtml(ex);
  const b = escHtml(lemma);
  return safe.replace(/(^|\s)(--+|~|—|–|-)(?=\s|[.,?!;:]|$)/g, (_m, p1: string) => `${p1}<b>${b}</b>`);
}
