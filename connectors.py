"""Extra sources beside eBay: RSS/Atom feeds listed in sources.json, plus shared cleanup helpers."""
import datetime, hashlib, html, json, pathlib, re, time, urllib.parse, urllib.robotparser
import xml.etree.ElementTree as ET

from listing_filters import is_ambiguous_bundle
import requests

AGENT = "AtticRadar/1.0 (personal feed reader)"
MAX_BYTES, KEEP_PER_FEED = 5_000_000, 500
TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_cid$|mc_eid$|_trk)")


def canonical(url):
    """Same page, same string: ignores tracking parameters, #fragments and host capitals."""
    u = urllib.parse.urlsplit(url.strip())
    query = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if not TRACKING.match(k)]
    return urllib.parse.urlunsplit((u.scheme.lower(), u.netloc.lower(), u.path.rstrip("/"),
                                    urllib.parse.urlencode(query), ""))


def dedupe(listings):
    """Drop repeats by ID, by page address, or by identical title, price and photo. First one wins."""
    seen, out = set(), []
    for x in listings:
        keys = [("id", x["id"]), ("url", canonical(x["url"]))]
        if x.get("image"):
            keys.append(("same", x["title"].strip().lower(), str(x.get("price")), x["image"]))
        if not any(k in seen for k in keys):
            out.append(x)
        seen.update(keys)
    return out


_ROBOTS = {}


def allowed(url):
    """Follow the site's robots.txt. If it cannot be read, do not fetch."""
    root = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    key = (requests.get, root)  # keyed on the fetcher so test doubles never share entries
    if key in _ROBOTS:
        return _ROBOTS[key] is None or _ROBOTS[key].can_fetch(AGENT, url)
    r = requests.get(root + "/robots.txt", headers={"User-Agent": AGENT}, timeout=8)
    if r.status_code in (404, 410):
        _ROBOTS[key] = None
        return True  # robots.txt does not exist
    if r.status_code in (401, 403, 423):
        raise PermissionError(
            f"robots.txt returned HTTP {r.status_code}; automated collection is blocked"
        )
    r.raise_for_status()
    rules = urllib.robotparser.RobotFileParser()
    rules.parse(r.text.splitlines())
    _ROBOTS[key] = rules
    return rules.can_fetch(AGENT, url)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def web(url):
    return url if re.match(r"https?://", url or "") else ""


def _meta_content(page, *names):
    """Read a meta tag content value without depending on attribute order."""
    for name in names:
        pattern = r'<meta\b(?=[^>]*(?:property|name|itemprop)=["\']' + re.escape(name) + r'["\'])[^>]*>'
        match = re.search(pattern, page, re.I)
        if match:
            value = re.search(r'content=["\']([^"\']+)["\']', match.group(0), re.I)
            if value:
                return html.unescape(value.group(1)).strip()
    return ""


