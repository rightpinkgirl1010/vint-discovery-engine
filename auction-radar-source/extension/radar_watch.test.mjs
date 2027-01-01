import test from 'node:test';
import assert from 'node:assert/strict';
import { isExcludedWatchTerm, normalizeWatchTerm, scanWatch } from './radar_watch.js';

test('watch terms normalize whitespace and reject excluded search terms', () => {
  assert.equal(normalizeWatchTerm('  Coach   Soho  '), 'Coach Soho');
  assert.equal(normalizeWatchTerm('Sean John'), '');
  assert.equal(normalizeWatchTerm('Akademiks jacket'), '');
  assert.equal(normalizeWatchTerm('mystery bundle'), '');
  assert.equal(normalizeWatchTerm('mystery bag'), '');
  assert.equal(normalizeWatchTerm('grab bag'), '');
  assert.equal(normalizeWatchTerm('surprise lot'), '');
  assert.equal(isExcludedWatchTerm('Sean'), true);
  assert.equal(isExcludedWatchTerm('Baby Phat purse'), false);
});

test('first scan establishes a baseline without notifying old inventory', () => {
  const listings = [
    { id: 'old-1', title: 'Coach Soho leather bag' },
    { id: 'bad-1', title: 'Sean John Coach bag' },
    { id: 'inactive', title: 'Coach Soho bag', active: false }
  ];
  const result = scanWatch(listings, 'Coach Soho', [], false);
  assert.equal(result.initialized, true);
  assert.deepEqual(result.fresh, []);
  assert.deepEqual(result.seen, ['old-1']);
});

test('later scans notify only unseen matching listings once', () => {
  const baseline = [{ id: 'old-1', title: 'Coach Soho leather bag' }];
  const first = scanWatch(baseline, 'Coach Soho', [], false);
  const updated = [
    ...baseline,
    { id: 'new-1', title: 'Vintage Coach Soho shoulder bag' },
    { id: 'bad-2', title: 'Akademiks Coach Soho bag' },
    { id: 'bad-3', title: 'Coach Soho mystery bag' },
    { id: 'other', title: 'Brighton leather purse' }
  ];
  const second = scanWatch(updated, 'Coach Soho', first.seen, true);
  assert.deepEqual(second.fresh.map(x => x.id), ['new-1']);
  const third = scanWatch(updated, 'Coach Soho', second.seen, true);
  assert.deepEqual(third.fresh, []);
});

test('Baby Phat remains eligible for saved-search alerts', () => {
  const result = scanWatch([{ id: 'bp-1', title: 'Baby Phat shoulder bag' }], 'Baby Phat', [], false);
  assert.deepEqual(result.seen, ['bp-1']);
});
