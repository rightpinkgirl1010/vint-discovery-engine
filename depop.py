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


def _image_candidates(value):
    """Collect distinct HTTPS image URLs from Depop's nested media variants."""
    found, seen = [], set()

    def walk(item):
        if isinstance(item, str):
            candidate = item.strip()
            if candidate.startswith("//"):
                candidate = "https:" + candidate
            parsed = urllib.parse.urlsplit(candidate)
            if parsed.scheme == "https" and parsed.hostname and candidate not in seen:
                seen.add(candidate)
                found.append(candidate)
        elif isinstance(item, list):
            for child in item:
                walk(child)
        elif isinstance(item, dict):
            preferred = (
                "original", "original_url", "originalUrl", "640", "600", "480",
                "image_url", "imageUrl", "secure_url", "secureUrl", "url", "src",
                "contentUrl", "content_url", "display_url", "displayUrl",
                "thumbnail_url", "thumbnailUrl", "thumbnail", "preview",
                "images", "image", "pictures", "photos", "media", "gallery",
                "variants", "sizes", "content", "asset",
            )
            for key in preferred:
                if key in item:
                    walk(item[key])

    walk(value)
    return found


def _first_image(value):
    """Extract the first usable HTTPS image URL from nested media."""
    candidates = _image_candidates(value)
    return candidates[0] if candidates else ""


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
        image_fields = (
            "preview", "images", "image", "image_url", "imageUrl",
            "pictures", "photos", "media", "gallery", "thumbnail",
            "thumbnail_url", "thumbnailUrl",
        )
        image_candidates = []
        for field in image_fields:
            image_candidates.extend(_image_candidates(product.get(field)))
        image_candidates = list(dict.fromkeys(image_candidates))
        image = image_candidates[0] if image_candidates else ""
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
            "price": str(price) if price is not None and price != "" else None, "currency": str(currency or ""),
            "brand": str(brand), "size": size, "ship": None, "image": image,
            "images": image_candidates,
            "url": str(url), "platform": "Depop", "source": "Depop", "condition": "",
            "listed": "", "checked": checked, "offers": False, "local": False,
            "active": True, "availability_status": "active", "search_fit": True,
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



def _query_window(queries, offset, limit):
    """Select a bounded wraparound batch so every configured query gets a turn."""
    if not queries:
        return [], 0
    try:
        start = int(offset or 0) % len(queries)
    except (TypeError, ValueError, OverflowError):
        start = 0
    count = min(max(0, int(limit)), len(queries))
    selected = [queries[(start + index) % len(queries)] for index in range(count)]
    return selected, (start + count) % len(queries)