def product_page_price(url):
    """Read the explicit price and currency from a public Thrifted product page."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc.lower().removeprefix("www.") != "thrifted.com":
        return None, None
    if not re.match(r"^/products/[^/]+/?$", parsed.path):
        return None, None
    try:
        if not allowed(url):
            return None, None
        response = requests.get(url, headers={"User-Agent": AGENT}, timeout=15)
        response.raise_for_status()
        page = response.text
    except requests.RequestException:
        return None, None
    amount = _meta_content(page, "product:price:amount", "og:price:amount", "price")
    currency = _meta_content(page, "product:price:currency", "og:price:currency", "priceCurrency") or "GBP"
    if not amount:
        scripts = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.I | re.S)
        for script in scripts:
            try:
                payload = json.loads(html.unescape(script))
            except (TypeError, ValueError):
                continue
            stack = payload if isinstance(payload, list) else [payload]
            while stack:
                item = stack.pop()
                if isinstance(item, dict):
                    offers = item.get("offers")
                    if isinstance(offers, list):
                        stack.extend(offers)
                    elif isinstance(offers, dict):
                        amount = str(offers.get("price") or offers.get("lowPrice") or "")
                        currency = str(offers.get("priceCurrency") or currency)
                    stack.extend(v for v in item.values() if isinstance(v, (dict, list)))
                elif isinstance(item, list):
                    stack.extend(item)
                if amount:
                    break
            if amount:
                break
    match = re.search(r"^\s*(\d[\d,]*(?:\.\d+)?)\s*$", amount)
    if not match:
        return None, None
    value = match.group(1).replace(",", "")
    try:
        if float(value) <= 0:
            return None, None
    except ValueError:
        return None, None
    return value, currency.upper()



US_SHIPPING_YES = re.compile(
    r"\b(?:ships?|deliver(?:s|y)?|shipping)\s+(?:to|within)\s+(?:the\s+)?(?:u\.?s\.?a?\.?|united states)\b"
    r"|\b(?:worldwide|international)\s+shipping\b|\bships?\s+worldwide\b",
    re.I,
)
US_SHIPPING_NO = re.compile(
    r"\b(?:do not|don't|does not|doesn't|cannot|can't|unable to)\s+"
    r"(?:ship|deliver)\s+(?:to\s+)?(?:the\s+)?(?:u\.?s\.?a?\.?|united states)\b"
    r"|\b(?:no|unavailable)\s+(?:shipping|delivery)\s+to\s+(?:the\s+)?(?:u\.?s\.?a?\.?|united states)\b",
    re.I,
)


def _country_code(value):
    value = str(value or "").strip().casefold()
    return "US" if value in {"us", "usa", "united states", "united states of america"} else value.upper()


def _shipping_destinations(payload):
    """Find explicit schema.org shipping destinations in nested JSON-LD."""
    found, stack = [], payload if isinstance(payload, list) else [payload]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            destination = item.get("shippingDestination")
            destinations = destination if isinstance(destination, list) else [destination]
            for target in destinations:
                if isinstance(target, dict):
                    address = target.get("addressCountry") or target.get("address")
                    if isinstance(address, dict):
                        address = address.get("addressCountry") or address.get("name")
                    if address:
                        found.append(_country_code(address))
                elif target:
                    found.append(_country_code(target))
            stack.extend(v for v in item.values() if isinstance(v, (dict, list)))
        elif isinstance(item, list):
            stack.extend(item)
    return found


def us_shipping_status_from_page(page):
    """Return ships_to_us, does_not_ship_to_us, or unknown from explicit evidence."""
    scripts = re.findall(
        r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
        page, re.I | re.S,
    )
    destinations = []
    for script in scripts:
        try:
            destinations.extend(_shipping_destinations(json.loads(html.unescape(script))))
        except (TypeError, ValueError):
            continue
    if "US" in destinations:
        return "ships_to_us"
    if destinations:
        return "does_not_ship_to_us"
    visible = html.unescape(re.sub(r"<[^>]+>", " ", page))
    visible = re.sub(r"\s+", " ", visible)
    if US_SHIPPING_NO.search(visible):
        return "does_not_ship_to_us"
    if US_SHIPPING_YES.search(visible):
        return "ships_to_us"
    return "unknown"


US_SHIPPING_DOMAIN_CACHE = {}


def check_us_shipping(url):
    """Check a product and its seller shipping policy; unknown is never treated as yes."""
    parsed = urllib.parse.urlsplit(str(url or ""))
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return "unknown"
    root = f"{parsed.scheme}://{parsed.netloc}"
    try:
        if not allowed(url):
            return "unknown"
        response = requests.get(url, headers={"User-Agent": AGENT}, timeout=12)
        response.raise_for_status()
        status = us_shipping_status_from_page(response.text)
        if status != "unknown":
            return status
        if root in US_SHIPPING_DOMAIN_CACHE:
            return US_SHIPPING_DOMAIN_CACHE[root]

        policy_urls = []
        for href, label in re.findall(
            r"""<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>""",
            response.text, re.I | re.S,
        ):
            label_text = re.sub(r"<[^>]+>", " ", html.unescape(label))
            if re.search(r"shipping|delivery", href + " " + label_text, re.I):
                policy_urls.append(urllib.parse.urljoin(url, html.unescape(href)))
        policy_urls.extend([
            root + "/policies/shipping-policy",
            root + "/pages/shipping-policy",
            root + "/pages/shipping",
        ])
        seen = set()
        for policy_url in policy_urls:
            policy_url = canonical(policy_url)
            if policy_url in seen or urllib.parse.urlsplit(policy_url).netloc != parsed.netloc:
                continue
            seen.add(policy_url)
            try:
                if not allowed(policy_url):
                    continue
                policy_response = requests.get(
                    policy_url, headers={"User-Agent": AGENT}, timeout=10,
                )
                if not policy_response.ok:
                    continue
                policy_status = us_shipping_status_from_page(policy_response.text)
                if policy_status != "unknown":
                    US_SHIPPING_DOMAIN_CACHE[root] = policy_status
                    return policy_status
            except (requests.RequestException, PermissionError, ValueError):
                continue
        US_SHIPPING_DOMAIN_CACHE[root] = "unknown"
        return "unknown"
    except (requests.RequestException, PermissionError, ValueError):
        return "unknown"



def listing_availability_from_page(page, product_url=None):
    """Read availability only from the primary Product JSON-LD node."""
    scripts = re.findall(
        r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
        page, re.I | re.S,
    )
    products = []

    def collect_products(value):
        if isinstance(value, dict):
            raw_type = value.get("@type", [])
            types = raw_type if isinstance(raw_type, list) else [raw_type]
            if any(str(kind).casefold() == "product" for kind in types):
                products.append(value)
                return
            for child in value.values():
                if isinstance(child, (dict, list)):
                    collect_products(child)
        elif isinstance(value, list):
            for child in value:
                collect_products(child)

    for script in scripts:
        try:
            collect_products(json.loads(html.unescape(script)))
        except (TypeError, ValueError):
            continue

    selected = []
    target = canonical(product_url) if product_url else ""
    if target:
        for product in products:
            candidates = [product.get("url"), product.get("@id"), product.get("mainEntityOfPage")]
            for candidate in candidates:
                if isinstance(candidate, dict):
                    candidate = candidate.get("@id") or candidate.get("url")
                if isinstance(candidate, str) and candidate.strip():
                    absolute = urllib.parse.urljoin(product_url, candidate.strip())
                    try:
                        if canonical(absolute) == target:
                            selected.append(product)
                            break
                    except (TypeError, ValueError):
                        continue
    if not selected and len(products) == 1:
        selected = products
    if len(selected) != 1:
        return "unknown"

    product = selected[0]
    values = []
    direct = product.get("availability")
    if direct:
        values.append(str(direct).rsplit("/", 1)[-1].casefold())
    offers = product.get("offers") or []
    offers = offers if isinstance(offers, list) else [offers]
    for offer in offers:
        if isinstance(offer, dict) and offer.get("availability"):
            values.append(str(offer["availability"]).rsplit("/", 1)[-1].casefold())

    normalized = set(values)
    sold = normalized.intersection({"soldout", "sold_out"})
    active = normalized.intersection({"instock", "limitedavailability", "onlineonly"})
    unavailable = normalized.intersection({"outofstock", "discontinued", "discontinuedoutofstock"})
    if sum((bool(sold), bool(active), bool(unavailable))) != 1:
        return "unknown"
    if sold:
        return "sold"
    if unavailable:
        return "unavailable"
    return "active"


def check_listing_availability(url):
    """Check explicit product status; a feed omission is never treated as a sale."""
    parsed = urllib.parse.urlsplit(str(url or ""))
    if parsed.scheme != "https" or not parsed.netloc:
        return "unknown", "invalid_url"
    try:
        if not allowed(url):
            return "unknown", "robots_blocked"
        if re.match(r"^/products/[^/]+/?$", parsed.path):
            product_path = parsed.path.rstrip("/") + ".js"
            product_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, product_path, "", ""))
            response = requests.get(product_url, headers={"User-Agent": AGENT}, timeout=10)
            if response.ok:
                payload = response.json()
                if isinstance(payload, dict) and isinstance(payload.get("available"), bool):
                    return ("active" if payload["available"] else "unavailable"), "shopify_product_json"
        response = requests.get(url, headers={"User-Agent": AGENT}, timeout=12)
        if response.status_code in (404, 410):
            return "unavailable", f"http_{response.status_code}"
        response.raise_for_status()
        status = listing_availability_from_page(response.text, url)
        return status, "product_page" if status != "unknown" else "no_explicit_status"
    except (requests.RequestException, PermissionError, ValueError):
        return "unknown", "check_failed"


def verify_listing_availability(listings, limit=400, checked_at=None):
    """Mark only explicit sold/unavailable evidence; preserve unknown as feed-confirmed active."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    eligible = [row for row in listings
                if row.get("availability_status") not in {"sold", "unavailable"}
                and not row.get("api_verified")]
    checks = eligible[:max(0, int(limit))]
    sold = unavailable = checked = 0
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(check_listing_availability, row.get("url", "")): row for row in checks}
        for future in as_completed(futures):
            row = futures[future]
            status, evidence = future.result()
            row["availability_checked"] = checked_at
            row["availability_evidence"] = evidence
            if status == "sold":
                row["active"] = False
                row["availability_status"] = "sold"
                sold += 1
            elif status == "unavailable":
                row["active"] = False
                row["availability_status"] = "unavailable"
                unavailable += 1
            elif status == "active":
                row["active"] = True
                row["availability_status"] = "active"
            checked += 1
    return {"availability_checked": checked, "sold_confirmed": sold,
            "unavailable_confirmed": unavailable,
            "availability_not_checked": max(0, len(eligible) - len(checks))}


