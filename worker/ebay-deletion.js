// Cloudflare Worker: eBay Marketplace Account Deletion endpoint.
// Attic Radar stores no eBay user names or IDs, so there is nothing to erase; this verifies and acknowledges.
// Secrets to set on the Worker: VERIFICATION_TOKEN, ENDPOINT_URL, EBAY_ID, EBAY_SECRET
const API = "https://api.ebay.com";
const keys = new Map(); // public keys, kept about an hour

const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");

// eBay sends a DER-encoded ECDSA signature; Web Crypto wants the two 32-byte numbers joined.
function derToRaw(der) {
  if (!(der instanceof Uint8Array) || der.length < 8 || der[0] !== 0x30) {
    throw new Error("Invalid DER signature");
  }
  let i = 2;
  if (der[1] & 0x80) {
    const lenCount = der[1] & 0x7f;
    if (lenCount === 0 || 2 + lenCount > der.length) {
      throw new Error("Invalid DER length");
    }
    i = 2 + lenCount;
  }
  const out = new Uint8Array(64);
  for (const offset of [0, 32]) {
    if (i + 2 > der.length || der[i] !== 0x02) {
      throw new Error("Invalid DER integer tag");
    }
    const len = der[i + 1];
    if (len === 0 || i + 2 + len > der.length) {
      throw new Error("Invalid DER integer length");
    }
    let part = der.slice(i + 2, i + 2 + len);
    while (part.length > 32 && part[0] === 0) part = part.slice(1);
    if (part.length > 32) {
      throw new Error("Invalid DER integer size");
    }
    out.set(part, offset + 32 - part.length);
    i += 2 + len;
  }
  if (i !== der.length) {
    throw new Error("Trailing bytes in DER signature");
  }
  return out;
}

async function publicKey(kid, env) {
  if (!env.EBAY_ID || !env.EBAY_SECRET) throw new Error("missing eBay credentials");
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
      if (!env.VERIFICATION_TOKEN || !env.ENDPOINT_URL) {
        console.error("Missing VERIFICATION_TOKEN or ENDPOINT_URL");
        return new Response(null, { status: 500 });
      }
      const data = new TextEncoder().encode(code + env.VERIFICATION_TOKEN + env.ENDPOINT_URL);
      return Response.json({ challengeResponse: hex(await crypto.subtle.digest("SHA-256", data)) });
    }
    if (request.method !== "POST") return new Response(null, { status: 405 });
    const sigHeader = request.headers.get("x-ebay-signature");
    if (!sigHeader) return new Response(null, { status: 412 });
    let header, sigBytes, rawBody;
    try {
      header = JSON.parse(atob(sigHeader));
      if (
        !header ||
        typeof header.kid !== "string" || !header.kid.trim() ||
        typeof header.signature !== "string" || !header.signature.trim()
      ) {
        return new Response(null, { status: 412 });
      }
      sigBytes = derToRaw(b64(header.signature));
      rawBody = await request.text();
    } catch {
      return new Response(null, { status: 412 });
    }
    try {
      const ok = await crypto.subtle.verify(
        { name: "ECDSA", hash: "SHA-1" }, await publicKey(header.kid, env),
        sigBytes, new TextEncoder().encode(rawBody));
      return new Response(null, { status: ok ? 204 : 412 });
    } catch (e) {
      console.error("Could not verify:", e.message);
      return new Response(null, { status: 500 }); // eBay will retry
    }
  },
};
