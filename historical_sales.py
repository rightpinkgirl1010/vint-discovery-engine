"""Free historical sale discovery from public web archives.

This is intentionally conservative: archive capture dates are provenance, NOT sale dates.
Only pages containing an explicit sale/event date become dated map events.
"""
import datetime as dt
import gzip
import hashlib
import html
import json
import re
import time
from html.parser import HTMLParser
from urllib.parse import unquote, urlparse

import requests


def _get_retry(url, **kwargs):
    """Make one short, bounded public-archive request; the next scheduled run can retry."""
    last = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(url, **kwargs)
            if response.status_code in (401, 403, 423):
                raise RuntimeError(f"Archive request stopped cleanly on HTTP {response.status_code} for {url}")
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last = exc
            if getattr(getattr(exc, "response", None), "status_code", None) in (401, 403, 423):
                raise RuntimeError(f"Archive request stopped cleanly on HTTP {exc.response.status_code} for {url}") from exc
            if attempt < MAX_RETRIES:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Archive request failed after {MAX_RETRIES + 1} attempts ({TIMEOUT}s timeout each): {last}") from last

START = (dt.date.today() - dt.timedelta(days=365 * 5)).strftime("%Y%m%d")
END = dt.date.today().strftime("%Y%m%d")
SEEDS = (
    "https://www.estatesales.net/MD/Frederick",
    "https://www.estatesales.net/MD/Baltimore",
    "https://www.estatesales.net/MD/Columbia",
    "https://www.estatesales.net/MD/Annapolis",
    "https://www.estatesales.net/MD/Gaithersburg",
    "https://www.estatesales.net/MD/Hagerstown",
    "https://www.estatesales.net/MD/Laurel",
    "https://www.estatesales.net/MD/Rockville",
    "https://www.estatesales.net/MD/Silver-Spring",
    "https://www.estatesales.net/MD/Westminster",
    "https://www.estatesales.net/DC/Washington",
    "https://www.estatesales.net/VA/Alexandria",
    "https://www.estatesales.net/VA/Arlington",
    "https://www.estatesales.net/VA/Leesburg",
    "https://estatesales.org/estate-sales/MD/Frederick",
    "https://estatesales.org/estate-sales/MD/Baltimore",
    "https://estatesales.org/estate-sales/DC/Washington",
    "https://www.yardsalesearch.com/yard-sales-md-frederick.html",
    "https://www.estatesales.net/MD/Bethesda/20814",
    "https://www.estatesales.net/MD/Bethesda/20817",
    "https://www.estatesales.net/PA/Gettysburg",
    "https://www.estatesales.net/PA/Chambersburg",
    "https://estatesales.org/estate-sales/pa/gettysburg",
)
HEADERS = {"User-Agent": "AtticRadar/1.0 (public archive research; contact via project repository)"}
MAX_RETRIES = 2
MAX_PAGES = 3
TIMEOUT = 5
STATE_CODES = {"DC", "MD", "VA", "PA", "WV"}


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.links, self._skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def _date(value):
    value = re.sub(r"\s+", " ", value or "").strip()
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%m/%d/%y",
                "%B %d %Y", "%b %d %Y"):
        try:
            return dt.datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def _event_dates(text):
    # Match explicitly labeled sale/event dates; do not substitute archive timestamps.
    labels = r"(?:sale\s+dates?|event\s+dates?|dates?\s+of\s+sale|when)"
    date = r"((?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+20\d{2}|\d{1,2}/\d{1,2}/20\d{2})"
    match = re.search(labels + r"[^.\n]{0,100}?" + date + r"(?:\s*(?:-|to|through|and|–|—)\s*" + date + r")?", text, re.I)
    if not match:
        return "", ""
    start = _date(match.group(1))
    end = _date(match.group(2)) if match.lastindex and match.lastindex >= 2 else ""
    return start, end or start


