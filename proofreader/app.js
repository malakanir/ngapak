/* Proofreader kamus — antarmuka statis, server lokal scripts/proofserve.py */
const $ = (id) => document.getElementById(id);

const FLAG_LABEL = {
  alpha: 'alfabet',
  suspicious: 'mencurigakan',
  nopos: 'tanpa kelas kata',
  empty: 'teks kosong',
  lowconf: 'conf. rendah',
};

let state = {
  entries: [],
  queue: { entries: [], counts: {}, missing_pdf_pages: [] },
  corrections: {},
  tab: 'all',
  currentId: null,
  search: '',
};

function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

async function loadAll() {
  const [entries, queue, corrections] = await Promise.all([
    fetch('/api/entries.json').then((r) => r.json()),
    fetch('/api/proof_queue.json').then((r) => r.json()),
    fetch('/api/corrections.json').then((r) => r.json()),
  ]);
  state.entries = entries;
  state.queue = queue;
  state.corrections = corrections || {};
  renderTabs();
  renderList();
  renderProgress();
}

function statusOf(id) {
  const c = state.corrections[id];
  if (!c) return null;
  return c.status || null;
}

function isReviewed(id) {
  return ['ok', 'fixed', 'skip'].includes(statusOf(id));
}

function filteredItems() {
  const onlyPending = $('onlyPending').checked;
  const q = state.search.trim().toLowerCase();
  return state.queue.entries.filter((it) => {
    if (state.tab === 'pending' && isReviewed(it.id)) return false;
    if (state.tab !== 'all' && state.tab !== 'pending' && !it.flags.includes(state.tab)) return false;
    if (onlyPending && isReviewed(it.id)) return false;
    if (q) {
      const e = state.entries[it.idx];
      const hay = (e.lemma || '') + ' ' + (e.text || '');
      if (!hay.toLowerCase().includes(q)) return false;
    }
    return true;
  });
}

function renderTabs() {
  const tabs = document.getElementById('tabs');
  const pend = state.queue.entries.filter((it) => !isReviewed(it.id)).length;
  const defs = [
    ['all', 'Semua', state.queue.entries.length],
    ['pending', 'Belum dicek', pend],
    ['alpha', 'Alfabet', state.queue.counts.alpha || 0],
    ['nopos', 'Tanpa kelas kata', state.queue.counts.nopos || 0],
    ['suspicious', 'Mencurigakan', state.queue.counts.suspicious || 0],
    ['empty', 'Kosong', state.queue.counts.empty || 0],
    ['lowconf', 'Conf. rendah', state.queue.counts.lowconf || 0],
  ];
  tabs.innerHTML = '';
  for (const [key, label, n] of defs) {
    const b = document.createElement('button');
    b.className = state.tab === key ? 'active' : '';
    b.innerHTML = `${label} <span class="cnt">${n}</span>`;
    b.onclick = () => { state.tab = key; renderTabs(); renderList(); pickFirstIfNeeded(); };
    tabs.appendChild(b);
  }
}

function renderProgress() {
  const total = state.queue.entries.length;
  const fixed = Object.values(state.corrections).filter((c) => c.status === 'fixed').length;
  const ok = Object.values(state.corrections).filter((c) => c.status === 'ok').length;
  const skip = Object.values(state.corrections).filter((c) => c.status === 'skip').length;
  $('progress').textContent = `${fixed + ok} / ${total} selesai · ${fixed} dikoreksi · ${ok} OK · ${skip} dilewati`;
}

function renderList() {
  const items = filteredItems();
  const ul = $('list');
  ul.innerHTML = '';
  for (const it of items) {
    const e = state.entries[it.idx];
    const st = statusOf(it.id);
    const li = document.createElement('li');
    if (it.id === state.currentId) li.className = 'active';
    const flags = it.flags.map((f) => `<span class="tag ${f}">${FLAG_LABEL[f] || f}</span>`).join('');
    const stTag = st ? `<span class="tag ${st}">${st === 'fixed' ? 'koreksi' : st === 'ok' ? 'OK' : 'lewati'}</span>` : '';
    li.innerHTML = `<div class="lem">${escapeHtml(e.lemma || '(tanpa lema)')} ${e.homonym ? `<span style="color:#6b6b6b;font-weight:400">${escapeHtml(e.homonym)}</span>` : ''}</div>
      <div class="meta">${flags} ${stTag} <span>hal. cetak ${escapeHtml(e.printed_page ?? '?')} · PDF ${it.pdf_page}${it.column}</span></div>`;
    li.onclick = () => selectEntry(it.id);
    ul.appendChild(li);
  }
  if (!items.length) {
    ul.innerHTML = '<li style="cursor:default;color:#6b6b6b">Tidak ada entri untuk filter ini.</li>';
  }
}

