"""Standalone, zero-cost standard-library Etsy Open API v3 connector.

Designed for rightpinkgirl1010/vint-discovery-engine (Attic Radar).

Features:
- Official Etsy Open API v3 support (https://openapi.etsy.com/v3/) using the
  optional ``ETSY_API_KEY`` environment variable (``x-api-key`` header).
- Graceful degradation when ``ETSY_API_KEY`` is unset: returns a structured
  ``not_configured`` result with zero network calls and no scraping fallback.
- Bad Moon Vintage legacy Etsy reference support, including the active Shopify
  Atom feed fallback reference (``https://shopbadmoon.com/collections/all.atom``)
  and legacy snapshot normalization.
- Normalization to the unified repository schema:
  ``title``, ``price``, ``url``, ``image_url``, ``source``, ``shop_name``,
  ``currency``, ``tags``.
- Bounded retries with exponential backoff (respecting numeric ``Retry-After``
  headers) on transient errors only; never attempts anti-bot or access-control
  bypasses.
- Safe JSON parsing with payload size cap and strict type validation.
- Zero external dependencies (Python standard library only).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
import re
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

ETSY_API_BASE = "https://openapi.etsy.com/v3/"
ETSY_LISTINGS_ACTIVE_PATH = "application/listings/active"
ETSY_SHOPS_PATH = "application/shops"

ENV_ETSY_API_KEY = "ETSY_API_KEY"
DEFAULT_USER_AGENT = "AtticRadar/1.0 (Etsy Open API v3 connector)"
DEFAULT_SOURCE = "Etsy Open API v3"
LEGACY_SOURCE = "Etsy · Bad Moon Vintage (legacy reference)"

MAX_RESPONSE_BYTES = 5_000_000
MAX_LIMIT = 100
DEFAULT_LIMIT = 25
MAX_RETRIES_CAP = 5
DEFAULT_MAX_RETRIES = 2
DEFAULT_TIMEOUT = 10.0
DEFAULT_BACKOFF_BASE = 0.5
DEFAULT_MAX_BACKOFF = 8.0

RETRYABLE_HTTP_CODES = frozenset({429, 500, 502, 503, 504})
AUTH_ERROR_CODES = frozenset({401, 403, 423})

TRACKING_PARAM_PREFIXES = ("utm_", "_trk")
TRACKING_PARAMS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid"})

BAD_MOON_VINTAGE_REFERENCE: Dict[str, Any] = {
    "name": "Bad Moon Vintage",
    "shop_name": "BadMoonVintageShop",
    "legacy_etsy_url": "https://www.etsy.com/shop/BadMoonVintageShop",
    "active_atom_feed": "https://shopbadmoon.com/collections/all.atom",
    "source": LEGACY_SOURCE,
    "notes": (
        "Legacy Etsy shop reference for Bad Moon Vintage. When ETSY_API_KEY is "
        "unset or the Etsy API is unavailable, use the repository's active "
        "Shopify Atom feed configured in sources.json."
    ),
}

_PRICE_RE = re.compile(r"[-+]?\d+(?:,\d{3})*(?:\.\d+)?")


@dataclass
class ConnectorResult:
    """Structured result returned by connector operations."""

    status: str
    listings: List[Dict[str, Any]] = field(default_factory=list)
    count: int = 0
    source: str = DEFAULT_SOURCE
    configured: bool = False
    error: Optional[str] = None
    attempts: int = 0
    http_status: Optional[int] = None
    reference: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "status": self.status,
            "listings": self.listings,
            "count": self.count,
            "source": self.source,
            "configured": self.configured,
            "error": self.error,
            "attempts": self.attempts,
            "http_status": self.http_status,
        }
        if self.reference is not None:
            payload["reference"] = self.reference
        return payload


def get_api_key(api_key: Optional[str] = None) -> str:
    """Return the configured Etsy API key, or an empty string if unset."""
    raw = api_key if api_key is not None else os.environ.get(ENV_ETSY_API_KEY, "")
    return raw.strip()


def is_configured(api_key: Optional[str] = None) -> bool:
    """Return True when a non-empty Etsy API key is available."""
    return bool(get_api_key(api_key))


def get_bad_moon_vintage_reference() -> Dict[str, Any]:
    """Return a copy of the legacy Bad Moon Vintage Etsy reference metadata."""
    return dict(BAD_MOON_VINTAGE_REFERENCE)


def canonicalize_url(raw_url: str) -> str:
    """Normalize a listing URL by lowercasing scheme/host and stripping tracking params."""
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


def _extract_price_and_currency(raw: Dict[str, Any]) -> Tuple[Optional[float], str]:
    """Parse Etsy Open API v3 Money objects or plain price values safely."""
    default_currency = str(raw.get("currency") or raw.get("currency_code") or "USD").strip().upper()
    if not default_currency:
        default_currency = "USD"

    price_value = raw.get("price")
    if isinstance(price_value, dict):
        amount = price_value.get("amount")
        divisor = price_value.get("divisor", 100)
        currency = str(price_value.get("currency_code") or default_currency).strip().upper() or "USD"
        try:
            amount_num = float(amount)
            divisor_num = float(divisor)
            if divisor_num == 0:
                return None, currency
            return round(amount_num / divisor_num, 2), currency
        except (TypeError, ValueError):
            return None, currency

    if isinstance(price_value, bool) or price_value is None:
        return None, default_currency

    if isinstance(price_value, (int, float)):
        return round(float(price_value), 2), default_currency

    if isinstance(price_value, str):
        match = _PRICE_RE.search(price_value.strip())
        if match:
            try:
                return round(float(match.group(0).replace(",", "")), 2), default_currency
            except ValueError:
                return None, default_currency

    return None, default_currency


def _extract_image_url(raw: Dict[str, Any]) -> str:
    """Extract the best available image URL from an Etsy listing or snapshot."""
    for key in ("image_url", "image", "thumbnail"):
        val = raw.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()

    images = raw.get("images")
    if isinstance(images, list):
        for img in images:
            if not isinstance(img, dict):
                continue
            for img_key in ("url_570xN", "url_fullxfull", "url_170x135", "url_75x75", "url"):
                candidate = img.get(img_key)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()

    return ""


def _extract_tags(raw: Dict[str, Any]) -> List[str]:
    """Normalize listing tags to a deduplicated list of non-empty strings."""
    raw_tags = raw.get("tags")
    if isinstance(raw_tags, str):
        items: Iterable[Any] = [part.strip() for part in raw_tags.split(",")]
    elif isinstance(raw_tags, (list, tuple, set)):
        items = raw_tags
    else:
        return []

    seen = set()
    cleaned: List[str] = []
    for item in items:
        if not isinstance(item, str):
            continue
        tag = item.strip()
        if not tag:
            continue
        key = tag.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(tag)
    return cleaned


def _extract_shop_name(raw: Dict[str, Any], default_shop_name: str = "") -> str:
    """Extract shop name from Etsy v3 payloads or legacy snapshots."""
    for key in ("shop_name", "seller"):
        val = raw.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()

    shop = raw.get("shop")
    if isinstance(shop, dict):
        nested_name = shop.get("shop_name") or shop.get("name")
        if isinstance(nested_name, str) and nested_name.strip():
            return nested_name.strip()

    if default_shop_name.strip():
        return default_shop_name.strip()

    shop_id = raw.get("shop_id")
    if isinstance(shop_id, (int, str)) and str(shop_id).strip():
        return f"shop-{str(shop_id).strip()}"

    return ""


def normalize_listing(
    raw: Any,
    *,
    source: str = DEFAULT_SOURCE,
    default_shop_name: str = "",
) -> Optional[Dict[str, Any]]:
    """Normalize an Etsy Open API v3 listing or legacy snapshot to the unified repo schema.

    Unified schema keys:
        title, price, url, image_url, source, shop_name, currency, tags

    Returns ``None`` if ``raw`` is not a dict or lacks both a title and a URL/listing_id.
    """
    if not isinstance(raw, dict):
        return None

    title = str(raw.get("title") or "").strip()
    raw_url = str(raw.get("url") or "").strip()
    listing_id = raw.get("listing_id")
    if not raw_url and listing_id is not None and str(listing_id).strip():
        raw_url = f"https://www.etsy.com/listing/{str(listing_id).strip()}"

    url = canonicalize_url(raw_url)
    if not title and not url:
        return None

    price, currency = _extract_price_and_currency(raw)
    image_url = _extract_image_url(raw)
    shop_name = _extract_shop_name(raw, default_shop_name=default_shop_name)
    tags = _extract_tags(raw)
    resolved_source = str(source or raw.get("source") or DEFAULT_SOURCE).strip() or DEFAULT_SOURCE

    return {
        "title": title,
        "price": price,
        "url": url,
        "image_url": image_url,
        "source": resolved_source,
        "shop_name": shop_name,
        "currency": currency,
        "tags": tags,
    }


def normalize_legacy_bad_moon_listing(raw: Any) -> Optional[Dict[str, Any]]:
    """Normalize a legacy Bad Moon Vintage Etsy listing snapshot or record."""
    return normalize_listing(
        raw,
        source=LEGACY_SOURCE,
        default_shop_name=BAD_MOON_VINTAGE_REFERENCE["shop_name"],
    )


def safe_json_loads(raw_bytes: bytes, *, max_bytes: int = MAX_RESPONSE_BYTES) -> Tuple[Optional[Any], Optional[str]]:
    """Safely decode UTF-8 JSON bytes with size and type guards."""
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


def _parse_retry_after(headers: Any, max_backoff: float) -> Optional[float]:
    """Parse numeric Retry-After header seconds, clamped to ``max_backoff``."""
    if headers is None:
        return None
    raw_value = headers.get("Retry-After") if hasattr(headers, "get") else None
    if raw_value is None:
        return None
    try:
        seconds = float(str(raw_value).strip())
    except (TypeError, ValueError):
        return None
    if seconds < 0:
        return 0.0
    return min(seconds, max_backoff)


def _clamp_retries(max_retries: int) -> int:
    return max(0, min(int(max_retries), MAX_RETRIES_CAP))


def _clamp_limit(limit: int) -> int:
    return max(1, min(int(limit), MAX_LIMIT))


def _build_url(path: str, params: Optional[Dict[str, Any]] = None) -> str:
    base = ETSY_API_BASE.rstrip("/") + "/"
    rel = path.lstrip("/")
    url = urllib_parse.urljoin(base, rel)
    if params:
        encoded = urllib_parse.urlencode(
            [(k, v) for k, v in params.items() if v is not None and v != ""],
            doseq=True,
        )
        if encoded:
            url = f"{url}?{encoded}"
    return url


def _dedupe_listings(listings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drop duplicate listings by canonical URL or (title, price, image_url)."""
    seen_urls = set()
    seen_triples = set()
    unique: List[Dict[str, Any]] = []

    for item in listings:
        url = item.get("url", "")
        triple = (
            item.get("title", "").lower(),
            item.get("price"),
            item.get("image_url", ""),
        )
        if url and url in seen_urls:
            continue
        if not url and triple in seen_triples:
            continue
        if url:
            seen_urls.add(url)
        seen_triples.add(triple)
        unique.append(item)

    return unique


