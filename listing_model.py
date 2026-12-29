"""Normalized listing records and safe import validation."""
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
import ipaddress
import re

from listing_filters import is_ambiguous_bundle

LISTING_FIELDS = (
    "id", "source", "sourceListingId", "canonicalUrl", "title", "description",
    "category", "subcategory", "price", "currency", "originalPrice",
    "shippingPrice", "totalEstimatedCost", "condition", "brand", "designer",
    "material", "era", "location", "sellerName", "imageUrl",
    "additionalImages", "availability", "listingType", "firstSeenAt",
    "lastSeenAt", "lastCheckedAt", "publishedAt", "sourceMethod",
    "verificationStatus", "importStatus", "provenance", "rawSourceReference",
)

def money_minor_units(value, currency="USD"):
    """Parse an explicit monetary value into integer minor units."""
    if value is None or str(value).strip() == "":
        return None
    match = re.search(r"[-+]?(?:\d+(?:\.\d+)?)", str(value).replace(",", ""))
    if not match:
        return None
    try:
        amount = Decimal(match.group(0))
    except InvalidOperation:
        return None
    if amount < 0:
        return None
    cents = amount * 100
    return int(cents) if cents == cents.to_integral_value() else None

def safe_http_url(value):
    """Accept public HTTP(S) URLs only; reject local/private destinations."""
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
            return None
        host = parsed.hostname.lower().rstrip(".")
        if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
            return None
        try:
            address = ipaddress.ip_address(host)
            if not address.is_global:
                return None
        except ValueError:
            if not re.fullmatch(r"(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)*[a-zA-Z]{2,63}", host):
                return None
        return parsed.geturl()
    except (ValueError, TypeError):
        return None

def normalize_listing(record, source_method="manual_url_import"):
    """Validate and normalize a user-provided or collector-provided record."""
    if not isinstance(record, dict):
        return None
    title = str(record.get("title") or "").strip()
    description = str(record.get("description") or "").strip()
    if is_ambiguous_bundle(title, description):
        return None
    url = safe_http_url(record.get("canonicalUrl") or record.get("url") or record.get("listing_url"))
    source = str(record.get("source") or record.get("platform") or "").strip()
    if not title or not url or not source:
        return None
    currency = str(record.get("currency") or "USD").upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        currency = "USD"
    row = {field: None for field in LISTING_FIELDS}
    row.update({
        "id": str(record.get("id") or "").strip() or None,
        "source": source,
        "sourceListingId": str(record.get("sourceListingId") or "").strip() or None,
        "canonicalUrl": url,
        "title": title,
        "description": description or None,
        "category": str(record.get("category") or "").strip() or None,
        "subcategory": str(record.get("subcategory") or "").strip() or None,
        "price": money_minor_units(record.get("price")),
        "currency": currency,
        "originalPrice": money_minor_units(record.get("originalPrice")),
        "shippingPrice": money_minor_units(record.get("shippingPrice")),
        "condition": str(record.get("condition") or "").strip() or None,
        "brand": str(record.get("brand") or "").strip() or None,
        "designer": str(record.get("designer") or "").strip() or None,
        "material": str(record.get("material") or "").strip() or None,
        "era": str(record.get("era") or "").strip() or None,
        "location": str(record.get("location") or "").strip() or None,
        "sellerName": str(record.get("sellerName") or "").strip() or None,
        "imageUrl": safe_http_url(record.get("imageUrl") or record.get("image")),
        "additionalImages": record.get("additionalImages") if isinstance(record.get("additionalImages"), list) else [],
        "availability": str(record.get("availability") or "unknown").strip() or "unknown",
        "listingType": str(record.get("listingType") or "product").strip(),
        "firstSeenAt": str(record.get("firstSeenAt") or record.get("checked") or "").strip() or None,
        "lastSeenAt": str(record.get("lastSeenAt") or record.get("checked") or "").strip() or None,
        "lastCheckedAt": str(record.get("lastCheckedAt") or record.get("checked") or "").strip() or None,
        "publishedAt": str(record.get("publishedAt") or record.get("listed") or "").strip() or None,
        "sourceMethod": source_method,
        "verificationStatus": str(record.get("verificationStatus") or "unverified").strip(),
        "importStatus": str(record.get("importStatus") or "manual").strip(),
        "provenance": str(record.get("provenance") or "user-provided").strip(),
        "rawSourceReference": url,
    })
    if row["price"] is not None:
        row["totalEstimatedCost"] = row["price"] + (row["shippingPrice"] or 0)
    return row
