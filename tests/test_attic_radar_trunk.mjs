import test from 'node:test';
import assert from 'node:assert/strict';

function storage() {
  const values = new Map();
  return {
    getItem(key) { return values.has(key) ? values.get(key) : null; },
    setItem(key, value) { values.set(key, String(value)); },
    removeItem(key) { values.delete(key); },
  };
}

test('Me and Sister trunks stay separate and preserve status snapshots', async () => {
  globalThis.window = {};
  globalThis.localStorage = storage();
  const trunk = (await import('../attic_radar_trunk.js?trunk-separation')).default || globalThis.window.AtticRadarTrunk;
  const coach = { id: 'coach-1', title: 'Vintage Coach Soho bag', price: '80', url: 'https://example.test/coach', image: 'https://example.test/coach.jpg' };
  trunk.setStatus(coach, 'Wanted');
  assert.equal(trunk.who(), 'Me');
  assert.equal(trunk.status('coach-1'), 'Wanted');
  assert.equal(trunk.count(), 1);
  trunk.setWho('Sister');
  assert.equal(trunk.status('coach-1'), '');
  trunk.setStatus({ id: 'shoe-1', title: 'Vintage boots', price: '50' }, 'Watching');
  assert.equal(trunk.count(), 1);
  assert.equal(trunk.list()[0].item.id, 'shoe-1');
});

