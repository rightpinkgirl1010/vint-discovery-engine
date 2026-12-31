import { wallToUtc, left } from './time.js';
import { merge, sync, isValidSyncServer } from './merge.js';
import { FILTER_CATEGORIES, ITEM_CATEGORIES, categorizeItem, countByCategory, compareAuctions, parseBidNum, generateSyncKey, OWNER_COLORS, OWNER_COLOR_KEYS, pickDefaultOwnerColor, resolveOwnerColor } from './categories.js';

const $ = id => document.getElementById(id);
const isPlainObject = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const isSafeHttpUrl = url => {
  if (typeof url !== 'string') return false;
  try { return /^https?:$/.test(new URL(url).protocol); } catch { return false; }
};
const isSafeImageUrl = url => typeof url === 'string' && /^https?:|^data:image\//i.test(url.trim());
const cleanImageUrl = url => {
  if (typeof url !== 'string') return '';
  const cleaned = url.trim().replace(/\\/g, '/');
  return isSafeImageUrl(cleaned) ? cleaned : '';
};

const deviceZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
let items = {};
let activeCategory = 'All';
let includeShipping = true;
let upcomingOnly = false;
let displayZone = deviceZone;
let serverUrl = '';
let syncKey = '';
let ownerColor = '';
let undoSnapshot = null;
const opened = new Set();
const picked = new Set();

const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
};

const setMsg = text => { if ($('msg')) $('msg').textContent = text; };

const formatDate = t => {
  if (!Number.isFinite(t)) return '';
  try {
    return new Intl.DateTimeFormat(undefined, {
      timeZone: displayZone || deviceZone,
      month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short'
    }).format(t);
  } catch {
    return new Date(t).toLocaleString();
  }
};

const formatCost = a => {
  const p = parseBidNum(a?.price);
  const s = parseBidNum(a?.shipping);
  if (p === null) return a?.price ? String(a.price) : '';
  if (!includeShipping) return '$' + p.toFixed(2);
  if (s === null) return '$' + p.toFixed(2) + (a?.shipping ? '' : ' + ship?');
  return '$' + (p + s).toFixed(2) + ' total';
};

const liveItems = () => Object.values(items).filter(a => a && typeof a === 'object' && !a.deleted);

function isFocusedInCards() {
  const ae = document.activeElement;
  return typeof ae?.matches === 'function' && ae.matches('#cards input:not([type=checkbox]), #cards select, #cards textarea');
}

async function persist() {
  await chrome.storage.local.set({ items });
  try { chrome.runtime.sendMessage('tick'); } catch {}
}

async function change(a, patch) {
  Object.assign(a, patch, { updated: Date.now() });
  await persist();
  draw();
}

async function runSync() {
  if (!serverUrl || !syncKey) return;
  if (!isValidSyncServer(serverUrl)) {
    setMsg('Cloudflare Sync URL must start with https://');
    return;
  }
  try {
    const remote = await sync(serverUrl, syncKey, items);
    items = merge(items, remote);
    await persist();
    setMsg('Cloud synced · ' + new Date().toLocaleTimeString());
    draw();
  } catch (e) {
    setMsg(e.message || 'Cloud sync failed');
  }
}