def _address(text):
    match = re.search(r"\b\d{1,6}\s+[A-Z0-9.' -]{2,60}\s(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Boulevard|Blvd|Way|Pike|Place|Pl)\b[^\n,]{0,30}", text, re.I)
    return re.sub(r"\s+", " ", match.group(0)).strip(" ,") if match else ""


def _location_from_url(url):
    path = unquote(urlparse(url).path)
    local_search = re.search(r"/yard-sales-(md|dc|va)-([a-z-]+)\.html$", path, re.I)
    if local_search:
        city = " ".join(word.capitalize() for word in local_search.group(2).split("-"))
        return city, local_search.group(1).upper(), ""
    parts = [part for part in path.split("/") if part]
    for index, part in enumerate(parts[:-1]):
        state = part.upper()
        city_slug = parts[index + 1]
        if state not in STATE_CODES or not re.fullmatch(r"[A-Za-z][A-Za-z-]*", city_slug):
            continue
        zipcode = next(
            (candidate for candidate in parts[index + 2:] if re.fullmatch(r"\d{5}", candidate)),
            "",
        )
        city = " ".join(word.capitalize() for word in city_slug.split("-"))
        return city, state, zipcode
    return "", "", ""


def _extract(url, body, source, captured, seed_url=""):
    parser = PageText()
    try:
        parser.feed(body)
    except Exception:
        return None
    text = re.sub(r"\s+", " ", html.unescape(" ".join(parser.parts)))
    if not re.search(r"estate sale|yard sale|garage sale|moving sale|tag sale|auction", text, re.I):
        return None
    start, end = _event_dates(text)
    if not start:
        return None
    title = next((x.strip() for x in parser.parts if re.search(
        r"estate sale|yard sale|garage sale|moving sale|tag sale|auction", x, re.I)), "")
    title = (title or urlparse(url).path.rsplit("/", 1)[-1] or "Archived sale listing")[:180]
    address = _address(text)
    city, state, zipcode = _location_from_url(url)
    if not city and seed_url:
        city, state, seed_zip = _location_from_url(seed_url)
        zipcode = zipcode or seed_zip
    key = hashlib.sha1((url + "|" + start).encode()).hexdigest()[:20]
    row = {
        "id": "archive|" + key, "title": title, "description": "Recovered from a public web-archive snapshot. Confirm details with the original source.",
        "event_type": "public_sale", "event_date": start, "start_date": start, "end_date": end,
        "address": address, "source": source,
        "platform": source, "url": url, "archive_capture": captured,
        "archive_url": ("https://web.archive.org/web/" + captured + "/" + url) if source == "Internet Archive Wayback Machine" else url,
        "historical": True, "historical_confidence": "archive_page_explicit_date",
    }
    if city:
        row["city"] = city
    if state:
        row["state"] = state
    if zipcode:
        row["zip"] = zipcode
    return row


def _wayback_urls(seed):
    params = {"url": seed + "/*", "matchType": "prefix", "from": START, "to": END,
              "output": "json", "filter": "statuscode:200", "collapse": "urlkey",
              "fl": "timestamp,original", "limit": str(MAX_PAGES)}
    response = _get_retry("https://web.archive.org/cdx/search/cdx", params=params,
                          headers=HEADERS, timeout=TIMEOUT)
    rows = response.json()
    if not isinstance(rows, list) or len(rows) < 2:
        return []
    return [(str(row[0]), str(row[1])) for row in rows[1:]
            if len(row) >= 2 and str(row[1]).startswith("http")]


