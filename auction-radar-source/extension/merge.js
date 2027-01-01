// Newest edit wins; removals are kept as {deleted:true} so they sync too.
const DANGEROUS_KEYS = new Set(['__proto__', 'constructor', 'prototype']);

const isPlainObject = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
const uniqueSent = (...lists) => [...new Set(lists.flatMap(l => (Array.isArray(l) ? l : []).filter(Number.isFinite)))];

export function isValidSyncServer(server) {
  if (typeof server !== 'string') return false;
  try {
    const u = new URL(server.trim());
    return u.protocol === 'https:';
  } catch {
    return false;
  }
}

export function merge(a = {}, b = {}) {
  const out = {};
  if (isPlainObject(a)) {
    for (const [k, v] of Object.entries(a)) {
      if (DANGEROUS_KEYS.has(k) || !isPlainObject(v)) continue;
      out[k] = { ...v, sent: uniqueSent(v.sent) };
    }
  }
  if (isPlainObject(b)) {
    for (const [k, v] of Object.entries(b)) {
      if (DANGEROUS_KEYS.has(k) || !isPlainObject(v)) continue;
      const prev = Object.prototype.hasOwnProperty.call(out, k) ? out[k] : undefined;
      if (!prev) {
        out[k] = { ...v, sent: uniqueSent(v.sent) };
      } else if ((Number(v.updated) || 0) > (Number(prev.updated) || 0)) {
        out[k] = { ...v, sent: prev.end === v.end ? uniqueSent(prev.sent, v.sent) : uniqueSent(v.sent) };
      } else if (prev.end === v.end) {
        out[k] = { ...prev, sent: uniqueSent(prev.sent, v.sent) };
      }
    }
  }
  return out;
}

export async function sync(server, key, items) {
  if (!isValidSyncServer(server)) throw new Error('Sync server must use https://');
  // text/plain is a CORS-safelisted content type, so Chrome does not send
  // an OPTIONS preflight. The Worker still authenticates every sync with this key.
  const r = await fetch(server.trim().replace(/\/$/, '') + '/sync', {
    method: 'POST',
    headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
    body: JSON.stringify({ key, items: isPlainObject(items) ? items : {} })
  });
  if (!r.ok) throw new Error('Sync failed: ' + r.status);
  const data = await r.json();
  if (!isPlainObject(data) || !isPlainObject(data.items)) throw new Error('Sync failed: invalid response');
  return data.items;
}


export async function fetchPublic(server) {
  if (!isValidSyncServer(server)) throw new Error('Sync server must use https://');
  const r = await fetch(server.trim().replace(/\/$/, '') + '/public', { method: 'GET', cache: 'no-store' });
  if (!r.ok) throw new Error('Public auction feed failed: ' + r.status);
  const data = await r.json();
  if (!isPlainObject(data) || !isPlainObject(data.items)) throw new Error('Public auction feed returned invalid data');
  return data.items;
}