function makeCard(a) {
  const cat = categorizeItem(a);
  const now = Date.now();
  const ms = Number.isFinite(a.end) ? a.end - now : Infinity;
  const article = el('article', { className: ms > 0 && ms < 6e5 ? 'urgent' : '' });

  const photo = el('div', { className: 'photo' });
  const tick = el('input', {
    type: 'checkbox',
    className: 'pick',
    checked: picked.has(a.url),
    ariaLabel: 'Select ' + (a.title || a.url),
    onchange: () => { tick.checked ? picked.add(a.url) : picked.delete(a.url); updateBulkCount(); }
  });
  const blank = () => photo.replaceChildren(tick, el('small', { textContent: 'No photo yet' }));
  const imgUrl = cleanImageUrl(a.image || '');
  if (imgUrl) {
    photo.append(tick, el('img', { src: imgUrl, alt: '', loading: 'lazy', referrerPolicy: 'no-referrer', onerror: blank }));
  } else {
    blank();
  }

  const count = el('b', { className: 'count' });
  if (Number.isFinite(a.end)) {
    count.dataset.end = String(a.end);
    count.textContent = left(a.end, now);
    count.className = 'count ' + (ms > 0 && ms < 6e5 ? 'now' : ms > 0 && ms < 36e5 ? 'soon' : '');
  } else {
    count.textContent = 'No end time';
  }

  const link = el('a', { textContent: a.title || a.url || 'Untitled auction', target: '_blank', rel: 'noopener noreferrer' });
  if (isSafeHttpUrl(a.url)) link.href = a.url;

  const badge = el('span', { className: 'badge', textContent: cat });
  const dotHex = resolveOwnerColor(a.ownerColor);
  if (dotHex) article.style.borderLeft = `3px solid ${dotHex}`;
  const dotEl = dotHex ? el('span', { className: 'owner-dot', title: `Tag: ${a.ownerColor}` }) : null;
  if (dotEl) dotEl.style.background = dotHex;
  const badges = el('div', { className: 'badges' }, ...(dotEl ? [dotEl] : []), badge);
  const priceEl = el('span', { className: 'price', textContent: formatCost(a) });

  const catSelect = el('select', {
    ariaLabel: 'Category',
    onchange: e => change(a, { category: e.target.value || undefined })
  }, new Option('Auto (' + categorizeItem({ ...a, category: undefined }) + ')', ''), ...ITEM_CATEGORIES.map(c => new Option(c, c)));
  catSelect.value = a.category || '';

  const field = (name, label) => el('input', {
    placeholder: label, ariaLabel: label, value: a[name] || '',
    onchange: e => change(a, { [name]: e.target.value })
  });

  const endInput = el('input', {
    type: 'datetime-local',
    ariaLabel: 'Set end time',
    onchange: e => {
      const t = wallToUtc(e.target.value, displayZone || deviceZone);
      if (t !== null) change(a, { end: t, manual: true, sent: [], moved: Date.now() });
    }
  });

  const details = el('details', {
    open: opened.has(a.url),
    ontoggle: () => details.open ? opened.add(a.url) : opened.delete(a.url)
  },
  el('summary', { textContent: 'Edit details' }),
  el('label', {}, 'Category', catSelect),
  el('label', {}, 'End time', endInput),
  el('label', {}, 'Current bid', field('price', 'Current bid')),
  el('label', {}, 'Shipping (incl. handling)', field('shipping', 'Shipping cost')),
  el('label', {}, 'Notes', field('note', 'Notes')),
  el('button', { type: 'button', textContent: 'Remove', onclick: () => change(a, { deleted: true }) }));

  article.append(
    photo,
    el('div', { className: 'line' }, count, priceEl),
    link,
    badges,
    a.end ? el('small', { textContent: 'Ends ' + formatDate(a.end) }) : el('small', { textContent: 'Add an end time under Edit details' })
  );
  if (a.shippingEstimate && a.handling) {
    article.append(el('small', { textContent: `Ship ${a.shippingEstimate} + Handling ${a.handling}` }));
  }
  article.append(details);
  return article;
}

function updateBulkCount() {
  if ($('pickedCount')) $('pickedCount').textContent = `${picked.size} selected`;
  if ($('undoBtn')) $('undoBtn').hidden = !undoSnapshot;
}

function tickCountdowns() {
  const now = Date.now();
  for (const b of document.querySelectorAll('#cards b[data-end]')) {
    const t = Number(b.dataset.end);
    if (!Number.isFinite(t)) continue;
    const ms = t - now;
    b.textContent = left(t, now);
    b.className = 'count ' + (ms > 0 && ms < 6e5 ? 'now' : ms > 0 && ms < 36e5 ? 'soon' : '');
    const card = b.closest('article');
    if (card) card.classList.toggle('urgent', ms > 0 && ms < 6e5);
  }
}

function draw() {
  if (isFocusedInCards()) return;
  const now = Date.now();
  const base = liveItems().filter(a => !upcomingOnly || (Number.isFinite(a.end) && a.end > now));
  const counts = countByCategory(base);

  const pills = FILTER_CATEGORIES.filter(c => c !== 'Other' || counts.Other > 0);
  $('cats').replaceChildren(...pills.map(c => el('button', {
    type: 'button',
    textContent: `${c} (${counts[c] || 0})`,
    ariaPressed: String(c === activeCategory),
    onclick: () => { activeCategory = c; draw(); }
  })));

  const q = ($('q').value || '').trim().toLowerCase();
  const sortMode = $('sort').value;
  const list = base
    .filter(a =>
      (activeCategory === 'All' || categorizeItem(a) === activeCategory) &&
      (!q || `${a.title || ''} ${a.url || ''} ${a.note || ''} ${a.ownerColor || ''} ${categorizeItem(a)}`.toLowerCase().includes(q))
    )
    .sort((a, b) => compareAuctions(sortMode, a, b));

  $('totalToggle').ariaPressed = String(includeShipping);
  $('totalToggle').textContent = includeShipping ? 'Shipping included' : 'Bid only';
  $('upcomingOnly').ariaPressed = String(upcomingOnly);
  $('selectAll').onclick = () => { list.forEach(a => picked.add(a.url)); updateBulkCount(); draw(); };
  updateBulkCount();

  if (!list.length) {
    $('cards').replaceChildren(el('div', {
      className: 'empty',
      textContent: base.length
        ? 'No items match this filter.'
        : 'No saved auctions yet. Click the Save pill on ShopGoodwill, eBay, or Depop, or save from the extension popup.'
    }));
    return;
  }

  $('cards').replaceChildren(...list.map(makeCard));
}

