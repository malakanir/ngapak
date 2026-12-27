/**
 * Kelas warna untuk tag kelas kata (POS).
 * n = nomina, v = verba, a = adjektiva, o = lainnya (adv, pron, p, krm, …).
 */
export type PosGroup = 'n' | 'v' | 'a' | 'o';

export function posClass(pos?: string | null): PosGroup {
  const p = (pos || '').trim().toLowerCase();
  if (p === 'n') return 'n';
  if (p === 'v') return 'v';
  if (p === 'a') return 'a';
  return 'o';
}

export function posBadge(pos?: string | null): string {
  const p = (pos || '').trim();
  return p ? `<span class="pos-tag pos-${posClass(p)}">${p.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c] as string))}</span>` : '';
}
