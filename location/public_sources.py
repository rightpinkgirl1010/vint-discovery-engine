"""Free public-data integrations for Attic Radar.

No keys, scraping credits, owner names, or individual parcel records are published.
LOC publication dates remain publication dates, never sale dates. NWS is forecast-only.
"""
import datetime as dt
import json
import pathlib
import re
import statistics
import urllib.parse

import requests

from location.classified_sources import collect_classified_searches, collect_hocomo_classifieds, collect_catoctin_classifieds

CENTER = (39.4143, -77.4105)
RADIUS = 0.75
HEADERS = {"User-Agent": "AtticRadar/1.0 (free public-data research; https://github.com/rightpinkgirl1010/vint-discovery-engine)"}
TIMEOUT = 20
OUT = pathlib.Path("data/public_sources.json")


def _get(url, params=None):
    """Fetch JSON from public endpoints with short retries and useful diagnostics."""
    last = None
    for attempt in range(2):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            if response.status_code in (429, 500, 502, 503, 504):
                last = RuntimeError(f"HTTP {response.status_code} from {url}")
            else:
                response.raise_for_status()
                try:
                    return response.json()
                except ValueError as exc:
                    excerpt = " ".join((response.text or "").split())[:180]
                    raise RuntimeError(
                        f"Non-JSON response from {url} (HTTP {response.status_code}): {excerpt or 'empty response'}"
                    ) from exc
        except requests.RequestException as exc:
            last = exc
        if attempt < 1:
            import time
            time.sleep(1)
    raise RuntimeError(f"Public data request failed after retries: {last}")


def _parcel_summary(service_url, name, layer_id=None):
    """Query only value-like fields and publish aggregate statistics, never parcel rows."""
    try:
        root = _get(service_url, {"f": "json"})
        layers = root.get("layers", [])
        if layer_id is None:
            candidates = [x for x in layers if re.search(r"parcel|property", x.get("name", ""), re.I)]
            if not candidates:
                return {"name": name, "status": "unavailable", "count": 0,
                        "message": "No parcel/property layer was advertised by this service."}
            layer_id = candidates[0]["id"]
        layer_url = service_url.rstrip("/") + "/" + str(layer_id)
        meta = _get(layer_url, {"f": "json"})
        fields = meta.get("fields", [])
        value_fields = [f["name"] for f in fields if re.search(
            r"(total|assessed|assessment|market|fullcash|justvalue).*?(value|amt)|^(totalvalue|assessedvalue|marketvalue|nfmttlvl)$",
            f.get("name", ""), re.I)]
        if not value_fields:
            return {"name": name, "status": "unavailable", "count": 0,
                    "message": "No clearly identified assessment-value field was exposed."}
        # Only request numeric assessment fields. Never request owner names or street addresses.
        query_url = layer_url + "/query"
        params = {
            "where": "1=1",
            "geometry": f"{CENTER[1]-RADIUS},{CENTER[0]-RADIUS},{CENTER[1]+RADIUS},{CENTER[0]+RADIUS}",
            "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "outFields": ",".join(value_fields),
            "returnGeometry": "false", "returnDistinctValues": "false",
            "resultRecordCount": 2000, "f": "json",
        }
        payload = _get(query_url, params)
        values = []
        for feature in payload.get("features", []):
            attrs = feature.get("attributes", {})
            # Prefer the first explicitly labeled total/assessed/market value field.
            for field in value_fields:
                try:
                    value = float(attrs.get(field))
                    if 0 < value < 100_000_000:
                        values.append(value)
                        break
                except (TypeError, ValueError):
                    continue
        if not values:
            return {"name": name, "status": "empty", "count": 0,
                    "message": "No assessment values returned in the local query area."}
        return {"name": name, "status": "ok", "count": len(values),
                "median_assessed_value": round(statistics.median(values)),
                "min_assessed_value": round(min(values)), "max_assessed_value": round(max(values)),
                "message": "Aggregate only; parcel addresses, IDs, geometries, and owner fields are not published.",
                "source_url": service_url}
    except Exception as exc:
        return {"name": name, "status": "unavailable", "count": 0, "message": str(exc)[:180]}


def collect_parcels():
    county = _parcel_summary(
        "https://fcgis.frederickcountymd.gov/server_pub/rest/services/Basemap/Parcels/MapServer",
        "Frederick County GIS parcels")
    maryland = _parcel_summary(
        "https://mdgeodata.md.gov/imap/rest/services/PlanningCadastre/MD_PropertyData/MapServer",
        "Maryland Open Data parcels")
    return [county, maryland]