function currentItem() {
  return state.queue.entries.find((it) => it.id === state.currentId) || null;
}

function pickFirstIfNeeded() {
  const items = filteredItems();
  if (!state.currentId || !items.some((it) => it.id === state.currentId)) {
    if (items.length) selectEntry(items[0].id);
    else { state.currentId = null; $('editor').hidden = true; $('editorEmpty').hidden = false; }
  }
}

function effectiveValues(e) {
  const c = state.corrections[e.id];
  const f = (c && c.fields) || {};
  return {
    lemma: f.lemma !== undefined ? f.lemma : (e.lemma || ''),
    homonym: f.homonym !== undefined ? f.homonym : (e.homonym || ''),
    alternates: f.alternates !== undefined ? f.alternates : (e.alternates || []),
    pos: f.pos !== undefined ? f.pos : (e.pos || ''),
    text: f.text !== undefined ? f.text : (e.text || ''),
    note: (c && c.note) || '',
  };
}

function selectEntry(id) {
  state.currentId = id;
  const it = currentItem();
  if (!it) return;
  const e = state.entries[it.idx];
  const v = effectiveValues(e);

  $('editorEmpty').hidden = true;
  $('editor').hidden = false;

  const st = statusOf(id);
  const flags = it.flags.map((f) => `<span class="tag ${f}">${FLAG_LABEL[f] || f}</span>`).join('');
  $('badges').innerHTML = flags + (st ? ` <span class="tag ${st}">${st === 'fixed' ? 'sudah dikoreksi' : st === 'ok' ? 'sudah OK' : 'dilewati'}</span>` : '');
  $('pageinfo').textContent = `hal. cetak ${e.printed_page ?? '?'} · PDF ${it.pdf_page} kolom ${it.column} · id ${e.id}`;

  $('fLemma').value = v.lemma;
  $('fHom').value = v.homonym;
  $('fAlt').value = (v.alternates || []).join(', ');
  const sel = $('fPos');
  if (v.pos && ![...sel.options].some((o) => o.value === v.pos)) {
    const o = document.createElement('option');
    o.value = v.pos; o.textContent = v.pos;
    sel.appendChild(o);
  }
  sel.value = v.pos || '';
  $('fText').value = v.text;
  $('fNote').value = v.note;

  $('ctxPrev').textContent = it.prev_lemma || '—';
  $('ctxNext').textContent = it.next_lemma || '—';
  $('rawLines').textContent = (e.raw_lines || []).join('\n');
  $('subList').innerHTML = (e.subentries || []).map((s) =>
    `<li><b>${escapeHtml(s.lemma)}</b> <span class="p">${escapeHtml(s.pos || '')}</span> — ${escapeHtml(s.text)}</li>`).join('');
  $('subCount').textContent = (e.subentries || []).length;

  const img = $('scanImg');
  img.src = `/api/page/${it.pdf_page}.png`;
  img.alt = `Scan PDF halaman ${it.pdf_page}`;
  $('openPage').href = `/api/page/${it.pdf_page}.png`;
  $('scanBox').classList.toggle('zoom', $('zoomChk').checked);
  $('scanBox').scrollTop = 0;

  const items = filteredItems();
  const pos = items.findIndex((x) => x.id === id);
  $('posCounter').textContent = pos >= 0 ? `${pos + 1} / ${items.length}` : '';
  $('saveMsg').textContent = '';

  renderList();
  $('fLemma').focus();
  $('fLemma').select();
}

