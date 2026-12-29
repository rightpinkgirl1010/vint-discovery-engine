// Deployment is managed by .github/workflows/deploy-favorites.yml; D1 enables shared public saves.
const MAX_ITEM_ID_LENGTH = 1024;
const MAX_BODY_BYTES = 4096;
const DEFAULT_ALLOWED_ORIGINS = "https://rightpinkgirl1010.github.io";

function allowedOrigin(origin, env) {
  if (!origin) return true;
  const allowed = String(env.ALLOWED_ORIGINS || DEFAULT_ALLOWED_ORIGINS)
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);
  return allowed.includes(origin);
}

function jsonResponse(payload, status, origin, corsAllowed) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store, no-cache, must-revalidate",
    "X-Content-Type-Options": "nosniff",
    "Vary": "Origin",
  });
  if (origin && corsAllowed) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    headers.set("Access-Control-Allow-Headers", "Content-Type");
    headers.set("Access-Control-Max-Age", "86400");
  }
  return new Response(JSON.stringify(payload), { status, headers });
}

function validItemId(value) {
  return typeof value === "string"
    && value.length > 0
    && value.length <= MAX_ITEM_ID_LENGTH
    && value.trim() === value
    && !/[\u0000-\u001f\u007f]/.test(value);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const corsAllowed = allowedOrigin(origin, env);

    if (!corsAllowed) {
      return jsonResponse({ ok: false, error: "Origin not allowed." }, 403, "", false);
    }

    if (request.method === "OPTIONS") {
      const headers = new Headers({
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Max-Age": "86400",
        "Vary": "Origin",
      });
      if (origin && corsAllowed) {
        headers.set("Access-Control-Allow-Origin", origin);
      }
      return new Response(null, { status: 204, headers });
    }

    if (url.pathname === "/api/health" && request.method === "GET") {
      if (!env.DB) return jsonResponse({ ok: false, error: "Database binding is missing." }, 503, origin, true);
      try {
        const row = await env.DB.prepare("SELECT COUNT(*) AS count FROM favorites").first();
        return jsonResponse({ ok: true, favorites_count: Number(row?.count || 0) }, 200, origin, true);
      } catch (error) {
        console.error("Health check D1 error:", error);
        return jsonResponse({ ok: false, error: "Favorites database is not ready." }, 503, origin, true);
      }
    }

    if (url.pathname !== "/api/favorites") {
      return jsonResponse({ ok: false, error: "Not found." }, 404, origin, true);
    }

    if (!env.DB) {
      return jsonResponse({ ok: false, error: "Favorites database is not configured." }, 503, origin, true);
    }

    if (request.method === "GET") {
      try {
        const result = await env.DB.prepare(
          "SELECT item_id FROM favorites ORDER BY created_at DESC, item_id ASC LIMIT 10000"
        ).all();
        const favorites = (result.results || []).map((row) => String(row.item_id));
        return jsonResponse({ ok: true, favorites, count: favorites.length }, 200, origin, true);
      } catch (error) {
        console.error("Failed to read favorites from D1:", error);
        return jsonResponse({ ok: false, error: "Could not read the shared favorites list." }, 503, origin, true);
      }
    }

    if (request.method !== "POST") {
      return jsonResponse({ ok: false, error: "Method not allowed." }, 405, origin, true);
    }

    const rawContentLength = request.headers.get("Content-Length");
    if (rawContentLength !== null && rawContentLength !== "") {
      const declaredLength = Number(rawContentLength);
      if (!Number.isFinite(declaredLength) || declaredLength < 0) {
        return jsonResponse({ ok: false, error: "Invalid Content-Length header." }, 400, origin, true);
      }
      if (declaredLength > MAX_BODY_BYTES) {
        return jsonResponse({ ok: false, error: "Request is too large." }, 413, origin, true);
      }
    }

    let body;
    try {
      const raw = await request.text();
      if (new TextEncoder().encode(raw).byteLength > MAX_BODY_BYTES) {
        return jsonResponse({ ok: false, error: "Request is too large." }, 413, origin, true);
      }
      body = JSON.parse(raw);
    } catch (error) {
      return jsonResponse({ ok: false, error: "Send a valid JSON request." }, 400, origin, true);
    }

    if (!validItemId(body?.id) || typeof body?.saved !== "boolean") {
      return jsonResponse({
        ok: false,
        error: "A valid item id and a true/false saved value are required.",
      }, 400, origin, true);
    }

    try {
      if (body.saved) {
        await env.DB.prepare(
          "INSERT OR IGNORE INTO favorites (item_id) VALUES (?)"
        ).bind(body.id).run();
      } else {
        await env.DB.prepare(
          "DELETE FROM favorites WHERE item_id = ?"
        ).bind(body.id).run();
      }
      return jsonResponse({ ok: true, id: body.id, saved: body.saved }, 200, origin, true);
    } catch (error) {
      console.error("Failed to update favorites in D1:", error);
      return jsonResponse({ ok: false, error: "Could not update the shared favorites list." }, 503, origin, true);
    }
  },
};
