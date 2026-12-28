"""Optional EstateSales.net regional feed through Scavio's documented API."""
import os
import requests

API = "https://api.scavio.dev/api/v1/estatesales/sales"
ZIP = os.getenv("ESTATESALES_ZIP", "21701").strip() or "21701"


def _first(row, *keys):
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return ""


def _normalize(item):
    location = item.get("location") if isinstance(item.get("location"), dict) else {}
    coords = item.get("coordinates") if isinstance(item.get("coordinates"), dict) else {}
    company = item.get("company") if isinstance(item.get("company"), dict) else {}
    dates = item.get("dates") if isinstance(item.get("dates"), list) else []
    first_date = dates[0] if dates and isinstance(dates[0], dict) else {}
    address = _first(item, "address", "street_address") or _first(location, "address", "street_address")
    latitude = _first(item, "latitude", "lat") or _first(coords, "latitude", "lat") or _first(location, "latitude", "lat")
    longitude = _first(item, "longitude", "lng", "lon") or _first(coords, "longitude", "lng", "lon") or _first(location, "longitude", "lng", "lon")
    sale_id = str(_first(item, "sale_id", "id"))
    title = str(_first(item, "title", "name") or "Estate sale")
    url = str(_first(item, "url", "sale_url", "link") or (f"https://www.estatesales.net/{sale_id}" if sale_id else "https://www.estatesales.net/MD/Frederick"))
    start = _first(item, "starts_at_local", "start_date", "start") or _first(first_date, "date", "starts_at_local")
    location_release = _first(item, "location_release_at", "address_release_at", "address_available_at", "location_available_at", "address_reveal_at") or _first(location, "location_release_at", "address_release_at", "address_available_at", "location_available_at", "address_reveal_at")
    return {
        "id": "estatesales|" + (sale_id or url), "title": title,
        "description": str(_first(item, "description", "summary")), "event_type": "public_sale",
        "sale_type": str(_first(item, "type_name", "type")), "event_date": str(start),
        "start_date": str(start), "end_date": str(_first(item, "ends_at_local", "end_date", "end")),
        "address": str(address), "location_release_at": str(location_release), "neighborhood": str(_first(item, "neighborhood", "neighbourhood", "district") or _first(location, "neighborhood", "neighbourhood", "district")), "city": str(_first(item, "city") or _first(location, "city") or "Frederick"),
        "state": str(_first(item, "state", "state_code") or _first(location, "state", "state_code") or "MD"),
        "zip": str(_first(item, "zip", "postal_code") or _first(location, "zip", "postal_code")),
        "latitude": float(latitude) if latitude not in (None, "") else None,
        "longitude": float(longitude) if longitude not in (None, "") else None,
        "distance_miles": _first(item, "distance_miles", "distance"), "source": "EstateSales.net",
        "platform": "EstateSales.net", "url": url,
        "company": str(_first(company, "name", "company_name") or _first(item, "company_name")),
        "picture_count": _first(item, "picture_count", "photos_count")
    }


def collect_estatesales(now):
    token = os.getenv("SCAVIO_API_KEY", "").strip()
    if not token:
        return [], {"name": "EstateSales.net", "status": "not_configured", "count": 0,
                    "message": "Add SCAVIO_API_KEY to enable automatic regional sale collection; direct search remains available.",
                    "checked": now}
    try:
        response = requests.post(API, headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
                                 json={"zip": ZIP, "when": "any", "sort": "distance"}, timeout=120)
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data", payload) if isinstance(payload, dict) else {}
        rows = data.get("sales", []) if isinstance(data, dict) else []
        events = [_normalize(x) for x in rows if isinstance(x, dict)]
        return events, {"name": "EstateSales.net", "status": "ok" if events else "empty", "count": len(events),
                        "message": f"{len(events)} regional sales returned for ZIP {ZIP}; map coordinates appear only when published by the source.",
                        "checked": now}
    except Exception as exc:
        return [], {"name": "EstateSales.net", "status": "error", "count": 0,
                    "message": str(exc)[:180], "checked": now}