function formValues() {
  const e = state.entries[currentItem().idx];
  const lemma = $('fLemma').value.trim();
  const homonym = $('fHom').value.trim();
  const alternates = $('fAlt').value.split(',').map((s) => s.trim()).filter(Boolean);
  const pos = $('fPos').value || null;
  const text = $('fText').value.replace(/\s+$/g, '');
  const note = $('fNote').value.trim();
  const changed = {
    lemma: lemma !== (e.lemma || ''),
    homonym: homonym !== (e.homonym || ''),
    alternates: JSON.stringify(alternates) !== JSON.stringify(e.alternates || []),
    pos: pos !== (e.pos || null),
    text: text !== (e.text || ''),
  };
  const fields = {};
  if (changed.lemma) fields.lemma = lemma;
  if (changed.homonym) fields.homonym = homonym || null;
  if (changed.alternates) fields.alternates = alternates;
  if (changed.pos) fields.pos = pos;
  if (changed.text) fields.text = text;
  return { fields, note, anyChange: Object.keys(fields).length > 0 };
}

async function saveCorrection(id, rec) {
  state.corrections[id] = rec;
  await fetch('/api/corrections.json', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ [id]: rec }),
  });
}

function advance() {
  // cari item berikutnya yang belum selesai di tab aktif (abaikan filter search/pending)
  const inTab = state.queue.entries.filter((it) => state.tab === 'all' || state.tab === 'pending' || it.flags.includes(state.tab));
  const pos = inTab.findIndex((x) => x.id === state.currentId);
  let next = null;
  for (let k = pos + 1; k < inTab.length; k++) {
    if (!isReviewed(inTab[k].id)) { next = inTab[k]; break; }
  }
  if (!next) {
    for (let k = 0; k <= pos && k < inTab.length; k++) {
      if (!isReviewed(inTab[k].id)) { next = inTab[k]; break; }
    }
  }
  renderTabs();
  renderProgress();
  if (next) selectEntry(next.id);
  else {
    state.currentId = null;
    $('editor').hidden = true;
    $('editorEmpty').hidden = false;
    $('editorEmpty').textContent = 'Semua entri di tab ini sudah diperiksa. 🎉';
    renderList();
  }
}

async function onSave() {
  const it = currentItem();
  if (!it) return;
  const { fields, note, anyChange } = formValues();
  const rec = {
    status: anyChange ? 'fixed' : 'ok',
    fields,
    note,
    at: new Date().toISOString(),
  };
  await saveCorrection(it.id, rec);
  advance();
}

async function onOk() {
  const it = currentItem();
  if (!it) return;
  await saveCorrection(it.id, { status: 'ok', fields: {}, note: $('fNote').value.trim(), at: new Date().toISOString() });
  advance();
}

async function onSkip() {
  const it = currentItem();
  if (!it) return;
  await saveCorrection(it.id, { status: 'skip', fields: {}, note: $('fNote').value.trim(), at: new Date().toISOString() });
  advance();
}

async function onReset() {
  const it = currentItem();
  if (!it) return;
  delete state.corrections[it.id];
  await fetch('/api/corrections.json', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ [it.id]: null }),
  });
  renderTabs(); renderProgress(); renderList();
  selectEntry(it.id);
}

function nav(delta) {
  const items = filteredItems();
  const pos = items.findIndex((x) => x.id === state.currentId);
  const n = items[pos + delta];
  if (n) selectEntry(n.id);
}

async function applyAll() {
  $('applyMsg').textContent = 'Menerapkan…';
  try {
    const r = await fetch('/api/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const j = await r.json();
    $('applyMsg').textContent = `Diterapkan: ${j.applied} entri`;
    await loadAll();
  } catch (err) {
    $('applyMsg').textContent = 'Gagal: ' + err;
  }
}

function bind() {
  $('saveBtn').onclick = onSave;
  $('okBtn').onclick = onOk;
  $('skipBtn').onclick = onSkip;
  $('resetBtn').onclick = onReset;
  $('prevBtn').onclick = () => nav(-1);
  $('nextBtn').onclick = () => nav(1);
  $('applyBtn').onclick = applyAll;
  $('zoomChk').onchange = () => $('scanBox').classList.toggle('zoom', $('zoomChk').checked);
  $('onlyPending').onchange = () => { renderList(); };
  $('searchBox').oninput = (ev) => { state.search = ev.target.value; renderList(); };
  document.addEventListener('keydown', (ev) => {
    if (ev.ctrlKey && ev.key === 'Enter') { ev.preventDefault(); onSave(); }
    else if (ev.altKey && ev.key === 'ArrowRight') { ev.preventDefault(); nav(1); }
    else if (ev.altKey && ev.key === 'ArrowLeft') { ev.preventDefault(); nav(-1); }
  });
}

bind();
loadAll().then(() => pickFirstIfNeeded());
