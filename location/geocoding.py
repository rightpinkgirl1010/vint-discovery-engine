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
              "matched_address": match.get("matchedAddress", ""),
              "geocoder": "U.S. Census Bureau Geocoder", "geocode_precision": "address_range"}
    if all((state_fips, county_fips, tract, block)):
        state_fips, county_fips, tract, block = state_fips.zfill(2), county_fips.zfill(3), tract.zfill(6), block.zfill(4)
        result.update({"state_fips": state_fips, "county_fips": county_fips, "tract": tract,
                       "block_group": block[0], "geoid": state_fips + county_fips + tract + block[0]})
    return result
