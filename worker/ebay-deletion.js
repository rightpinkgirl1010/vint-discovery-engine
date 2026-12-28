// Cloudflare Worker: eBay Marketplace Account Deletion endpoint.
// Attic Radar stores no eBay user names or IDs, so there is nothing to erase; this verifies and acknowledges.
// Secrets to set on the Worker: VERIFICATION_TOKEN, ENDPOINT_URL, EBAY_ID, EBAY_SECRET
const API = "https://api.ebay.com";
const keys = new Map(); // public keys, kept about an hour

const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");

// eBay sends a DER-encoded ECDSA signature; Web Crypto wants the two 32-byte numbers joined.
function derToRaw(der) {
  let i = der[1] & 0x80 ? 2 + (der[1] & 0x7f) : 2;
  const out = new Uint8Array(64);
  for (const offset of [0, 32]) {
    const len = der[i + 1];
    let part = der.slice(i + 2, i + 2 + len);
    while (part.length > 32) part = part.slice(1);
    out.set(part, offset + 32 - part.length);
    i += 2 + len;
  }
  return out;
}

async function publicKey(kid, env) {
  const hit = keys.get(kid);
  if (hit && hit.until > Date.now()) return hit.key;
  const t = await fetch(`${API}/identity/v1/oauth2/token`, {
    method: "POST",
    headers: {
      Authorization: "Basic " + btoa(`${env.EBAY_ID}:${env.EBAY_SECRET}`),
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: new URLSearchParams({ grant_type: "client_credentials", scope: `${API}/oauth/api_scope` }),
  });
  if (!t.ok) throw new Error("token " + t.status);
  const r = await fetch(`${API}/commerce/notification/v1/public_key/${encodeURIComponent(kid)}`, {
    headers: { Authorization: "Bearer " + (await t.json()).access_token },
  });
  if (!r.ok) throw new Error("public key " + r.status);
  const pem = (await r.json()).key.replace(/-----[^-]+-----|\s/g, "");
  const key = await crypto.subtle.importKey("spki", b64(pem), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
  keys.set(kid, { key, until: Date.now() + 36e5 });
  return key;
}

export default {
  async fetch(request, env) {
    if (request.method === "GET") {
      const code = new URL(request.url).searchParams.get("challenge_code");
      if (!code) return new Response("eBay notification endpoint");
      const data = new TextEncoder().encode(code + env.VERIFICATION_TOKEN + env.ENDPOINT_URL);
      return Response.json({ challengeResponse: hex(await crypto.subtle.digest("SHA-256", data)) });
    }
    if (request.method !== "POST") return new Response(null, { status: 405 });
    let message, header;
    try {
      header = JSON.parse(atob(request.headers.get("x-ebay-signature")));
      message = JSON.parse(await request.text());
    } catch {
      return new Response(null, { status: 412 });
    }
    try {
      const ok = await crypto.subtle.verify(
        { name: "ECDSA", hash: "SHA-1" }, await publicKey(header.kid, env),
        derToRaw(b64(header.signature)), new TextEncoder().encode(JSON.stringify(message)));
      return new Response(null, { status: ok ? 204 : 412 });
    } catch (e) {
      console.log("Could not verify:", e.message);
      return new Response(null, { status: 500 }); // eBay will retry
    }
  },
};
