"""Authorized live provider integrations for Resale Live Finder."""
import os
from urllib.parse import urlparse


FOUR = ("Poshmark", "Mercari", "Depop", "Vinted")


def _text(record, *keys):
    for key in keys:
        value = record.get(key)
        if isinstance(value, dict):
            value = value.get("amount") or value.get("value") or value.get("text")
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _url(record, *keys):
    for key in keys:
        value = record.get(key)
        if isinstance(value, dict):
            value = value.get("url") or value.get("href")
        if isinstance(value, list):
            value = next((item for item in value if isinstance(item, str)), "")
        if isinstance(value, str) and value.startswith(("http://", "https://")):
            return value
    return ""


def _image(record):
    for key in ("image", "imageUrl", "image_url", "thumbnail", "photo", "picture"):
        value = record.get(key)
        if isinstance(value, dict):
            value = value.get("url") or value.get("src")
        if isinstance(value, list):
            value = next((item.get("url") or item.get("src") if isinstance(item, dict) else item
                          for item in value if isinstance(item, (dict, str))), "")
        if isinstance(value, str) and value.startswith(("http://", "https://")):
            return value
    images = record.get("images")
    if isinstance(images, list):
        for image in images:
            if isinstance(image, str) and image.startswith(("http://", "https://")):
                return image
            if isinstance(image, dict):
                value = image.get("url") or image.get("src")
                if isinstance(value, str) and value.startswith(("http://", "https://")):
                    return value
    return ""


def normalize_apify_record(record):
    if not isinstance(record, dict):
        return None

    title = _text(record, "title", "name", "productTitle")
    url = _url(record, "url", "link", "listingUrl", "listing_url", "productUrl", "itemUrl")
    if not title or not url:
        return None

    platform = _text(record, "platform", "marketplace", "source", "site")
    platform = platform.lower()
    if "posh" in platform:
        platform = "Poshmark"
    elif "mercari" in platform:
        platform = "Mercari"
    elif "depop" in platform:
        platform = "Depop"
    elif "vinted" in platform:
        platform = "Vinted"
    else:
        host = urlparse(url).hostname or ""
        if "poshmark" in host:
            platform = "Poshmark"
        elif "mercari" in host:
            platform = "Mercari"
        elif "depop" in host:
            platform = "Depop"
        elif "vinted" in host:
            platform = "Vinted"
        else:
            platform = ""
    if platform not in FOUR:
        return None

    price = _text(record, "price", "priceValue", "price_value", "cost")
    currency = _text(record, "currency", "currencyCode", "currency_code")
    description = _text(record, "description", "details", "subtitle")

    return {
        "platform": platform,
        "title": title,
        "price": price,
        "currency": currency,
        "image": _image(record),
        "url": url,
        "description": description,
    }


def apify_search(query):
    """Paid scraping is disabled by project policy; use the manual marketplace links."""
    return [], [
        {"platform": platform, "status": "disabled_by_zero_cost_policy",
         "message": "Automated scraping is disabled. Open the marketplace search link instead."}
        for platform in FOUR
    ]


def facebook_search(query):
    """Paid search API is disabled by project policy; use Facebook's public search page."""
    return [], {
        "platform": "Facebook",
        "status": "disabled_by_zero_cost_policy",
        "message": "Automated SearchAPI.io calls are disabled. Open Facebook Marketplace manually.",
    }
