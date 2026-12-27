import { defineConfig } from 'astro/config';

// Konfigurasi alamat situs.
// Di GitHub Actions, GITHUB_REPOSITORY berbentuk "user/repo" → otomatis
//   site = https://user.github.io, base = /repo/   (kecuali repo user.github.io)
// Bisa ditimpa lewat env SITE_URL dan BASE_PATH.
function resolveSite() {
  const repo = process.env.GITHUB_REPOSITORY || '';
  const [owner, name] = repo.split('/');
  let site = process.env.SITE_URL || '';
  let base = process.env.BASE_PATH || '';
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
