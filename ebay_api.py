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


class EbayApiError(RuntimeError):
    def __init__(self, message, status=None, retry_after=None):
        self.status = status
        self.retry_after = str(retry_after).strip() if retry_after not in (None, "") else None
        if self.retry_after:
            message = f"{message} (Retry-After: {self.retry_after})"
        super().__init__(message)


def _json_request(url, headers, data=None, timeout=25):
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict):
                raise EbayApiError("eBay API response expected object payload")
            return payload
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:240]
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        raise EbayApiError(f"eBay API HTTP {exc.code}: {detail}", exc.code, retry_after) from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise EbayApiError(f"eBay API request failed: {str(exc)[:180]}") from exc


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
    return token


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


def _select_queries(settings, now):
    """Reserve most hourly Browse API slots for priority queries while rotating general coverage."""
    settings = settings if isinstance(settings, dict) else {}
    queries = settings.get("queries", [])
    priority = settings.get("priority_queries", [])
    if not isinstance(queries, list) or not all(isinstance(q, str) and q.strip() for q in queries):
        raise ValueError("Search queries must be a list of non-empty strings")
    if not isinstance(priority, list) or not all(isinstance(q, str) and q.strip() for q in priority):
        raise ValueError("Priority search queries must be a list of non-empty strings")
    if not priority:
        configured_limit = settings.get("max_total_searches_per_run", settings.get("max_searches_per_run", MAX_QUERIES))
        limit = min(MAX_QUERIES, max(1, int(configured_limit)))
        return _rotate([q.strip() for q in queries], limit, now), 0

    total_limit = min(MAX_QUERIES, max(1, int(settings.get("max_total_searches_per_run", MAX_QUERIES))))
    priority_limit = min(total_limit, max(0, int(settings.get("priority_searches_per_run", total_limit // 2))))
    general_limit = total_limit - priority_limit
    if "max_searches_per_run" in settings:
        general_limit = min(general_limit, max(0, int(settings.get("max_searches_per_run", general_limit))))
    if not queries:
        priority_limit = total_limit
        general_limit = 0

    priority_selected = _rotate([q.strip() for q in priority], priority_limit, now)
    general_selected = _rotate([q.strip() for q in queries], general_limit, now)
    selected = []
    seen = set()
    for query in priority_selected + general_selected:
        key = query.casefold()
        if key not in seen:
            seen.add(key)
            selected.append(query)
    return selected[:total_limit], len([q for q in selected if q in priority_selected])


def _listing(item, checked, query):
    if not isinstance(item, dict):
        return None
    item_id = str(item.get("itemId") or "").strip()
    url = str(item.get("itemWebUrl") or "").strip()
    if not item_id or not url.startswith(("https://www.ebay.com/itm/", "https://ebay.com/itm/")):
        return None
    title = " ".join(str(item.get("title") or "").split()).strip()
    if len(title) < 3:
        return None
    price = item.get("price") if isinstance(item.get("price"), dict) else {}
    image = item.get("image") if isinstance(item.get("image"), dict) else {}
    shipping_options = item.get("shippingOptions")
    shipping = shipping_options[0] if isinstance(shipping_options, list) and shipping_options else {}
    shipping = shipping if isinstance(shipping, dict) else {}
    shipping_cost = shipping.get("shippingCost")
    shipping_cost = shipping_cost if isinstance(shipping_cost, dict) else {}
    location = item.get("itemLocation")
    location = location if isinstance(location, dict) else {}
    identity = hashlib.sha1(item_id.encode("utf-8")).hexdigest()[:18]
    currency = str(price.get("currency") or "").upper() or None
    return {
        "id": "ebay|" + identity,
        "title": title[:240],
        "price": str(price.get("value")) if price.get("value") is not None else None,
        "currency": currency,
        "price_currency": currency,
        "ship": str(shipping_cost.get("value")) if shipping_cost.get("value") is not None else None,
        "image": str(image.get("imageUrl") or ""),
        "url": url,
        "platform": "eBay",
        "source": "eBay",
        "condition": str(item.get("condition") or ""),
        "listed": str(item.get("itemCreationDate") or ""),
        "location": ", ".join(
            value for value in (
                str(location.get(k) or "").strip()
                for k in ("city", "stateOrProvince")
            ) if value
        ),
        "offers": False,
        "local": False,
        "checked": checked,
        "active": True,
        "availability_status": "active",
        "us_shipping_status": "ships_to_us",  # guaranteed by deliveryCountry:US
        "api_verified": True,
        "search_fit": True,
        "search_queries": [query],
    }


def collect(settings, previous, now, environ=None):
    """Return fresh API results and a source-health record; preserve old rows on failure."""
    env = os.environ if environ is None else environ
    previous = previous if isinstance(previous, list) else []
    old = [{**row, "active": False, "availability_status": "unverified"}
           for row in previous if isinstance(row, dict) and row.get("source") == "eBay"]
    settings = settings if isinstance(settings, dict) else {}
    if not settings.get("enabled", False):
        return old, {"name": "eBay", "status": "off", "count": len(old),
                     "message": "Disabled in sources.json", "checked": now}
    client_id = str(
        env.get("EBAY_CLIENT_ID")
        or env.get("EBAY_ID")
        or env.get("EBAY_APP_ID")
        or ""
    ).strip()
    client_secret = str(
        env.get("EBAY_CLIENT_SECRET")
        or env.get("EBAY_SECRET")
        or env.get("EBAY_CERT_ID")
        or ""
    ).strip()
    if not client_id or not client_secret:
        missing = []
        if not client_id:
            missing.append("EBAY_CLIENT_ID (or EBAY_ID / EBAY_APP_ID)")
        if not client_secret:
            missing.append("EBAY_CLIENT_SECRET (or EBAY_SECRET / EBAY_CERT_ID)")
        return old, {"name": "eBay", "status": "not_configured", "count": len(old),
                     "message": "Official Browse API is enabled but missing: " + " and ".join(missing) + ".",
                     "checked": now}
    if "-SBX-" in client_id.upper():
        return old, {"name": "eBay", "status": "error", "count": len(old),
                     "message": "Sandbox eBay credentials detected (-SBX-). Switch to Production App ID and Cert ID to pull live active listings.",
                     "checked": now}
    queries = settings.get("queries", [])
    priority_queries = settings.get("priority_queries", [])
    if (not isinstance(queries, list) or not all(isinstance(q, str) and q.strip() for q in queries)
            or not isinstance(priority_queries, list)
            or not all(isinstance(q, str) and q.strip() for q in priority_queries)
            or (not queries and not priority_queries)):
        return old, {"name": "eBay", "status": "error", "count": len(old),
                     "message": "Search and priority queries must be lists of non-empty strings", "checked": now}
    try:
        selected, priority_count = _select_queries(settings, now)
        if not selected:
            raise ValueError("No search queries selected")
        token = _token(client_id, client_secret)
        found = {}
        errors = []
        for query in selected:
            params = urllib.parse.urlencode({"q": query, "limit": "50",
                                             "filter": "deliveryCountry:US"})
            page_url = SEARCH_URL + "?" + params
            seen_pages = set()
            for _page in range(4):
                if page_url in seen_pages:
                    break
                seen_pages.add(page_url)
                try:
                    payload = _json_request(page_url, {
                        "Authorization": "Bearer " + token,
                        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
                        "Accept": "application/json",
                    })
                except EbayApiError as exc:
                    if exc.status in (401, 403, 423, 429):
                        raise
                    errors.append(f"{query}: {str(exc)[:80]}")
                    break
                summaries = payload.get("itemSummaries", [])
                if not isinstance(summaries, list):
                    summaries = []
                for item in summaries:
                    row = _listing(item, now, query)
                    if row:
                        prior = found.get(row["id"])
                        if prior:
                            if query not in prior["search_queries"]:
                                prior["search_queries"].append(query)
                        else:
                            found[row["id"]] = row
                next_url = payload.get("next")
                if not isinstance(next_url, str) or not next_url:
                    break
                parsed_next = urllib.parse.urlparse(next_url)
                parsed_search = urllib.parse.urlparse(SEARCH_URL)
                if (parsed_next.scheme != "https"
                        or parsed_next.netloc != parsed_search.netloc
                        or parsed_next.path != parsed_search.path):
                    break
                page_url = next_url
        fresh = list(found.values())[:MAX_RESULTS]
        if not fresh:
            if errors:
                return old, {"name": "eBay", "status": "unavailable", "count": len(old),
                             "message": f"Browse API searches failed ({len(errors)}/{len(selected)}): {errors[0]}"[:220],
                             "checked": now}
            return old, {"name": "eBay", "status": "empty", "count": len(old),
                         "message": f"Browse API completed {len(selected)} searches but returned no valid listing summaries; previous rows retained as unverified.",
                         "checked": now}
        merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
        # Keep a usable successful result status when at least one query worked;
        # expose incomplete coverage in the message instead of hiding valid rows.
        status = "ok"
        msg = f"{len(fresh)} listings from {len(selected) - len(errors)}/{len(selected)} official Browse API searches"
        if priority_count:
            msg += f" ({priority_count} priority handbag / {len(selected) - priority_count} general)"
        if errors:
            msg += f" (partial error: {len(errors)} failed; {errors[0][:100]})"
        return merged, {"name": "eBay", "status": status, "count": len(merged),
                        "message": msg,
                        "checked": now}
    except EbayApiError as exc:
        status = "blocked" if exc.status in (401, 403, 423, 429) else "unavailable"
        return old, {"name": "eBay", "status": status, "count": len(old),
                     "message": str(exc)[:220], "checked": now}
    except (TypeError, ValueError, OverflowError) as exc:
        return old, {"name": "eBay", "status": "error", "count": len(old),
                     "message": str(exc)[:220], "checked": now}