def liked_ids(path=pathlib.Path("data/favorites.json")):
    """IDs on the shared saved-finds list."""
    try:
        return {str(value) for value in json.loads(path.read_text(encoding="utf-8-sig")).get("ids", [])}
    except (OSError, ValueError, AttributeError):
        return set()


def keep_liked(kept, candidates, previous, liked):
    """Add back liked listings that were sold, or dropped from a source, so they stay viewable."""
    have = {row.get("id") for row in kept}
    earlier = {row.get("id"): row for row in previous}
    current = {row.get("id"): row for row in candidates}
    for key in sorted(liked - have):
        row, old = current.get(key) or earlier.get(key), earlier.get(key) or {}
        if not row:
            continue
        status = row.get("availability_status")
        if status not in {"sold", "unavailable"}:
            status = old.get("availability_status")
        if status not in {"sold", "unavailable"}:
            status = "unverified"
        kept.append({**row, "active": False, "availability_status": status, "search_fit": False})
    return kept


def _load_shipping_cache(path):
    if not path:
        return {}
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        return {url: (str(status), float(stamp)) for url, (status, stamp) in data.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _save_shipping_cache(path, cache, now):
    if not path:
        return
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fresh = {url: entry for url, entry in cache.items() if now - entry[1] < 7 * 86400}
    target.write_text(json.dumps(fresh), encoding="utf-8")


def apply_listing_policy(listings, policy=None):
    """Enforce USD-only pricing and optional strict US-shipping verification."""
    policy = policy or {}
    allowed_currencies = {
        str(code).upper() for code in policy.get("allowed_currencies", ["USD"])
    }
    require_us = bool(policy.get("require_us_shipping", True))
    exclude_unknown = bool(policy.get("exclude_unverified_shipping", True))
    check_limit = max(0, int(policy.get("shipping_check_limit", 600)))
    candidates, excluded_currency, excluded_unknown_currency = [], 0, 0
    for row in listings:
        amount = row.get("price")
        raw_amount = str(amount or "")
        currency = str(row.get("price_currency") or row.get("currency") or "").strip().upper()
        if not currency:
            if re.search(r"£|\bGBP\b", raw_amount, re.I):
                currency = "GBP"
            elif re.search(r"€|\bEUR\b", raw_amount, re.I):
                currency = "EUR"
            elif re.search(r"\bCAD\b|C\$|CA\$", raw_amount, re.I):
                currency = "CAD"
            elif re.search(r"\bAUD\b|A\$", raw_amount, re.I):
                currency = "AUD"
            elif re.search(r"\bNZD\b|NZ\$", raw_amount, re.I):
                currency = "NZD"
            elif re.search(r"\bUSD\b|US\$", raw_amount, re.I):
                currency = "USD"
        if amount not in (None, "") and not currency:
            excluded_unknown_currency += 1
            continue
        if amount not in (None, "") and currency not in allowed_currencies:
            excluded_currency += 1
            continue
        row["price_currency"] = currency or None
        candidates.append(row)

    def drop_gone(rows):
        counts = verify_listing_availability(
            rows, policy.get("listing_check_limit", 400),
            policy.get("checked_at") or datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        return [row for row in rows
                if row.get("availability_status") not in {"sold", "unavailable"}], counts

    candidates = [row for row in candidates
                  if row.get("availability_status") not in {"sold", "unavailable"}]
    if not require_us:
        candidates, availability_counts = drop_gone(candidates)
        return candidates, {"excluded_non_us_currency": excluded_currency,
                            "excluded_unknown_currency": excluded_unknown_currency,
                            "excluded_non_us_shipping": 0, "shipping_unknown": 0,
                            **availability_counts}
    from concurrent.futures import ThreadPoolExecutor, as_completed
    to_check = [row for row in candidates if row.get("active") is not False
                and row.get("us_shipping_status") not in {"ships_to_us", "does_not_ship_to_us"}]
    cache_path = policy.get("shipping_cache_path")
    cache = _load_shipping_cache(cache_path)
    now = time.time()
    uncached = []
    for row in to_check:
        status, stamp = cache.get(str(row.get("url")), ("", 0))
        # Definite answers last a week; "unknown" is retried after a day.
        if status and now - stamp < (86400 if status == "unknown" else 7 * 86400):
            row["us_shipping_status"] = status
        else:
            uncached.append(row)
    uncached = uncached[:check_limit]
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(check_us_shipping, row.get("url", "")): row for row in uncached}
        for future in as_completed(futures):
            row = futures[future]
            row["us_shipping_status"] = future.result()
            cache[str(row.get("url"))] = (row["us_shipping_status"], now)
    _save_shipping_cache(cache_path, cache, now)
    kept, excluded_shipping, unknown = [], 0, 0
    for row in candidates:
        status = row.get("us_shipping_status", "unknown")
        if status == "ships_to_us":
            kept.append(row)
        elif status == "unknown" and not exclude_unknown:
            unknown += 1
            kept.append(row)
        else:
            excluded_shipping += 1
    kept, availability_counts = drop_gone(kept)
    return kept, {"excluded_non_us_currency": excluded_currency,
                  "excluded_unknown_currency": excluded_unknown_currency,
                  "excluded_non_us_shipping": excluded_shipping,
                  "shipping_unknown": unknown, **availability_counts}

def parse(content, name, include=(), now="", kind=""):
    """Turn RSS or Atom into listings. A price is used only if the feed states one."""
    root = ET.fromstring(content)
    if local(root.tag) not in ("rss", "feed", "RDF"):
        raise ValueError("not an RSS or Atom feed")
    out = []
    for item in (e for e in root.iter() if local(e.tag) in ("item", "entry")):
        text, link, image, price, body, price_currency = {}, "", "", None, "", None
        for e in item.iter():
            tag, value = local(e.tag), (e.text or "").strip()
            if tag == "link":
                if e.get("href") and e.get("rel", "alternate") == "alternate":
                    link = link or e.get("href")
                link = link or value
            elif tag in ("thumbnail", "content", "enclosure") and e.get("url"):
                if e.get("type", "image").startswith("image"):
                    image = image or e.get("url")
            elif tag == "price" and value:
                m = re.match(r"(?:USD|\$)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:USD)?$", value)
                currency = (e.get("currency") or e.get("currencyCode") or "").strip().upper()
                if m and (not currency or re.fullmatch(r"[A-Z]{3}", currency)):
                    price = price or m[1].replace(",", "")
                    price_currency = price_currency or currency or None
            if tag in ("description", "summary", "content", "encoded"):
                body += value
            elif value:
                text.setdefault(tag, value)
        title = html.unescape(re.sub(r"<[^>]+>", "", text.get("title", ""))).strip()
        link = web(link.strip())
        if not (title and link):
            continue
        if name.strip().casefold() == "thrifted":
            parsed_link = urllib.parse.urlsplit(link)
            if parsed_link.netloc.lower().removeprefix("www.") != "thrifted.com" or not re.match(r"^/products/[^/]+/?$", parsed_link.path):
                continue
        if is_ambiguous_bundle(title, body):
            continue
        if include and not any(w.lower() in (title + " " + body).lower() for w in include):
            continue
        if not image:
            m = re.search(r'<img[^>]+src=["\']([^"\']+)', body)
            image = html.unescape(m[1]) if m else ""
        row = {
            "id": "f|" + hashlib.sha1(canonical(link).encode()).hexdigest()[:16],
            "title": title, "price": price, "price_currency": price_currency or ("GBP" if name.strip().casefold() == "thrifted" and price else None), "ship": None, "image": web(image), "url": link,
            "platform": name, "source": name, "condition": "", "offers": False, "local": False,
            "listed": iso(text.get("published") or text.get("pubDate") or ""), "checked": now,
            "active": True, "availability_status": "active", "search_fit": True,
        }
        # Preserve only explicit event metadata supplied as RSS/Atom fields.
        aliases = {
            "address": ("address", "street_address", "street"),
            "city": ("city", "locality"),
            "state": ("state", "region"),
            "zip": ("zip", "zipcode", "postal_code", "postalcode"),
            "event_date": ("event_date", "sale_date", "start_date", "start"),
            "end_date": ("end_date", "sale_end", "end"),
            "location": ("location",),
            "location_release_at": ("location_release_at", "address_release_at", "address_available_at", "location_available_at", "address_reveal_at"),
        }
        for target, names in aliases.items():
            value = next((text.get(key) for key in names if text.get(key)), "")
            if value:
                row[target] = value
        if kind == "sale" or re.search(r"\b(estate|yard|garage|tag|moving|rummage) sales?\b|\bauction\b", title, re.I):
            row["event_type"] = "public_sale"
        out.append(row)
    return out


def iso(value):
    """RSS dates (RFC 822) and Atom dates (ISO) both become ISO; unknown formats become blank."""
    from email.utils import parsedate_to_datetime
    for read in (parsedate_to_datetime, lambda v: datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            return read(value).isoformat()
        except (TypeError, ValueError):
            pass
    return ""


def load_config(path=pathlib.Path("sources.json")):
    return json.loads(path.read_text(encoding="utf-8-sig")).get("feeds", []) if path.exists() else []


def collect_feeds(feeds, previous, now):
    """Each feed succeeds or fails alone. Failures keep that feed's earlier listings."""
    listings, status = [], []
    for number, feed in enumerate(feeds, 1):
        name = str(feed.get("name") or f"Feed {number}")
        old = [{**x, "active": False, "availability_status": "unverified"} for x in previous
               if x.get("source") == name and (
                   name.strip().casefold() != "thrifted"
                   or (
                       urllib.parse.urlsplit(str(x.get("url") or "")).netloc.lower().removeprefix("www.") == "thrifted.com"
                       and re.match(r"^/products/[^/]+/?$", urllib.parse.urlsplit(str(x.get("url") or "")).path)
                   )
               )]
        new, state, message = [], "off", "Switched off in sources.json"
        if feed.get("enabled", True):
            print(f"[{number}/{len(feeds)}] Checking {name}...", flush=True)
            try:
                url = feed["url"]
                if not web(url):
                    raise ValueError("url must start with http:// or https://")
                if not allowed(url):
                    raise PermissionError("the site's robots.txt does not allow automated reading")
                r = requests.get(url, headers={"User-Agent": AGENT}, timeout=12)
                r.raise_for_status()
                if len(r.content) > MAX_BYTES:
                    raise ValueError("feed is larger than 5 MB")
                new = parse(r.content, name, feed.get("include", []), now, feed.get("kind", ""))
                if name.strip().casefold() == "thrifted":
                    for row in new:
                        if row.get("price") is None:
                            row["price"], row["price_currency"] = product_page_price(row["url"])
                    priced = sum(1 for row in new if row.get("price") is not None)
                    message = f"{len(new)} product listings; {priced} with verified page prices"
                else:
                    message = f"{len(new)} items in the feed"
                state = "ok"
            except PermissionError as e:
                state, message = "blocked", str(e)[:200]
            except Exception as e:  # one bad feed must not stop the others
                # A feed still on trial must not turn the whole run red.
                state, message = "unavailable" if feed.get("trial") else "error", str(e)[:200]
        fresh_urls = {canonical(x.get("url", "")) for x in new}
        merged = dedupe(new + old)[:KEEP_PER_FEED]
        for row in merged:
            if canonical(row.get("url", "")) in fresh_urls:
                row["active"] = True
                row["availability_status"] = "active"
                row["search_fit"] = True
            else:
                row["active"] = False
                row["availability_status"] = "unverified"
        listings += merged
        status.append({"name": name, "status": state, "count": len(merged), "message": message, "checked": now})
        print(f"[{number}/{len(feeds)}] {name}: {state}, {message}; {len(merged)} kept", flush=True)
    return listings, status




def preserve_snapshot_state(listings, updated, previous_data, shop_all=None, sales=None):
    """Keep the last good listing, match-progress, and sale snapshots on empty runs."""
    previous_data = previous_data if isinstance(previous_data, dict) else {}
    if not listings and previous_data.get("listings"):
        listings = preserve_last_good_listings([], previous_data["listings"])
        updated = previous_data.get("updated") or updated
        shop_all = previous_data.get("shop_all") or shop_all
    if not sales and previous_data.get("sales"):
        sales = previous_data["sales"]
    return listings, updated, shop_all, sales or []


def reconcile_source_counts(statuses, before_policy, after_policy):
    """Report eligible inventory counts separately from pre-policy discoveries."""
    source_names = {
        str(row.get("source") or row.get("platform") or "")
        for row in before_policy if isinstance(row, dict)
    }
    for report in statuses:
        name = str(report.get("name") or "")
        if not name or name not in source_names:
            continue
        eligible = [
            row for row in after_policy
            if isinstance(row, dict)
            and name in {str(row.get("source") or ""), str(row.get("platform") or "")}
        ]
        discovered = int(report.get("count") or 0)
        active = sum(1 for row in eligible if row.get("active") is not False)
        report["discovered_count"] = discovered
        report["count"] = len(eligible)
        report["active_count"] = active
        report["retained_unverified_count"] = len(eligible) - active
        report["excluded_count"] = max(0, discovered - len(eligible))
    return statuses


def preserve_last_good_listings(candidate, previous):
    """Never replace a non-empty saved inventory with an empty collector result."""
    return candidate if candidate else previous


def add_source_history(statuses, previous_statuses, now):
    """Attach each source's most recent success and a separate current error field."""
    prior = {
        str(item.get("name") or ""): item
        for item in (previous_statuses or [])
        if isinstance(item, dict)
    }
    output = []
    for original in statuses or []:
        item = dict(original)
        old = prior.get(str(item.get("name") or ""), {})
        state = item.get("status")
        if state in ("ok", "partial"):
            item["last_success"] = now
        else:
            item["last_success"] = old.get("last_success") or (
                old.get("checked") if old.get("status") in ("ok", "partial") else None
            )
        item["error"] = item.get("message") if state in ("error", "blocked", "unavailable", "partial") else None
        output.append(item)
    return output
