import { wallToUtc, left, due } from './time.js';
import { merge, sync, fetchPublic, isValidSyncServer } from './merge.js';
import { FILTER_CATEGORIES, ITEM_CATEGORIES, categorizeItem, countByCategory, compareAuctions, OWNER_COLORS, OWNER_COLOR_KEYS, pickDefaultOwnerColor, resolveOwnerColor } from './categories.js';

const $ = id => document.getElementById(id);
const get = (k, d) => { try { return JSON.parse(localStorage.getItem('ar-' + k)) ?? d; } catch { return d; } };
const set = (k, v) => localStorage.setItem('ar-' + k, JSON.stringify(v));
const isPlainObject = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const isSafeHttpUrl = url => {
  if (typeof url !== 'string') return false;
  try { return /^https?:$/.test(new URL(url).protocol); } catch { return false; }
};
let items = isPlainObject(get('items', {})) ? get('items', {}) : {}, view = 'Overview', activeCategory = 'All';
const device = Intl.DateTimeFormat().resolvedOptions().timeZone;
const zone = () => get('zone', '') || device;
const fmt = (t, o) => new Intl.DateTimeFormat(undefined, { timeZone: zone(), ...o }).format(t);
const full = t => fmt(t, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: !get('h24', false), timeZoneName: 'short' });
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const live = () => Object.values(items).filter(a => a && typeof a === 'object' && !a.deleted);
function change(a, patch) { Object.assign(a, patch, { updated: Date.now() }); set('items', items); draw(); push(); }
async function pullPublic() {
  const server = get('server', '') || 'https://auction-radar-sync.attic-radar-feedback.workers.dev';
  try {
    const remote = await fetchPublic(server);
    const combined = merge(remote, items);
    if (JSON.stringify(combined) !== JSON.stringify(items)) {
      items = combined;
      set('items', items);
      draw();
    }
    $('msg').textContent = 'Public auctions loaded · ' + live().length + ' listings';
  } catch (e) {
    $('msg').textContent = e.message;
  }
}
async function push() {
  const server = get('server', ''), key = get('key', '');
  if (!server || !key) return;
  if (!isValidSyncServer(server)) { $('msg').textContent = 'Sync server must use https://'; return; }
  try { const r = await sync(server, key, items); items = merge(items, r); set('items', items); $('msg').textContent = 'Synced ' + full(Date.now()); draw(); }
  catch (e) { $('msg').textContent = e.message; }
}
const within = ms => a => a.end > Date.now() && a.end - Date.now() < ms;
const today = a => a.end > Date.now() && fmt(a.end, {}) === fmt(Date.now(), {});
const active = a => !a.status || a.status === 'Watching';
const views = {
  Overview: within(864e5), 'All auctions': () => true, 'Ending soon': within(864e5), Saved: active, 'Auction events': a => a.event,
  Calendar: a => a.end > Date.now(), Notifications: () => false, Won: a => a.status === 'Won', Passed: a => a.status === 'Passed',
  Settings: () => false, Help: () => false,
  'Ending today': today, 'Within 1 hour': within(36e5), 'Within 10 minutes': within(6e5), Active: a => active(a) && !(a.end <= Date.now()),
  'Recently updated': a => Date.now() - a.updated < 864e5
};
const menu = Object.keys(views).slice(0, 11);
function go(v) { view = v; if (v === 'Settings') $('settings').open = true; draw(); }
const opened = new Set(), picked = new Set();
let undo = null;
const bucket = a => !a.end ? 'Needs an end time' : within(6e5)(a) ? 'Right now: under 10 minutes' : within(36e5)(a) ? 'Within the hour' : today(a) ? 'Later today' : 'Coming up';
function save() { set('items', items); draw(); push(); }
function bulk(patch) {
  const chosen = [...picked].map(u => items[u]).filter(Boolean);
  if (!chosen.length) return;
  undo = chosen.map(a => ({ ...a }));
  chosen.forEach(a => Object.assign(a, patch, { updated: Date.now() }));
  picked.clear(); save();
}
const cash = v => /^[\d.,]+$/.test(v) ? '$' + v : String(v);
const num = v => { const t = String(v ?? '').trim(); return /^free( shipping)?$/i.test(t) ? 0 : /^\$?\s*\d[\d,]*(\.\d+)?$/.test(t) ? +t.replace(/[^\d.]/g, '') : null; };
const usd = n => '$' + n.toFixed(2);
function cost(a) {
  const price = num(a.price), ship = num(a.shipping);
  if (!a.price) return '';
  if (!get('total', false)) return cash(a.price);
  if (price === null) return cash(a.price) + ', total unknown';
  return ship === null ? usd(price) + ' + unknown shipping' : usd(price + ship) + ' with shipping';
}
function isFocusedInCards() {
  const ae = document.activeElement;
  return typeof ae?.matches === 'function' && ae.matches('#cards input:not([type=checkbox]), #cards select, #cards textarea');
}
function row(a) {
  const tick = el('input', { type: 'checkbox', checked: picked.has(a.url), ariaLabel: 'Select ' + (a.title || a.url), onchange: () => { tick.checked ? picked.add(a.url) : picked.delete(a.url); draw(); } });
  const pic = el('div', { className: 'thumb' }); if (/^https?:|^data:image\//i.test(a.image || '')) pic.append(el('img', { src: a.image, alt: '', referrerPolicy: 'no-referrer' }));
  const link = el('a', { textContent: a.title || a.url, target: '_blank', rel: 'noopener noreferrer' }); if (isSafeHttpUrl(a.url)) link.href = a.url;
  const count = el('b'); if (a.end) count.dataset.end = a.end; else count.textContent = 'No end time';
  return el('div', { className: 'item' }, tick, pic, link, el('span', { textContent: cost(a) }), count);
}
function card(a) {
  const cat = categorizeItem(a);
  const c = el('article'), link = el('a', { textContent: a.title || a.url, target: '_blank', rel: 'noopener noreferrer' });
  if (isSafeHttpUrl(a.url)) link.href = a.url;
  const photo = el('div', { className: 'photo' });
  const blank = () => photo.replaceChildren(el('small', { textContent: 'No photo yet' }));
  if (/^https?:|^data:image\//i.test(a.image || '')) photo.append(el('img', { src: a.image, alt: '', loading: 'lazy', referrerPolicy: 'no-referrer', onerror: blank })); else blank();
  const count = el('b', { className: 'count' }); count.dataset.end = a.end || '';
  const field = (name, label) => el('input', { placeholder: label, ariaLabel: label, value: a[name] || '', onchange: e => change(a, { [name]: e.target.value }) });
  const status = el('select', { ariaLabel: 'Status', onchange: e => change(a, { status: e.target.value }) }, ...['Watching', 'Won', 'Lost', 'Passed'].map(s => new Option(s)));
  status.value = a.status || 'Watching';
  const catSelect = el('select', {
    ariaLabel: 'Category',
    onchange: e => change(a, { category: e.target.value || undefined })
  }, new Option('Auto (' + categorizeItem({ ...a, category: undefined }) + ')', ''), ...ITEM_CATEGORIES.map(cName => new Option(cName, cName)));
  catSelect.value = a.category || '';
  const end = el('input', { type: 'datetime-local', ariaLabel: 'Set end time in your display zone', onchange: e => {
    const t = wallToUtc(e.target.value, zone()); if (t !== null) change(a, { end: t, manual: true, sent: [], moved: Date.now() }); } });
  const edit = el('details', { open: opened.has(a.url), ontoggle: () => edit.open ? opened.add(a.url) : opened.delete(a.url) }, el('summary', { textContent: 'Edit details' }),
    el('label', {}, 'End time', end), el('label', {}, 'Category', catSelect), field('price', 'Current bid'), field('shipping', 'Shipping cost'), field('max', 'My maximum bid'), field('folder', 'Folder'), field('event', 'Sale or event'), field('note', 'Notes'), status,
    el('button', { textContent: 'Remove', onclick: () => change(a, { deleted: true }) }));
  const price = el('span', { className: 'price', textContent: cost(a) });
  c.append(photo, el('div', { className: 'line' }, a.end ? count : el('b', { textContent: 'No end time' }), price), link,
    el('small', { className: 'cat-tag', textContent: cat }),
    ...(resolveOwnerColor(a.ownerColor) ? [(() => { const d = el('span', { className: 'owner-dot', title: `Tag: ${a.ownerColor}` }); d.style.background = resolveOwnerColor(a.ownerColor); c.style.borderLeft = `3px solid ${resolveOwnerColor(a.ownerColor)}`; return d; })()] : []),
    el('small', { textContent: a.end ? 'Ends ' + full(a.end) + (a.manual ? ', entered by you' : '') : 'Add one under Edit details' }));
  const maxBid = num(a.max), curBid = num(a.price);
  if (maxBid !== null && curBid !== null && curBid >= maxBid) c.append(el('small', { className: 'now', textContent: 'At or over your maximum' }));
  if (Array.isArray(a.history) && a.history.length > 1) c.append(el('small', { textContent: 'Bids seen: ' + a.history.map(h => h.price).join(' → ') }));
  c.append(edit);
  return c;
}
function draw() {
  if (isFocusedInCards()) return;
  const all = live(), over = view === 'Overview', hour = +fmt(Date.now(), { hour: 'numeric', hourCycle: 'h23' });
  $('hello').textContent = `Good ${hour < 12 ? 'morning' : hour < 18 ? 'afternoon' : 'evening'}`;
  $('page').textContent = view; $('date').textContent = fmt(Date.now(), { weekday: 'long', month: 'long', day: 'numeric' });
  $('nav').replaceChildren(...menu.map(v => el('button', { textContent: v, ariaCurrent: v === view ? 'page' : 'false', onclick: () => go(v) })));
  $('sort').hidden = $('folder').hidden = over; $('feed').hidden = !over; $('help').hidden = view !== 'Help'; $('settings').hidden = view !== 'Settings'; $('notes').hidden = view !== 'Notifications';
  $('stats').replaceChildren(...[['Total saved', 'All auctions'], ['Ending today', 'Ending today'], ['Ending within 1 hour', 'Within 1 hour'], ['Ending within 10 minutes', 'Within 10 minutes'], ['Active auctions', 'Active'], ['Recently updated', 'Recently updated']]
    .map(([label, v]) => el('button', { onclick: () => go(v) }, el('b', { textContent: all.filter(views[v]).length }), el('small', { textContent: label }))));

  const viewBase = all.filter(a => over ? active(a) && !(a.end <= Date.now()) : views[view](a));
  const counts = countByCategory(viewBase);
  if ($('cats')) {
    $('cats').hidden = ['Settings', 'Help', 'Notifications'].includes(view);
    const pills = FILTER_CATEGORIES.filter(c => c !== 'Other' || counts.Other > 0);
    $('cats').replaceChildren(...pills.map(c => el('button', {
      type: 'button',
      textContent: `${c} (${counts[c] || 0})`,
      ariaPressed: String(c === activeCategory),
      onclick: () => { activeCategory = c; draw(); }
    })));
  }

  const folder = $('folder').value;
  $('folder').replaceChildren(new Option('All folders', ''), ...[...new Set(all.map(a => a.folder).filter(Boolean))].map(f => new Option(f)));
  $('folder').value = folder;
  const sortMode = $('sort').value;
  const q = $('q').value.toLowerCase();
  const group = over ? bucket : view === 'Calendar' ? a => fmt(a.end, { weekday: 'long', month: 'long', day: 'numeric' }) : view === 'Auction events' ? a => a.event : null;
  const list = viewBase
    .filter(a =>
      (activeCategory === 'All' || categorizeItem(a) === activeCategory) &&
      (!$('folder').value || a.folder === $('folder').value) &&
      `${a.title || ''} ${a.url || ''} ${a.event || ''} ${a.note || ''} ${a.ownerColor || ''} ${categorizeItem(a)}`.toLowerCase().includes(q)
    )
    .sort((a, b) => (!group && !over) ? compareAuctions(sortMode, a, b) : ((a.end || 9e15) - (b.end || 9e15)));
  if (over) list.sort((a, b) => !!a.end - !!b.end || (a.end || 0) - (b.end || 0));
  if (view === 'Auction events') list.sort((a, b) => String(a.event || '').localeCompare(String(b.event || '')));
  let head = '';
  const rows = get('rows', false), show = rows ? row : card;
  $('cards').className = rows ? 'rows' : '';
  $('mode').textContent = rows ? 'Show pictures' : 'Show list';
  $('bulk').hidden = !rows;
  $('total').ariaPressed = String(get('total', false));
  $('total').textContent = get('total', false) ? 'Shipping included' : 'Without shipping';
  $('picked').textContent = picked.size + ' selected';
  $('all').onclick = () => { list.forEach(a => picked.add(a.url)); draw(); };
  $('undo').hidden = !undo;
  $('cards').replaceChildren(...list.flatMap(a => group && group(a) !== head ? [el('h3', { textContent: (head = group(a)) + ' (' + list.filter(x => group(x) === head).length + ')' }), show(a)] : [show(a)]));
  $('heading').textContent = '';
  if (!list.length && !['Settings', 'Help', 'Notifications'].includes(view)) $('cards').textContent = over ? 'Nothing to watch. Paste a listing link to start.' : 'Nothing here yet.';
  const events = all.flatMap(a => [...(Array.isArray(a.history) ? a.history : []).map(h => [h.at, `Bid seen at ${h.price}`, a]), ...(a.moved ? [[a.moved, 'End time changed', a]] : [])]).sort((x, y) => y[0] - x[0]).slice(0, 8);
  $('feed').replaceChildren(el('h2', { textContent: 'Recent activity' }), ...(events.length ? events.map(([at, what, a]) => el('p', {}, `${a.title || a.url}: ${what} `, el('small', { textContent: full(at) }))) : [el('small', { textContent: 'Price and end-time changes will appear here.' })]));
  tick();
}
function tick() {
  for (const b of document.querySelectorAll('[data-end]')) {
    const ms = Number(b.dataset.end) - Date.now();
    const urgency = ms > 0 && ms < 6e5 ? 'Ending now · ' : ms > 0 && ms < 36e5 ? 'Ending soon · ' : ''; b.textContent = b.dataset.end ? urgency + left(+b.dataset.end) : '';
    b.className = ms > 0 && ms < 6e5 ? 'now' : ms > 0 && ms < 36e5 ? 'soon' : '';
  }
  const { alerts } = due(live().filter(a => !['Won', 'Lost', 'Passed'].includes(a.status)), Date.now());
  if (!alerts.length) return;
  set('items', items);
  const log = [...alerts.map(a => `${a.title || a.url} ends ${full(a.end)}`), ...get('log', [])].slice(0, 30); set('log', log); showLog();
  if (globalThis.Notification?.permission === 'granted') new Notification('Auctions ending soon', { body: log.slice(0, alerts.length).join('\n') });
}
function showLog() {
  const log = get('log', []); $('bell').textContent = `Alerts ${log.length}`;
  $('notes').replaceChildren(...(log.length ? [...log.map(t => el('p', { textContent: t })), el('button', { textContent: 'Clear', onclick: () => { set('log', []); showLog(); } })] : [el('p', { textContent: 'All quiet — no ending-soon alerts yet.' })]));
}
for (const id of ['q', 'sort', 'folder']) $(id).oninput = draw;
$('add').onclick = () => {
  let u; try { u = new URL($('url').value); } catch { return; }
  if (!/^https?:$/.test(u.protocol)) return;
  u.hash = ''; const a = items[u.href];
  const ownerColor = resolveOwnerColor(get('ownerColor', '')) ? get('ownerColor') : pickDefaultOwnerColor();
  const next = a && !a.deleted ? a : { url: u.href, title: u.hostname, end: null, sent: [], history: [] };
  if (!next.category) next.category = categorizeItem(next);
  if (!next.ownerColor) next.ownerColor = ownerColor;
  change(items[u.href] = next, {}); $('url').value = ''; if (!items[u.href].end) { opened.add(u.href); set('rows', false); go('Overview'); }
};
for (const z of new Set([device, ...Intl.supportedValuesOf('timeZone')])) $('zone').add(new Option(z));
$('zone').add(new Option(`Automatic (${device})`, ''), 0);
$('zone').value = get('zone', ''); $('zone').onchange = () => { set('zone', $('zone').value); draw(); };
$('h24').checked = get('h24', false); $('h24').onchange = () => { set('h24', $('h24').checked); draw(); };
let myColor = resolveOwnerColor(get('ownerColor', '')) ? get('ownerColor') : pickDefaultOwnerColor();
if (!get('ownerColor', '')) set('ownerColor', myColor);
function renderSwatches() {
  const box = $('swatches');
  if (!box) return;
  box.replaceChildren(...OWNER_COLOR_KEYS.map(key => {
    const btn = el('button', { type: 'button', className: 'swatch', title: `Tag color: ${key}`, ariaLabel: `${key} tag color`, ariaPressed: String(myColor === key), onclick: () => { myColor = key; set('ownerColor', key); renderSwatches(); } });
    btn.style.background = OWNER_COLORS[key];
    return btn;
  }));
}
renderSwatches();
for (const id of ['server', 'key']) {
  $(id).value = get(id, '');
  $(id).onchange = () => {
    const val = $(id).value.trim();
    if (id === 'server' && val && !isValidSyncServer(val)) {
      $('msg').textContent = 'Sync server must start with https://';
      return;
    }
    set(id, val);
    push();
  };
}
$('newkey').onclick = () => {
  if (get('key', '')) return $('msg').textContent = 'You already have a key. Copy it to your other devices.';
  $('key').value = [...crypto.getRandomValues(new Uint8Array(32))].map(x => x.toString(16).padStart(2, '0')).join(''); $('key').onchange();
};
$('copy').onclick = () => navigator.clipboard.writeText(get('key', ''));
$('syncnow').onclick = push;
$('alerts').onclick = () => Notification.requestPermission();
$('export').onclick = () => {
  const blobUrl = URL.createObjectURL(new Blob([JSON.stringify(items)], { type: 'application/json' }));
  el('a', { href: blobUrl, download: 'auctions.json' }).click();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
};
$('import').onchange = async e => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (!isPlainObject(parsed)) throw new Error('Invalid format');
    items = merge(items, parsed);
    set('items', items);
    draw();
    push();
  } catch {
    $('msg').textContent = 'That file is not an Auction Radar export.';
  }
};
$('bell').onclick = () => go('Notifications');
$('slim').onclick = () => document.body.classList.toggle('slim');
$('mode').onclick = () => { set('rows', !get('rows', false)); picked.clear(); draw(); };
$('total').onclick = () => { set('total', !get('total', false)); draw(); };
$('pass').onclick = () => bulk({ status: 'Passed' });
$('remove').onclick = () => bulk({ deleted: true });
$('move').onchange = () => { if ($('move').value.trim()) bulk({ folder: $('move').value.trim() }); $('move').value = ''; };
$('undo').onclick = () => { if (!undo) return; undo.forEach(a => items[a.url] = { ...a, updated: Date.now() }); undo = null; save(); };
setInterval(draw, 30000);
showLog(); draw(); pullPublic(); push(); setInterval(tick, 1000); setInterval(push, 60000); setInterval(pullPublic, 60000);
