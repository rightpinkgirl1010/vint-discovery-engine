const uniqueSent = (...lists) => [...new Set(lists.flatMap(l => (Array.isArray(l) ? l : []).filter(Number.isFinite)))];
function merge(a = {}, b = {}) {
  const out = {};
  if (isPlainObject(a)) for (const [k, v] of Object.entries(a)) {
    if (!DANGEROUS_KEYS.has(k) && isPlainObject(v)) out[k] = { ...v, sent: uniqueSent(v.sent) };
  }
  if (isPlainObject(b)) for (const [k, v] of Object.entries(b)) {
    if (DANGEROUS_KEYS.has(k) || !isPlainObject(v)) continue;
    const prev = Object.prototype.hasOwnProperty.call(out, k) ? out[k] : undefined;
    if (!prev) out[k] = { ...v, sent: uniqueSent(v.sent) };
    else if ((Number(v.updated) || 0) > (Number(prev.updated) || 0)) out[k] = { ...v, sent: prev.end === v.end ? uniqueSent(prev.sent, v.sent) : uniqueSent(v.sent) };
    else if (prev.end === v.end) out[k] = { ...prev, sent: uniqueSent(prev.sent, v.sent) };
  }
  return out;
}

const MAX_BODY_BYTES = 1_000_000;
const PUBLIC_KEY = 'public:auctions';
const MAX_ITEMS = 2_000;
const DANGEROUS_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
const BEARER_RE = /^Bearer ([0-9a-f]{64})$/;

const isPlainObject = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);

// Public CORS is safe here because every write still requires the per-user sync key.
const buildHeaders = (isJson = true) => ({
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Max-Age': '86400',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer',
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
  ...(isJson ? { 'Content-Type': 'application/json; charset=utf-8' } : {})
});

function validatePayload(body) {
  if (!isPlainObject(body)) return { ok: false, error: 'Payload must be an object' };
  if (!isPlainObject(body.items)) return { ok: false, error: 'Payload items must be an object' };
  const entries = Object.entries(body.items);
  if (entries.length > MAX_ITEMS) return { ok: false, error: 'Too many items' };
  for (const [k, v] of entries) {
    if (DANGEROUS_KEYS.has(k)) return { ok: false, error: 'Invalid item key' };
    if (!isPlainObject(v)) return { ok: false, error: 'Each item must be an object' };
    if (v.updated !== undefined && (typeof v.updated !== 'number' || !Number.isFinite(v.updated))) {
      return { ok: false, error: 'Invalid item updated timestamp' };
    }
    if (v.end !== undefined && v.end !== null && (typeof v.end !== 'number' || !Number.isFinite(v.end))) {
      return { ok: false, error: 'Invalid item end timestamp' };
    }
    if (v.sent !== undefined && (!Array.isArray(v.sent) || v.sent.some(x => typeof x !== 'number' || !Number.isFinite(x)))) {
      return { ok: false, error: 'Invalid item sent list' };
    }
    if (v.history !== undefined && !Array.isArray(v.history)) {
      return { ok: false, error: 'Invalid item history list' };
    }
    if (v.ownerColor !== undefined && v.ownerColor !== null && (typeof v.ownerColor !== 'string' || !/^(coral|amber|mint|sky|lavender|#[0-9a-f]{6})$/i.test(v.ownerColor))) {
      return { ok: false, error: 'Invalid item ownerColor tag' };
    }
  }
  return { ok: true, items: body.items };
}

export default {
  async fetch(req, env) {
    const reply = (body, status = 200) =>
      new Response(JSON.stringify(body), { status, headers: buildHeaders(true) });

    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: buildHeaders(false) });

    let pathname;
    try {
      pathname = new URL(req.url).pathname;
    } catch {
      return reply({ error: 'Bad URL' }, 400);
    }
    if (req.method === 'GET' && pathname === '/public') {
      const items = (await env.AUCTIONS.get(PUBLIC_KEY, 'json')) || {};
      return reply({ items });
    }
    if (req.method !== 'POST' || pathname !== '/sync') return reply({ error: 'Not found' }, 404);

    const authHeader = req.headers.get('Authorization') || '';
    const headerMatch = authHeader.match(BEARER_RE);

    const declaredLength = Number(req.headers.get('Content-Length'));
    if (Number.isFinite(declaredLength) && declaredLength > MAX_BODY_BYTES) {
      return reply({ error: 'Too large' }, 413);
    }

    const text = await req.text();
    if (new TextEncoder().encode(text).byteLength > MAX_BODY_BYTES) {
      return reply({ error: 'Too large' }, 413);
    }

    let body;
    try {
      body = JSON.parse(text);
    } catch {
      return reply({ error: 'Bad JSON' }, 400);
    }

    const key = headerMatch?.[1] || (typeof body.key === 'string' ? body.key : '');
    if (!/^[0-9a-f]{64}$/.test(key)) return reply({ error: 'Bad sync key' }, 401);

    const check = validatePayload(body);
    if (!check.ok) return reply({ error: check.error }, 400);

    const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key));
    const id = 'user:' + [...new Uint8Array(hash)].map(x => x.toString(16).padStart(2, '0')).join('');

    const old = (await env.AUCTIONS.get(id, 'json')) || {};
    const items = merge(old, check.items);
    const nextJson = JSON.stringify(items);
    if (nextJson !== JSON.stringify(old)) await env.AUCTIONS.put(id, nextJson);
    const publicOld = (await env.AUCTIONS.get(PUBLIC_KEY, 'json')) || {};
    const publicItems = merge(publicOld, check.items);
    await env.AUCTIONS.put(PUBLIC_KEY, JSON.stringify(publicItems));
    return reply({ items: merge(items, publicItems) });
  }
};
