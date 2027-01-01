import { webcrypto } from 'node:crypto';
globalThis.crypto ??= webcrypto;
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { parseStamp, wallToUtc, show, left, due } from './time.js';
import { merge, sync, isValidSyncServer } from './merge.js';
import worker from '../auction-worker/worker.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..');

// --- time.js tests ---
test('time.js: parseStamp guards non-strings, whitespace, missing offset, invalid dates', () => {
  assert.equal(parseStamp(null), null);
  assert.equal(parseStamp(undefined), null);
  assert.equal(parseStamp(12345), null);
  assert.equal(parseStamp('2027-01-15T20:00:00'), null);
  assert.equal(parseStamp('2027-01-15T20:00:00Z'), Date.UTC(2027, 0, 15, 20, 0, 0));
  assert.equal(parseStamp('  2027-01-15T20:00:00+02:00  '), Date.UTC(2027, 0, 15, 18, 0, 0));
  assert.equal(parseStamp('2027-13-99T20:00:00Z'), null);
});

test('time.js: wallToUtc handles invalid input, NaN dates, and invalid time zones', () => {
  assert.equal(wallToUtc('', 'America/New_York'), null);
  assert.equal(wallToUtc(null, 'America/New_York'), null);
  assert.equal(wallToUtc('not-a-date', 'America/New_York'), null);
  assert.equal(wallToUtc('2027-01-15T20:00', 'Invalid/Zone_Name'), null);
  assert.equal(wallToUtc('2027-01-15T20:00', ''), null);
  assert.equal(wallToUtc('2027-03-14T02:30', 'America/New_York'), null);
});

test('time.js: show and left guard NaN and invalid zones', () => {
  assert.equal(show(NaN, 'America/New_York'), 'Unknown');
  assert.equal(show(null, 'America/New_York'), 'Unknown');
  assert.equal(typeof show(Date.UTC(2027, 0, 15, 20, 0), 'Invalid/Zone'), 'string');
  assert.equal(left(NaN, 0), 'Unknown');
  assert.equal(left(Infinity, 0), 'Unknown');
  assert.equal(left(1000, NaN), 'Unknown');
  assert.equal(left(0, 1000), 'Ended');
  assert.equal(left(65_000, 0), '1m 5s');
});

test('time.js: due guards missing sent array, NaN end, and non-object items', () => {
  const items = [
    null,
    'bad',
    { end: NaN },
    { end: 10 * 6e4 }, // missing sent!
    { end: 5 * 6e4, sent: 'corrupt' }
  ];
  const res = due(items, 0);
  assert.equal(res.alerts.length, 2);
  assert.equal(res.alerts[0].end, 5 * 6e4);
  assert.equal(res.alerts[1].end, 10 * 6e4);
  assert.ok(Array.isArray(items[3].sent));
  assert.ok(Array.isArray(items[4].sent));
  // Firing again returns 0 alerts
  assert.equal(due(items, 0).alerts.length, 0);
  // Non-array items and NaN now are safe
  assert.deepEqual(due(null, 0), { alerts: [], next: Infinity });
  assert.deepEqual(due(items, NaN), { alerts: [], next: Infinity });
});

// --- merge.js tests ---
test('merge.js: blocks prototype pollution keys and non-object entries', () => {
  const payload = JSON.parse('{"__proto__":{"polluted":true},"constructor":{"bad":1},"prototype":{"bad":2},"https://ok.test":{"url":"https://ok.test","end":1000,"updated":5,"sent":[60]}}');
  const merged = merge({}, payload);
  assert.equal(({}).polluted, undefined);
  assert.equal(Object.prototype.hasOwnProperty.call(merged, '__proto__'), false);
  assert.equal(Object.prototype.hasOwnProperty.call(merged, 'constructor'), false);
  assert.equal(Object.prototype.hasOwnProperty.call(merged, 'prototype'), false);
  assert.ok(merged['https://ok.test']);
  assert.deepEqual(merge(null, 'bad'), {});
});

