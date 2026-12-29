"""Official eBay Browse API collector.

Uses application OAuth credentials only. It does not scrape eBay pages, use
browser automation, or retry access-denied/rate-limit responses.
"""
import base64
import datetime
import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request

import connectors

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"
MAX_QUERIES = 8
MAX_RESULTS = 180
PAGE_SIZE = 50
MAX_PAGES_PER_QUERY = (MAX_RESULTS + PAGE_SIZE - 1) // PAGE_SIZE


class EbayApiError(RuntimeError):
    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _json_request(url, headers, data=None, timeout=25):
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            payload = json.loads(raw)
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:240]
        except Exception:
            detail = ""
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        suffix = f" (Retry-After: {retry_after})" if retry_after else ""
        raise EbayApiError(f"eBay API HTTP {exc.code}: {detail}{suffix}", exc.code, retry_after=retry_after) from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise EbayApiError(f"eBay API request failed: {str(exc)[:180]}") from exc
    if not isinstance(payload, dict):
        raise EbayApiError("Malformed eBay API JSON response: expected object")
    return payload


def _token(client_id, client_secret):
    encoded = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode("ascii")
    payload = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "scope": SCOPE,
    }).encode("ascii")
    result = _json_request(TOKEN_URL, {
        "Authorization": "Basic " + encoded,
        "Content-Type": "application/x-www-form-urlencoded",
    }, data=payload)
    token = result.get("access_token") if isinstance(result, dict) else None
    if not isinstance(token, str) or not token.strip():
        raise EbayApiError("eBay OAuth response did not include an access token")
    return token.strip()


