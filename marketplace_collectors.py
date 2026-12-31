"""Bounded visible-search collectors for authorized marketplace searches.

Uses rendered public search pages only for platforms where that method is permitted;
eBay is routed through its official Browse API. It does not log in, solve challenges,
or bypass access controls. A challenge or refusal stops collection and preserves
the previous successful snapshot.
"""
import datetime
import hashlib
import re
import time
import urllib.parse
from urllib.parse import urlsplit

import connectors
from listing_filters import filter_ambiguous_bundles

PLATFORMS = {
    "Poshmark": {
        "host": "poshmark.com",
        "currency": "USD",
        "search": "https://poshmark.com/search?query={query}",
        "paths": ("/listing/",),
    },
    "Mercari": {
        "host": "mercari.com",
        "currency": "USD",
        "search": "https://www.mercari.com/search/?keyword={query}",
        "paths": ("/us/item/",),
    },
    "Vinted": {
        "host": "vinted.com",
        "currency": "USD",
        "search": "https://www.vinted.com/catalog?search_text={query}",
        "paths": ("/items/",),
    },
}
MAX_RESULTS = 180
MAX_QUERIES = 8
MIN_DELAY_SECONDS = 10


def _absolute_url(value, base_host):
    """Resolve a URL and require HTTPS, a hostname, and no embedded credentials."""
    if not value:
        return ""
    url = urllib.parse.urljoin("https://" + base_host, str(value).strip())
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return ""
    return url


