"""Address-to-coordinate and Census block-group lookup for public sale addresses."""
import requests

GEOCODER = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"


def geocode_public_address(address, city="Frederick", state="MD", zipcode="", timeout=20):
    """Geocode a publicly advertised full street address; no API key is required."""
    address = str(address or "").strip()
    if not address:
        return None
    query = ", ".join(x for x in (address, city, state, zipcode) if x)
    response = requests.get(
        GEOCODER,
        params={"address": query, "benchmark": "Public_AR_Current",
                "vintage": "Current_Current", "format": "json", "layers": "all"},
        headers={"User-Agent": "AtticRadar/1.1 (public sale event mapping)"},
        timeout=timeout,
    )
    response.raise_for_status()
    matches = response.json().get("result", {}).get("addressMatches", [])
    if not matches:
        return None
    match = matches[0]
    coords = match.get("coordinates") or {}
    geos = match.get("geographies") or {}
    census = (geos.get("Census Blocks") or [{}])[0]
    block = str(census.get("BLOCK", ""))
    state_fips, county_fips, tract = (str(census.get(k, "")) for k in ("STATE", "COUNTY", "TRACT"))
    if coords.get("x") is None or coords.get("y") is None:
        return None
    result = {"longitude": float(coords["x"]), "latitude": float(coords["y"]),
              "geocoder": "U.S. Census Bureau Geocoder", "geocode_precision": "address_range"}
    if all((state_fips, county_fips, tract, block)):
        state_fips, county_fips, tract, block = state_fips.zfill(2), county_fips.zfill(3), tract.zfill(6), block.zfill(4)
        result.update({"state_fips": state_fips, "county_fips": county_fips, "tract": tract,
                       "block_group": block[0], "geoid": state_fips + county_fips + tract + block[0]})
    return result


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
    allowed = {'neighbourhood', 'suburb', 'quarter', 'borough', 'residential', 'hamlet'}
    for match in response.json():
        address = match.get('address') or {}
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