"""Bounded Etsy Open API v3 collector; no Etsy page scraping or access-control bypass."""
import datetime
import hashlib

import connectors
from etsy_connector import EtsyConnector


def _select_queries(queries, limit, now):
    if len(queries) <= limit:
        return list(queries)
    try:
        stamp = datetime.datetime.fromisoformat(str(now).replace("Z", "+00:00"))
        hour = int(stamp.timestamp() // 3600)
    except (TypeError, ValueError, OverflowError):
        hour = 0
    start = (hour * limit) % len(queries)
    return [queries[(start + index) % len(queries)] for index in range(limit)]


def collect(settings, previous, now, connector=None):
    """Collect a rotating query window and retain the last-good snapshot on API failure."""
    settings = settings if isinstance(settings, dict) else {}
    previous = previous if isinstance(previous, list) else []
    old = [{**row, "active": False, "availability_status": "unverified"}
           for row in previous if isinstance(row, dict) and row.get("source") == "Etsy"]
    status = {"name": "Etsy", "status": "off", "count": len(old),
              "message": "Disabled in sources.json", "checked": now}
    if not settings.get("enabled", False):
        return old, status

    connector = connector or EtsyConnector()
    if not connector.configured:
        status.update(status="not_configured",
                      message="Set ETSY_API_KEY to the Etsy keystring:shared_secret pair.")
        return old, status

    queries = settings.get("queries") or []
    if not isinstance(queries, list) or not queries or not all(isinstance(q, str) and q.strip() for q in queries):
        status.update(status="error", message="Etsy queries must be a non-empty list.")
        return old, status

    try:
        limit = min(12, max(1, int(settings.get("max_searches_per_run", 8))))
        page_limit = min(100, max(1, int(settings.get("results_per_search", 50))))
        max_price = settings.get("max_price")
        shop_location = str(settings.get("shop_location") or "United States")
    except (TypeError, ValueError, OverflowError) as exc:
        status.update(status="error", message=f"Invalid Etsy search limits: {str(exc)[:120]}")
        return old, status

    found, failed = {}, None
    for query in _select_queries([q.strip() for q in queries], limit, now):
        result = connector.search_active_listings(
            keywords=query, limit=page_limit, sort_on="created",
            max_price=max_price, shop_location=shop_location,
        )
        if result.status != "ok":
            failed = result
            break
        for item in result.listings:
            url = str(item.get("url") or "")
            title = str(item.get("title") or "").strip()
            if not url.startswith("https://www.etsy.com/") or not title:
                continue
            identity = hashlib.sha1(url.encode("utf-8")).hexdigest()[:18]
            row = {
                "id": "etsy|" + identity, "title": title[:240], "url": url,
                "price": item.get("price"), "price_currency": item.get("currency"),
                "currency": item.get("currency"), "image": item.get("image_url") or "",
                "platform": "Etsy", "source": "Etsy", "shop_name": item.get("shop_name") or "",
                "tags": item.get("tags") or [], "checked": now, "active": True,
                "availability_status": "active", "api_verified": True, "search_fit": True,
                "search_queries": [query],
            }
            prior = found.get(row["id"])
            if prior:
                prior["search_queries"] = sorted(set(prior["search_queries"] + [query]))
            else:
                found[row["id"]] = row

    fresh = connectors.dedupe(list(found.values()))
    merged = connectors.dedupe(fresh + old)[:180]
    if failed is not None:
        state = "partial" if fresh else failed.status
        message = f"{len(fresh)} API listings before stop: {failed.error or failed.status}"
    else:
        state = "ok" if fresh else "empty"
        message = f"{len(fresh)} listings from the official Etsy API."
    status.update(status=state, count=len(merged), message=message)
    return merged, status
