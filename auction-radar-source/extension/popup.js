import { parseStamp, wallToUtc, show, left } from './time.js';
import { isValidSyncServer } from './merge.js';
import { categorizeItem, generateSyncKey, splitPopupTabs, OWNER_COLORS, OWNER_COLOR_KEYS, pickDefaultOwnerColor, resolveOwnerColor } from './categories.js';

const $ = id => document.getElementById(id);
const local = Intl.DateTimeFormat().resolvedOptions().timeZone;
for (const z of new Set([local, ...Intl.supportedValuesOf('timeZone')])) $('zone').add(new Option(z));

const isSafeHttpUrl = url => {
  if (typeof url !== 'string') return false;
  try {
    return /^https?:$/.test(new URL(url).protocol);
  } catch {
    return false;
  }
};
const isSafeImageUrl = url => typeof url === 'string' && /^https?:|^data:image\//i.test(url.trim());
const cleanImageUrl = url => {
  if (typeof url !== 'string') return '';
  const cleaned = url.trim().replace(/\\/g, '/');
  return isSafeImageUrl(cleaned) ? cleaned : '';
};

const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
let url = null;
if (tab?.url && isSafeHttpUrl(tab.url)) {
  const u = new URL(tab.url);
  u.hash = '';
  [...u.searchParams.keys()].filter(k => /^(utm_|fbclid|gclid)/.test(k)).forEach(k => u.searchParams.delete(k));
  url = u.href;
}

let page = {};
if (url && typeof tab?.id === 'number') {
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['extractors.js'] });
    const res = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => globalThis.AuctionRadarExtractors?.extractListing(document, location.href, Date.now()) || {}
    });
    if (res?.[0]?.result && typeof res[0].result === 'object') page = res[0].result;
  } catch {}
}

let { items = {} } = await chrome.storage.local.get('items');
if (!items || typeof items !== 'object' || Array.isArray(items)) items = {};
let activeTab = 'saved';
const old = url && !items[url]?.deleted ? items[url] : undefined;
const detected = typeof page.end === 'number' && Number.isFinite(page.end)
  ? page.end
  : parseStamp(page.end);
const end = old?.manual ? old.end : detected ?? old?.end ?? null;

$('title').value = old?.title || page.title || '';
$('price').value = page.price ?? old?.price ?? '';
$('ship').value = page.shipping ?? old?.shipping ?? '';

const rawImg = cleanImageUrl(page.image || old?.image || '');
if (rawImg) {
  $('img').referrerPolicy = 'no-referrer';
  $('img').src = rawImg;
} else {
  $('img').remove();
}

if (!url) {
  $('status').textContent = 'Open an http or https listing page to save it.';
  $('save').disabled = true;
} else {
  const breakdown = page.shippingEstimate && page.handling
    ? ` · Ship ${page.shippingEstimate} + Hand ${page.handling}`
    : '';
  const autoCat = categorizeItem({ title: $('title').value, url, category: old?.category });
  $('status').textContent = (end ? `Ends ${show(end)} (${old?.manual ? 'entered by you' : 'read from page'})` : 'Ending time unknown') + breakdown + ` · ${autoCat}`;
}

async function store() { await chrome.storage.local.set({ items }); chrome.runtime.sendMessage('tick'); render(); }
function update(a, newEnd, price) { // extensions reset reminders; price changes are logged
  if (!Array.isArray(a.sent)) a.sent = [];
  if (!Array.isArray(a.history)) a.history = [];
  if (newEnd !== a.end) { if (a.end) a.moved = Date.now(); a.end = newEnd; a.sent = []; }
  if (price && price !== a.history.at(-1)?.price) a.history.push({ price, at: Date.now() });
  a.price = price; a.shipping = $('ship').value; a.updated = Date.now(); a.deleted = false;
  a.category = a.category || categorizeItem(a);
}

if (old) {
  if (end !== old.end || $('price').value !== old.price || $('ship').value !== (old.shipping ?? '')) update(old, end, $('price').value);
  $('save').textContent = 'Update saved auction';
  store();
}

$('save').onclick = () => {
  if (!url) return;
  let newEnd = end, manual = old?.manual ?? false;
  if ($('end').value) {
    newEnd = wallToUtc($('end').value, $('zone').value); manual = true;
    if (newEnd === null) return $('status').textContent = 'That time is skipped by daylight saving. Pick another.';
  }
  const a = items[url] ??= { url, end: null, sent: [], history: [] };
  const safeImg = cleanImageUrl(page.image) || cleanImageUrl(a.image);
  const nextTitle = $('title').value;

  Object.assign(a, {
    title: nextTitle,
    image: safeImg || undefined,
    handling: page.handling || a.handling || '',
    shippingEstimate: page.shippingEstimate || a.shippingEstimate || '',
    category: old?.category || categorizeItem({ title: nextTitle, url }),
    ...(ownerColor ? { ownerColor } : (a.ownerColor ? { ownerColor: a.ownerColor } : {})),
    manual
  });
  update(a, newEnd, String($('price').value));
  $('status').textContent = `Saved locally (${a.category}) · instant dashboard ready.` + (newEnd ? ` Ends ${show(newEnd)}` : '');
  store();
};

