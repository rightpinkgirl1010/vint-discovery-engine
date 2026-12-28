"""Address-to-coordinate and Census block-group lookup.

The exact address is used only for the geocoder request. Callers should persist
only the returned coordinates and Census GEOID, never a resident identity.
"""
import requests

GEOCODER = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"


def geocode_public_address(address, city="Frederick", state="MD", timeout=20):
    """Return public address coordinates and Census geography, or None."""
    address = str(address or "").strip()
    if not address:
        return None
    response = requests.get(
        GEOCODER,
        params={
            "address": ", ".join(x for x in (address, city, state) if x),
            "benchmark": "Public_AR_Current",
            "vintage": "Current_Current",
            "format": "json",
        },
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
    state_fips = str(census.get("STATE", ""))
    county_fips = str(census.get("COUNTY", ""))
    tract = str(census.get("TRACT", ""))
    if not all((coords.get("x"), coords.get("y"), state_fips, county_fips, tract, block)):
        return None
    return {
        "longitude": float(coords["x"]),
        "latitude": float(coords["y"]),
        "state": state_fips.zfill(2),
        "county": county_fips.zfill(3),
        "tract": tract.zfill(6),
        "block_group": block[0],
        "geoid": state_fips.zfill(2) + county_fips.zfill(3) + tract.zfill(6) + block[0],
        "matched_address": match.get("matchedAddress", ""),
    }
