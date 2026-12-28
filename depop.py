"""Optional Depop search collector using the public site in a real browser.

This collector does not bypass access controls, CAPTCHAs, login walls, or robots.txt.
If Depop disallows automated access or changes its response format, it preserves
the last successful Depop snapshot and reports the source error.
"""
import urllib.parse

import connectors

MAX_SCROLLS = 20
MAX_RESULTS = 500


def parse_products(data, checked):
    """Convert Depop search JSON products to Attic Radar's shared listing shape."""
    products = data.get("products", []) if isinstance(data, dict) else []
    rows = []
    for product in products:
        if not isinstance(product, dict):
            continue

        product_id = product.get("id")
        slug = str(product.get("slug") or "").strip()
        title = str(product.get("title") or slug.replace("-", " ").title()).strip()

        pricing = product.get("pricing") or {}
        original = pricing.get("original_price") or {}
        if isinstance(original, dict):
            price = original.get("total_price", "")
            currency = original.get("currency_code", "")
        else:
            price, currency = original, ""
        if isinstance(price, dict):
            price = price.get("amount", price.get("value", ""))

        preview = product.get("preview") or {}
        if isinstance(preview, dict):
            image = preview.get("640") or preview.get("480") or preview.get("320") or ""
        else:
            image = preview if isinstance(preview, str) else ""

        sizes = product.get("sizes") or []
        if isinstance(sizes, str):
            sizes = [sizes]
        size = ", ".join(str(value) for value in sizes)

        url = product.get("url") or (
            "https://www.depop.com/products/"
            + urllib.parse.quote(slug, safe="-") + "/" if slug else ""
        )
        parsed = urllib.parse.urlsplit(str(url))
        if not (
            product_id is not None and title
            and parsed.scheme == "https"
            and parsed.netloc.lower() in {"depop.com", "www.depop.com"}
        ):
            continue

        rows.append({
            "id": f"depop|{product_id}",
            "title": title,
            "price": str(price) if price != "" else None,
            "currency": str(currency or ""),
            "brand": str(product.get("brand_name") or ""),
            "size": size,
            "ship": None,
            "image": str(image or ""),
            "url": str(url),
            "platform": "Depop",
            "source": "Depop",
            "condition": "",
            "listed": "",
            "checked": checked,
            "offers": False,
            "local": False,
        })
    return rows


def collect(config, previous, now):
    """Collect configured Depop searches; preserve old results on source failures."""
    old = [row for row in previous if row.get("source") == "Depop"]
    status = {
        "name": "Depop",
        "status": "off",
        "count": len(old),
        "message": "Disabled in sources.json",
        "checked": now,
    }

    if not isinstance(config, dict):
        status.update(status="error", message="Depop configuration must be an object")
        return old, status
    if not config.get("enabled", False):
        return old, status

    queries = config.get("queries")
    if not isinstance(queries, list) or not queries or not all(
        isinstance(query, str) and query.strip() for query in queries
    ):
        status.update(status="error", message="queries must be a non-empty list of search terms")
        return old, status

    max_scrolls = config.get("max_scrolls", 3)
    if isinstance(max_scrolls, bool) or not isinstance(max_scrolls, int) or not 0 <= max_scrolls <= MAX_SCROLLS:
        status.update(status="error", message=f"max_scrolls must be an integer from 0 to {MAX_SCROLLS}")
        return old, status

    urls = [
        "https://www.depop.com/search/?" + urllib.parse.urlencode({"q": query.strip()})
        for query in queries
    ]
    found = {}
    failures = []
    allowed_urls = []
    for url in urls:
        try:
            if not connectors.allowed(url):
                failures.append("Depop robots.txt does not permit automated search access")
            else:
                allowed_urls.append(url)
        except Exception as exc:
            failures.append(f"Could not verify Depop robots.txt: {str(exc)[:120]}")

    if not allowed_urls:
        message = failures[0] if failures else "No permitted Depop searches"
        status.update(status="error", message=message)
        return old, status

    try:
        from playwright.sync_api import sync_playwright

        response_count = 0

        def handle_response(response):
            nonlocal response_count
            if "api/v3/search/products" not in response.url and "api/v2/search/products" not in response.url:
                return
            response_count += 1
            try:
                for row in parse_products(response.json(), now):
                    found[row["id"]] = row
            except Exception as exc:
                failures.append(f"Could not parse Depop search response: {str(exc)[:120]}")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(
                    viewport={"width": 1280, "height": 800},
                    user_agent=connectors.AGENT,
                )
                page.on("response", handle_response)
                for url in allowed_urls:
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=60000)
                        for _ in range(max_scrolls):
                            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                            page.wait_for_timeout(1800)
                    except Exception as exc:
                        failures.append(f"Depop search failed: {str(exc)[:140]}")
            finally:
                browser.close()

        if not response_count:
            raise RuntimeError(
                "No Depop search data was returned. The site may have changed its "
                "response format or may require a permitted access method."
            )

        fresh = connectors.dedupe(list(found.values()))[:MAX_RESULTS]
        if not fresh:
            raise RuntimeError("Depop returned search responses but no valid listings could be parsed")

        merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
        state = "partial" if failures else "ok"
        message = f"{len(fresh)} listings collected from {len(allowed_urls)} permitted searches"
        if failures:
            message += f"; {len(failures)} search/access issue(s)"
        status.update(status=state, count=len(merged), message=message)
        return merged, status

    except Exception as exc:
        status.update(status="error", message=str(exc)[:200])
        return old, status
