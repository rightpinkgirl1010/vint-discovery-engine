"""Aggregate neighborhood context from ACS 5-year block-group estimates.

No person-level records are requested or produced. ACS estimates and margins
of error are retained together; these are contextual statistics, not evidence
about any particular household or its possessions.
"""
import math
import os
import requests

ACS_YEAR = 2024
ACS_URL = f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5"

OLDER_OWNER = [f"B25007_{n:03d}E" for n in range(7, 12)]
OLDER_RENTER = [f"B25007_{n:03d}E" for n in range(17, 22)]
OLDER_OWNER_MOE = [f"B25007_{n:03d}M" for n in range(7, 12)]
OLDER_RENTER_MOE = [f"B25007_{n:03d}M" for n in range(17, 22)]
VARIABLES = [
    "NAME", "B25007_001E", "B25007_001M", "B25007_002E", "B25007_002M",
    "B25007_012E", "B25007_012M", *OLDER_OWNER, *OLDER_RENTER,
    *OLDER_OWNER_MOE, *OLDER_RENTER_MOE,
    "B25035_001E", "B25035_001M", "B19013_001E", "B19013_001M",
    "B25077_001E", "B25077_001M",
]


def _number(value):
    try:
        number = int(value)
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def _sum_valid(values):
    parsed = [_number(value) for value in values]
    return sum(parsed) if all(value is not None for value in parsed) else None


def _combined_moe(values):
    parsed = [_number(value) for value in values]
    if any(value is None for value in parsed):
        return None
    return round(math.sqrt(sum(value * value for value in parsed)))


def fetch_block_group_context(geography, api_key=None, timeout=30):
    """Fetch one block group's aggregate ACS profile; no key is required for low-volume public requests."""
    required = ("state", "county", "tract", "block_group")
    if not isinstance(geography, dict) or not all(str(geography.get(k, "")).strip() for k in required):
        raise ValueError("A complete Census block-group geography is required.")
    api_key = (api_key or os.getenv("CENSUS_API_KEY", "")).strip()
    if not api_key:
        raise RuntimeError("CENSUS_API_KEY is required for ACS data queries. The Census Geocoder remains keyless.")
    params = {
        "key": api_key,
        "get": ",".join(VARIABLES),
        "for": f"block group:{str(geography['block_group']).zfill(1)}",
        "in": f"state:{str(geography['state']).zfill(2)} county:{str(geography['county']).zfill(3)} tract:{str(geography['tract']).zfill(6)}",
    }
    response = requests.get(ACS_URL, params=params, timeout=timeout)
    response.raise_for_status()
    rows = response.json()
    if len(rows) < 2:
        raise ValueError("The Census API returned no block-group estimate.")
    header, values = rows[0], dict(zip(rows[0], rows[1]))
    older = _sum_valid([values.get(v) for v in OLDER_OWNER + OLDER_RENTER])
    older_moe = _combined_moe([values.get(v) for v in OLDER_OWNER_MOE + OLDER_RENTER_MOE])
    occupied = _number(values.get("B25007_001E"))
    owner = _number(values.get("B25007_002E"))
    renter = _number(values.get("B25007_012E"))
    return {
        "geoid": str(geography.get("geoid") or ""),
        "geography_name": values.get("NAME", ""),
        "source": "U.S. Census Bureau, 2024 ACS 5-year estimates",
        "table": "B25007, B25035, B19013, B25077",
        "householders_55_plus_estimate": older,
        "householders_55_plus_margin_of_error": older_moe,
        "householders_55_plus_share": round(older / occupied, 4) if older is not None and occupied else None,
        "occupied_households_estimate": occupied,
        "owner_occupied_estimate": owner,
        "renter_occupied_estimate": renter,
        "owner_occupied_share": round(owner / occupied, 4) if owner is not None and occupied else None,
        "median_year_structure_built": _number(values.get("B25035_001E")),
        "median_year_structure_built_margin_of_error": _number(values.get("B25035_001M")),
        "median_household_income": _number(values.get("B19013_001E")),
        "median_household_income_margin_of_error": _number(values.get("B19013_001M")),
        "median_owner_occupied_home_value": _number(values.get("B25077_001E")),
        "median_owner_occupied_home_value_margin_of_error": _number(values.get("B25077_001M")),
        "interpretation": "Area-level context only; not a profile of any individual household and not evidence of the age or value of items for sale.",
    }
