"""Address-to-coordinate and Census block-group lookup for public sale addresses."""
import os
import requests

GEOCODER = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
GEOAPIFY_GEOCODER = "https://api.geoapify.com/v1/geocode/search"
GEOAPIFY_BIAS = "-77.4105,39.4143"


def _census_geocode(address, city="Frederick", state="MD", zipcode="", timeout=20):
    """Return Census coordinates and block-group identifiers when available."""
    query = ", ".join(x for x in (address, city, state, zipcode) if x)
    response = requests.get(
        GEOCODER,
        params={"address": query, "benchmark": "Public_AR_Current",
                "vintage": "Current_Current", "format": "json", "layers": "all"},
        headers={"User-Agent": "AtticRadar/1.1 (public sale event mapping)"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    result_obj = payload.get("result") if isinstance(payload, dict) else None
    matches = result_obj.get("addressMatches") if isinstance(result_obj, dict) else None
    if not isinstance(matches, list) or not matches:
        return None
    match = matches[0]
    if not isinstance(match, dict):
        return None
    coords = match.get("coordinates") if isinstance(match.get("coordinates"), dict) else {}
    geos = match.get("geographies") if isinstance(match.get("geographies"), dict) else {}
    blocks = geos.get("Census Blocks")
    census = blocks[0] if isinstance(blocks, list) and blocks and isinstance(blocks[0], dict) else {}
    block = str(census.get("BLOCK") or "").strip()
    state_fips, county_fips, tract = (str(census.get(k) or "").strip() for k in ("STATE", "COUNTY", "TRACT"))
    if coords.get("x") is None or coords.get("y") is None:
        return None
    try:
        lon, lat = float(coords["x"]), float(coords["y"])
    except (TypeError, ValueError):
        return None
    result = {"longitude": lon, "latitude": lat,
              "geocoder": "U.S. Census Bureau Geocoder", "geocode_precision": "address_range"}
    if all((state_fips, county_fips, tract, block)):
        state_fips, county_fips, tract, block = state_fips.zfill(2), county_fips.zfill(3), tract.zfill(6), block.zfill(4)
        result.update({"state_fips": state_fips, "county_fips": county_fips, "tract": tract,
                       "block_group": block[0], "geoid": state_fips + county_fips + tract + block[0]})
    return result


def _geoapify_geocode(address, city="Frederick", state="MD", zipcode="", timeout=15):
    """Use Geoapify as a fallback; never log or return the secret-bearing request URL."""
    api_key = os.environ.get("GEOAPIFY_API_KEY", "").strip()
    if not api_key:
        return None
    query = ", ".join(x for x in (address, city, state, zipcode, "USA") if x)
    try:
        response = requests.get(
            GEOAPIFY_GEOCODER,
            params={"text": query, "format": "json", "limit": 1,
                    "filter": "countrycode:us", "bias": "proximity:" + GEOAPIFY_BIAS,
                    "apiKey": api_key},
            headers={"User-Agent": "AtticRadar/1.2 (public sale event mapping)"},
            timeout=timeout,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        if not results:
            return None
        result = results[0]
        props = result.get("properties") or result
        lat, lon = props.get("lat"), props.get("lon")
        rank = props.get("rank") or {}
        confidence = rank.get("confidence")
        # Avoid publishing uncertain city/street-level guesses as exact sale pins.
        if lat is None or lon is None or (confidence is not None and float(confidence) < 0.65):
            return None
        if str(props.get("country_code", "us")).lower() != "us":
            return None
        return {
            "longitude": float(lon), "latitude": float(lat),
            "geocoder": "Geoapify Geocoding API",
            "geocode_precision": str(rank.get("match_type") or props.get("result_type") or "address"),
            "geocode_confidence": float(confidence) if confidence is not None else None,
        }
    except (requests.RequestException, ValueError, TypeError, KeyError):
        # Do not include exception text: request URLs can contain the API key.
        return None


def geocode_public_address(address, city="Frederick", state="MD", zipcode="", timeout=20):
    """Use free Census geocoding first (including GEOID), then Geoapify as a keyed fallback."""
    address = str(address or "").strip()
    if not address:
        return None
    try:
        census = _census_geocode(address, city, state, zipcode, timeout)
        if census:
            return census
    except (requests.RequestException, ValueError, TypeError, KeyError, AttributeError):
        pass
    return _geoapify_geocode(address, city, state, zipcode, min(timeout, 15))


def geocode_neighborhood(neighborhood, city='Frederick', state='MD', zipcode='', timeout=20):
    """Return a center for a named neighborhood feature, never a city-center fallback."""
    neighborhood = str(neighborhood or '').strip()
    if not neighborhood:
        return None
    query = ', '.join(x for x in (neighborhood, city, state, zipcode) if x)
    response = requests.get(
        'https://nominatim.openstreetmap.org/search',
        params={'q': query, 'format': 'jsonv2', 'addressdetails': 1, 'limit': 5},
        headers={'User-Agent': 'AtticRadar/1.1 (neighborhood-level public sale mapping)'},
        timeout=timeout,
    )
    response.raise_for_status()
    try:
        matches = response.json()
    except ValueError:
        return None
    if not isinstance(matches, list):
        return None
    allowed = {'neighbourhood', 'suburb', 'quarter', 'borough', 'residential', 'hamlet'}
    for match in matches:
        if not isinstance(match, dict):
            continue
        address = match.get('address') if isinstance(match.get('address'), dict) else {}
        feature_type = str(match.get('type') or '').lower()
        named = str(address.get('neighbourhood') or address.get('suburb') or address.get('quarter') or '').strip().lower()
        if feature_type in allowed and named:
            try:
                return {'latitude': float(match['lat']), 'longitude': float(match['lon']),
                        'geocoder': 'OpenStreetMap Nominatim', 'geocode_precision': 'neighborhood_centroid',
                        'matched_neighborhood': named}
            except (KeyError, TypeError, ValueError):
                continue
    return None
