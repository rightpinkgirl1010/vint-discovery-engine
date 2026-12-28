"""Optional Apify and SearchAPI collection for the static Attic Radar site.

No network calls occur unless the matching ENABLE_* variable is explicitly true.
"""
import hashlib
import os
import re
from decimal import Decimal, InvalidOperation

from connectors import canonical, dedupe
from resale_live_app.providers import FOUR, apify_search, facebook_search

MARKETPLACES = FOUR + ("Facebook",)
DEFAULT_QUERIES = (
    "FUBU Phat Farm Akademiks Rocawear vintage streetwear",
    "Wu Wear Wu Tang vintage graphic shirts",
    "90s Y2K vintage graphic tee clothing lots",
    "Y2K baggy jeans denim streetwear vintage",
    "vintage Coach Dooney Bourke leather handbags",
    "Etienne Aigner Brighton vintage leather purses",
    "vintage leather shoulder bags pocketbooks",
    "vintage boots leather shoes size 10",
    "vintage sneakers shoes size 11 12",
    "vintage clothing mystery bundles lots",
)


def _enabled(name):
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _price(value):
    if value is None:
        return None
    match = re.search(r"\d[\d,]*(?:\.\d{1,2})?", str(value))
    if not match:
        return None
    try:
        return float(Decimal(match.group(0).replace(",", "")))
    except InvalidOperation:
        return None


def _listing(record, now):
    platform = record.get("platform")
    url = record.get("url")
    title = str(record.get("title") or "").strip()
    if platform not in MARKETPLACES or not title or not url:
        return None
    key = hashlib.sha256((platform + "|" + canonical(url)).encode()).hexdigest()[:24]
    currency = str(record.get("currency") or "USD").upper()
    price = _price(record.get("price")) if currency == "USD" else None
    return {
        "id": "m|" + key,
        "title": title,
        "price": price,
        "ship": None,
        "image": record.get("image") or "",
        "url": url,
        "platform": platform,
        "condition": "",
        "listed": record.get("listed") or "",
        "offers": False,
        "local": False,
        "source": platform,
        "checked": now,
    }


def _queries():
    configured = os.getenv("RESALE_QUERIES", "").strip()
    queries = [q.strip() for q in configured.split("|") if q.strip()] if configured else list(DEFAULT_QUERIES)
    try:
        limit = max(1, min(10, int(os.getenv("RESALE_QUERY_LIMIT", "10"))))
    except ValueError:
        limit = 10
    return queries[:limit]


def collect_marketplaces(previous, now):
    """Return fresh marketplace rows plus prior rows for sources that are off or fail."""
    previous_market = [x for x in previous if str(x.get("id", "")).startswith("m|")]
    statuses = []
    new_rows = []
    replace_platforms = set()

    if _enabled("ENABLE_APIFY_COLLECTION"):
        token_present = bool(os.getenv("APIFY_TOKEN", "").strip())
        if not token_present:
            statuses.extend({"name": p, "status": "not_configured", "count": 0,
                             "message": "Add the APIFY_TOKEN Actions secret."} for p in FOUR)
        else:
            raw_by_platform = {p: [] for p in FOUR}
            errors = {p: [] for p in FOUR}
            for query in _queries():
                try:
                    records, results = apify_search(query)
                    for record in records:
                        if record.get("platform") in raw_by_platform:
                            raw_by_platform[record["platform"]].append(record)
                    for result in results:
                        platform = result.get("platform")
                        if result.get("status") == "error" and platform in errors:
                            errors[platform].append(result.get("message", "Provider error"))
                except Exception as exc:
                    for p in FOUR:
                        errors[p].append(str(exc)[:180])
            for platform in FOUR:
                rows = [_listing(r, now) for r in raw_by_platform[platform]]
                rows = [r for r in rows if r]
                rows = dedupe(rows)
                if rows:
                    new_rows.extend(rows)
                    replace_platforms.add(platform)
                    state, message = "ok", f"{len(rows)} listings collected across {len(_queries())} searches"
                elif errors[platform]:
                    state, message = "error", errors[platform][-1][:200]
                else:
                    state, message = "empty_or_blocked", "Provider returned no usable listings; earlier results are retained."
                statuses.append({"name": platform, "status": state, "count": len(rows),
                                 "message": message, "checked": now})
    else:
        statuses.extend({"name": p, "status": "off", "count": sum(x.get("platform") == p for x in previous_market),
                         "message": "Enable ENABLE_APIFY_COLLECTION to run paid Apify searches.",
                         "checked": now} for p in FOUR)

    if _enabled("ENABLE_FACEBOOK_COLLECTION"):
        if not os.getenv("SEARCHAPI_KEY", "").strip():
            statuses.append({"name": "Facebook", "status": "not_configured",
                             "count": 0, "message": "Add the SEARCHAPI_KEY Actions secret.", "checked": now})
        else:
            records, result = [], None
            errors = []
            for query in _queries():
                try:
                    found, status = facebook_search(query)
                    records.extend(found)
                    if status.get("status") == "error":
                        errors.append(status.get("message", "Provider error"))
                    result = status
                except Exception as exc:
                    errors.append(str(exc)[:180])
            rows = [_listing(r, now) for r in records]
            rows = dedupe([r for r in rows if r])
            if rows:
                new_rows.extend(rows)
                replace_platforms.add("Facebook")
                state, message = "ok", f"{len(rows)} listings collected across {len(_queries())} searches"
            elif errors:
                state, message = "error", errors[-1][:200]
            else:
                state = (result or {}).get("status", "empty_or_blocked")
                message = (result or {}).get("message", "No usable listings returned; earlier results are retained.")
            statuses.append({"name": "Facebook", "status": state, "count": len(rows),
                             "message": message, "checked": now})
    else:
        statuses.append({"name": "Facebook", "status": "off",
                         "count": sum(x.get("platform") == "Facebook" for x in previous_market),
                         "message": "Enable ENABLE_FACEBOOK_COLLECTION to run SearchAPI searches.",
                         "checked": now})

    retained = [x for x in previous_market if x.get("platform") not in replace_platforms]
    return dedupe(new_rows + retained), statuses