function downloadBlob(content, type, filename) {
  const blobUrl = URL.createObjectURL(new Blob([content], { type }));
  el('a', { href: blobUrl, download: filename }).click();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

const csvCell = v => '"' + String(v ?? '').replace(/"/g, '""') + '"';

async function bulkPatch(patch) {
  const chosen = [...picked].map(u => items[u]).filter(Boolean);
  if (!chosen.length) return;
  undoSnapshot = chosen.map(a => ({ ...a }));
  const now = Date.now();
  chosen.forEach(a => Object.assign(a, patch, { updated: now }));
  picked.clear();
  await persist();
  draw();
}

// Wire controls
$('q').oninput = draw;
$('sort').onchange = draw;
$('totalToggle').onclick = () => { includeShipping = !includeShipping; draw(); };
$('upcomingOnly').onclick = () => { upcomingOnly = !upcomingOnly; draw(); };
$('bulkPass').onclick = () => bulkPatch({ status: 'Passed' });
$('bulkRemove').onclick = () => bulkPatch({ deleted: true });
$('undoBtn').onclick = async () => {
  if (!undoSnapshot) return;
  const now = Date.now();
  undoSnapshot.forEach(a => { items[a.url] = { ...a, updated: now }; });
  undoSnapshot = null;
  await persist();
  draw();
};

$('exportJson').onclick = () => {
  downloadBlob(JSON.stringify(items, null, 2), 'application/json', 'auction-radar-export.json');
  setMsg('Exported JSON snapshot.');
};

$('exportCsv').onclick = () => {
  const header = ['Title', 'Category', 'Tag Color', 'Bid', 'Shipping', 'Total', 'Ends', 'Status', 'URL'].join(',');
  const rows = liveItems().map(a => {
    const p = parseBidNum(a.price);
    const s = parseBidNum(a.shipping);
    const tot = p !== null && s !== null ? '$' + (p + s).toFixed(2) : (p !== null ? '$' + p.toFixed(2) : '');
    return [a.title, categorizeItem(a), resolveOwnerColor(a.ownerColor) ? a.ownerColor : '', a.price, a.shipping, tot, a.end ? new Date(a.end).toISOString() : '', a.status || 'Watching', a.url]
      .map(csvCell).join(',');
  });
  downloadBlob([header, ...rows].join('\n'), 'text/csv;charset=utf-8', 'auction-radar-export.csv');
  setMsg('Exported CSV.');
};

$('importFile').onchange = async e => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (!isPlainObject(parsed)) throw new Error('Invalid');
    items = merge(items, parsed);
    await persist();
    setMsg('Imported items successfully.');
    draw();
  } catch {
    setMsg('That file is not a valid Auction Radar JSON export.');
  }
  e.target.value = '';
};

for (const z of new Set([deviceZone, ...Intl.supportedValuesOf('timeZone')])) $('zone').add(new Option(z));
$('zone').onchange = () => { displayZone = $('zone').value || deviceZone; draw(); };

$('server').onchange = async () => {
  const val = $('server').value.trim();
  if (val && !isValidSyncServer(val)) {
    setMsg('Cloudflare Sync URL must start with https://');
    return;
  }
  serverUrl = val;
  await chrome.storage.local.set({ server: val });
  setMsg(val ? 'Cloud sync URL saved.' : 'Cloud sync optional — saving locally.');
};

$('key').onchange = async () => {
  syncKey = $('key').value.trim();
  await chrome.storage.local.set({ key: syncKey });
};

$('syncNow').onclick = runSync;

// Initial load from chrome.storage.local
const stored = await chrome.storage.local.get(['items', 'server', 'key', 'ownerColor']);
items = isPlainObject(stored?.items) ? stored.items : {};
serverUrl = typeof stored?.server === 'string' ? stored.server : '';
ownerColor = resolveOwnerColor(stored?.ownerColor) ? stored.ownerColor : pickDefaultOwnerColor();
if (!stored?.ownerColor) await chrome.storage.local.set({ ownerColor });
syncKey = typeof stored?.key === 'string' && stored.key ? stored.key : generateSyncKey();
if (!stored?.key) await chrome.storage.local.set({ key: syncKey });

$('server').value = serverUrl;
$('key').value = syncKey;
$('zone').value = displayZone;
function renderSwatches() {
  const box = $('swatches');
  if (!box) return;
  box.replaceChildren(...OWNER_COLOR_KEYS.map(key => {
    const btn = el('button', {
      type: 'button',
      className: 'swatch',
      title: `Tag color: ${key}`,
      ariaLabel: `${key} tag color`,
      ariaPressed: String(ownerColor === key),
      onclick: async () => {
        ownerColor = key;
        await chrome.storage.local.set({ ownerColor });
        renderSwatches();
      }
    });
    btn.style.background = OWNER_COLORS[key];
    return btn;
  }));
}
renderSwatches();

// Live updates when floating Save pill or popup writes to chrome.storage.local
chrome.storage.onChanged?.addListener?.((changes, area) => {
  if (area !== 'local') return;
  if (changes.items && isPlainObject(changes.items.newValue)) {
    items = changes.items.newValue;
    $('liveStatus').textContent = 'Updated live · ' + new Date().toLocaleTimeString();
    draw();
  }
});

draw();
setInterval(tickCountdowns, 1000);