$('copyExport').onclick = async () => {
  const payload = JSON.stringify(items, null, 2);
  try {
    await navigator.clipboard.writeText(payload);
    $('status').textContent = 'Copied Export JSON — paste or import into Attic Radar / dashboard.';
  } catch {
    $('status').textContent = 'Clipboard blocked. Open the dashboard or use Export in Settings.';
  }
};

$('openDash').onclick = async () => {
  const { dashboardUrl = '' } = await chrome.storage.local.get('dashboardUrl');
  if (dashboardUrl && isValidSyncServer(dashboardUrl)) {
    chrome.tabs.create({ url: dashboardUrl });
    return;
  }
  // Never send users to the extension's internal dashboard. Open the public Auction Radar page.
  chrome.tabs.create({ url: 'https://rightpinkgirl1010.github.io/vint-discovery-engine/auction-radar/' });
};

function setTab(next) {
  activeTab = next;
  if ($('tabSaved')) $('tabSaved').setAttribute('aria-selected', String(next === 'saved'));
  if ($('tabUpcoming')) $('tabUpcoming').setAttribute('aria-selected', String(next === 'upcoming'));
  render();
}
if ($('tabSaved')) $('tabSaved').onclick = () => setTab('saved');
if ($('tabUpcoming')) $('tabUpcoming').onclick = () => setTab('upcoming');

function tickCountdowns() {
  const now = Date.now();
  const { saved, upcoming } = splitPopupTabs(items, now);
  if ($('tabSaved')) $('tabSaved').textContent = `Saved (${saved.length})`;
  if ($('tabUpcoming')) $('tabUpcoming').textContent = `Upcoming (${upcoming.length})`;
  for (const b of document.querySelectorAll('#list b[data-end]')) {
    const t = Number(b.dataset.end);
    b.textContent = Number.isFinite(t) ? left(t, now) : 'Time unknown';
  }
}

function render() {
  const now = Date.now();
  const { saved, upcoming } = splitPopupTabs(items, now);
  if ($('tabSaved')) $('tabSaved').textContent = `Saved (${saved.length})`;
  if ($('tabUpcoming')) $('tabUpcoming').textContent = `Upcoming (${upcoming.length})`;
  const shown = activeTab === 'upcoming' ? upcoming : saved;

  if (!shown.length) {
    const empty = document.createElement('li');
    empty.className = 'empty';
    empty.textContent = activeTab === 'upcoming'
      ? 'No upcoming auctions right now.'
      : 'No saved auctions yet.';
    $('list').replaceChildren(empty);
    return;
  }

  $('list').replaceChildren(...shown.map(a => {
    const li = document.createElement('li');
    const link = document.createElement('a');
    const b = document.createElement('b');
    const badge = document.createElement('span');
    const x = document.createElement('button');

    if (isSafeHttpUrl(a.url)) link.href = a.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = a.title || a.url || 'Untitled auction';

    badge.className = 'badge';
    badge.textContent = categorizeItem(a);

    if (Number.isFinite(a.end)) {
      b.dataset.end = String(a.end);
      b.textContent = left(a.end, now);
    } else {
      b.textContent = 'Time unknown';
    }

    const hist = Array.isArray(a.history) ? a.history : [];
    x.textContent = 'Remove';
    x.onclick = () => { items[a.url] = { ...a, deleted: true, updated: Date.now() }; store(); };
    const dotHex = resolveOwnerColor(a.ownerColor);
    const dot = dotHex ? Object.assign(document.createElement('span'), { className: 'owner-dot', title: `Tag: ${a.ownerColor}` }) : '';
    if (dot) { dot.style.background = dotHex; li.style.borderLeft = `2px solid ${dotHex}`; }
    li.append(dot, link, document.createElement('br'), b, badge, hist.length ? ` ${hist.map(h => h.price).join(' → ')}` : '', x);
    return li;
  }));
}

// Auto-generate a 64-hex sync key on first load if none exists
const storedSync = await chrome.storage.local.get(['ownerColor', 'server', 'dashboardUrl', 'key']);
let ownerColor = resolveOwnerColor(storedSync.ownerColor) ? storedSync.ownerColor : pickDefaultOwnerColor();
if (!storedSync.ownerColor) await chrome.storage.local.set({ ownerColor });
if (!storedSync.key) {
  const freshKey = generateSyncKey();
  await chrome.storage.local.set({ key: freshKey });
  storedSync.key = freshKey;
}

