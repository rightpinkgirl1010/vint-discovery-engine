"""Official Etsy Open API v3 collector for public active listings.

Public marketplace search requires an approved app/API key. It uses only
Etsy's documented endpoints and never scrapes rendered Etsy pages.
"""
import datetime
import os
import time

import requests

import connectors

API_ROOT = "https://openapi.etsy.com/v3/application"
MAX_QUERIES = 8
MAX_PER_QUERY = 25
MAX_RESULTS = 200
MAX_IMAGE_BATCH = 100
TIMEOUT = 20


def _old_rows(previous, now):
    rows = []
    for row in previous or []:
        if str(row.get("source") or row.get("platform") or "").casefold() == "etsy":
            stale = dict(row)
            stale["active"] = False
            stale["availability_status"] = "unverified"
            stale["checked"] = now
            rows.append(stale)
    return rows


def _status(name, status, count, message, now):
    return {"name": name, "status": status, "count": count, "message": message, "checked": now}


def _request(path, api_key, params=None):
    response = requests.get(
        API_ROOT + path,
        headers={"x-api-key": api_key, "Accept": "application/json"},
        params=params or {},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def _price(value):
    price = value.get("price") or {}
    try:
        amount = float(price.get("amount")) / float(price.get("divisor") or 100)
    except (TypeError, ValueError, ZeroDivisionError):
        amount = None
    return amount, str(price.get("currency_code") or "USD").upper()


def _image_url(image):
    if not isinstance(image, dict):
        return ""
    return str(
        image.get("url_570xN") or image.get("url_fullxfull")
        or image.get("url_300x300") or image.get("url_170x135") or ""
    )


def _iso_timestamp(value):
    try:
        return datetime.datetime.fromtimestamp(
            int(value), tz=datetime.timezone.utc
        ).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def _normalize(item, image_map, query, now):
    listing_id = item.get("listing_id")
    if not listing_id:
        return None
    amount, currency = _price(item)
    images = image_map.get(str(listing_id), [])
    image = next((_image_url(x) for x in images if _image_url(x)), "")
    url = item.get("url") or f"https://www.etsy.com/listing/{listing_id}"
    return {
        "id": f"etsy|{listing_id}",
        "title": str(item.get("title") or "Etsy listing").strip(),
        "description": str(item.get("description") or "").strip(),
        "url": url,
        "image": image,
        "price": amount,
        "currency": currency,
        "source": "Etsy",
        "platform": "Etsy",
        "active": str(item.get("state") or "active").casefold() == "active",
        "availability_status": "active",
        "condition": "Not specified",
        "listed": _iso_timestamp(item.get("creation_timestamp")),
        "checked": now,
        "shop_id": item.get("shop_id"),
        "tags": item.get("tags") or [],
        "materials": item.get("materials") or [],
        "search_fit": query,
    }


def _rotate_queries(queries, now, limit):
    if not queries:
        return []
    try:
        stamp = datetime.datetime.fromisoformat(str(now).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        stamp = time.time()
    start = int(stamp // 3600) * limit % len(queries)
    return [queries[(start + index) % len(queries)] for index in range(min(limit, len(queries)))]


def collect(settings, previous, now, environ=None):
    settings = settings or {}
    env = os.environ if environ is None else environ
    old = _old_rows(previous, now)
    if not settings.get("enabled", False):
        return old, _status("Etsy", "off", len(old), "Disabled in sources.json", now)
    api_key = str(env.get("ETSY_API_KEY") or "").strip()
    if not api_key:
        return old, _status(
            "Etsy", "not_configured", len(old),
            "Requires an approved Etsy Open API keystring:shared-secret in the ETSY_API_KEY Actions secret; public marketplace access may require Commercial Access.",
            now,
        )
    queries = [str(query).strip() for query in settings.get("queries", []) if str(query).strip()]
    if not queries:
        return old, _status("Etsy", "invalid_config", len(old), "No Etsy search queries configured.", now)

    selected = _rotate_queries(
        queries, now, min(MAX_QUERIES, int(settings.get("max_searches_per_run", MAX_QUERIES)))
    )
    fresh_by_id, ids_by_query = {}, {}
    delay = max(0.0, min(5.0, float(settings.get("minimum_delay_seconds", 1))))
    try:
        for index, query in enumerate(selected):
            payload = _request("/listings/active", api_key, {
                "keywords": query,
                "limit": min(MAX_PER_QUERY, int(settings.get("max_results_per_query", MAX_PER_QUERY))),
                "offset": 0,
                "sort_on": settings.get("sort_on", "created"),
                "sort_order": settings.get("sort_order", "desc"),
            })
            results = payload.get("results") or []
            ids = []
            for item in results:
                listing_id = item.get("listing_id")
                if listing_id:
                    ids.append(str(listing_id))
                    fresh_by_id[str(listing_id)] = (item, query)
            ids_by_query[query] = ids
            if index + 1 < len(selected) and delay:
                time.sleep(delay)
    except requests.HTTPError as exc:
        code = getattr(exc.response, "status_code", 0)
        status = "blocked" if code in (401, 403) else "rate_limited" if code == 429 else "unavailable"
        message = f"Etsy Open API returned HTTP {code}; stopped without retry."
        return connectors.dedupe(old), _status("Etsy", status, len(old), message, now)
    except (requests.RequestException, ValueError, KeyError) as exc:
        return connectors.dedupe(old), _status("Etsy", "unavailable", len(old), f"Etsy API request failed: {str(exc)[:180]}", now)

    listing_ids = list(fresh_by_id)[:MAX_RESULTS]
    image_map = {}
    image_errors = []
    for start in range(0, len(listing_ids), MAX_IMAGE_BATCH):
        batch = listing_ids[start:start + MAX_IMAGE_BATCH]
        try:
            payload = _request("/listings/batch", api_key, {
                "listing_ids": ",".join(batch),
                "includes": "Images,Shop",
            })
            for item in payload.get("results") or []:
                image_map[str(item.get("listing_id"))] = item.get("images") or []
        except requests.HTTPError as exc:
            code = getattr(exc.response, "status_code", 0)
            image_errors.append(f"image batch HTTP {code}")
            if code in (401, 403, 429):
                break
        except requests.RequestException as exc:
            image_errors.append(str(exc)[:100])

    fresh = []
    for listing_id in listing_ids:
        item, query = fresh_by_id[listing_id]
        row = _normalize(item, image_map, query, now)
        if row and row["active"]:
            fresh.append(row)
    rows = connectors.dedupe(fresh + old)[:MAX_RESULTS]
    image_count = sum(1 for row in fresh if row.get("image"))
    status = "ok" if fresh and not image_errors else "partial" if fresh else "empty"
    message = f"{len(fresh)} active listings from {len(selected)} official API searches; {image_count} have listing photos."
    if image_errors:
        message += " Image enrichment incomplete: " + "; ".join(image_errors[:2])
    return rows, _status("Etsy", status, len(fresh), message, now)
