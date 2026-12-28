"""Optional Depop search collector using the public site in a real browser.

This collector never bypasses authentication, CAPTCHAs, login walls, or security controls.
A robots.txt exception is honored only when the separately documented Depop authorization
is explicitly enabled in sources.json. Otherwise normal robots.txt checks apply.
"""
import urllib.parse

import connectors

MAX_SCROLLS = 20
MAX_RESULTS = 500


def _product_records(payload):
    """Find product arrays inside flat and wrapped marketplace JSON responses."""
    found, seen = [], set()
    keys = {"products", "items", "results", "product_results", "search_results"}
    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key.lower() in keys and isinstance(child, list):
                    for item in child:
                        if isinstance(item, dict):
                            marker = str(item.get("id") or item.get("product_id") or id(item))
                            if marker not in seen:
                                seen.add(marker)
                                found.append(item)
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(payload)
    return found


def _first_image(value):
    """Extract a usable HTTPS image URL from Depop's varied nested media shapes."""
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.startswith("//"):
            candidate = "https:" + candidate
        parsed = urllib.parse.urlsplit(candidate)
        if parsed.scheme == "https" and parsed.hostname:
            return candidate
        return ""
    if isinstance(value, list):
        for item in value:
            image = _first_image(item)
            if image:
                return image
    if isinstance(value, dict):
        # Prefer full-size/original media before thumbnails, then recurse through
        # newer and older Depop response field names.
        preferred = (
            "original", "original_url", "originalUrl", "640", "600", "480",
            "image_url", "imageUrl", "secure_url", "secureUrl", "url", "src",
            "contentUrl", "content_url", "display_url", "displayUrl",
            "thumbnail_url", "thumbnailUrl", "thumbnail", "preview",
            "images", "image", "pictures", "photos", "media", "gallery",
            "variants", "sizes",
        )
        for key in preferred:
            if key in value:
                image = _first_image(value[key])
                if image:
                    return image
    return ""


def parse_products(data, checked):
    """Convert supported Depop search JSON variants to the shared listing shape."""
    rows = []
    for product in _product_records(data):
        product_id = product.get("id") or product.get("product_id")
        slug = str(product.get("slug") or product.get("permalink") or "").strip()
        title = str(product.get("title") or product.get("name") or
                    slug.replace("-", " ").title()).strip()
        pricing = product.get("pricing") or {}
        original = pricing.get("original_price") or pricing.get("price") or product.get("price") or {}
        currency = ""
        if isinstance(original, dict):
            currency = original.get("currency_code") or original.get("currency") or ""
            price = original.get("total_price", original.get("amount", original.get("value", "")))
        else:
            price = original
        if isinstance(price, dict):
            price = price.get("amount", price.get("value", ""))
        image = _first_image(product.get("preview") or product.get("images") or
                             product.get("image") or product.get("image_url") or
                             product.get("pictures") or "")
        sizes = product.get("sizes") or product.get("size") or []
        if isinstance(sizes, str):
            sizes = [sizes]
        if isinstance(sizes, dict):
            sizes = [sizes.get("name") or sizes.get("value") or ""]
        size = ", ".join(str(value) for value in sizes if value)
        url = product.get("url") or product.get("product_url") or ""
        if not url and slug:
            url = "https://www.depop.com/products/" + urllib.parse.quote(slug, safe="-") + "/"
        elif isinstance(url, str) and url.startswith("/"):
            url = "https://www.depop.com" + url
        parsed = urllib.parse.urlsplit(str(url))
        if not (product_id is not None and title and parsed.scheme == "https"
                and parsed.netloc.lower() in {"depop.com", "www.depop.com"}):
            continue
        brand = product.get("brand_name") or product.get("brand") or ""
        if isinstance(brand, dict):
            brand = brand.get("name") or brand.get("title") or ""
        rows.append({
            "id": f"depop|{product_id}", "title": title,
            "price": str(price) if price != "" else None, "currency": str(currency or ""),
            "brand": str(brand), "size": size, "ship": None, "image": image,
            "url": str(url), "platform": "Depop", "source": "Depop", "condition": "",
            "listed": "", "checked": checked, "offers": False, "local": False,
        })
    return rows


