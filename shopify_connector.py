"""Standalone zero-dependency Shopify storefront connector for vint-discovery-engine.

Fetches public Shopify ``/products.json`` and ``/collections.json`` feeds using
only the Python standard library and normalizes products into a unified listing
dictionary schema. Includes bounded retries, per-request timeouts, per-store
page/SKU caps, and clean error handling without any anti-bot bypasses.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import email.utils
import json
import logging
import socket
import sys
import time
from typing import Any, Callable, Mapping, Sequence
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

LISTING_SCHEMA_KEYS: tuple[str, ...] = (
    "title",
    "price",
    "url",
    "image_url",
    "source",
    "vendor",
    "tags",
    "available",
)

DEFAULT_USER_AGENT = (
    "vint-discovery-engine/1.0 (+https://github.com/rightpinkgirl1010/vint-discovery-engine)"
)
DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_BASE_SECONDS = 0.5
DEFAULT_MAX_BACKOFF_SECONDS = 8.0
DEFAULT_PAGE_LIMIT = 250
DEFAULT_MAX_PAGES = 10
DEFAULT_MAX_COLLECTIONS = 15

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
NON_RETRYABLE_BLOCK_CODES: frozenset[int] = frozenset({401, 403})


@dataclass(frozen=True)
class StorefrontConfig:
    """Configuration for a single public Shopify vintage storefront."""

    domain: str
    entry_path: str
    name: str | None = None
    max_pages: int = DEFAULT_MAX_PAGES
    max_skus: int | None = None
    max_collections: int = DEFAULT_MAX_COLLECTIONS
    page_limit: int = DEFAULT_PAGE_LIMIT

    @property
    def base_url(self) -> str:
        return f"https://{self.domain}"

    @property
    def collection_handle(self) -> str | None:
        """Return collection handle when entry_path points to /collections/<handle>."""
        path = self.entry_path.strip("/")
        parts = path.split("/")
        if len(parts) == 2 and parts[0] == "collections" and parts[1]:
            return parts[1]
        return None

    @property
    def uses_collection_discovery(self) -> bool:
        """Return True when entry_path is a collections index page."""
        path = self.entry_path.strip("/")
        return path in {"collections", "pages/collections"}


VERIFIED_STOREFRONTS: tuple[StorefrontConfig, ...] = (
    StorefrontConfig(
        domain="shopthevintagepoint.com",
        entry_path="/collections/shop-all",
        name="The Vintage Point",
    ),
    StorefrontConfig(
        domain="holythrift.com",
        entry_path="/pages/collections",
        name="Holy Thrift",
    ),
    StorefrontConfig(
        domain="shopvintagecollection.com",
        entry_path="/collections/available-items",
        name="Shop Vintage Collection",
    ),
    StorefrontConfig(
        domain="ragstock.com",
        entry_path="/collections",
        name="Ragstock",
        max_pages=2,
        max_skus=200,
        max_collections=5,
    ),
    StorefrontConfig(
        domain="goodstyleshop.com",
        entry_path="/collections/all",
        name="Good Style Shop",
    ),
    StorefrontConfig(
        domain="flyingapplevintage.com",
        entry_path="/collections",
        name="Flying Apple Vintage",
    ),
    StorefrontConfig(
        domain="hellathrifty.com",
        entry_path="/collections",
        name="Hella Thrifty",
    ),
    StorefrontConfig(
        domain="vangie.co",
        entry_path="/collections/all-products-1",
        name="Vangie",
    ),
    StorefrontConfig(
        domain="vintagerareusa.com",
        entry_path="/collections",
        name="Vintage Rare USA",
    ),
    StorefrontConfig(
        domain="westofvintage.com",
        entry_path="/collections",
        name="West of Vintage",
    ),
    StorefrontConfig(
        domain="agentthrift.com",
        entry_path="/",
        name="Agent Thrift",
    ),
    StorefrontConfig(
        domain="thevintagetwin.com",
        entry_path="/collections/all",
        name="The Vintage Twin",
    ),
)

STOREFRONTS_BY_DOMAIN: dict[str, StorefrontConfig] = {
    store.domain: store for store in VERIFIED_STOREFRONTS
}


class ShopifyConnectorError(Exception):
    """Base error for storefront connector failures."""

    def __init__(
        self,
        message: str,
        *,
        url: str | None = None,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.url = url
        self.status_code = status_code
        self.retryable = retryable


@dataclass
class FetchResult:
    """Structured result for a storefront fetch run."""

    source: str
    listings: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    pages_fetched: int = 0
    truncated: bool = False

    @property
    def ok(self) -> bool:
        return bool(self.listings) or not self.errors


def _parse_retry_after(header_value: str | None) -> float | None:
    """Parse HTTP Retry-After header (delta-seconds or HTTP-date)."""
    if not header_value:
        return None
    raw = header_value.strip()
    if not raw:
        return None
    try:
        delay = float(raw)
        return max(0.0, delay)
    except ValueError:
        pass
    try:
        retry_dt = email.utils.parsedate_to_datetime(raw)
        return max(0.0, retry_dt.timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return None


def _parse_price(raw_price: Any) -> float | None:
    """Convert Shopify variant price string/number into a float, or None."""
    if raw_price is None or isinstance(raw_price, bool):
        return None
    if isinstance(raw_price, (int, float)):
        return round(float(raw_price), 2)
    text = str(raw_price).strip().lstrip("$").replace(",", "")
    if not text:
        return None
    try:
        return round(float(text), 2)
    except ValueError:
        return None


def _normalize_tags(raw_tags: Any) -> list[str]:
    """Normalize Shopify product tags (list or comma-separated string)."""
    if raw_tags is None:
        return []
    if isinstance(raw_tags, str):
        return [tag.strip() for tag in raw_tags.split(",") if tag.strip()]
    if isinstance(raw_tags, Sequence) and not isinstance(raw_tags, (bytes, bytearray)):
        return [str(tag).strip() for tag in raw_tags if str(tag).strip()]
    return []


def _extract_image_url(product: Mapping[str, Any]) -> str:
    """Extract primary image URL from a Shopify product payload."""
    images = product.get("images")
    if isinstance(images, Sequence) and not isinstance(images, (str, bytes, bytearray)):
        for img in images:
            if isinstance(img, Mapping):
                src = img.get("src")
                if isinstance(src, str) and src.strip():
                    return src.strip()
    image = product.get("image")
    if isinstance(image, Mapping):
        src = image.get("src")
        if isinstance(src, str) and src.strip():
            return src.strip()
    return ""


def normalize_product(
    product: Mapping[str, Any],
    store: StorefrontConfig,
) -> dict[str, Any] | None:
    """Map a raw Shopify product JSON object into the unified listing schema.

    Returns ``None`` if the payload lacks a usable title or handle.
    """
    title = str(product.get("title") or "").strip()
    handle = str(product.get("handle") or "").strip().strip("/")
    if not title or not handle:
        return None

    variants_raw = product.get("variants")
    variants = (
        [v for v in variants_raw if isinstance(v, Mapping)]
        if isinstance(variants_raw, Sequence)
        and not isinstance(variants_raw, (str, bytes, bytearray))
        else []
    )

    available = False
    available_prices: list[float] = []
    all_prices: list[float] = []
    for variant in variants:
        variant_available = bool(variant.get("available", False))
        parsed_price = _parse_price(variant.get("price"))
        if parsed_price is not None:
            all_prices.append(parsed_price)
            if variant_available:
                available_prices.append(parsed_price)
        if variant_available:
            available = True

    if available_prices:
        price: float | None = min(available_prices)
    elif all_prices:
        price = min(all_prices)
    else:
        price = _parse_price(product.get("price"))

    vendor = str(product.get("vendor") or "").strip() or (store.name or store.domain)
    url = f"{store.base_url}/products/{urllib.parse.quote(handle, safe='-_.~')}"

    return {
        "title": title,
        "price": price,
        "url": url,
        "image_url": _extract_image_url(product),
        "source": store.domain,
        "vendor": vendor,
        "tags": _normalize_tags(product.get("tags")),
        "available": available,
    }


def build_products_feed_url(
    store: StorefrontConfig,
    *,
    collection_handle: str | None = None,
    page: int = 1,
    limit: int | None = None,
) -> str:
    """Build a public Shopify products.json feed URL."""
    eff_limit = max(1, min(limit or store.page_limit, 250))
    eff_page = max(1, page)
    handle = collection_handle if collection_handle is not None else store.collection_handle
    query = urllib.parse.urlencode({"limit": eff_limit, "page": eff_page})
    if handle:
        quoted = urllib.parse.quote(handle.strip("/"), safe="-_.~")
        return f"{store.base_url}/collections/{quoted}/products.json?{query}"
    return f"{store.base_url}/products.json?{query}"


def build_collections_feed_url(
    store: StorefrontConfig,
    *,
    page: int = 1,
    limit: int = DEFAULT_PAGE_LIMIT,
) -> str:
    """Build a public Shopify collections.json feed URL."""
    eff_limit = max(1, min(limit, 250))
    eff_page = max(1, page)
    query = urllib.parse.urlencode({"limit": eff_limit, "page": eff_page})
    return f"{store.base_url}/collections.json?{query}"


class ShopifyConnector:
    """Zero-dependency HTTP client for public Shopify JSON feeds."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_base: float = DEFAULT_BACKOFF_BASE_SECONDS,
        max_backoff: float = DEFAULT_MAX_BACKOFF_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        request_delay: float = 0.0,
        opener: Callable[..., Any] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.max_backoff = max_backoff
        self.user_agent = user_agent
        self.request_delay = max(0.0, request_delay)
        self._opener = opener or urllib.request.urlopen
        self._sleep = sleep_fn

    def fetch_json(self, url: str) -> dict[str, Any]:
        """Fetch and decode a JSON object from ``url`` with bounded retries."""
        headers = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        last_error: ShopifyConnectorError | None = None

        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with self._opener(req, timeout=self.timeout) as resp:
                    status = getattr(resp, "status", None)
                    if status is None and hasattr(resp, "getcode"):
                        status = resp.getcode()
                    raw_body = resp.read()
            except urllib.error.HTTPError as exc:
                status_code = exc.code
                retry_after = _parse_retry_after(
                    exc.headers.get("Retry-After") if exc.headers else None
                )
                if status_code in NON_RETRYABLE_BLOCK_CODES:
                    raise ShopifyConnectorError(
                        f"Access blocked (HTTP {status_code}) for {url}; skipping without bypass.",
                        url=url,
                        status_code=status_code,
                        retryable=False,
                    ) from exc
                if status_code not in RETRYABLE_STATUS_CODES:
                    raise ShopifyConnectorError(
                        f"HTTP {status_code} error for {url}.",
                        url=url,
                        status_code=status_code,
                        retryable=False,
                    ) from exc
                last_error = ShopifyConnectorError(
                    f"Retryable HTTP {status_code} error for {url}.",
                    url=url,
                    status_code=status_code,
                    retryable=True,
                )
                if attempt < self.max_retries:
                    delay = (
                        min(retry_after, self.max_backoff)
                        if retry_after is not None
                        else min(self.backoff_base * (2**attempt), self.max_backoff)
                    )
                    self._sleep(delay)
                    continue
                raise last_error from exc
            except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
                last_error = ShopifyConnectorError(
                    f"Network error fetching {url}: {exc}",
                    url=url,
                    retryable=True,
                )
                if attempt < self.max_retries:
                    delay = min(self.backoff_base * (2**attempt), self.max_backoff)
                    self._sleep(delay)
                    continue
                raise last_error from exc

            try:
                text = raw_body.decode("utf-8") if isinstance(raw_body, (bytes, bytearray)) else str(raw_body)
                payload = json.loads(text)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ShopifyConnectorError(
                    f"Invalid JSON payload from {url}: {exc}",
                    url=url,
                    status_code=status,
                    retryable=False,
                ) from exc

            if not isinstance(payload, dict):
                raise ShopifyConnectorError(
                    f"Expected JSON object from {url}, got {type(payload).__name__}.",
                    url=url,
                    status_code=status,
                    retryable=False,
                )
            return payload

        raise last_error or ShopifyConnectorError(f"Failed fetching {url}", url=url)

    def discover_collections(
        self,
        store: StorefrontConfig,
        *,
        max_collections: int | None = None,
    ) -> list[str]:
        """Fetch public collection handles from ``/collections.json``."""
        cap = store.max_collections if max_collections is None else max_collections
        url = build_collections_feed_url(store, page=1, limit=min(cap, 250))
        payload = self.fetch_json(url)
        collections = payload.get("collections")
        if not isinstance(collections, list):
            return []

        handles: list[str] = []
        seen: set[str] = set()
        for col in collections:
            if not isinstance(col, Mapping):
                continue
            handle = str(col.get("handle") or "").strip().strip("/")
            if not handle or handle in seen:
                continue
            seen.add(handle)
            handles.append(handle)
            if len(handles) >= cap:
                break
        return handles

    def _fetch_paginated_products(
        self,
        store: StorefrontConfig,
        *,
        collection_handle: str | None,
        max_pages: int,
        max_skus: int | None,
        seen_urls: set[str],
        result: FetchResult,
    ) -> None:
        """Fetch paginated products.json entries into ``result``."""
        for page in range(1, max_pages + 1):
            if max_skus is not None and len(result.listings) >= max_skus:
                result.truncated = True
                return
            if self.request_delay > 0 and result.pages_fetched > 0:
                self._sleep(self.request_delay)

            feed_url = build_products_feed_url(
                store,
                collection_handle=collection_handle,
                page=page,
                limit=store.page_limit,
            )
            payload = self.fetch_json(feed_url)
            result.pages_fetched += 1

            products = payload.get("products")
            if not isinstance(products, list) or not products:
                return

            for raw_product in products:
                if not isinstance(raw_product, Mapping):
                    continue
                listing = normalize_product(raw_product, store)
                if listing is None:
                    continue
                if listing["url"] in seen_urls:
                    continue
                seen_urls.add(listing["url"])
                result.listings.append(listing)
                if max_skus is not None and len(result.listings) >= max_skus:
                    result.truncated = True
                    return

            if len(products) < store.page_limit:
                return

        if max_pages > 0:
            result.truncated = True

    def fetch_storefront(
        self,
        store: StorefrontConfig,
        *,
        max_pages: int | None = None,
        max_skus: int | None = None,
    ) -> FetchResult:
        """Fetch normalized listings for a single storefront."""
        eff_max_pages = store.max_pages if max_pages is None else max_pages
        eff_max_skus = store.max_skus if max_skus is None else max_skus

        result = FetchResult(source=store.domain)
        seen_urls: set[str] = set()

        if eff_max_pages <= 0 or (eff_max_skus is not None and eff_max_skus <= 0):
            return result

        try:
            if store.uses_collection_discovery:
                handles: list[str] = []
                try:
                    handles = self.discover_collections(store)
                except ShopifyConnectorError as exc:
                    if exc.status_code == 404:
                        logger.info(
                            "No /collections.json on %s; falling back to /products.json",
                            store.domain,
                        )
                    else:
                        result.errors.append(str(exc))
                        return result

                if handles:
                    for handle in handles:
                        remaining_pages = eff_max_pages - result.pages_fetched
                        if remaining_pages <= 0:
                            result.truncated = True
                            break
                        if eff_max_skus is not None and len(result.listings) >= eff_max_skus:
                            result.truncated = True
                            break
                        self._fetch_paginated_products(
                            store,
                            collection_handle=handle,
                            max_pages=remaining_pages,
                            max_skus=eff_max_skus,
                            seen_urls=seen_urls,
                            result=result,
                        )
                else:
                    self._fetch_paginated_products(
                        store,
                        collection_handle=None,
                        max_pages=eff_max_pages,
                        max_skus=eff_max_skus,
                        seen_urls=seen_urls,
                        result=result,
                    )
            else:
                self._fetch_paginated_products(
                    store,
                    collection_handle=store.collection_handle,
                    max_pages=eff_max_pages,
                    max_skus=eff_max_skus,
                    seen_urls=seen_urls,
                    result=result,
                )
        except ShopifyConnectorError as exc:
            result.errors.append(str(exc))

        return result

    def fetch_all_storefronts(
        self,
        storefronts: Sequence[StorefrontConfig] = VERIFIED_STOREFRONTS,
        *,
        max_pages: int | None = None,
        max_skus: int | None = None,
    ) -> dict[str, Any]:
        """Fetch listings from multiple storefronts, isolating per-store failures."""
        listings: list[dict[str, Any]] = []
        results_by_store: dict[str, FetchResult] = {}
        errors: dict[str, list[str]] = {}

        for store in storefronts:
            res = self.fetch_storefront(
                store,
                max_pages=max_pages,
                max_skus=max_skus,
            )
            results_by_store[store.domain] = res
            listings.extend(res.listings)
            if res.errors:
                errors[store.domain] = res.errors

        return {
            "listings": listings,
            "errors": errors,
            "stores": {
                domain: {
                    "count": len(res.listings),
                    "pages_fetched": res.pages_fetched,
                    "truncated": res.truncated,
                    "errors": res.errors,
                }
                for domain, res in results_by_store.items()
            },
        }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch public Shopify product feeds for verified indie vintage storefronts."
    )
    parser.add_argument(
        "--store",
        action="append",
        dest="stores",
        help="Storefront domain to fetch (repeatable). Defaults to all 12 verified storefronts.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Override maximum pages fetched per storefront.",
    )
    parser.add_argument(
        "--max-skus",
        type=int,
        default=None,
        help="Override maximum SKU/product count per storefront.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Per-request timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_MAX_RETRIES,
        help=f"Maximum retries for transient errors (default: {DEFAULT_MAX_RETRIES}).",
    )
    parser.add_argument(
        "--output",
        default="-",
        help="Output JSON file path, or '-' for stdout (default: '-').",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.stores:
        selected: list[StorefrontConfig] = []
        for domain in args.stores:
            normalized = domain.strip().lower().removeprefix("https://").removeprefix("http://").strip("/")
            store = STOREFRONTS_BY_DOMAIN.get(normalized)
            if store is None:
                print(f"Unknown storefront domain: {domain}", file=sys.stderr)
                return 2
            selected.append(store)
    else:
        selected = list(VERIFIED_STOREFRONTS)

    connector = ShopifyConnector(timeout=args.timeout, max_retries=args.retries)
    summary = connector.fetch_all_storefronts(
        selected,
        max_pages=args.max_pages,
        max_skus=args.max_skus,
    )

    serialized = json.dumps(summary, indent=2)
    if args.output == "-":
        print(serialized)
    else:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
