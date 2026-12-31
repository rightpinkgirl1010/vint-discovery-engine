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

const start = () => { chrome.alarms.create('tick', { periodInMinutes: 1 }); tick(); };
chrome.runtime.onInstalled.addListener(start);
chrome.runtime.onStartup.addListener(start);
chrome.alarms.onAlarm.addListener(tick);
chrome.runtime.onMessage.addListener(() => { tick(); });
chrome.notifications.onClicked.addListener(url => {
  if (isSafeHttpUrl(url)) chrome.tabs.create({ url });
});
