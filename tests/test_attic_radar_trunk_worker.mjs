import test from 'node:test';
import assert from 'node:assert/strict';
import { webcrypto } from 'node:crypto';
import worker from '../worker.js';

if (!globalThis.crypto) globalThis.crypto = webcrypto;

function environment() {
  const values = new Map();
  return {
    values,
    ATTIC_KV: {
      async get(key, type) {
        const value = values.get(key);
        if (value == null) return null;
        return type === 'json' ? JSON.parse(value) : value;
      },
      async put(key, value) { values.set(key, String(value)); }
    }
  };
}
async function post(env, code, doc) {
  const request = new Request('https://worker.example.workers.dev/api/trunk', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, doc })
  });
  const response = await worker.fetch(request, env);
  return { response, body: await response.json() };
}

test('Cloudflare trunk endpoint merges both people and keeps the newest status', async () => {
  const env = environment(), code = 'private-family-code-2027';
  const first = await post(env, code, {
    changes: { Me: { bag: { status: 'Wanted', t: 100 } }, Sister: {} },
    items: { bag: { id: 'bag', title: 'Vintage Coach bag', _t: 100 } },
    hunts: { Me: [{ query: 'Coach' }], Sister: [] },
    huntUpdated: { Me: 100, Sister: 0 },
    seen: { Me: ['old-listing'], Sister: [] }
  });
  assert.equal(first.response.status, 200);
  assert.equal(first.body.ok, true);
  assert.equal(first.body.doc.changes.Me.bag.status, 'Wanted');

  const second = await post(env, code, {
    changes: { Me: { bag: { status: 'Watching', t: 200 } }, Sister: { boots: { status: 'Bought', t: 150 }, purse: { status: 'Claimed', t: 160 } } },
    items: { boots: { id: 'boots', title: 'Vintage boots', _t: 150 }, purse: { id: 'purse', title: 'Local pickup purse', _t: 160 } },
    hunts: { Me: [], Sister: [{ query: 'boots' }] },
    huntUpdated: { Me: 0, Sister: 150 },
    seen: { Me: [], Sister: ['sister-seen'] }
  });
  assert.equal(second.response.status, 200);
  assert.equal(second.body.doc.changes.Me.bag.status, 'Watching');
  assert.equal(second.body.doc.changes.Sister.boots.status, 'Bought');
  assert.equal(second.body.doc.changes.Sister.purse.status, 'Claimed');
  assert.equal(second.body.doc.items.bag.title, 'Vintage Coach bag');
  assert.equal(second.body.doc.items.boots.title, 'Vintage boots');
  assert.deepEqual(second.body.doc.seen.Me, ['old-listing']);
  assert.deepEqual(second.body.doc.seen.Sister, ['sister-seen']);

  const stale = await post(env, code, {
    changes: { Me: { bag: { status: 'Passed', t: 99 } }, Sister: { boots: { status: 'Wanted', t: 149 } } }
  });
  assert.equal(stale.body.doc.changes.Me.bag.status, 'Watching');
  assert.equal(stale.body.doc.changes.Sister.boots.status, 'Bought');
});

test('Cloudflare trunk endpoint rejects short family codes', async () => {
  const result = await post(environment(), 'short', {});
  assert.equal(result.response.status, 400);
  assert.equal(result.body.ok, false);
  assert.match(result.body.error, /Family code/);
});
