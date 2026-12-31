"""Standalone, zero-key standard-library ShopGoodwill collector module.

Designed for rightpinkgirl1010/vint-discovery-engine (Attic Radar).

Live audit notes (checked 2026-12-30):
- ``https://shopgoodwill.com/robots.txt`` sets ``Crawl-delay: 120`` and
  explicitly disallows ``/shopgoodwill/``, ``/home-preview/``, ``/checkout/``,
  and ``/categories/listing?st=`` for ``User-agent: *``.
- No public RSS/Atom feed is advertised (``/rss`` redirects to ``/error/404``).
- Unauthenticated browser ``GET`` to
  ``https://buyerapi.shopgoodwill.com/api/Search/ItemListing`` returned
  HTTP ``405`` (Method Not Allowed).

Design rules:
- Zero external dependencies (Python standard library only).
- Zero API keys or credentials required.
- NO anti-bot bypasses, NO spoofed browser fingerprints, NO retries on
  HTTP 401/403/423.
- Always provides a zero-key ``search_link_fallback`` builder returning
  human-clickable search URLs (flagged ``robots_crawling_allowed=False``
  because ``robots.txt`` disallows ``/categories/listing?st=`` for crawlers).
- Includes a safe JSON parser for ``buyerapi`` item listing payloads if an
  unauthenticated public endpoint responds with HTTP 200.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import datetime
import hashlib
import json
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

SHOPGOODWILL_BASE_URL = "https://shopgoodwill.com"
SHOPGOODWILL_SEARCH_PATH = "/categories/listing"
SHOPGOODWILL_ITEM_URL_PREFIX = "https://shopgoodwill.com/item/"
BUYER_API_SEARCH_URL = "https://buyerapi.shopgoodwill.com/api/Search/ItemListing"
ROBOTS_TXT_URL = "https://shopgoodwill.com/robots.txt"

DEFAULT_SOURCE = "ShopGoodwill"
DEFAULT_USER_AGENT = "AtticRadar/1.0 (ShopGoodwill zero-key audit collector)"
DEFAULT_TIMEOUT = 15.0
DEFAULT_PAGE_SIZE = 40
MAX_PAGE_SIZE = 100
MAX_RESPONSE_BYTES = 5_000_000

ROBOTS_CRAWL_DELAY_SECONDS = 120
ROBOTS_DISALLOWED_PREFIXES = (
    "/shopgoodwill/",
    "/home-preview/",
    "/checkout/",
    "/categories/listing?st=",
)

STOP_HTTP_CODES = frozenset({401, 403, 423})
TRACKING_PARAM_PREFIXES = ("utm_", "_trk")
TRACKING_PARAMS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid"})

DEFAULT_SEARCH_TERMS: Tuple[str, ...] = (
    "vintage brass lamp",
    "mid century modern ceramic",
    "vintage denim jacket",
    "vintage sterling ring",
)


@dataclass
class CollectorResult:
    """Structured result returned by ShopGoodwill collector operations."""

    status: str
    listings: List[Dict[str, Any]] = field(default_factory=list)
    count: int = 0
    source: str = DEFAULT_SOURCE
    configured: bool = True
    error: Optional[str] = None
    attempts: int = 0
    http_status: Optional[int] = None
    fallback_links: List[Dict[str, Any]] = field(default_factory=list)
    robots_crawl_delay: int = ROBOTS_CRAWL_DELAY_SECONDS

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "listings": self.listings,
            "count": self.count,
            "source": self.source,
            "configured": self.configured,
            "error": self.error,
            "attempts": self.attempts,
            "http_status": self.http_status,
            "fallback_links": self.fallback_links,
            "robots_crawl_delay": self.robots_crawl_delay,
        }


def canonicalize_url(raw_url: str) -> str:
    """Normalize a URL by lowercasing scheme/host and stripping tracking params."""
    url = (raw_url or "").strip()
    if not url:
        return ""
    try:
        parsed = urllib_parse.urlsplit(url)
    except ValueError:
        return url

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return url

    filtered_query: List[Tuple[str, str]] = []
    for key, value in urllib_parse.parse_qsl(parsed.query, keep_blank_values=True):
        lower_key = key.lower()
        if lower_key in TRACKING_PARAMS or lower_key.startswith(TRACKING_PARAM_PREFIXES):
            continue
        filtered_query.append((key, value))

    return urllib_parse.urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path,
            urllib_parse.urlencode(filtered_query, doseq=True),
            "",
        )
    )


def build_search_link(term: str) -> str:
    """Build a human-clickable ShopGoodwill search URL for a single term."""
    cleaned = " ".join(str(term or "").split()).strip()
    if not cleaned:
        return ""
    encoded = urllib_parse.urlencode({"st": cleaned})
    return f"{SHOPGOODWILL_BASE_URL}{SHOPGOODWILL_SEARCH_PATH}?{encoded}"


def search_link_fallback(
    search_terms: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """Build zero-key human-clickable search links for all provided search terms.

    Note: ``robots.txt`` disallows ``/categories/listing?st=`` for automated
    crawlers, so every returned record sets ``robots_crawling_allowed`` to
    ``False``. These URLs are intended for manual user navigation only.
    """
    raw_terms = DEFAULT_SEARCH_TERMS if search_terms is None else search_terms
    seen = set()
    links: List[Dict[str, Any]] = []
    for term in raw_terms:
        cleaned = " ".join(str(term or "").split()).strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        links.append(
            {
                "query": cleaned,
                "url": build_search_link(cleaned),
                "source": DEFAULT_SOURCE,
                "robots_crawling_allowed": False,
                "crawl_delay_seconds": ROBOTS_CRAWL_DELAY_SECONDS,
            }
        )
    return links


def safe_json_loads(
    raw_bytes: bytes,
    *,
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> Tuple[Optional[Any], Optional[str]]:
    """Safely decode UTF-8 JSON bytes with payload size and type guards."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        return None, "invalid_response_type"
    if len(raw_bytes) > max_bytes:
        return None, f"response_too_large:{len(raw_bytes)}"
    if not raw_bytes.strip():
        return None, "empty_response"

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"utf8_decode_error:{exc}"

    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"invalid_json:{exc.msg}"


