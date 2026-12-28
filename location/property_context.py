"""Free, sale-independent neighborhood property context for Attic Radar.

Uses public 2024 ACS 5-year estimates and Census TIGERweb block-group
boundaries. Population, median resident age, income and housing statistics are
aggregate area context, not individual household profiles or property appraisals.
"""
import datetime as dt
import json
import math
import os
import pathlib
import time

import requests

CENTER = (39.4143, -77.4105)
RADIUS_MILES = 55  # include block groups near the edge; browser applies 10/25/50 mi
ACS_URL = "https://api.census.gov/data/2024/acs/acs5"
TIGER_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/Generalized_ACS2024/Tracts_Blocks/MapServer/6/query"
HOME_BANDS = [
    ("Under $10,000", 2), ("$10,000–$14,999", 3), ("$15,000–$19,999", 4),
    ("$20,000–$24,999", 5), ("$25,000–$29,999", 6), ("$30,000–$34,999", 7),
    ("$35,000–$39,999", 8), ("$40,000–$49,999", 9), ("$50,000–$59,999", 10),
    ("$60,000–$69,999", 11), ("$70,000–$79,999", 12), ("$80,000–$89,999", 13),
    ("$90,000–$99,999", 14), ("$100,000–$124,999", 15), ("$125,000–$149,999", 16),
    ("$150,000–$174,999", 17), ("$175,000–$199,999", 18), ("$200,000–$249,999", 19),
    ("$250,000–$299,999", 20), ("$300,000–$399,999", 21), ("$400,000–$499,999", 22),
    ("$500,000–$749,999", 23), ("$750,000–$999,999", 24),
    ("$1,000,000–$1,499,999", 25), ("$1,500,000–$1,999,999", 26),
    ("$2,000,000 or more", 27),
]
def _json_get(session, url, params, timeout):
    """Retry transient Census/TIGER failures and surface non-JSON response details."""
    last = None
    for attempt in range(2):
        try:
            response = session.get(url, params=params, timeout=timeout)
            if getattr(response, "status_code", 200) in (429, 500, 502, 503, 504):
                last = RuntimeError(f"HTTP {response.status_code} from {url}")
            else:
                response.raise_for_status()
                try:
                    return response.json()
                except ValueError as exc:
                    excerpt = " ".join((getattr(response, "text", "") or "").split())[:180]
                    raise RuntimeError(
                        f"Non-JSON response from {url} (HTTP {getattr(response, 'status_code', 'unknown')}): "
                        f"{excerpt or 'empty response'}"
                    ) from exc
        except Exception as exc:
            last = exc
        if attempt < 1:
            time.sleep(1)
    raise RuntimeError(f"Request failed after retries for {url}: {last}")


BUILD_BANDS = [
    ("2020 or later", 2), ("2010–2019", 3), ("2000–2009", 4), ("1990–1999", 5),
    ("1980–1989", 6), ("1970–1979", 7), ("1960–1969", 8), ("1950–1959", 9),
    ("1940–1949", 10), ("1939 or earlier", 11),
]


def _distance(lat1, lon1, lat2, lon2):
    rad = math.pi / 180
    a = math.sin((lat2-lat1)*rad/2)**2 + math.cos(lat1*rad)*math.cos(lat2*rad)*math.sin((lon2-lon1)*rad/2)**2
    return 3958.7613 * 2 * math.asin(math.sqrt(a))


def _coords(geometry):
    def walk(value):
        if isinstance(value, (list, tuple)):
            if len(value) >= 2 and isinstance(value[0], (int, float)) and isinstance(value[1], (int, float)):
                yield (value[0], value[1])
            else:
                for item in value:
                    yield from walk(item)
    return list(walk(geometry.get("coordinates", [])))


def _centroid(geometry):
    points = _coords(geometry)
    if not points:
        return None
    return (sum(p[1] for p in points)/len(points), sum(p[0] for p in points)/len(points))


def _safe_int(value):
    try:
        n = int(value)
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None

