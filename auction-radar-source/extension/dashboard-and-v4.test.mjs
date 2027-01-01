import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { webcrypto } from 'node:crypto';
import { fileURLToPath } from 'node:url';

globalThis.crypto ??= webcrypto;

import { OWNER_COLORS, OWNER_COLOR_KEYS, pickDefaultOwnerColor, resolveOwnerColor } from './categories.js';
import worker from '../auction-worker/worker.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..');

test('extension/dashboard.html exists and includes full dashboard controls', () => {
  const html = fs.readFileSync(path.join(__dirname, 'dashboard.html'), 'utf8');
  assert.match(html, /<script type="module" src="dashboard\.js"><\/script>/);
  assert.match(html, /id="cats"/);
  assert.match(html, /id="exportJson"/);
  assert.match(html, /id="exportCsv"/);
  assert.match(html, /id="importFile"/);
  assert.match(html, /id="bulkPass"/);
  assert.match(html, /id="bulkRemove"/);
  assert.match(html, /id="undoBtn"/);
  assert.match(html, /id="swatches"/);
  assert.ok(!html.includes('ownerLabel'), 'should not ask user to type a name/label');
  assert.match(html, /Total price: Low → High/);
  assert.match(html, /Category A→Z/);
});

test('extension/dashboard.js integrates chrome.storage.local, onChanged, ownerColor dot, and security hardening', () => {
  const src = fs.readFileSync(path.join(__dirname, 'dashboard.js'), 'utf8');
  assert.match(src, /chrome\.storage\.local\.get/);
  assert.match(src, /chrome\.storage\.local\.set/);
  assert.match(src, /chrome\.storage\.onChanged/);
  assert.match(src, /resolveOwnerColor/);
  assert.match(src, /pickDefaultOwnerColor/);
  assert.match(src, /URL\.revokeObjectURL/);
  assert.match(src, /noopener noreferrer/);
  assert.match(src, /referrerPolicy:\s*'no-referrer'/);
  assert.match(src, /isValidSyncServer/);
  assert.match(src, /isFocusedInCards/);
  assert.match(src, /setInterval\(tickCountdowns,\s*1000\)/);
  assert.ok(!src.includes('innerHTML'));
});

test('extension/popup.js Open Saved Items always opens real dashboard page and uses color tag', () => {
  const popup = fs.readFileSync(path.join(__dirname, 'popup.js'), 'utf8');
  assert.match(popup, /chrome\.tabs\.create\(\{\s*url:\s*'https:\/\/rightpinkgirl1010\.github\.io\/vint-discovery-engine\/auction-radar\/'\s*\}\)/);
  assert.match(popup, /Saved locally .* instant dashboard ready/);
  assert.match(popup, /resolveOwnerColor/);
  assert.ok(!popup.includes('ownerLabel'));

  const popupHtml = fs.readFileSync(path.join(__dirname, 'popup.html'), 'utf8');
  assert.match(popupHtml, /Cloud sync optional/);
  assert.match(popupHtml, /id="swatches"/);
  assert.ok(!popupHtml.includes('ownerLabel'));
});

test('ownerColor palette helpers resolve valid tags, block CSS injection, and handle legacy items', () => {
  assert.equal(OWNER_COLOR_KEYS.length, 5);
  for (const k of OWNER_COLOR_KEYS) {
    assert.match(resolveOwnerColor(k), /^#[0-9a-f]{6}$/);
    assert.equal(resolveOwnerColor(k), OWNER_COLORS[k]);
  }
  assert.equal(resolveOwnerColor('#7bc48a'), '#7bc48a');
  assert.equal(resolveOwnerColor('#ABCDEF'), '#abcdef');
  assert.equal(resolveOwnerColor(undefined), '');
  assert.equal(resolveOwnerColor(null), '');
  assert.equal(resolveOwnerColor(''), '');
  assert.equal(resolveOwnerColor('red;background:url(evil)'), '');
  assert.equal(resolveOwnerColor('invalid-color'), '');

  const picked = pickDefaultOwnerColor(webcrypto);
  assert.ok(OWNER_COLOR_KEYS.includes(picked));
});

test('worker.js validates optional ownerColor field without breaking legacy items', async () => {
  const key = '0123456789abcdef'.repeat(4);
  const store = new Map();
  const env = {
    AUCTIONS: {
      async get(k, t) { const v = store.get(k); return v ? (t === 'json' ? JSON.parse(v) : v) : null; },
      async put(k, v) { store.set(k, v); }
    }
  };
  const post = items => worker.fetch(new Request('https://api.test/sync', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify({ items })
  }), env);

  // Legacy item without ownerColor
  assert.equal((await post({ 'https://e.test/legacy': { url: 'https://e.test/legacy', updated: 1 } })).status, 200);
  // Palette key
  assert.equal((await post({ 'https://e.test/mint': { url: 'https://e.test/mint', updated: 2, ownerColor: 'mint' } })).status, 200);
  // Hex value
  assert.equal((await post({ 'https://e.test/hex': { url: 'https://e.test/hex', updated: 3, ownerColor: '#7cb7e8' } })).status, 200);
  // Invalid CSS injection rejected
  assert.equal((await post({ 'https://e.test/bad': { url: 'https://e.test/bad', updated: 4, ownerColor: 'red;position:fixed' } })).status, 400);
});

test('manifest.json is bumped to 0.5.0 with minimal matches and shared categories.js matches', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, 'manifest.json'), 'utf8'));
  assert.equal(manifest.version, '0.5.0');
  assert.ok(!manifest.content_scripts[0].matches.includes('<all_urls>'));
  assert.equal(
    fs.readFileSync(path.join(rootDir, 'extension/categories.js'), 'utf8'),
    fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/categories.js'), 'utf8')
  );
});