def _parse_price(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if isinstance(value, str):
        cleaned = value.strip().lstrip("$").replace(",", "")
        if not cleaned:
            return None
        try:
            return round(float(cleaned), 2)
        except ValueError:
            return None
    return None


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def normalize_listing(
    raw: Any,
    *,
    source: str = DEFAULT_SOURCE,
    query: str = "",
    checked: str = "",
) -> Optional[Dict[str, Any]]:
    """Normalize a ShopGoodwill ``buyerapi`` item record to the unified repo schema.

    Returns ``None`` if ``raw`` is not a dict or lacks both a title and an
    item identifier/URL.
    """
    if not isinstance(raw, dict):
        return None

    title = " ".join(str(raw.get("title") or "").split()).strip()
    raw_item_id = raw.get("itemId")
    if raw_item_id is None:
        raw_item_id = raw.get("id")
    item_id = str(raw_item_id).strip() if raw_item_id is not None else ""

    raw_url = str(raw.get("url") or raw.get("itemUrl") or "").strip()
    if not raw_url and item_id:
        raw_url = f"{SHOPGOODWILL_ITEM_URL_PREFIX}{urllib_parse.quote(item_id, safe='')}"
    url = canonicalize_url(raw_url)

    if not title and not url:
        return None

    price = _parse_price(raw.get("currentPrice"))
    if price is None:
        price = _parse_price(raw.get("minimumBid"))
    if price is None:
        price = _parse_price(raw.get("price"))

    image_url = str(
        raw.get("imageURL")
        or raw.get("imageUrl")
        or raw.get("image_url")
        or raw.get("image")
        or ""
    ).strip()

    shop_name = str(
        raw.get("sellerName")
        or raw.get("shop_name")
        or (f"seller-{raw['sellerId']}" if raw.get("sellerId") not in (None, "") else "")
        or DEFAULT_SOURCE
    ).strip()

    shipping_price = _parse_price(raw.get("shippingPrice"))
    end_time = str(raw.get("endTime") or "").strip()
    identity_seed = item_id or url or title
    digest = hashlib.sha1(identity_seed.encode("utf-8")).hexdigest()[:18]

    return {
        "id": f"sgw|{digest}",
        "title": title[:240],
        "price": price,
        "currency": "USD",
        "shipping_price": shipping_price,
        "url": url,
        "image_url": image_url,
        "source": source,
        "shop_name": shop_name,
        "end_time": end_time,
        "tags": [],
        "search_queries": [query] if query else [],
        "checked": checked or _utc_now_iso(),
    }


def _dedupe_listings(listings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen_urls = set()
    seen_keys = set()
    unique: List[Dict[str, Any]] = []
    for item in listings:
        url = item.get("url", "")
        key = (
            str(item.get("title", "")).lower(),
            item.get("price"),
            item.get("image_url", ""),
        )
        if url and url in seen_urls:
            continue
        if not url and key in seen_keys:
            continue
        if url:
            seen_urls.add(url)
        seen_keys.add(key)
        unique.append(item)
    return unique


def parse_item_listing_response(
    payload: Any,
    *,
    query: str = "",
    checked: str = "",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Safely extract and normalize listings from a ShopGoodwill JSON payload."""
    if not isinstance(payload, dict):
        return [], "unexpected_json_shape"

    raw_items: Any = None
    search_results = payload.get("searchResults")
    if isinstance(search_results, dict) and isinstance(search_results.get("items"), list):
        raw_items = search_results["items"]
    elif isinstance(payload.get("items"), list):
        raw_items = payload["items"]
    elif isinstance(payload.get("results"), list):
        raw_items = payload["results"]

    if not isinstance(raw_items, list):
        return [], "missing_items_list"

    normalized: List[Dict[str, Any]] = []
    for raw in raw_items:
        item = normalize_listing(raw, query=query, checked=checked)
        if item is not None:
            normalized.append(item)

    return _dedupe_listings(normalized), None


def _build_search_payload(query: str, *, page_size: int = DEFAULT_PAGE_SIZE, page: int = 1) -> bytes:
    clamped_size = max(1, min(int(page_size), MAX_PAGE_SIZE))
    clamped_page = max(1, int(page))
    body = {
        "searchText": query.strip(),
        "pageSize": clamped_size,
        "page": clamped_page,
        "isSize": False,
        "isWeddingCatagory": "false",
        "isMultipleCategoryIds": False,
        "isFromHeaderMenuTab": False,
    }
    return json.dumps(body).encode("utf-8")


class ShopGoodwillCollector:
    """Zero-key ShopGoodwill collector that stops cleanly on HTTP 401/403/423."""

    def __init__(
        self,
        *,
        endpoint_url: str = BUYER_API_SEARCH_URL,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = DEFAULT_TIMEOUT,
        urlopen_fn: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.endpoint_url = (endpoint_url or BUYER_API_SEARCH_URL).strip()
        self.user_agent = (user_agent or DEFAULT_USER_AGENT).strip()
        self.timeout = max(0.1, float(timeout))
        self._urlopen = urlopen_fn or urllib_request.urlopen

    def fetch_listings(
        self,
        query: str,
        *,
        page_size: int = DEFAULT_PAGE_SIZE,
        page: int = 1,
        method: str = "POST",
        search_terms: Optional[Sequence[str]] = None,
    ) -> CollectorResult:
        """Perform a single unauthenticated request to ``buyerapi`` with no retries.

        Stops immediately on HTTP 401/403/423 (or 405) and always includes
        zero-key ``search_link_fallback`` URLs.
        """
        cleaned_query = " ".join(str(query or "").split()).strip()
        fallback_terms = search_terms if search_terms is not None else ([cleaned_query] if cleaned_query else [])
        fallbacks = search_link_fallback(fallback_terms)

        http_method = method.upper().strip() or "POST"
        data = _build_search_payload(cleaned_query, page_size=page_size, page=page) if http_method == "POST" else None
        headers = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        if data is not None:
            headers["Content-Type"] = "application/json"

        req = urllib_request.Request(self.endpoint_url, data=data, headers=headers, method=http_method)

        try:
            with self._urlopen(req, timeout=self.timeout) as resp:
                status_code = getattr(resp, "status", None)
                if status_code is None and hasattr(resp, "getcode"):
                    status_code = resp.getcode()
                http_status = int(status_code) if status_code is not None else 200
                raw_body = resp.read(MAX_RESPONSE_BYTES + 1)
        except urllib_error.HTTPError as exc:
            code = int(exc.code)
            if code == 401:
                status = "unauthorized"
            elif code in (403, 423):
                status = "blocked"
            elif code == 405:
                status = "method_not_allowed"
            else:
                status = "unavailable" if code >= 500 or code == 429 else "error"
            return CollectorResult(
                status=status,
                source=DEFAULT_SOURCE,
                configured=True,
                error=f"http_{code}",
                attempts=1,
                http_status=code,
                fallback_links=fallbacks,
            )
        except (urllib_error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            return CollectorResult(
                status="unavailable",
                source=DEFAULT_SOURCE,
                configured=True,
                error=f"network_error:{reason}",
                attempts=1,
                http_status=None,
                fallback_links=fallbacks,
            )

        if http_status in STOP_HTTP_CODES:
            return CollectorResult(
                status="unauthorized" if http_status == 401 else "blocked",
                source=DEFAULT_SOURCE,
                configured=True,
                error=f"http_{http_status}",
                attempts=1,
                http_status=http_status,
                fallback_links=fallbacks,
            )

        if http_status != 200:
            status = "method_not_allowed" if http_status == 405 else "error"
            return CollectorResult(
                status=status,
                source=DEFAULT_SOURCE,
                configured=True,
                error=f"http_{http_status}",
                attempts=1,
                http_status=http_status,
                fallback_links=fallbacks,
            )

        payload, json_error = safe_json_loads(raw_body)
        if json_error is not None:
            return CollectorResult(
                status="error",
                source=DEFAULT_SOURCE,
                configured=True,
                error=json_error,
                attempts=1,
                http_status=http_status,
                fallback_links=fallbacks,
            )

        listings, parse_error = parse_item_listing_response(payload, query=cleaned_query)
        if parse_error is not None:
            return CollectorResult(
                status="error",
                source=DEFAULT_SOURCE,
                configured=True,
                error=parse_error,
                attempts=1,
                http_status=http_status,
                fallback_links=fallbacks,
            )

        return CollectorResult(
            status="ok",
            listings=listings,
            count=len(listings),
            source=DEFAULT_SOURCE,
            configured=True,
            error=None,
            attempts=1,
            http_status=http_status,
            fallback_links=fallbacks,
        )

    def collect_search_terms(
        self,
        search_terms: Optional[Sequence[str]] = None,
        *,
        live_fetch: bool = False,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> CollectorResult:
        """Collect results for multiple search terms, defaulting to link fallback.

        When ``live_fetch=True``, stops immediately on the first HTTP 401/403/423
        response without issuing further requests.
        """
        terms = list(DEFAULT_SEARCH_TERMS if search_terms is None else search_terms)
        fallbacks = search_link_fallback(terms)
        if not live_fetch:
            return CollectorResult(
                status="fallback",
                listings=[],
                count=0,
                source=DEFAULT_SOURCE,
                configured=True,
                error=None,
                attempts=0,
                http_status=None,
                fallback_links=fallbacks,
            )

        collected: List[Dict[str, Any]] = []
        total_attempts = 0
        last_status: Optional[int] = None
        for entry in fallbacks:
            result = self.fetch_listings(
                entry["query"],
                page_size=page_size,
                search_terms=terms,
            )
            total_attempts += result.attempts
            last_status = result.http_status
            if result.http_status in STOP_HTTP_CODES:
                result.attempts = total_attempts
                result.listings = _dedupe_listings(collected)
                result.count = len(result.listings)
                return result
            if result.status == "ok":
                collected.extend(result.listings)
            elif not collected:
                result.attempts = total_attempts
                return result

        unique = _dedupe_listings(collected)
        return CollectorResult(
            status="ok",
            listings=unique,
            count=len(unique),
            source=DEFAULT_SOURCE,
            configured=True,
            error=None,
            attempts=total_attempts,
            http_status=last_status,
            fallback_links=fallbacks,
        )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Zero-key ShopGoodwill collector (defaults to search_link_fallback)."
    )
    parser.add_argument(
        "--term",
        action="append",
        dest="terms",
        help="Search term (repeatable). Defaults to built-in vintage search terms.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Attempt unauthenticated buyerapi request (stops immediately on 401/403/423).",
    )
    args = parser.parse_args(argv)

    collector = ShopGoodwillCollector()
    result = collector.collect_search_terms(search_terms=args.terms, live_fetch=args.live)
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