def collect_loc():
    """Search Chronicling America's page-level OCR for historical sale leads.

    These records are deliberately not sale events: publication dates are not
    sale dates, and no address or map coordinate is inferred from OCR.
    """
    import time

    queries = (
        "public sale Frederick",
        "estate sale Frederick",
        "yard sale Frederick",
        "auction Frederick",
    )
    rows, errors, seen = [], [], set()
    for index, query in enumerate(queries):
        try:
            data = _get("https://www.loc.gov/collections/chronicling-america/", {
                "fo": "json",
                "dl": "page",
                "qs": query,
                "ops": "AND",
                "searchType": "advanced",
                "c": 30,
                "start_date": "1900-01-01",
                "end_date": "1963-12-31",
                "location_state": "maryland",
            })
            for item in data.get("results", []):
                raw_id = item.get("id") or item.get("url") or ""
                url = urllib.parse.urljoin("https://www.loc.gov", str(raw_id))
                parsed = urllib.parse.urlsplit(url)
                if parsed.hostname not in ("www.loc.gov", "loc.gov") or not parsed.path.startswith("/resource/"):
                    continue
                key = "loc:" + parsed.path.rstrip("/")
                if key in seen:
                    continue

                title = item.get("title") or item.get("description") or "Historic newspaper page"
                if isinstance(title, list):
                    title = title[0] if title else "Historic newspaper page"
                description = item.get("description") or []
                if isinstance(description, str):
                    description = [description]
                full_text = item.get("full_text") or item.get("ocr") or ""
                if isinstance(full_text, list):
                    full_text = " ".join(str(part) for part in full_text)
                # Only expose text as an OCR excerpt when the API actually returned
                # the page's OCR field. A search hit without that field is still a
                # useful lead, but its metadata must not be presented as OCR text.
                excerpt_source = re.sub(r"\s+", " ", str(full_text)).strip()
                match = re.search(
                    r".{0,180}\b(?:public sale|estate sale|yard sale|garage sale|auction|classified)\b.{0,220}",
                    excerpt_source,
                    re.I,
                )
                excerpt = (match.group(0) if match else excerpt_source[:400]).strip()
                lead_note = (
                    excerpt[:420]
                    if excerpt else
                    "The page was returned by the Library of Congress page-level OCR search for "
                    + query + ", but the API response did not include its OCR text. Open the original page to inspect it."
                )

                date = item.get("date") or item.get("date_issued") or ""
                rows.append({
                    "id": key,
                    "title": str(title)[:220],
                    "description": lead_note[:420] + " Publication date is not a sale date; verify the original notice.",
                    "ocr_excerpt": excerpt[:420],
                    "publication_date": str(date)[:40],
                    "source": "Library of Congress Chronicling America page OCR",
                    "url": url,
                    "image": "",
                    "event_type": "archive_discovery",
                    "discovery_type": "newspaper_classified_lead",
                    "matched_query": query,
                    "historical": True,
                    "sale_date_verified": False,
                })
                seen.add(key)

            # LOC asks clients to keep request rates low; space out page searches.
            if index < len(queries) - 1:
                time.sleep(3)
        except Exception as exc:
            errors.append(str(exc)[:150])

    result = rows[:100]
    status = "ok" if result else "unavailable" if errors else "empty"
    message = (
        f"{len(result)} historic newspaper-page leads found. These are not confirmed sale events; publication dates are not sale dates."
        if result else (errors[-1] if errors else "No matching Frederick-area newspaper pages were returned.")
    )
    return result, {
        "name": "Library of Congress Chronicling America page OCR",
        "status": status,
        "count": len(result),
        "message": message,
    }

def collect_weather():
    """Fetch current/near-term Frederick forecast; no historical weather is fabricated."""
    try:
        point = _get(f"https://api.weather.gov/points/{CENTER[0]},{CENTER[1]}")
        forecast_url = point.get("properties", {}).get("forecast")
        if not forecast_url:
            raise RuntimeError("NWS did not return a forecast URL.")
        forecast = _get(forecast_url)
        periods = []
        for p in forecast.get("properties", {}).get("periods", [])[:14]:
            periods.append({
                "start": p.get("startTime"), "end": p.get("endTime"),
                "name": p.get("name"), "temperature": p.get("temperature"),
                "temperature_unit": p.get("temperatureUnit"),
                "wind": p.get("windSpeed"), "wind_direction": p.get("windDirection"),
                "precipitation_probability": (p.get("probabilityOfPrecipitation") or {}).get("value"),
                "short_forecast": p.get("shortForecast"),
                "detailed_forecast": p.get("detailedForecast"),
            })
        return {"name": "National Weather Service", "status": "ok", "count": len(periods),
                "checked": dt.datetime.now(dt.timezone.utc).isoformat(),
                "forecast_url": forecast_url, "periods": periods,
                "message": "Forecast only; historical weather is not supplied by this endpoint."}
    except Exception as exc:
        return {"name": "National Weather Service", "status": "unavailable", "count": 0,
                "checked": dt.datetime.now(dt.timezone.utc).isoformat(), "message": str(exc)[:180]}


def collect_public_sources():
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    parcels = collect_parcels()
    newspaper_rows, newspaper_status = collect_loc()
    hocomo_rows, hocomo_status = collect_hocomo_classifieds()\n    catoctin_rows, catoctin_status = collect_catoctin_classifieds()\n    classified_listings = hocomo_rows + catoctin_rows
    weather = collect_weather()
    result = {
        "updated": now,
        "center": {"latitude": CENTER[0], "longitude": CENTER[1]},
        "coverage_note": "Frederick-centered public-data lookup. Parcel values are aggregate sample summaries only.",
        "parcel_summaries": parcels,
        "newspaper_discoveries": newspaper_rows,
        "classified_sources": collect_classified_searches(),
        "classified_listings": classified_listings,
        "weather": weather,
        "sources": [
            {"name": "Frederick County GIS", "url": "https://gis-fcgmd.opendata.arcgis.com/"},
            {"name": "Maryland Open Data", "url": "https://opendata.maryland.gov/"},
            {"name": "Library of Congress API", "url": "https://www.loc.gov/apis/"},
            {"name": "Common Crawl", "url": "https://commoncrawl.org/get-started"},
            {"name": "National Weather Service API", "url": "https://www.weather.gov/documentation/services-web-api"},
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    tmp.replace(OUT)
    status = [
        {"name": x["name"], "status": x["status"], "count": x["count"], "message": x["message"], "checked": now}
        for x in parcels
    ] + [newspaper_status, {"name": "Local newspaper classifieds", "status": "search_ready", "count": 20, "message": "Five local publishers with four targeted live-search passes each; results open on the publisher or search engine and require verification.", "checked": now}, hocomo_status, catoctin_status, {k: weather[k] for k in ("name", "status", "count", "message", "checked")}]
    return result, status
