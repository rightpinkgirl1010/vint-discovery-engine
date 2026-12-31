import { due, left, show } from './time.js';
import { merge, sync } from './merge.js';

const isSafeHttpUrl = url => {
  if (typeof url !== 'string') return false;
  try {
    return /^https?:$/.test(new URL(url).protocol);
  } catch {
    return false;
  }
};

const safeTitle = a => String(a?.title || a?.url || 'Untitled auction').slice(0, 50);

let queue = Promise.resolve();
const tick = () => queue = queue.then(async () => {
  let { items = {}, server, key } = await chrome.storage.local.get(['items', 'server', 'key']);
  if (!items || typeof items !== 'object' || Array.isArray(items)) items = {};
  if (server && key) try {
    const remote = await sync(server, key, items);
    items = merge((await chrome.storage.local.get('items')).items || {}, remote);
  } catch (e) { console.warn(e); }
  const { alerts, next } = due(
    Object.values(items).filter(a => a && typeof a === 'object' && !a.deleted && !['Won', 'Lost', 'Passed'].includes(a.status)),
    Date.now()
  );
  await chrome.storage.local.set({ items });
  const [first] = alerts;
  if (first) {
    const notifId = isSafeHttpUrl(first.url) ? first.url : `auction:${Date.now()}`;
    chrome.notifications.create(notifId, {
      type: 'basic', iconUrl: 'icon.png', priority: 2,
      title: alerts.length > 1 ? `${alerts.length} auctions ending soon` : `Ends in ${left(first.end)}`,
      message: alerts.map(a => `${safeTitle(a)} · ${show(a.end)}`).join('\n')
    });
  }
  if (next < Infinity) chrome.alarms.create('next', { when: next });
}).catch(console.error);


const RADAR_SITE = 'https://rightpinkgirl1010.github.io/vint-discovery-engine/';
const RADAR_DATA_URL = RADAR_SITE + 'data/listings.json';
const WATCH_TERMS_KEY = 'atticRadarWatchTerms';
const WATCH_SEEN_KEY = 'atticRadarWatchSeen';
const WATCH_INIT_KEY = 'atticRadarWatchInitialized';
const RADAR_EXCLUDED = /\\b(?:sean(?:\\s+john)?|akademiks|mystery(?:\\s+bundle)?)\\b/i;

async function checkRadarWatches() {
  try {
    const stored = await chrome.storage.local.get([WATCH_TERMS_KEY, WATCH_SEEN_KEY, WATCH_INIT_KEY]);
    const terms = Array.isArray(stored[WATCH_TERMS_KEY])
      ? [...new Set(stored[WATCH_TERMS_KEY].filter(x => typeof x === 'string').map(x => x.trim()).filter(x => x && x.length <= 80))]
      : [];
    if (!terms.length) return;

    const response = await fetch(RADAR_DATA_URL, { cache: 'no-store' });
    if (!response.ok) throw new Error('Attic Radar feed HTTP ' + response.status);
    const payload = await response.json();
    const listings = Array.isArray(payload) ? payload : (Array.isArray(payload.listings) ? payload.listings : []);
    const seen = stored[WATCH_SEEN_KEY] && typeof stored[WATCH_SEEN_KEY] === 'object' ? { ...stored[WATCH_SEEN_KEY] } : {};
    const initialized = stored[WATCH_INIT_KEY] && typeof stored[WATCH_INIT_KEY] === 'object' ? { ...stored[WATCH_INIT_KEY] } : {};
    const notifications = [];

    for (const term of terms) {
      const key = term.toLowerCase();
      const words = key.split(/\\s+/).filter(Boolean);
      const matches = listings.filter(item => {
        if (!item || typeof item !== 'object' || item.active === false || !item.id) return false;
        const text = [item.title, item.brand, item.description, item.category].filter(Boolean).join(' ');
        return !RADAR_EXCLUDED.test(text) && words.every(word => text.toLowerCase().includes(word));
      });
      const ids = new Set(Array.isArray(seen[key]) ? seen[key].map(String) : []);
      if (!initialized[key]) {
        matches.forEach(item => ids.add(String(item.id)));
        initialized[key] = true;
        seen[key] = [...ids].slice(-1200);
        continue;
      }
      const fresh = [];
      for (const item of matches) {
        const id = String(item.id);
        if (ids.has(id)) continue;
        ids.add(id);
        fresh.push(item);
      }
      seen[key] = [...ids].slice(-1200);
      if (fresh.length) notifications.push({ term, items: fresh });
    }

    await chrome.storage.local.set({
      [WATCH_SEEN_KEY]: seen,
      [WATCH_INIT_KEY]: initialized
    });

    for (const group of notifications) {
      const target = new URL('radar.html', RADAR_SITE);
      target.searchParams.set('q', group.term);
      const notificationId = target.toString();
      const examples = group.items.slice(0, 3).map(item => {
        const price = String(item.price || '').trim();
        return safeTitle(item) + (price ? ' · ' + price : '');
      });
      chrome.notifications.create(notificationId, {
        type: 'basic',
        iconUrl: 'icon.png',
        priority: 1,
        title: group.items.length + ' new Attic Radar find' + (group.items.length === 1 ? '' : 's'),
        message: examples.join('\\n'),
        contextMessage: 'Saved search: ' + group.term
      });
    }
  } catch (error) {
    console.warn('Attic Radar saved-search check failed:', error);
  }
}

const start = () => { chrome.alarms.create('tick', { periodInMinutes: 1 }); chrome.alarms.create('radar-watch', { periodInMinutes: 15 }); tick(); checkRadarWatches(); };
chrome.runtime.onInstalled.addListener(start);
chrome.runtime.onStartup.addListener(start);
chrome.alarms.onAlarm.addListener(alarm => { if (alarm && alarm.name === 'radar-watch') checkRadarWatches(); else tick(); });
chrome.runtime.onMessage.addListener(() => { tick(); checkRadarWatches(); });
chrome.notifications.onClicked.addListener(url => {
  if (isSafeHttpUrl(url)) chrome.tabs.create({ url });
});
