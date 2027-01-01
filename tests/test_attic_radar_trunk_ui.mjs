import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

test('main site links the working trunk UI and exposes trunk status controls', async () => {
  const [index, page, ui] = await Promise.all([
    readFile(new URL('../index.html', import.meta.url), 'utf8'),
    readFile(new URL('../trunk.html', import.meta.url), 'utf8'),
    readFile(new URL('../attic_radar_trunk_ui.js', import.meta.url), 'utf8')
  ]);
  assert.match(index, /href="trunk\.html"/);
  assert.match(index, /src="attic_radar_trunk_ui\.js"/);
  assert.match(page, /id="trunkMe"/);
  assert.match(page, /id="trunkSister"/);
  assert.match(page, /id="syncTrunk"/);
  assert.match(page, /id="exportTrunkCsv"/);
  assert.match(ui, /data-trunk-status/);
  assert.match(ui, /Claimed/);
  assert.match(ui, /api\.syncNow\(\)/);
});
