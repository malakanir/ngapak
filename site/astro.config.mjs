import { defineConfig } from 'astro/config';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

// Konfigurasi alamat situs.
// 1. Bila ada public/CNAME (domain kustom, mis. ngapak.malakanir.my.id), situs
//    disajikan di akar domain → site = https://<domain>, base = /.
// 2. Selain itu, di GitHub Actions GITHUB_REPOSITORY berbentuk "user/repo" →
//    site = https://user.github.io, base = /repo/ (kecuali repo user.github.io).
// Bisa ditimpa lewat env SITE_URL dan BASE_PATH.
function readCname() {
  try {
    const cnameFile = fileURLToPath(new URL('./public/CNAME', import.meta.url));
    const first = readFileSync(cnameFile, 'utf8').trim().split(/\s+/)[0] || '';
    return first.replace(/^https?:\/\//i, '').replace(/\/+$/, '');
  } catch {
    return '';
  }
}

function resolveSite() {
  const repo = process.env.GITHUB_REPOSITORY || '';
  const [owner, name] = repo.split('/');
  const cname = readCname();
  let site = process.env.SITE_URL || '';
  let base = process.env.BASE_PATH || '';
  if (cname && !site && !base) {
    return { site: `https://${cname}`, base: '/' };
  }
  if (owner) {
    if (!site) site = `https://${owner}.github.io`;
    if (!base) base = name && !/\.github\.io$/i.test(name) ? `/${name}/` : '/';
  }
  return {
    site: site || 'https://malakanir.github.io',
    base: base || '/ngapak/',
  };
}

const { site, base } = resolveSite();

export default defineConfig({
  site,
  base,
  trailingSlash: 'always',
  build: { format: 'directory' },
  devToolbar: { enabled: false },
});