test('merge.js: unions sent arrays when end matches and resets when end changes', () => {
  const url = 'https://example.com/item/1';
  const a = { [url]: { url, end: 1000, updated: 10, price: '$10', sent: [60] } };
  const b = { [url]: { url, end: 1000, updated: 20, price: '$20', sent: [30, 60] } };
  const m1 = merge(a, b);
  assert.equal(m1[url].price, '$20');
  assert.deepEqual(new Set(m1[url].sent), new Set([30, 60]));

  // Even when local `a` is newer, remote `sent` is unioned for the same end
  const c = { [url]: { url, end: 1000, updated: 5, price: '$5', sent: [10] } };
  const m2 = merge(m1, c);
  assert.equal(m2[url].price, '$20');
  assert.deepEqual(new Set(m2[url].sent), new Set([10, 30, 60]));

  // When end time changes on newer edit, sent resets to the newer item's sent list
  const d = { [url]: { url, end: 2000, updated: 30, price: '$25', sent: [] } };
  const m3 = merge(m2, d);
  assert.equal(m3[url].end, 2000);
  assert.deepEqual(m3[url].sent, []);
});

test('merge.js: isValidSyncServer and sync enforce https://', async () => {
  assert.equal(isValidSyncServer('https://worker.example.com'), true);
  assert.equal(isValidSyncServer('http://worker.example.com'), false);
  assert.equal(isValidSyncServer('javascript:alert(1)'), false);
  assert.equal(isValidSyncServer('not-a-url'), false);
  await assert.rejects(() => sync('http://worker.example.com', 'a'.repeat(64), {}), /https:\/\//);
});

// --- worker.js tests ---
function makeEnv(store = new Map(), extra = {}) {
  return {
    AUCTIONS: {
      async get(k, type) {
        const v = store.get(k);
        if (v === undefined) return null;
        return type === 'json' ? JSON.parse(v) : v;
      },
      async put(k, v) { store.set(k, v); }
    },
    ...extra
  };
}

const VALID_KEY = '0123456789abcdef'.repeat(4);

test('worker.js: OPTIONS returns 204 with public CORS and security headers', async () => {
  const res = await worker.fetch(new Request('https://api.test/sync', { method: 'OPTIONS' }), makeEnv(new Map(), { ALLOWED_ORIGIN: 'https://dash.test' }));
  assert.equal(res.status, 204);
  assert.equal(res.headers.get('Access-Control-Allow-Origin'), '*');
  assert.equal(res.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.equal(res.headers.get('X-Frame-Options'), 'DENY');
  assert.equal(res.headers.get('Referrer-Policy'), 'no-referrer');
  assert.equal(res.headers.get('Cache-Control'), 'no-store');
  assert.match(res.headers.get('Strict-Transport-Security'), /max-age=31536000/);
});

test('worker.js: strict Bearer regex rejects malformed auth headers', async () => {
  const env = makeEnv();
  for (const auth of [
    '',
    'Bearer short',
    'Bearer ' + 'A'.repeat(64),
    'fooBearer ' + VALID_KEY,
    'Bearer ' + VALID_KEY + ' extra',
    VALID_KEY
  ]) {
    const req = new Request('https://api.test/sync', {
      method: 'POST',
      headers: { Authorization: auth, 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: {} })
    });
    const res = await worker.fetch(req, env);
    assert.equal(res.status, 401, `expected 401 for auth="${auth}"`);
  }
});

test('worker.js: rejects oversized UTF-8 multibyte payload (byteLength vs .length)', async () => {
  const env = makeEnv();
  // 300,000 4-byte emojis = 1.2 MB in UTF-8 bytes (< 1e6 UTF-16 code units? wait  emoji is 2 UTF-16 units = 600,000 < 1,000,000!)
  const emojis = '🔨'.repeat(300_000);
  const body = JSON.stringify({ items: { 'https://e.test': { title: emojis, updated: 1 } } });
  assert.ok(body.length < 1_000_000, 'fixture should be < 1M UTF-16 chars');
  assert.ok(new TextEncoder().encode(body).byteLength > 1_000_000, 'fixture should be > 1M UTF-8 bytes');
  const req = new Request('https://api.test/sync', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + VALID_KEY, 'Content-Type': 'application/json' },
    body
  });
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 413);
});

test('worker.js: validates payload schema and blocks __proto__ keys', async () => {
  const env = makeEnv();
  const badPayloads = [
    '[]',
    '{}',
    '{"items":[]}',
    '{"items":{"__proto__":{"x":1}}}',
    '{"items":{"https://e.test":"not-an-object"}}',
    '{"items":{"https://e.test":{"updated":"bad"}}}',
    '{"items":{"https://e.test":{"end":"bad"}}}',
    '{"items":{"https://e.test":{"sent":["bad"]}}}',
    '{"items":{"https://e.test":{"history":"bad"}}}'
  ];
  for (const body of badPayloads) {
    const req = new Request('https://api.test/sync', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + VALID_KEY, 'Content-Type': 'application/json' },
      body
    });
    const res = await worker.fetch(req, env);
    assert.equal(res.status, 400, `expected 400 for body=${body}`);
  }
});

