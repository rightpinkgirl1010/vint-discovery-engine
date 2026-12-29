"""Extra sources beside eBay: RSS/Atom feeds listed in sources.json, plus shared cleanup helpers."""
import datetime, hashlib, html, json, pathlib, re, urllib.parse, urllib.robotparser
import xml.etree.ElementTree as ET
import requests

AGENT = "AtticRadar/1.0 (personal feed reader)"
MAX_BYTES, KEEP_PER_FEED = 5_000_000, 500
TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_cid$|mc_eid$|_trk)")
# Explicit user exclusions: Sean and the Sean John label, plus Akademiks spelling variants.
BLOCKED_BRAND_TERMS = re.compile(r"\\bsean\\b|\\bakademik(?:s)?\\b|\\bakademic(?:s)?\\b", re.I)


def contains_blocked_terms(*values):
    """Return True when listing or Pinterest metadata contains an excluded name/brand."""
    return bool(BLOCKED_BRAND_TERMS.search(" ".join(str(value or "") for value in values)))


def is_blocked_listing(row):
    """Apply exclusions to every text field so aliases and source titles cannot slip through."""
    return isinstance(row, dict) and contains_blocked_terms(*row.values())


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
        if is_blocked_listing(x):
            continue
        keys = [("id", x["id"]), ("url", canonical(x["url"]))]
        if x.get("image"):
            keys.append(("same", x["title"].strip().lower(), str(x.get("price")), x["image"]))
        if not any(k in seen for k in keys):
            out.append(x)
        seen.update(keys)
    return out


def allowed(url):
    """Follow the site's robots.txt. If it cannot be read, do not fetch."""
    root = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    r = requests.get(root + "/robots.txt", headers={"User-Agent": AGENT}, timeout=8)
    if r.status_code in (404, 410):
        return True  # robots.txt does not exist
    if r.status_code in (401, 403, 423):
        raise PermissionError(
            f"robots.txt returned HTTP {r.status_code}; automated collection is blocked"
        )
    r.raise_for_status()
    rules = urllib.robotparser.RobotFileParser()
    rules.parse(r.text.splitlines())
    return rules.can_fetch(AGENT, url)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def web(url):
    return url if re.match(r"https?://", url or "") else ""


def parse(content, name, include=(), now="", kind=""):
    """Turn RSS or Atom into listings. A price is used only if the feed states one."""
    root = ET.fromstring(content)
    if local(root.tag) not in ("rss", "feed", "RDF"):
        raise ValueError("not an RSS or Atom feed")
    out = []
    for item in (e for e in root.iter() if local(e.tag) in ("item", "entry")):
        text, link, image, price, body = {}, "", "", None, ""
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
                currency = e.get("currency", "USD")
                if m and currency == "USD":
                    price = price or m[1].replace(",", "")
            if tag in ("description", "summary", "content", "encoded"):
                body += value
            elif value:
                text.setdefault(tag, value)
        title = html.unescape(re.sub(r"<[^>]+>", "", text.get("title", ""))).strip()
        link = web(link.strip())
        if not (title and link):
            continue
        if include and not any(w.lower() in (title + " " + body).lower() for w in include):
            continue
        if not image:
            m = re.search(r'<img[^>]+src=["\']([^"\']+)', body)
            image = html.unescape(m[1]) if m else ""
        row = {
            "id": "f|" + hashlib.sha1(canonical(link).encode()).hexdigest()[:16],
            "title": title, "price": price, "ship": None, "image": web(image), "url": link,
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
        old = [{**x, "active": False, "availability_status": "unverified"} for x in previous if x.get("source") == name]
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
                state, message = "ok", f"{len(new)} items in the feed"
            except PermissionError as e:
                state, message = "blocked", str(e)[:200]
            except Exception as e:  # one bad feed must not stop the others
                state, message = "error", str(e)[:200]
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
