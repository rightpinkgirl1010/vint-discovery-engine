import { merge } from '../extension/merge.js';

const MAX_BODY_BYTES = 1_000_000;
const MAX_ITEMS = 2_000;
const DANGEROUS_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
const BEARER_RE = /^Bearer ([0-9a-f]{64})$/;

const isPlainObject = v => Boolean(v) && typeof v === 'object' && !Array.isArray(v);

// NOTE: In production, set ALLOWED_ORIGIN in Wrangler vars/secrets to your exact
// dashboard/extension origin (e.g. "https://auctions.example.com") instead of "*".
const buildHeaders = (env, isJson = true) => ({
  'Access-Control-Allow-Origin': env?.ALLOWED_ORIGIN || '*',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer',
  'Cache-Control': 'no-store',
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
      new Response(JSON.stringify(body), { status, headers: buildHeaders(env, true) });

    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: buildHeaders(env, false) });

    let pathname;
    try {
      pathname = new URL(req.url).pathname;
    } catch {
      return reply({ error: 'Bad URL' }, 400);
    }
    if (req.method !== 'POST' || pathname !== '/sync') return reply({ error: 'Not found' }, 404);

    const authHeader = req.headers.get('Authorization') || '';
    const match = authHeader.match(BEARER_RE);
    if (!match) return reply({ error: 'Bad sync key' }, 401);
    const key = match[1];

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

    const check = validatePayload(body);
    if (!check.ok) return reply({ error: check.error }, 400);

    const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key));
    const id = 'user:' + [...new Uint8Array(hash)].map(x => x.toString(16).padStart(2, '0')).join('');

    const old = (await env.AUCTIONS.get(id, 'json')) || {};
    const items = merge(old, check.items);
    const nextJson = JSON.stringify(items);
    if (nextJson !== JSON.stringify(old)) await env.AUCTIONS.put(id, nextJson);
    return reply({ items });
  }
};
