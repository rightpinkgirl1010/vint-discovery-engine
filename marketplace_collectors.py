"""Bounded public-search collectors for Poshmark, Mercari, and Vinted.

Uses ordinary visible search pages only. It does not log in, solve challenges,
or bypass access controls. Listing fields are taken from rendered result cards.
"""
import hashlib
import re
import time
import urllib.parse
from urllib.parse import urlsplit

import connectors

PLATFORMS = {
    "Poshmark": {
        "host": "poshmark.com",
        "search": "https://poshmark.com/search?query={query}",
        "paths": ("/listing/",),
    },
    "Mercari": {
        "host": "mercari.com",
        "search": "https://www.mercari.com/search/?keyword={query}",
        "paths": ("/us/item/",),
    },
    "Vinted": {
        "host": "vinted.com",
        "search": "https://www.vinted.com/catalog?search_text={query}",
        "paths": ("/items/",),
    },
}
MAX_RESULTS = 180
MAX_QUERIES = 3
MIN_DELAY_SECONDS = 10


def _absolute_url(href, host):
    if not href:
        return ""
    url = urllib.parse.urljoin("https://" + host, href.strip())
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    return url


def parse_cards(cards, platform, checked):
    """Validate extracted visible cards and convert them to the common listing schema."""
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
        if len(title) < 3:
            continue
        price_text = str(card.get("price") or "")
        match = re.search(r"(?:US\s*)?\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", price_text)
        price = match.group(1).replace(",", "") if match else None
        image = _absolute_url(card.get("image"), host)
        if image and urlsplit(image).scheme != "https":
            image = ""
        identity = hashlib.sha1(connectors.canonical(url).encode()).hexdigest()[:18]
        rows.append({
            "id": platform.lower() + "|" + identity,
            "title": title[:240], "price": price, "ship": None,
            "image": image, "url": url, "platform": platform,
            "condition": "", "listed": "", "offers": False, "local": False,
            "source": platform, "checked": checked, "active": True,
            "availability_status": "active", "search_fit": True,
        })
    return connectors.dedupe(rows)[:MAX_RESULTS]


def _extract_visible_cards(page, platform):
    """Extract only visible product links and their nearest card-like container."""
    paths = PLATFORMS[platform]["paths"]
    return page.evaluate("""(paths) => {
      const seen = new Set(), out = [];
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
        out.push({href, title, price: priceMatch ? priceMatch[0] : '',
          image: img ? (img.currentSrc || img.src || img.getAttribute('data-src') || '') : ''});
      }
      return out;
    }""", list(paths))


def collect(config, previous, now):
    """Collect a small number of searches per enabled marketplace; preserve last-good data."""
    all_rows, statuses = [], []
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
        queries = queries[:min(MAX_QUERIES, max(1, int(settings.get("max_searches_per_run", MAX_QUERIES))))]
        delay = max(MIN_DELAY_SECONDS, float(settings.get("minimum_delay_seconds", MIN_DELAY_SECONDS)))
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
                        url = details["search"].format(query=urllib.parse.quote_plus(query.strip()))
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
                            if any(word in title for word in ("captcha", "verify you are human", "access denied")):
                                raise PermissionError("A site access challenge appeared; collection stopped")
                            for row in parse_cards(_extract_visible_cards(page, platform), platform, now):
                                found[row["id"]] = row
                            print(f"{platform} search {index + 1}: {len(found)} unique listings so far", flush=True)
                        except PermissionError as exc:
                            errors.append(str(exc))
                            break
                        except Exception as exc:
                            errors.append(f"Search {index + 1}: {type(exc).__name__}: {str(exc)[:150]}")
                finally:
                    browser.close()
            if not navigated:
                if errors and ("HTTP 401" in errors[0] or "HTTP 403" in errors[0] or
                               "HTTP 429" in errors[0] or "HTTP 503" in errors[0] or
                               "challenge appeared" in errors[0]):
                    raise PermissionError(errors[0])
                raise RuntimeError(errors[0] if errors else "No search page could be loaded")
            if not found:
                if errors and any(("HTTP 401" in issue or "HTTP 403" in issue or
                                   "HTTP 429" in issue or "HTTP 503" in issue or
                                   "challenge appeared" in issue) for issue in errors):
                    raise PermissionError(errors[-1])
                raise RuntimeError("Search pages loaded, but no valid visible listing cards were extracted")
            fresh = connectors.dedupe(list(found.values()))[:MAX_RESULTS]
            merged = connectors.dedupe(fresh + old)[:MAX_RESULTS]
            state = "partial" if errors else "ok"
            message = f"{len(fresh)} listings from {navigated}/{len(queries)} public searches"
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
    return all_rows, statuses