def _select_queries(queries, max_queries, now):
    """Rotate a bounded window through the configured queries on hourly runs."""
    if len(queries) <= max_queries:
        return list(queries)
    try:
        stamp = datetime.datetime.fromisoformat(str(now).replace("Z", "+00:00"))
        hour = int(stamp.timestamp() // 3600)
    except (TypeError, ValueError, OverflowError):
        hour = 0
    start = (hour * max_queries) % len(queries)
    return [queries[(start + index) % len(queries)] for index in range(max_queries)]


def parse_cards(cards, platform, checked):
    """Validate visible listing cards and convert them to the common listing schema."""
    config = PLATFORMS[platform]
    host = config["host"]
    rows = []
    for card in cards or []:
        url = _absolute_url(card.get("href"), host)
        parsed = urlsplit(url)
        if parsed.hostname not in {host, "www." + host}:
            continue
        if not any(path in parsed.path for path in config["paths"]):
            continue
        title = re.sub(r"\s+", " ", str(card.get("title") or "")).strip()
        if len(title) < 3 or title.lower() in {"shop on ebay", "sponsored"}:
            continue
        price_text = str(card.get("price") or "")
        match = re.search(r"(?:US\s*)?\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", price_text)
        price = match.group(1).replace(",", "") if match else None
        # Marketplace product photos commonly live on a separate CDN hostname.
        image = _absolute_url(card.get("image"), host)
        identity = hashlib.sha1(connectors.canonical(url).encode()).hexdigest()[:18]
        rows.append({
            "id": platform.lower() + "|" + identity,
            "title": title[:240], "price": price, "price_currency": str(card.get("currency") or config.get("currency") or "").upper() if price is not None else None, "ship": None,
            "image": image, "url": url, "platform": platform,
            "condition": "", "listed": "", "offers": False, "local": False,
            "source": platform, "checked": checked, "active": True,
            "availability_status": "active", "search_fit": True,
        })
    return connectors.dedupe(rows)[:MAX_RESULTS]


def _extract_visible_cards(page, platform):
    """Extract listing links and card fields from the rendered search results."""
    config = PLATFORMS[platform]
    return page.evaluate(r"""({paths, platform}) => {
      const out = [], seen = new Set();
      const imageFor = node => {
        const img = node && node.querySelector('img');
        return img ? (img.currentSrc || img.src || img.getAttribute('data-src') ||
          img.getAttribute('data-lazy-src') || '') : '';
      };
      if (platform === 'eBay') {
        for (const card of document.querySelectorAll('li.s-item')) {
          const link = card.querySelector('a[href*="/itm/"]');
          if (!link) continue;
          const href = link.getAttribute('href') || '';
          if (seen.has(href)) continue;
          seen.add(href);
          const heading = card.querySelector('.s-item__title, [role="heading"]');
          const price = card.querySelector('.s-item__price');
          const image = card.querySelector('.s-item__image-img') || card.querySelector('img');
          out.push({
            href,
            title: ((heading && heading.innerText) || link.getAttribute('aria-label') ||
              link.getAttribute('title') || (image && image.getAttribute('alt')) || '').trim(),
            price: price ? price.innerText.trim() : (card.innerText || ''),
            image: image ? (image.currentSrc || image.src || image.getAttribute('data-src') || '') : ''
          });
        }
        if (out.length) return out;
      }
      for (const a of document.querySelectorAll('a[href]')) {
        const href = a.getAttribute('href') || '';
        if (!paths.some(p => href.includes(p)) || seen.has(href)) continue;
        seen.add(href);
        let node = a;
        for (let i = 0; i < 5 && node && node !== document.body; i++, node = node.parentElement) {
          const text = (node.innerText || '').trim();
          if (text.length >= 8 && text.length <= 1800 &&
              (node.querySelector('img') || node.querySelector('[data-testid*="price"], [class*="price"]'))) break;
        }
        node = node || a;
        const img = node.querySelector('img');
        const title = (a.getAttribute('aria-label') || a.getAttribute('title') ||
          (a.innerText || '').trim() || (img && img.getAttribute('alt')) || '').trim();
        const text = (node.innerText || a.innerText || '').trim();
        const priceMatch = text.match(/(?:US\s*)?\$\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?/);
        out.push({href, title, price: priceMatch ? priceMatch[0] : '', image: imageFor(node)});
      }
      return out;
    }""", {"paths": list(config["paths"]), "platform": platform})


def collect(config, previous, now):
    """Collect a bounded query window per enabled marketplace; preserve last-good data."""
    all_rows, statuses = [], []
    # eBay is collected only through its official Browse API, never via rendered search pages.
    import ebay_api
    ebay_rows, ebay_status = ebay_api.collect((config or {}).get("ebay", {}), previous, now)
    statuses.append(ebay_status)
    all_rows.extend(ebay_rows)
    print(f"eBay: {ebay_status['status']} — {ebay_status['message']}", flush=True)
    import etsy_api
    etsy_rows, etsy_status = etsy_api.collect((config or {}).get("etsy", {}), previous, now)
    statuses.append(etsy_status)
    all_rows.extend(etsy_rows)
    print(f"Etsy: {etsy_status['status']} — {etsy_status['message']}", flush=True)
    for platform, details in PLATFORMS.items():
        old = [{**row, "active": False, "availability_status": "unverified"}
               for row in previous if row.get("source") == platform]
        settings = (config or {}).get(platform.lower(), {})
        status = {"name": platform, "status": "off", "count": len(old),
                  "message": "Disabled in sources.json", "checked": now}
        if not settings.get("enabled", False):
            statuses.append(status)
            all_rows.extend(old)
            continue
        if settings.get("authorized_website_search_permission") is not True:
            status.update(status="blocked", message="Explicit website-search authorization flag is missing")
            statuses.append(status)
            all_rows.extend(old)
            continue
        queries = settings.get("queries", [])
        if not isinstance(queries, list) or not queries or not all(isinstance(q, str) and q.strip() for q in queries):
            status.update(status="error", message="Search queries must be a non-empty list")
            statuses.append(status)
            all_rows.extend(old)
            continue
        try:
            requested = int(settings.get("max_searches_per_run", MAX_QUERIES))
            max_searches = min(MAX_QUERIES, max(1, requested))
            delay = max(MIN_DELAY_SECONDS, float(settings.get("minimum_delay_seconds", MIN_DELAY_SECONDS)))
        except (TypeError, ValueError, OverflowError) as exc:
            status.update(status="error", message=f"Invalid search limits: {str(exc)[:120]}")
            statuses.append(status)
            all_rows.extend(old)
            continue
        queries = _select_queries([q.strip() for q in queries], max_searches, now)
        found, errors, navigated = {}, [], 0
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 900},
                                            user_agent=connectors.AGENT)
                    for index, query in enumerate(queries):
                        if index:
                            time.sleep(delay)
                        url = details["search"].format(query=urllib.parse.quote_plus(query))
                        print(f"{platform} search {index + 1}/{len(queries)}: {query}", flush=True)
                        try:
                            response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
                            if response and response.status in (401, 403, 429, 503):
                                raise PermissionError(f"Search page returned HTTP {response.status}; stopping without retry")
                            if response and response.status >= 400:
                                raise RuntimeError(f"Search page returned HTTP {response.status}")
                            navigated += 1
                            page.wait_for_timeout(1800)
                            title = page.title().lower()
                            body = page.locator("body").inner_text(timeout=5000).lower()[:3000]
                            challenge_markers = (
                                "captcha", "verify you are human", "access denied",
                                "pardon our interruption", "please verify yourself",
                            )
                            if any(word in title or word in body for word in challenge_markers):
                                raise PermissionError("A site access challenge appeared; collection stopped")
                            for row in parse_cards(_extract_visible_cards(page, platform), platform, now):
                                prior_queries = found.get(row["id"], {}).get("search_queries", [])
                                if query not in prior_queries:
                                    prior_queries.append(query)
                                row["search_queries"] = prior_queries
                                found[row["id"]] = row
                            print(f"{platform} search {index + 1}: {len(found)} unique listings so far", flush=True)
                        except PermissionError as exc:
                            errors.append(str(exc))
                            break
                        except Exception as exc:
                            errors.append(f"Search {index + 1}: {type(exc).__name__}: {str(exc)[:150]}")
                finally:
                    browser.close()
            blocked_markers = ("HTTP 401", "HTTP 403", "HTTP 429", "HTTP 503", "challenge appeared")
            if not navigated:
                if errors and any(marker in errors[0] for marker in blocked_markers):
                    raise PermissionError(errors[0])
                raise RuntimeError(errors[0] if errors else "No search page could be loaded")
            if not found:
                if errors and any(any(marker in issue for marker in blocked_markers) for issue in errors):
                    raise PermissionError(errors[-1])
                raise RuntimeError("Search pages loaded, but no valid visible listing cards were extracted")
            fresh = connectors.dedupe(list(found.values()))[:MAX_RESULTS]
            merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
            state = "partial" if errors else "ok"
            message = f"{len(fresh)} listings from {navigated}/{len(queries)} visible searches"
            if errors:
                message += "; " + "; ".join(errors[:2])
            status.update(status=state, count=len(merged), message=message)
            all_rows.extend(merged)
        except Exception as exc:
            status.update(status="blocked" if isinstance(exc, PermissionError) else "unavailable",
                          message=str(exc)[:220])
            all_rows.extend(old)
        statuses.append(status)
        print(f"{platform}: {status['status']} — {status['message']}", flush=True)
    all_rows, excluded_bundles = filter_ambiguous_bundles(all_rows)
    if excluded_bundles:
        print(f"Excluded {excluded_bundles} opaque mystery/ambiguous bundle listings.", flush=True)
    return all_rows, statuses