class EtsyConnector:
    """Zero-dependency client for Etsy Open API v3 with graceful degradation."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_base: float = DEFAULT_BACKOFF_BASE,
        max_backoff: float = DEFAULT_MAX_BACKOFF,
        urlopen_fn: Optional[Callable[..., Any]] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = get_api_key(api_key)
        self.user_agent = (user_agent or DEFAULT_USER_AGENT).strip()
        self.timeout = max(0.1, float(timeout))
        self.max_retries = _clamp_retries(max_retries)
        self.backoff_base = max(0.0, float(backoff_base))
        self.max_backoff = max(0.0, float(max_backoff))
        self._urlopen = urlopen_fn or urllib_request.urlopen
        self._sleep = sleep_fn

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _request_json(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        source: str = DEFAULT_SOURCE,
        reference: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[ConnectorResult]]:
        """Perform a GET request with bounded exponential backoff and safe JSON parsing."""
        if not self.configured:
            return None, ConnectorResult(
                status="not_configured",
                source=source,
                configured=False,
                error=f"{ENV_ETSY_API_KEY} is not set",
                attempts=0,
                reference=reference,
            )

        url = _build_url(path, params)
        headers = {
            "x-api-key": self.api_key,
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        req = urllib_request.Request(url, headers=headers, method="GET")

        attempts = 0
        last_error: Optional[str] = None
        last_status: Optional[int] = None

        for attempt in range(self.max_retries + 1):
            attempts = attempt + 1
            try:
                with self._urlopen(req, timeout=self.timeout) as resp:
                    status_code = getattr(resp, "status", None)
                    if status_code is None and hasattr(resp, "getcode"):
                        status_code = resp.getcode()
                    last_status = int(status_code) if status_code is not None else 200
                    raw_body = resp.read(MAX_RESPONSE_BYTES + 1)
            except urllib_error.HTTPError as exc:
                last_status = exc.code
                last_error = f"http_{exc.code}"
                if exc.code in AUTH_ERROR_CODES:
                    return None, ConnectorResult(
                        status="blocked" if exc.code in (403, 423) else "unauthorized",
                        source=source,
                        configured=True,
                        error=last_error,
                        attempts=attempts,
                        http_status=exc.code,
                        reference=reference,
                    )
                if exc.code in RETRYABLE_HTTP_CODES and attempt < self.max_retries:
                    retry_after = _parse_retry_after(exc.headers, self.max_backoff)
                    delay = (
                        retry_after
                        if retry_after is not None
                        else min(self.backoff_base * (2**attempt), self.max_backoff)
                    )
                    self._sleep(delay)
                    continue
                return None, ConnectorResult(
                    status="unavailable" if exc.code in RETRYABLE_HTTP_CODES else "error",
                    source=source,
                    configured=True,
                    error=last_error,
                    attempts=attempts,
                    http_status=exc.code,
                    reference=reference,
                )
            except (urllib_error.URLError, TimeoutError, OSError) as exc:
                reason = getattr(exc, "reason", exc)
                last_error = f"network_error:{reason}"
                if attempt < self.max_retries:
                    delay = min(self.backoff_base * (2**attempt), self.max_backoff)
                    self._sleep(delay)
                    continue
                return None, ConnectorResult(
                    status="unavailable",
                    source=source,
                    configured=True,
                    error=last_error,
                    attempts=attempts,
                    http_status=last_status,
                    reference=reference,
                )

            data, parse_error = safe_json_loads(raw_body)
            if parse_error is not None:
                return None, ConnectorResult(
                    status="error",
                    source=source,
                    configured=True,
                    error=parse_error,
                    attempts=attempts,
                    http_status=last_status,
                    reference=reference,
                )

            if not isinstance(data, dict):
                return None, ConnectorResult(
                    status="error",
                    source=source,
                    configured=True,
                    error="unexpected_json_shape",
                    attempts=attempts,
                    http_status=last_status,
                    reference=reference,
                )

            return {"data": data, "attempts": attempts, "http_status": last_status}, None

        return None, ConnectorResult(
            status="unavailable",
            source=source,
            configured=True,
            error=last_error or "max_retries_exceeded",
            attempts=attempts,
            http_status=last_status,
            reference=reference,
        )

    def search_active_listings(
        self,
        keywords: str = "",
        *,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
        sort_on: str = "score",
        includes: str = "Images,Shop",
        max_price: Optional[float] = None,
        shop_location: str = "",
    ) -> ConnectorResult:
        """Search public active Etsy listings via Open API v3."""
        params: Dict[str, Any] = {
            "limit": _clamp_limit(limit),
            "offset": max(0, int(offset)),
            "sort_on": sort_on,
            "includes": includes,
        }
        if keywords and keywords.strip():
            params["keywords"] = keywords.strip()
        if max_price not in (None, ""):
            params["max_price"] = max_price
        if shop_location and shop_location.strip():
            params["shop_location"] = shop_location.strip()

        payload, error_result = self._request_json(
            ETSY_LISTINGS_ACTIVE_PATH,
            params=params,
            source=DEFAULT_SOURCE,
        )
        if error_result is not None:
            return error_result

        assert payload is not None
        data = payload["data"]
        raw_results = data.get("results")
        if not isinstance(raw_results, list):
            return ConnectorResult(
                status="error",
                source=DEFAULT_SOURCE,
                configured=True,
                error="missing_results_list",
                attempts=payload["attempts"],
                http_status=payload["http_status"],
            )

        normalized: List[Dict[str, Any]] = []
        for item in raw_results:
            listing = normalize_listing(item, source=DEFAULT_SOURCE)
            if listing is not None:
                normalized.append(listing)

        unique_listings = _dedupe_listings(normalized)
        return ConnectorResult(
            status="ok",
            listings=unique_listings,
            count=len(unique_listings),
            source=DEFAULT_SOURCE,
            configured=True,
            error=None,
            attempts=payload["attempts"],
            http_status=payload["http_status"],
        )

    def fetch_shop_listings(
        self,
        shop_id_or_name: str,
        *,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
        includes: str = "Images,Shop",
        source: str = DEFAULT_SOURCE,
        default_shop_name: str = "",
        reference: Optional[Dict[str, Any]] = None,
    ) -> ConnectorResult:
        """Fetch active listings for a specific Etsy shop ID or shop name."""
        identifier = (shop_id_or_name or "").strip()
        if not identifier:
            return ConnectorResult(
                status="error",
                source=source,
                configured=self.configured,
                error="missing_shop_identifier",
                attempts=0,
                reference=reference,
            )

        shop_id = identifier
        total_attempts = 0

        if not identifier.isdigit():
            lookup_payload, lookup_err = self._request_json(
                ETSY_SHOPS_PATH,
                params={"shop_name": identifier, "limit": 1},
                source=source,
                reference=reference,
            )
            if lookup_err is not None:
                return lookup_err
            assert lookup_payload is not None
            total_attempts += lookup_payload["attempts"]
            shops = lookup_payload["data"].get("results")
            if not isinstance(shops, list) or not shops or not isinstance(shops[0], dict):
                return ConnectorResult(
                    status="not_found",
                    source=source,
                    configured=True,
                    error=f"shop_not_found:{identifier}",
                    attempts=total_attempts,
                    http_status=lookup_payload["http_status"],
                    reference=reference,
                )
            resolved_id = shops[0].get("shop_id")
            if resolved_id is None:
                return ConnectorResult(
                    status="error",
                    source=source,
                    configured=True,
                    error="missing_shop_id",
                    attempts=total_attempts,
                    http_status=lookup_payload["http_status"],
                    reference=reference,
                )
            shop_id = str(resolved_id)
            if not default_shop_name:
                default_shop_name = str(shops[0].get("shop_name") or identifier)

        path = f"application/shops/{urllib_parse.quote(shop_id, safe='')}/listings/active"
        payload, error_result = self._request_json(
            path,
            params={
                "limit": _clamp_limit(limit),
                "offset": max(0, int(offset)),
                "includes": includes,
            },
            source=source,
            reference=reference,
        )
        if error_result is not None:
            error_result.attempts += total_attempts
            return error_result

        assert payload is not None
        total_attempts += payload["attempts"]
        raw_results = payload["data"].get("results")
        if not isinstance(raw_results, list):
            return ConnectorResult(
                status="error",
                source=source,
                configured=True,
                error="missing_results_list",
                attempts=total_attempts,
                http_status=payload["http_status"],
                reference=reference,
            )

        normalized: List[Dict[str, Any]] = []
        for item in raw_results:
            listing = normalize_listing(
                item,
                source=source,
                default_shop_name=default_shop_name or identifier,
            )
            if listing is not None:
                normalized.append(listing)

        unique_listings = _dedupe_listings(normalized)
        return ConnectorResult(
            status="ok",
            listings=unique_listings,
            count=len(unique_listings),
            source=source,
            configured=True,
            error=None,
            attempts=total_attempts,
            http_status=payload["http_status"],
            reference=reference,
        )

    def fetch_bad_moon_vintage(
        self,
        *,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> ConnectorResult:
        """Fetch Bad Moon Vintage listings via Etsy API v3, or degrade gracefully.

        Always includes ``reference`` pointing to the legacy Etsy URL and the
        repository's active Shopify Atom feed fallback.
        """
        ref = get_bad_moon_vintage_reference()
        return self.fetch_shop_listings(
            ref["shop_name"],
            limit=limit,
            offset=offset,
            source=LEGACY_SOURCE,
            default_shop_name=ref["name"],
            reference=ref,
        )


def fetch_etsy_listings(
    keywords: str = "",
    *,
    api_key: Optional[str] = None,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
    sort_on: str = "score",
) -> ConnectorResult:
    """Convenience function to search active Etsy listings using ETSY_API_KEY."""
    connector = EtsyConnector(api_key=api_key)
    return connector.search_active_listings(
        keywords=keywords,
        limit=limit,
        offset=offset,
        sort_on=sort_on,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Minimal CLI entrypoint outputting normalized JSON."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Zero-dependency Etsy Open API v3 connector (graceful when ETSY_API_KEY is unset)."
    )
    parser.add_argument("--keywords", default="", help="Search keywords for active listings.")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Maximum listings (1-100).")
    parser.add_argument(
        "--bad-moon",
        action="store_true",
        help="Fetch legacy Bad Moon Vintage shop reference via Etsy Open API v3.",
    )
    args = parser.parse_args(argv)

    connector = EtsyConnector()
    result = (
        connector.fetch_bad_moon_vintage(limit=args.limit)
        if args.bad_moon
        else connector.search_active_listings(keywords=args.keywords, limit=args.limit)
    )
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