def _rotate(queries, limit, now):
    if len(queries) <= limit:
        return list(queries)
    try:
        stamp = datetime.datetime.fromisoformat(str(now).replace("Z", "+00:00"))
        hour = int(stamp.timestamp() // 3600)
    except (TypeError, ValueError, OverflowError):
        hour = 0
    start = (hour * limit) % len(queries)
    return [queries[(start + index) % len(queries)] for index in range(limit)]


def _total_count(payload):
    total = payload.get("total")
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        return None
    return total


def _listing(item, checked, query):
    if not isinstance(item, dict):
        return None
    item_id = str(item.get("itemId") or "").strip()
    url = str(item.get("itemWebUrl") or "").strip()
    if not item_id or not url.startswith("https://www.ebay.com/itm/"):
        return None
    title = " ".join(str(item.get("title") or "").split()).strip()
    if len(title) < 3:
        return None
    price = item.get("price") if isinstance(item.get("price"), dict) else {}
    image = item.get("image") if isinstance(item.get("image"), dict) else {}
    shipping_options = item.get("shippingOptions")
    shipping = shipping_options[0] if isinstance(shipping_options, list) and shipping_options and isinstance(shipping_options[0], dict) else {}
    shipping_cost = shipping.get("shippingCost") if isinstance(shipping.get("shippingCost"), dict) else {}
    location = item.get("itemLocation") if isinstance(item.get("itemLocation"), dict) else {}
    loc_parts = [str(location.get(k) or "").strip() for k in ("city", "stateOrProvince")]
    identity = hashlib.sha1(item_id.encode("utf-8")).hexdigest()[:18]
    return {
        "id": "ebay|" + identity,
        "title": title[:240],
        "price": str(price.get("value")) if price.get("value") is not None else None,
        "currency": str(price.get("currency") or "").upper() or None,
        "ship": str(shipping_cost.get("value")) if shipping_cost.get("value") is not None else None,
        "image": str(image.get("imageUrl") or ""),
        "url": url,
        "platform": "eBay",
        "source": "eBay",
        "condition": str(item.get("condition") or ""),
        "listed": str(item.get("itemCreationDate") or ""),
        "location": ", ".join(part for part in loc_parts if part),
        "offers": False,
        "local": False,
        "checked": checked,
        "active": True,
        "availability_status": "active",
        "search_fit": True,
        "search_queries": [query],
    }


def collect(settings, previous, now, environ=None):
    """Return fresh API results and a source-health record; preserve old rows on failure."""
    env = os.environ if environ is None else environ
    old = [{**row, "active": False, "availability_status": "unverified"}
           for row in (previous or []) if isinstance(row, dict) and row.get("source") == "eBay"]
    settings = settings if isinstance(settings, dict) else {}
    if not settings.get("enabled", False):
        return old, {"name": "eBay", "status": "off", "count": len(old),
                     "message": "Disabled in sources.json", "checked": now}
    client_id = str(env.get("EBAY_CLIENT_ID") or "").strip()
    client_secret = str(env.get("EBAY_CLIENT_SECRET") or "").strip()
    if not client_id or not client_secret:
        return old, {"name": "eBay", "status": "not_configured", "count": len(old),
                     "message": "Official Browse API is enabled but EBAY_CLIENT_ID / EBAY_CLIENT_SECRET are not configured.",
                     "checked": now}
    queries = settings.get("queries", [])
    if not isinstance(queries, list) or not queries or not all(isinstance(q, str) and q.strip() for q in queries):
        return old, {"name": "eBay", "status": "error", "count": len(old),
                     "message": "Search queries must be a non-empty list", "checked": now}
    try:
        max_queries = min(MAX_QUERIES, max(1, int(settings.get("max_searches_per_run", MAX_QUERIES))))
        selected = _rotate([q.strip() for q in queries], max_queries, now)
        token = _token(client_id, client_secret)
        found = {}
        errors = []
        blocked_error = None
        for query in selected:
            if len(found) >= MAX_RESULTS or blocked_error is not None:
                break
            offset = 0
            for _page in range(MAX_PAGES_PER_QUERY):
                params = {"q": query, "limit": str(PAGE_SIZE)}
                if offset > 0:
                    params["offset"] = str(offset)
                try:
                    payload = _json_request(SEARCH_URL + "?" + urllib.parse.urlencode(params), {
                        "Authorization": "Bearer " + token,
                        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
                        "Accept": "application/json",
                    })
                except EbayApiError as exc:
                    errors.append(exc)
                    if exc.status in (401, 403, 429):
                        blocked_error = exc
                    break
                if not isinstance(payload, dict):
                    break
                summaries = payload.get("itemSummaries")
                if not isinstance(summaries, list) or not summaries:
                    break
                for item in summaries:
                    row = _listing(item, now, query)
                    if row:
                        prior = found.get(row["id"])
                        if prior:
                            if query not in prior["search_queries"]:
                                prior["search_queries"].append(query)
                        else:
                            found[row["id"]] = row
                offset += len(summaries)
                total = _total_count(payload)
                has_next = bool(payload.get("next"))
                if len(found) >= MAX_RESULTS or (total is not None and offset >= total) or (not has_next and total is None):
                    break
        fresh = list(found.values())[:MAX_RESULTS]
        if not fresh and errors:
            primary_error = blocked_error or errors[-1]
            status = "blocked" if primary_error.status in (401, 403, 429) else "unavailable"
            return old, {"name": "eBay", "status": status, "count": len(old),
                         "message": str(primary_error)[:220], "checked": now}
        if not fresh:
            return old, {"name": "eBay", "status": "empty", "count": len(old),
                         "message": f"Browse API completed {len(selected)} searches but returned no valid listing summaries; previous rows retained as unverified.",
                         "checked": now}
        merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
        message = f"{len(fresh)} listings from {len(selected)} official Browse API searches"
        if errors:
            message += f" ({len(errors)} partial error(s): {str(errors[-1])[:120]})"
        return merged, {"name": "eBay", "status": "ok", "count": len(merged),
                        "message": message,
                        "checked": now}
    except EbayApiError as exc:
        status = "blocked" if exc.status in (401, 403, 429) else "unavailable"
        return old, {"name": "eBay", "status": status, "count": len(old),
                     "message": str(exc)[:220], "checked": now}
    except (TypeError, ValueError, OverflowError) as exc:
        return old, {"name": "eBay", "status": "error", "count": len(old),
                     "message": str(exc)[:220], "checked": now}