def collect(config, previous, now):
    """Collect public Depop search results under a persisted, serialized request budget."""
    import datetime
    import json
    import pathlib
    import threading
    import time
    from urllib.parse import urlsplit

    old = [{**row, "active": False, "availability_status": "unverified"} for row in previous if row.get("source") == "Depop"]
    status = {"name": "Depop", "status": "off", "count": len(old),
              "message": "Disabled in sources.json", "checked": now}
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
    max_searches = min(int(limits.get("max_searches_per_run", 8)), 8)
    max_pages = min(int(limits.get("max_pages_per_search", 3)), 3)
    retry_delay = float(limits.get("retry_delay_seconds", 60))
    max_retries = min(int(limits.get("max_retries_per_request", 1)), 1)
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
    queries, next_query_offset = _query_window(
        queries, state.get("query_offset", 0), max_searches
    )
    print(
        f"Depop rotating query batch: {len(queries)} of {len(config.get('queries') or DEFAULT_QUERIES)} "
        f"configured searches; next offset {next_query_offset}",
        flush=True,
    )

    found, failures = {}, []
    blocked_reason = ""
    gate_lock = threading.Lock()
    gate_state = {"limited": False, "count": 0}

    def guarded_request(route):
        request = route.request
        host = (urlsplit(request.url).hostname or "").lower()
        if host != "depop.com" and not host.endswith(".depop.com"):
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

    urls = ["https://www.depop.com/search/?" + urllib.parse.urlencode({"q": q.strip()})
            for q in queries]
    try:
        from playwright.sync_api import sync_playwright

        response_count = 0
        def handle_response(response):
            nonlocal response_count
            host = (urlsplit(response.url).hostname or "").lower()
            if host != "depop.com" and not host.endswith(".depop.com"):
                return
            content_type = response.headers.get("content-type", "").lower()
            if "json" not in content_type:
                return
            try:
                payload = response.json()
                parsed_rows = parse_products(payload, now)
                if parsed_rows:
                    response_count += 1
                    for row in parsed_rows:
                        found[row["id"]] = row
                    path = urlsplit(response.url).path[:100]
                    print(f"Depop JSON listing response: HTTP {response.status}, {len(parsed_rows)} valid records, endpoint {path}", flush=True)
            except Exception as exc:
                failures.append(f"JSON response parse issue: {type(exc).__name__}: {str(exc)[:100]}")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800},
                                        user_agent=connectors.AGENT)
                page.route("**/*", guarded_request)
                page.on("response", handle_response)
                page.on("requestfailed", lambda request: print(
                    f"Depop request failed: {urlsplit(request.url).hostname or 'unknown'} "
                    f"{urlsplit(request.url).path[:90]}; {request.failure or 'unknown reason'}",
                    flush=True) if (lambda host: host == "depop.com" or host.endswith(".depop.com"))((urlsplit(request.url).hostname or "").lower()) else None)

                for query_number, url in enumerate(urls, 1):
                    print(f"Depop search {query_number}/{len(urls)}: starting", flush=True)
                    if gate_state["limited"]:
                        failures.append("Depop request budget reached; remaining searches stopped")
                        break
                    succeeded = False
                    for attempt in range(max_retries + 1):
                        try:
                            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                            http_status = response.status if response else "no-main-response"
                            page_title = page.title()[:100]
                            print(f"Depop search {query_number}: navigation HTTP {http_status}; title={page_title!r}", flush=True)
                            if response and response.status in (401, 403, 423, 429):
                                blocked_reason = f"Depop refused automated search with HTTP {response.status}; stopped this run immediately and preserved prior listings."
                                print(blocked_reason, flush=True)
                                break
                            if response and response.status >= 400:
                                failures.append(f"Search navigation returned HTTP {response.status}")
                                break
                            if any(marker in page_title.lower() for marker in ("just a moment", "verify you are human", "access denied")):
                                blocked_reason = "Depop presented an access or security challenge; stopped this run without attempting to work around it."
                                print(blocked_reason, flush=True)
                                break
                            before = len(found)
                            for _ in range(max_pages - 1):
                                if gate_state["limited"]:
                                    break
                                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                                page.wait_for_timeout(1000)
                            succeeded = True
                            print(f"Depop search {query_number}/{len(urls)}: loaded; {len(found) - before} new listings; {len(found)} total", flush=True)
                            break
                        except Exception as exc:
                            detail = f"{type(exc).__name__}: {str(exc)[:180]}"
                            if attempt >= max_retries:
                                failures.append(f"Search {query_number} failed: {detail}")
                                print(f"Depop search {query_number}: failed after retry: {detail}", flush=True)
                            else:
                                print(f"Depop search {query_number}: retry {attempt + 1}/{max_retries}: {detail}", flush=True)
                                time.sleep(retry_delay)
                    if blocked_reason or (not succeeded and gate_state["limited"]):
                        break
            finally:
                browser.close()

        if gate_state["limited"]:
            failures.append("A configured Depop request ceiling was reached; collection stopped safely")
        if blocked_reason:
            status.update(status="blocked", message=blocked_reason)
            return old, status
        if not response_count:
            raise RuntimeError("No valid product records were found in Depop JSON responses. Check navigation status, request failures, and endpoint diagnostics above.")
        fresh = connectors.dedupe(list(found.values()))[:MAX_RESULTS]
        if not fresh:
            raise RuntimeError("Depop returned JSON responses but no valid listings could be parsed")
        fresh_ids = {row.get("id") for row in fresh}
        merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
        for row in merged:
            if row.get("id") in fresh_ids:
                row["active"] = True
                row["availability_status"] = "active"
                row["search_fit"] = True
            else:
                row["active"] = False
                row["availability_status"] = "unverified"
        state["query_offset"] = next_query_offset
        _save_rate_state(state_path, state)
        state_name = "partial" if failures else "ok"
        message = (f"{len(fresh)} listings collected; {gate_state['count']} first-party GET requests; "
                   f"{len(urls)} searches; {max_pages} pages/search maximum")
        if failures:
            message += f"; {len(failures)} issue(s), with prior listings preserved"
        status.update(status=state_name, count=len(merged), message=message)
        return merged, status
    except Exception as exc:
        message = str(exc)[:220]
        status.update(status="unavailable" if "No valid product records" in message else "error",
                      message=message)
        return old, status