def _safe_float(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n >= 0 else None
    except (TypeError, ValueError):
        return None


def _mean_build_year(values):
    """Estimate average housing construction year from ACS decade-band counts."""
    midpoints = {
        2: 2022, 3: 2015, 4: 2005, 5: 1995, 6: 1985,
        7: 1975, 8: 1965, 9: 1955, 10: 1945, 11: 1930,
    }
    weighted = []
    for number, year in midpoints.items():
        count = _safe_int(values.get(f"B25034_{number:03d}E"))
        if count is not None:
            weighted.append((year, count))
    total = sum(count for _, count in weighted)
    if not total:
        return None
    return round(sum(year * count for year, count in weighted) / total)


def _dominant(values, bands, table):
    rows = [(label, _safe_int(values.get(f"{table}_{number:03d}E"))) for label, number in bands]
    valid = [(label, count) for label, count in rows if count is not None]
    if not valid or sum(count for _, count in valid) == 0:
        return None, None
    label, count = max(valid, key=lambda row: row[1])
    return label, count


def _fetch_boundaries(session, timeout):
    south = CENTER[0] - RADIUS_MILES / 69.0
    north = CENTER[0] + RADIUS_MILES / 69.0
    lon_delta = RADIUS_MILES / (69.0 * math.cos(math.radians(CENTER[0])))
    params = {
        "where": "1=1",
        "geometry": f"{CENTER[1]-lon_delta},{south},{CENTER[1]+lon_delta},{north}",
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "GEOID,STATE,COUNTY,TRACT,BLKGRP,NAME",
        "returnGeometry": "true",
        "outSR": 4326,
        "f": "geoJSON",
    }
    payload = _json_get(session, TIGER_URL, params, timeout)
    features = payload.get("features", [])
    if not features:
        raise RuntimeError("TIGERweb returned no block-group boundaries for the Frederick-area search envelope.")
    return features


def collect_property_context(output_path="data/property_context.json", session=None, timeout=12):
    """Fetch aggregate housing context; preserve the last good snapshot on source failure."""
    session = session or requests.Session()
    path = pathlib.Path(output_path)
    census_key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not census_key:
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            count = len(old.get("features", []))
        except Exception:
            old, count = {"features": []}, 0
        return old, {"name": "Census property context", "status": "credentials_required", "count": count,
                     "message": "The Census Bureau now requires an API key for ACS data requests. Add CENSUS_API_KEY as a GitHub Actions secret; the last good snapshot is preserved.",
                     "checked": dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        features = _fetch_boundaries(session, timeout)
        groups = {}
        for feature in features:
            props = feature.get("properties") or {}
            geoid = str(props.get("GEOID") or "")
            center = _centroid(feature.get("geometry") or {})
            if len(geoid) != 12 or not center:
                continue
            distance = _distance(CENTER[0], CENTER[1], center[0], center[1])
            if distance <= RADIUS_MILES:
                groups[geoid] = {"feature": feature, "distance": round(distance, 2)}
        if not groups:
            raise RuntimeError("No usable block groups were returned.")

        by_county = {}
        for geoid in groups:
            state, county = geoid[:2], geoid[2:5]
            by_county.setdefault((state, county), set()).add(geoid)

        estimates = {}
        variables = ["NAME", "B01002_001E", "B01003_001E", "B19013_001E", "B25003_001E", "B25003_002E", "B25003_003E"]
        variables += [f"B25075_{n:03d}E" for _, n in HOME_BANDS]
        variables += [f"B25034_{n:03d}E" for _, n in BUILD_BANDS]
        for (state, county), wanted in sorted(by_county.items()):
            params = {
                "get": ",".join(variables),
                "for": "block group:*",
                "in": f"state:{state} county:{county} tract:*",
                "key": census_key,
            }
            rows = _json_get(session, ACS_URL, params, timeout)
            if len(rows) < 2:
                continue
            headers = rows[0]
            for row in rows[1:]:
                values = dict(zip(headers, row))
                geoid = values.get("state", "") + values.get("county", "") + values.get("tract", "") + values.get("block group", "")
                if geoid in wanted:
                    estimates[geoid] = values
            time.sleep(0.15)  # modest pacing for free public endpoints

        output = []
        for geoid, item in groups.items():
            values = estimates.get(geoid)
            if not values:
                continue
            props = item["feature"].get("properties") or {}
            home_label, home_count = _dominant(values, HOME_BANDS, "B25075")
            build_label, build_count = _dominant(values, BUILD_BANDS, "B25034")
            median_income = _safe_int(values.get("B19013_001E"))
            median_age = _safe_float(values.get("B01002_001E"))
            population = _safe_int(values.get("B01003_001E"))
            mean_build_year = _mean_build_year(values)
            total = _safe_int(values.get("B25003_001E"))
            owner = _safe_int(values.get("B25003_002E"))
            renter = _safe_int(values.get("B25003_003E"))
            item_props = {
                "geoid": geoid,
                "name": props.get("NAME") or values.get("NAME") or "Census block group",
                "distance_miles": item["distance"],
                "median_household_income": median_income,
                "median_age_estimate": median_age,
                "total_population_estimate": population,
                "estimated_mean_year_built": mean_build_year,
                "occupied_housing_units_estimate": total,
                "owner_occupied_units_estimate": owner,
                "renter_occupied_units_estimate": renter,
                "owner_occupied_share": round(owner / total, 4) if owner is not None and total else None,
                "dominant_owner_home_value_band": home_label,
                "dominant_owner_home_value_band_units": home_count,
                "dominant_structure_year_built_band": build_label,
                "dominant_structure_year_built_band_units": build_count,
                "source": "U.S. Census Bureau, 2024 ACS 5-year estimates (B01002, B01003, B19013, B25034, B25075, B25003)",
            }
            output.append({"type": "Feature", "geometry": item["feature"]["geometry"], "properties": item_props})
        if not output:
            raise RuntimeError("No ACS block-group estimates matched the TIGERweb boundaries.")

        result = {
            "updated": dt.datetime.now(dt.timezone.utc).isoformat(),
            "center": {"latitude": CENTER[0], "longitude": CENTER[1]},
            "coverage_radius_miles": RADIUS_MILES,
            "source": "U.S. Census Bureau 2024 ACS 5-year estimates and TIGERweb 2024 generalized block-group boundaries",
            "feature_count": len(output),
            "interpretation": (
                "Aggregate Census block-group context only. Population and median resident age describe "
                "the area, not individuals. Home values are owner-occupied value bands, not individual "
                "property appraisals or sale prices. Structure age and tenure describe the area's "
                "housing stock, not any specific sale or household. Median household income is an area-level estimate, not an individual household attribute."
            ),
            "features": output,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return result, {"name": "Census property context", "status": "ok", "count": len(output),
                        "message": "Independent block-group housing context refreshed.", "checked": result["updated"]}
    except Exception as exc:
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            count = len(old.get("features", []))
        except Exception:
            old, count = {"features": []}, 0
        return old, {"name": "Census property context", "status": "stale" if count else "unavailable",
                     "count": count, "message": str(exc)[:220], "checked": dt.datetime.now(dt.timezone.utc).isoformat()}


def attach_sale_observations(snapshot, sale_events, output_path="data/property_context.json"):
    """Attach dated, block-group-level sale counts without changing ACS home-value estimates."""
    counts = {}
    seen = set()
    for event in sale_events or []:
        geoid = str(event.get("geoid") or event.get("GEOID") or "")
        if len(geoid) != 12 or not geoid.isdigit():
            continue
        if event.get("within_search_radius") is False:
            continue
        raw = event.get("event_date") or event.get("sale_date") or event.get("start_date") or event.get("start") or ""
        date = str(raw)[:10]
        try:
            dt.date.fromisoformat(date)
        except ValueError:
            continue
        key = str(event.get("id") or event.get("url") or (geoid + date))
        if key in seen:
            continue
        seen.add(key)
        counts.setdefault(geoid, set()).add(date)
    for feature in snapshot.get("features", []):
        props = feature.setdefault("properties", {})
        props["observed_sale_dates"] = sorted(counts.get(str(props.get("geoid") or ""), set()))
    snapshot["sale_observations_updated"] = dt.datetime.now(dt.timezone.utc).isoformat()
    snapshot["sale_observations_note"] = (
        "Dated sale-event counts are observed listings only. They are displayed separately and do not "
        "alter ACS home-value bands or imply the value of goods in a household."
    )
    path = pathlib.Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return snapshot
