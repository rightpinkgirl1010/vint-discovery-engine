"""Authorized live provider integrations for Resale Live Finder."""
import os
from urllib.parse import urlparse

import requests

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
    token = os.getenv("APIFY_TOKEN", "").strip()
    if not token:
        return [], [
            {"platform": p, "status": "not_configured", "message": "Set APIFY_TOKEN"}
            for p in FOUR
        ]

    try:
        from apify_client import ApifyClient

        client = ApifyClient(token)
        run = client.actor("brilliant_gum/reseller-market-scraper").call(
            run_input={
                "searchQuery": query,
                "platforms": [p.lower() for p in FOUR],
                "mode": "active",
                "condition": "all",
                "vintedCountry": "us",
                "maxResultsPerPlatform": 30,
                "proxyCountry": "US",
            },
            timeout_secs=300,
        )
        dataset_id = (run or {}).get("defaultDatasetId")
        if not dataset_id:
            raise ValueError("The Apify actor completed without a default dataset.")

        raw_records = list(client.dataset(dataset_id).iterate_items())
        records = []
        for record in raw_records:
            normalized = normalize_apify_record(record)
            if normalized:
                records.append(normalized)

        counts = {
            p: sum(r["platform"] == p for r in records)
            for p in FOUR
        }
        statuses = [
            {
                "platform": p,
                "status": "ok" if counts[p] else "empty_or_blocked",
                "count": counts[p],
                "message": "" if counts[p] else "No listing data returned; the source may block automated access.",
            }
            for p in FOUR
        ]
        return records, statuses
    except Exception as exc:
        message = str(exc).strip()[:220] or exc.__class__.__name__
        return [], [
            {"platform": p, "status": "error", "message": message}
            for p in FOUR
        ]


def facebook_search(query):
    key = os.getenv("SEARCHAPI_KEY", "").strip()
    if not key:
        return [], {
            "platform": "Facebook",
            "status": "not_configured",
            "message": "Set SEARCHAPI_KEY",
        }

    try:
        response = requests.get(
            "https://www.searchapi.io/api/v1/search",
            params={
                "engine": "facebook_marketplace",
                "q": query,
                "location": os.getenv("FACEBOOK_LOCATION") or "frederick",
            },
            headers={"Authorization": "Bearer " + key},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("error"):
            raise ValueError(str(data["error"]))

        records = []
        items = data.get("organic_results")
        if not isinstance(items, list):
            items = data.get("listings", data.get("items", []))
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            title = _text(item, "title", "name")
            url = _url(item, "link", "url", "listing_url")
            if not title or not url:
                continue
            records.append({
                "platform": "Facebook",
                "title": title,
                "price": _text(item, "price", "price_value", "amount"),
                "currency": _text(item, "currency", "currency_code"),
                "image": _image(item),
                "url": url,
                "description": _text(item, "description", "details"),
            })
        return records, {
            "platform": "Facebook",
            "status": "ok" if records else "empty_or_blocked",
            "count": len(records),
            "message": "" if records else "No listing data returned.",
        }
    except (requests.RequestException, ValueError) as exc:
        return [], {
            "platform": "Facebook",
            "status": "error",
            "message": str(exc).strip()[:220],
        }