def _robots_allowed(config):
    """Honor only the explicit, separately authorized Depop robots.txt exception."""
    if config.get("robots_txt_exception") is True:
        return True
    return connectors.allowed("https://www.depop.com/search/")


def _save_rate_state(path, state):
    """Persist rolling request timestamps and the UTC daily count across Actions runs."""
    import json
    import os
    import pathlib
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state), encoding="utf-8")
    os.replace(temporary, path)


def collect(config, previous, now):
    """Collect public Depop search results under a persisted, serialized request budget."""
    import datetime
    import json
    import pathlib
    import threading
    import time
    from urllib.parse import urlsplit

    old = [row for row in previous if row.get("source") == "Depop"]
    status = {
        "name": "Depop", "status": "off", "count": len(old),
        "message": "Disabled in sources.json", "checked": now,
    }
    if not isinstance(config, dict):
        status.update(status="error", message="Depop configuration must be an object")
        return old, status
    if not config.get("enabled", False):
        return old, status
    if config.get("test_mode", True) is not True:
        status.update(status="off", message="Depop test mode is not enabled")
        return old, status
    limits = config.get("limits") or {}
    requests_per_minute = int(limits.get("requests_per_minute", 6))
    requests_per_hour = int(limits.get("requests_per_hour", 180))
    requests_per_day = int(limits.get("requests_per_day", 1000))
    min_delay = float(limits.get("minimum_delay_seconds", 10))
    max_searches = min(int(limits.get("max_searches_per_run", 25)), 25)
    max_pages = min(int(limits.get("max_pages_per_search", 3)), 3)
    retry_delay = float(limits.get("retry_delay_seconds", 60))
    max_retries = min(int(limits.get("max_retries_per_request", 2)), 2)
    if min(requests_per_minute, requests_per_hour, requests_per_day, max_searches, max_pages) < 1 or min_delay < 10:
        status.update(status="error", message="Invalid Depop limits; minimum request delay cannot be below 10 seconds")
        return old, status

    queries = config.get("queries")
    if not isinstance(queries, list) or not queries or not all(
        isinstance(query, str) and query.strip() for query in queries
    ):
        status.update(status="error", message="queries must be a non-empty list of search terms")
        return old, status

    try:
        if not _robots_allowed(config):
            status.update(status="blocked", message="Depop robots.txt does not permit automated search; use direct search links.")
            return old, status
    except Exception as exc:
        status.update(status="unavailable", message=f"Could not verify Depop robots.txt safely: {str(exc)[:140]}")
        return old, status

    queries = queries[:max_searches]

    state_path = pathlib.Path(config.get("rate_state_path", "data/depop_rate_state.json"))
    try:
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except Exception:
        state = {}
    utc_day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if state.get("day") != utc_day:
        state = {"day": utc_day, "day_count": 0, "timestamps": [], "last_request": 0}
    state.setdefault("timestamps", [])
    state.setdefault("day_count", 0)
    state.setdefault("last_request", 0)

    found = {}
    failures = []
    gate_lock = threading.Lock()
    gate_state = {"limited": False, "count": 0}

    def guarded_request(route):
        """Serialize first-party GETs and enforce rolling minute/hour/day budgets."""
        request = route.request
        host = (urlsplit(request.url).hostname or "").lower()
        if host != "depop.com" and not host.endswith(".depop.com"):
            # Let the public page load its ordinary CDN assets. Only Depop-hosted
            # requests are subject to the Depop collection budget and method rule.
            route.continue_()
            return
        if request.method != "GET":
            route.abort()
            return

        with gate_lock:
            while True:
                current = time.time()
                timestamps = [stamp for stamp in state["timestamps"] if current - stamp < 3600]
                minute = [stamp for stamp in timestamps if current - stamp < 60]
                state["timestamps"] = timestamps
                if state["day_count"] >= requests_per_day:
                    gate_state["limited"] = True
                    route.abort()
                    return
                waits = [max(0, state["last_request"] + min_delay - current)]
                if len(minute) >= requests_per_minute:
                    waits.append(max(0, minute[0] + 60 - current))
                if len(timestamps) >= requests_per_hour:
                    waits.append(max(0, timestamps[0] + 3600 - current))
                wait_for = max(waits)
                if wait_for <= 0:
                    break
                time.sleep(wait_for)

            stamp = time.time()
            state["timestamps"].append(stamp)
            state["last_request"] = stamp
            state["day_count"] += 1
            gate_state["count"] += 1
            _save_rate_state(state_path, state)
        route.continue_()

    urls = [
        "https://www.depop.com/search/?" + urllib.parse.urlencode({"q": query.strip()})
        for query in queries
    ]
    try:
        from playwright.sync_api import sync_playwright

        response_count = 0

        def handle_response(response):
            nonlocal response_count
            route_name = response.url.lower()
            if "search" not in route_name or not any(token in route_name for token in ("product", "listing")):
                return
            if not response.ok:
                failures.append(f"Depop search endpoint returned HTTP {response.status}")
                return
            try:
                parsed_rows = parse_products(response.json(), now)
                if parsed_rows:
                    response_count += 1
                    for row in parsed_rows:
                        found[row["id"]] = row
                else:
                    failures.append("Depop search response contained no recognizable product records")
            except Exception as exc:
                failures.append(f"Could not parse Depop search response: {str(exc)[:120]}")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(
                    viewport={"width": 1280, "height": 800},
                    user_agent=connectors.AGENT,
                )
                page.route("**/*", guarded_request)
                page.on("response", handle_response)

                for query_number, url in enumerate(urls, 1):
                    print(f"Depop search {query_number}/{len(urls)}: starting", flush=True)
                    if gate_state["limited"]:
                        failures.append("Depop request budget reached; remaining searches stopped")
                        break
                    succeeded = False
                    for attempt in range(max_retries + 1):
                        try:
                            page.goto(url, wait_until="domcontentloaded", timeout=60000)
                            # Initial navigation is page 1. At most max_pages - 1 scroll pages.
                            for _ in range(max_pages - 1):
                                if gate_state["limited"]:
                                    break
                                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                                page.wait_for_timeout(1000)
                            succeeded = True
                            print(f"Depop search {query_number}/{len(urls)}: completed; {len(found)} unique listings so far", flush=True)
                            break
                        except Exception as exc:
                            if attempt >= max_retries:
                                failures.append(f"Depop search failed after retries: {str(exc)[:140]}")
                                print(f"Depop search {query_number}/{len(urls)}: failed after retries", flush=True)
                            else:
                                print(f"Depop search {query_number}/{len(urls)}: retrying after an error", flush=True)
                                time.sleep(retry_delay)
                    if not succeeded and gate_state["limited"]:
                        break
            finally:
                browser.close()

        if gate_state["limited"]:
            failures.append("A configured Depop request ceiling was reached; collection stopped safely")
        if not response_count:
            raise RuntimeError(
                "No supported Depop product data was exposed by the public search page. "
                "The response format may have changed or automated search may be restricted; "
                "direct Depop search links remain available."
            )
        fresh = connectors.dedupe(list(found.values()))[:MAX_RESULTS]
        if not fresh:
            raise RuntimeError("Depop returned search responses but no valid listings could be parsed")

        merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
        state_name = "partial" if failures else "ok"
        message = (
            f"{len(fresh)} listings collected; {gate_state['count']} first-party GET requests; "
            f"{min(len(urls), max_searches)} searches maximum; {max_pages} pages/search maximum"
        )
        if failures:
            message += f"; {len(failures)} issue(s), with prior listings preserved"
        status.update(status=state_name, count=len(merged), message=message)
        return merged, status
    except Exception as exc:
        message = str(exc)[:200]
        status.update(status="unavailable" if "No supported Depop product data" in message else "error",
                      message=message)
        return old, status
