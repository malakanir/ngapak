/** Gabungkan path dengan base situs (mis. "/ngapak/"). */
export function href(path: string): string {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const clean = String(path).replace(/^\/+/, '');
  return `${base}/${clean}`;
}

/** URL absolut memakai `site` + base (untuk kanonik/OG). */
export function absoluteUrl(path: string, site: URL | string | undefined): string {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const siteStr = String(site || '').replace(/\/+$/, '');
  return `${siteStr}${base}/${String(path).replace(/^\/+/, '')}`;
}
