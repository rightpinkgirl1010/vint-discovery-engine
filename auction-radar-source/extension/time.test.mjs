import test from 'node:test'; import assert from 'node:assert';
import { parseStamp, wallToUtc, due } from './time.js';
const iso = t => new Date(t).toISOString().slice(0, 16);
test('zones and DST', () => {
  assert.equal(iso(wallToUtc('2027-01-15T20:00', 'America/Los_Angeles')), '2027-01-16T04:00');
  assert.equal(iso(wallToUtc('2027-07-15T20:00', 'America/New_York')), '2027-07-16T00:00');
  assert.equal(iso(wallToUtc('2027-01-15T01:00', 'Asia/Tokyo')), '2027-01-14T16:00');
  assert.equal(wallToUtc('2027-03-14T02:30', 'America/New_York'), null);
  assert.equal(iso(wallToUtc('2027-11-07T01:30', 'America/New_York')), '2027-11-07T05:30');
  assert.equal(parseStamp('2027-01-15T20:00:00'), null);
});
test('reminders fire once', () => {
  const a = { end: 10 * 6e4, sent: [] };
  assert.equal(due([a], 0).alerts.length, 1);
  assert.equal(due([a], 0).alerts.length, 0);
  assert.equal(due([a], 0).next, 5 * 6e4);
});