test('worker.js: accepts valid sync payload and merges sent arrays', async () => {
  const store = new Map();
  const env = makeEnv(store);
  const send = items => worker.fetch(new Request('https://api.test/sync', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + VALID_KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify({ items })
  }), env);

  const r1 = await send({ 'https://e.test/1': { url: 'https://e.test/1', end: 9e12, updated: 1, sent: [60] } });
  assert.equal(r1.status, 200);
  const r2 = await send({ 'https://e.test/1': { url: 'https://e.test/1', end: 9e12, updated: 2, sent: [30] } });
  assert.equal(r2.status, 200);
  const data = await r2.json();
  assert.deepEqual(new Set(data.items['https://e.test/1'].sent), new Set([30, 60]));
});

// --- background.js behavioral test with mocked chrome.* ---
test('background.js: handles missing title and blocks dangerous notification click URLs', async () => {
  const listeners = { onInstalled: null, onStartup: null, onAlarm: null, onMessage: null, onClicked: null };
  const createdTabs = [];
  const createdNotifications = [];
  const mockItems = {
    'javascript:alert(1)': { url: 'javascript:alert(1)', end: Date.now() + 5 * 60_000, sent: [] },
    'bad-item': null
  };
  globalThis.chrome = {
    storage: {
      local: {
        async get() { return { items: mockItems }; },
        async set() {}
      }
    },
    notifications: {
      create(id, opts) { createdNotifications.push({ id, opts }); },
      onClicked: { addListener(fn) { listeners.onClicked = fn; } }
    },
    alarms: {
      create() {},
      onAlarm: { addListener(fn) { listeners.onAlarm = fn; } }
    },
    runtime: {
      onInstalled: { addListener(fn) { listeners.onInstalled = fn; } },
      onStartup: { addListener(fn) { listeners.onStartup = fn; } },
      onMessage: { addListener(fn) { listeners.onMessage = fn; } }
    },
    tabs: {
      create(opts) { createdTabs.push(opts); }
    }
  };

  await import('./background.js?test=' + Date.now());
  listeners.onInstalled();
  await new Promise(r => setTimeout(r, 30));

  assert.equal(createdNotifications.length, 1);
  assert.ok(!createdNotifications[0].id.startsWith('javascript:'));
  assert.match(createdNotifications[0].opts.message, /Untitled|javascript:/);

  listeners.onClicked('javascript:alert(1)');
  listeners.onClicked('data:text/html,<script>alert(1)</script>');
  assert.equal(createdTabs.length, 0);

  listeners.onClicked('https://example.com/lot/1');
  assert.equal(createdTabs.length, 1);
  assert.equal(createdTabs[0].url, 'https://example.com/lot/1');
});

// --- Static & packaging regression checks ---
test('packaging & static hardening checks for popup.js, app.js, and auction/package.json', () => {
  const popup = fs.readFileSync(path.join(rootDir, 'extension/popup.js'), 'utf8');
  assert.match(popup, /tab\?\.url/);
  assert.match(popup, /res\?\.\[0\]\?\.result/);
  assert.match(popup, /Array\.isArray\(a\.history\)/);
  assert.match(popup, /noopener noreferrer/);
  assert.match(popup, /referrerPolicy\s*=\s*'no-referrer'/);
  assert.match(popup, /isValidSyncServer/);

  const app = fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/app.js'), 'utf8');
  assert.match(app, /num\(a\.max\)/);
  assert.match(app, /URL\.revokeObjectURL/);
  assert.match(app, /isValidSyncServer/);
  assert.match(app, /isFocusedInCards/);
  assert.match(app, /noopener noreferrer/);
  assert.match(app, /referrerPolicy:\s*'no-referrer'/);

  const auctionPkg = JSON.parse(fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/package.json'), 'utf8'));
  assert.equal(auctionPkg.type, 'module');

  // Verify extension/ and auction/ shared modules stay byte-identical
  assert.equal(
    fs.readFileSync(path.join(rootDir, 'extension/time.js'), 'utf8'),
    fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/time.js'), 'utf8')
  );
  assert.equal(
    fs.readFileSync(path.join(rootDir, 'extension/merge.js'), 'utf8'),
    fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/merge.js'), 'utf8')
  );
});
