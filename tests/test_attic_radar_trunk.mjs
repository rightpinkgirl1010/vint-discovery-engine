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