function renderSwatches() {
  const box = $('swatches');
  if (!box) return;
  box.replaceChildren(...OWNER_COLOR_KEYS.map(key => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'swatch';
    btn.style.background = OWNER_COLORS[key];
    btn.setAttribute('aria-label', `${key} tag color`);
    btn.setAttribute('aria-pressed', String(ownerColor === key));
    btn.onclick = async () => { ownerColor = key; await chrome.storage.local.set({ ownerColor }); renderSwatches(); };
    return btn;
  }));
}
renderSwatches();
for (const id of ['server', 'dashboardUrl', 'key']) {
  $(id).value = storedSync[id] || '';
  $(id).onchange = async () => {
    const val = $(id).value.trim();
    if ((id === 'server' || id === 'dashboardUrl') && val && !isValidSyncServer(val)) {
      $('status').textContent = `${id === 'server' ? 'Cloudflare Sync URL' : 'Dashboard URL'} must start with https://`;
      return;
    }
    await chrome.storage.local.set({ [id]: val });
    chrome.runtime.sendMessage('tick');
  };
}
$('showKey').onclick = () => {
  const visible = $('key').type === 'text';
  $('key').type = visible ? 'password' : 'text';
  $('showKey').textContent = visible ? 'Show key' : 'Hide key';
};
$('copyKey').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('key').value);
    $('status').textContent = 'Sync key copied. Paste this same key into the dashboard Settings.';
  } catch {
    $('status').textContent = 'Copy blocked. Click Show key, select the key, then press Ctrl+C.';
  }
};
render(); setInterval(tickCountdowns, 1000);

const WATCH_TERMS_KEY = 'atticRadarWatchTerms';
const WATCH_SEEN_KEY = 'atticRadarWatchSeen';
const WATCH_INIT_KEY = 'atticRadarWatchInitialized';
const WATCH_EXCLUDED = /\\b(?:sean(?:\\s+john)?|akademiks|mystery(?:\\s+bundle)?)\\b/i;

async function renderRadarWatches() {
  const stored = await chrome.storage.local.get(WATCH_TERMS_KEY);
  const terms = Array.isArray(stored[WATCH_TERMS_KEY]) ? stored[WATCH_TERMS_KEY] : [];
  const list = $('watchList');
  if (!list) return;
  if (!terms.length) {
    const empty = document.createElement('li');
    empty.className = 'empty';
    empty.textContent = 'No saved searches yet.';
    list.replaceChildren(empty);
    return;
  }
  list.replaceChildren(...terms.map(term => {
    const li = document.createElement('li');
    const label = document.createElement('span');
    const remove = document.createElement('button');
    label.textContent = term;
    remove.type = 'button';
    remove.textContent = 'Remove';
    remove.onclick = async () => {
      const next = terms.filter(value => value !== term);
      const state = await chrome.storage.local.get([WATCH_SEEN_KEY, WATCH_INIT_KEY]);
      const seen = state[WATCH_SEEN_KEY] && typeof state[WATCH_SEEN_KEY] === 'object' ? { ...state[WATCH_SEEN_KEY] } : {};
      const initialized = state[WATCH_INIT_KEY] && typeof state[WATCH_INIT_KEY] === 'object' ? { ...state[WATCH_INIT_KEY] } : {};
      delete seen[String(term).toLowerCase()];
      delete initialized[String(term).toLowerCase()];
      await chrome.storage.local.set({ [WATCH_TERMS_KEY]: next, [WATCH_SEEN_KEY]: seen, [WATCH_INIT_KEY]: initialized });
      if ($('watchStatus')) $('watchStatus').textContent = 'Search removed.';
      await renderRadarWatches();
      try { chrome.runtime.sendMessage('tick'); } catch {}
    };
    li.append(label, remove);
    return li;
  }));
}

async function addRadarWatch() {
  const input = $('watchQuery');
  const status = $('watchStatus');
  const term = String(input?.value || '').trim().replace(/\\s+/g, ' ').slice(0, 80);
  if (!term) { if (status) status.textContent = 'Enter a search phrase first.'; return; }
  if (WATCH_EXCLUDED.test(term)) { if (status) status.textContent = 'That search contains an excluded term.'; return; }
  const stored = await chrome.storage.local.get(WATCH_TERMS_KEY);
  const terms = Array.isArray(stored[WATCH_TERMS_KEY]) ? stored[WATCH_TERMS_KEY] : [];
  if (terms.some(value => String(value).toLowerCase() === term.toLowerCase())) {
    if (status) status.textContent = 'That search is already being watched.';
    return;
  }
  if (terms.length >= 20) { if (status) status.textContent = 'You can save up to 20 searches.'; return; }
  await chrome.storage.local.set({ [WATCH_TERMS_KEY]: [...terms, term] });
  input.value = '';
  if (status) status.textContent = 'Added. The first check establishes a baseline; future new listings can trigger alerts.';
  await renderRadarWatches();
  try { chrome.runtime.sendMessage('tick'); } catch {}
}
if ($('addWatch')) $('addWatch').addEventListener('click', addRadarWatch);
if ($('watchQuery')) $('watchQuery').addEventListener('keydown', event => { if (event.key === 'Enter') addRadarWatch(); });
renderRadarWatches();