def _commoncrawl_urls(seed):
    # Common Crawl's free CDX index is queried across a small set of recent crawl indexes.
    info = _get_retry("https://index.commoncrawl.org/collinfo.json", headers=HEADERS, timeout=TIMEOUT)
    all_indexes = info.json()
    indexes_by_year = {}
    for item in all_indexes:
        match = re.search(r"CC-MAIN-(20\d{2})", str(item.get("id", "")))
        if match and int(match.group(1)) >= dt.date.today().year - 5:
            indexes_by_year.setdefault(match.group(1), item)
    indexes = list(indexes_by_year.values())[:1]  # newest available crawl only; avoid serial multi-year index scans
    found, index_errors = [], []
    per_index_limit = max(1, MAX_PAGES // max(1, len(indexes)))
    for index in indexes:
        if len(found) >= MAX_PAGES:
            break
        api = index.get("cdx-api")
        if not api:
            continue
        try:
            response = requests.get(api, params={"url": seed + "/*", "output": "json",
                "filter": "status:200", "collapse": "urlkey", "pageSize": str(per_index_limit)},
                headers=HEADERS, timeout=TIMEOUT)
            if response.ok:
                for line in response.text.splitlines()[:per_index_limit]:
                    try:
                        row = json.loads(line)
                        found.append((str(row.get("timestamp", "")), str(row.get("url", "")),
                                      str(row.get("filename", "")), int(row.get("offset", 0)),
                                      int(row.get("length", 0))))
                    except (ValueError, TypeError):
                        continue
        except requests.RequestException as exc:
            index_errors.append(str(exc)[:140])
            continue
    if not found and index_errors:
        raise RuntimeError(index_errors[-1])
    return found


def _commoncrawl_page(filename, offset, length):
    response = _get_retry("https://data.commoncrawl.org/" + filename,
        headers={**HEADERS, "Range": f"bytes={offset}-{offset + length - 1}"}, timeout=TIMEOUT)
    raw = response.content
    try:
        raw = gzip.decompress(raw)
    except OSError:
        pass
    # WARC record header then HTTP response header then HTML payload.
    split = raw.find(b"\r\n\r\n")
    if split >= 0:
        raw = raw[split + 4:]
        split = raw.find(b"\r\n\r\n")
        if split >= 0:
            raw = raw[split + 4:]
    return raw[:2_000_000].decode("utf-8", "ignore")


def collect_historical_sales(now=None):
    now = now or dt.datetime.now(dt.timezone.utc).isoformat()
    events, status = [], []
    seen = set()
    for seed in SEEDS:
        host = urlparse(seed).netloc
        print(f"Historical archive check: {host}", flush=True)
        for source_name, getter in (("Internet Archive Wayback Machine", _wayback_urls),
                                    ("Common Crawl", _commoncrawl_urls)):
            count, errors = 0, []
            try:
                print(f"  Checking {source_name}...", flush=True)
                records = getter(seed)
                for record in records:
                    try:
                        if source_name == "Internet Archive Wayback Machine":
                            captured, url = record
                            replay = f"https://web.archive.org/web/{captured}id_/{url}"
                            page = _get_retry(replay, headers=HEADERS, timeout=TIMEOUT)
                            if not page.ok:
                                continue
                            row = _extract(url, page.text, source_name, captured, seed_url=seed)
                        else:
                            captured, url, filename, offset, length = record
                            if not (url and filename and length):
                                continue
                            page = _commoncrawl_page(filename, offset, length)
                            row = _extract(url, page, source_name, captured, seed_url=seed)
                        if source_name == "Common Crawl" and not (START <= captured[:8] <= END):
                            continue
                        if row and row["id"] not in seen:
                            seen.add(row["id"])
                            events.append(row)
                            count += 1
                    except Exception as exc:
                        errors.append(str(exc)[:160])
                        continue
            except Exception as exc:
                errors.append(str(exc)[:160])
            print(f"  {source_name}: {count} dated events", flush=True)
            status.append({"name": source_name + " · " + host,
                "status": "ok" if count else "empty" if not errors else "degraded" if "503" in errors[-1] or "502" in errors[-1] or "504" in errors[-1] or "429" in errors[-1] else "unavailable",
                "count": count, "message": (f"{count} dated historical event(s) recovered; archive captures are not sale dates."
                    if count else ("Archive temporarily rate-limited or unavailable; retry on the next scheduled collection. Previously recovered events are retained." if errors and any(code in errors[-1] for code in ("503", "502", "504", "429")) else errors[-1] if errors else "No dated sale pages were recoverable for this archive path.")),
                "checked": now})
    return events, status