test('trunk JSON export imports into Sister when Me imports Me, and CSV is safe', async () => {
  globalThis.window = {};
  globalThis.localStorage = storage();
  const trunk = (await import('../attic_radar_trunk.js?trunk-share')).default || globalThis.window.AtticRadarTrunk;
  trunk.setStatus({ id: 'item-1', title: '=SUM(1,1)', price: '10', url: 'https://example.test', address: 'Frederick, Maryland', event_date: '2027-01-05' }, 'Bought');
  trunk.addHunt('Coach', []);
  const file = trunk.exportObject();
  assert.equal(file.who, 'Me');
  const target = trunk.importObject(file);
  assert.equal(target, 'Sister');
  trunk.setWho('Sister');
  assert.equal(trunk.status('item-1'), 'Bought');
  assert.deepEqual(trunk.hunts(), [{ query: 'Coach', brand: '', category: '', maxPrice: '', fitMode: '' }]);
  assert.match(trunk.csv(), /'=SUM/);
  assert.match(trunk.csv(), /Event date/);
  assert.match(trunk.csv(), /Frederick, Maryland/);
});

test('saved hunts baseline existing listings and only return new permitted matches', async () => {
  globalThis.window = {};
  globalThis.localStorage = storage();
  const trunk = (await import('../attic_radar_trunk.js?trunk-hunts')).default || globalThis.window.AtticRadarTrunk;
  const old = { id: 'old', title: 'Coach Soho shoulder bag', brand: 'Coach' };
  const fresh = { id: 'new', title: 'Vintage Coach Soho leather bag', brand: 'Coach' };
  const blocked = { id: 'bad', title: 'Sean John Coach Soho bag', brand: 'Sean John' };
  const mystery = { id: 'mystery', title: 'Coach Soho mystery bag', brand: 'Coach' };
  trunk.addHunt('Coach Soho', [old]);
  assert.deepEqual(trunk.checkNewMatches([old, fresh, blocked, mystery]).map(x => x.id), ['new']);
  assert.deepEqual(trunk.checkNewMatches([old, fresh, blocked, mystery]), []);
  assert.deepEqual(trunk.hunts(), [{ query: 'Coach Soho', brand: '', category: '', maxPrice: '', fitMode: '' }]);
  trunk.setWho('Sister');
  assert.deepEqual(trunk.hunts(), []);
  trunk.setWho('Me');
  trunk.removeHunt(0);
  assert.deepEqual(trunk.hunts(), []);
});

test('importing a different person’s file while Sister is selected targets Sister', async () => {
  globalThis.window = {};
  globalThis.localStorage = storage();
  const trunk = (await import('../attic_radar_trunk.js?trunk-import-target')).default || globalThis.window.AtticRadarTrunk;
  trunk.setWho('Sister');
  const target = trunk.importObject({ who: 'Me', marks: { 'bag-2': 'Watching' }, items: { 'bag-2': { id: 'bag-2', title: 'Vintage bag' } } });
  assert.equal(target, 'Sister');
  assert.equal(trunk.status('bag-2'), 'Watching');
});

test('structured hunts enforce brand, category and maximum price', async () => {
  globalThis.window = {};
  globalThis.localStorage = storage();
  const trunk = (await import('../attic_radar_trunk.js?trunk-structured-hunts')).default || globalThis.window.AtticRadarTrunk;
  const baseline = { id: 'baseline', title: 'Coach shoulder bag', brand: 'Coach', category: 'handbag', price: '90' };
  const good = { id: 'good', title: 'Vintage Coach tote bag', brand: 'Coach', category: 'handbag', price: '80' };
  const expensive = { id: 'expensive', title: 'Vintage Coach tote bag', brand: 'Coach', category: 'handbag', price: '180' };
  const wrongBrand = { id: 'wrong-brand', title: 'Vintage Dooney tote bag', brand: 'Dooney', category: 'handbag', price: '80' };
  const wrongCategory = { id: 'wrong-category', title: 'Coach boots', brand: 'Coach', category: 'shoes', price: '80' };
  trunk.addHunt({ query: 'Coach', brand: 'Coach', category: 'bags', maxPrice: '100' }, [baseline]);
  assert.deepEqual(trunk.checkNewMatches([baseline, good, expensive, wrongBrand, wrongCategory]).map(x => x.id), ['good']);
  assert.deepEqual(trunk.hunts(), [{ query: 'Coach', brand: 'Coach', category: 'bags', maxPrice: '100', fitMode: '' }]);
});

test('family-code sync merges remote trunk statuses and hunts without losing local state', async () => {
  globalThis.window = { ATTIC_RADAR_API_URL: 'https://attic-radar-api.example.workers.dev' };
  globalThis.localStorage = storage();
  globalThis.localStorage.setItem('ar-family-code', 'shared-family-code-2027');
  const previousFetch = globalThis.fetch;
  let requestBody;
  globalThis.fetch = async (url, options) => {
    assert.equal(url, 'https://attic-radar-api.example.workers.dev/api/trunk');
    requestBody = JSON.parse(options.body);
    return {
      ok: true,
      json: async () => ({
        ok: true,
        doc: {
          changes: { Me: { 'remote-bag': { status: 'Watching', t: 20 } }, Sister: {} },
          items: { 'remote-bag': { id: 'remote-bag', title: 'Vintage bag', _t: 20 } },
          hunts: { Me: [{ query: 'Coach', brand: 'Coach' }], Sister: [] },
          huntUpdated: { Me: 20, Sister: 0 },
          seen: { Me: ['already-seen'], Sister: [] }
        }
      })
    };
  };
  try {
    const trunk = (await import('../attic_radar_trunk.js?trunk-family-sync')).default || globalThis.window.AtticRadarTrunk;
    trunk.setStatus({ id: 'local-shoe', title: 'Vintage boots' }, 'Wanted');
    assert.equal(await trunk.syncNow(), true);
    assert.equal(requestBody.code, 'shared-family-code-2027');
    assert.equal(requestBody.doc.changes.Me['local-shoe'].status, 'Wanted');
    assert.equal(trunk.status('remote-bag'), 'Watching');
    assert.equal(trunk.getItem('remote-bag').title, 'Vintage bag');
    assert.equal(trunk.hunts()[0].query, 'Coach');
    assert.match(trunk.syncStatus(), /Trunk synced/);
  } finally {
    globalThis.fetch = previousFetch;
  }
});
