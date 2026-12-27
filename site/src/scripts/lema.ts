// Tombol "Salin definisi" dan "Bagikan" di halaman lema.
const copyBtn = document.getElementById('copy-btn') as HTMLButtonElement | null;
const shareBtn = document.getElementById('share-btn') as HTMLButtonElement | null;
const statusEl = document.getElementById('copy-status');

function setStatus(msg: string): void {
  if (!statusEl) return;
  statusEl.textContent = msg;
  window.setTimeout(() => {
    if (statusEl.textContent === msg) statusEl.textContent = '';
  }, 2600);
}

async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* coba cara lama di bawah */
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-1000px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch {
    return false;
  }
}

copyBtn?.addEventListener('click', async () => {
  const text = copyBtn.dataset.copyText || '';
  if (!text) return;
  const ok = await copyText(text);
  setStatus(ok ? 'Definisi disalin.' : 'Gagal menyalin — silakan salin manual dari definisi.');
});

shareBtn?.addEventListener('click', async () => {
  const url = window.location.href;
  const title = shareBtn.dataset.shareTitle || document.title;
  if (typeof navigator.share === 'function') {
    try {
      await navigator.share({ title, url });
      return;
    } catch {
      /* pengguna membatalkan atau tidak didukung → fallback salin tautan */
    }
  }
  const ok = await copyText(url);
  setStatus(ok ? 'Tautan halaman disalin.' : url);
});
