"""Aggregate neighborhood context from ACS 5-year block-group estimates.

All household income, owner-occupied home value, structure age, and householder
age context is reported as published ranges/bands, never as a neighborhood
median. Counts and margins of error remain paired. These are contextual area
statistics, not evidence about any individual household or its possessions.
"""
import math
import os
import requests

ACS_YEAR = 2024
ACS_URL = f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5"

# B25007: age of householder by tenure. Five 55+ bands are retained separately.
AGE_BANDS = [
    ("55_to_59", "55–59"),
    ("60_to_64", "60–64"),
    ("65_to_74", "65–74"),
    ("75_to_84", "75–84"),
    ("85_plus", "85+"),
]
AGE_OWNER_EST = [f"B25007_{n:03d}E" for n in range(7, 12)]
AGE_RENTER_EST = [f"B25007_{n:03d}E" for n in range(17, 22)]
AGE_OWNER_MOE = [f"B25007_{n:03d}M" for n in range(7, 12)]
AGE_RENTER_MOE = [f"B25007_{n:03d}M" for n in range(17, 22)]

# B25034: year structure built. The Census publishes these ten ranges.
STRUCTURE_BANDS = [
    ("2020_or_later", "2020 or later", 2),
    ("2010_to_2019", "2010–2019", 3),
    ("2000_to_2009", "2000–2009", 4),
    ("1990_to_1999", "1990–1999", 5),
    ("1980_to_1989", "1980–1989", 6),
    ("1970_to_1979", "1970–1979", 7),
    ("1960_to_1969", "1960–1969", 8),
    ("1950_to_1959", "1950–1959", 9),
    ("1940_to_1949", "1940–1949", 10),
    ("1939_or_earlier", "1939 or earlier", 11),
]

# B19001: household income ranges in 2024 inflation-adjusted dollars.
INCOME_BANDS = [
    ("under_10000", "Under $10,000", 2),
    ("10000_to_14999", "$10,000–$14,999", 3),
    ("15000_to_19999", "$15,000–$19,999", 4),
    ("20000_to_24999", "$20,000–$24,999", 5),
    ("25000_to_29999", "$25,000–$29,999", 6),
    ("30000_to_34999", "$30,000–$34,999", 7),
    ("35000_to_39999", "$35,000–$39,999", 8),
    ("40000_to_44999", "$40,000–$44,999", 9),
    ("45000_to_49999", "$45,000–$49,999", 10),
    ("50000_to_59999", "$50,000–$59,999", 11),
    ("60000_to_74999", "$60,000–$74,999", 12),
    ("75000_to_99999", "$75,000–$99,999", 13),
    ("100000_to_124999", "$100,000–$124,999", 14),
    ("125000_to_149999", "$125,000–$149,999", 15),
    ("150000_to_199999", "$150,000–$199,999", 16),
    ("200000_plus", "$200,000 or more", 17),
]

# B25075: owner-occupied home value ranges.
HOME_VALUE_BANDS = [
    ("under_10000", "Under $10,000", 2),
    ("10000_to_14999", "$10,000–$14,999", 3),
    ("15000_to_19999", "$15,000–$19,999", 4),
    ("20000_to_24999", "$20,000–$24,999", 5),
    ("25000_to_29999", "$25,000–$29,999", 6),
    ("30000_to_34999", "$30,000–$34,999", 7),
    ("35000_to_39999", "$35,000–$39,999", 8),
    ("40000_to_49999", "$40,000–$49,999", 9),
    ("50000_to_59999", "$50,000–$59,999", 10),
    ("60000_to_69999", "$60,000–$69,999", 11),
    ("70000_to_79999", "$70,000–$79,999", 12),
    ("80000_to_89999", "$80,000–$89,999", 13),
    ("90000_to_99999", "$90,000–$99,999", 14),
    ("100000_to_124999", "$100,000–$124,999", 15),
    ("125000_to_149999", "$125,000–$149,999", 16),
    ("150000_to_174999", "$150,000–$174,999", 17),
    ("175000_to_199999", "$175,000–$199,999", 18),
    ("200000_to_249999", "$200,000–$249,999", 19),
    ("250000_to_299999", "$250,000–$299,999", 20),
    ("300000_to_399999", "$300,000–$399,999", 21),
    ("400000_to_499999", "$400,000–$499,999", 22),
    ("500000_to_749999", "$500,000–$749,999", 23),
    ("750000_to_999999", "$750,000–$999,999", 24),
    ("1000000_to_1499999", "$1,000,000–$1,499,999", 25),
    ("1500000_to_1999999", "$1,500,000–$1,999,999", 26),
    ("2000000_plus", "$2,000,000 or more", 27),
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


def _band_rows(values, bands, table, *, include_moe=True):
    rows = {}
    for key, label, number in bands:
        estimate = _number(values.get(f"{table}_{number:03d}E"))
        row = {"label": label, "estimate": estimate}
        if include_moe:
            row["margin_of_error"] = _number(values.get(f"{table}_{number:03d}M"))
        rows[key] = row
    return rows


def fetch_block_group_context(geography, api_key=None, timeout=30):
    """Fetch one block group's aggregate ACS profile; requires CENSUS_API_KEY."""
    required = ("state", "county", "tract", "block_group")
    if not isinstance(geography, dict) or not all(str(geography.get(k, "")).strip() for k in required):
        raise ValueError("A complete Census block-group geography is required.")
    api_key = (api_key or os.getenv("CENSUS_API_KEY", "")).strip()
    if not api_key:
        raise RuntimeError("CENSUS_API_KEY is required for ACS data queries. The Census Geocoder remains keyless.")

    variables = [
        "NAME", "B25007_001E", "B25007_001M", "B25007_002E", "B25007_002M",
        "B25007_012E", "B25007_012M",
        *AGE_OWNER_EST, *AGE_RENTER_EST, *AGE_OWNER_MOE, *AGE_RENTER_MOE,
        *[f"B25034_{n:03d}{suffix}" for _, _, n in STRUCTURE_BANDS for suffix in ("E", "M")],
        *[f"B19001_{n:03d}{suffix}" for _, _, n in INCOME_BANDS for suffix in ("E", "M")],
        *[f"B25075_{n:03d}{suffix}" for _, _, n in HOME_VALUE_BANDS for suffix in ("E", "M")],
    ]
    params = {
        "key": api_key,
        "get": ",".join(variables),
        "for": f"block group:{str(geography['block_group']).zfill(1)}",
        "in": f"state:{str(geography['state']).zfill(2)} county:{str(geography['county']).zfill(3)} tract:{str(geography['tract']).zfill(6)}",
    }
    response = requests.get(ACS_URL, params=params, timeout=timeout)
    response.raise_for_status()
    rows = response.json()
    if len(rows) < 2:
        raise ValueError("The Census API returned no block-group estimate.")
    _, values = rows[0], dict(zip(rows[0], rows[1]))

    occupied = _number(values.get("B25007_001E"))
    owner = _number(values.get("B25007_002E"))
    renter = _number(values.get("B25007_012E"))
    age_bands = {}
    for (key, label), owner_e, renter_e, owner_m, renter_m in zip(
        AGE_BANDS, AGE_OWNER_EST, AGE_RENTER_EST, AGE_OWNER_MOE, AGE_RENTER_MOE
    ):
        age_bands[key] = {
            "label": label,
            "owner_occupied_estimate": _number(values.get(owner_e)),
            "owner_occupied_margin_of_error": _number(values.get(owner_m)),
            "renter_occupied_estimate": _number(values.get(renter_e)),
            "renter_occupied_margin_of_error": _number(values.get(renter_m)),
        }

    return {
        "geoid": str(geography.get("geoid") or ""),
        "geography_name": values.get("NAME", ""),
        "source": "U.S. Census Bureau, 2024 ACS 5-year estimates",
        "tables": ["B25007", "B25034", "B19001", "B25075"],
        "householder_age_55_plus_ranges": age_bands,
        "occupied_households_estimate": occupied,
        "owner_occupied_estimate": owner,
        "renter_occupied_estimate": renter,
        "owner_occupied_share": round(owner / occupied, 4) if owner is not None and occupied else None,
        "structure_year_built_ranges": _band_rows(values, STRUCTURE_BANDS, "B25034"),
        "household_income_ranges_2024_dollars": _band_rows(values, INCOME_BANDS, "B19001"),
        "owner_occupied_home_value_ranges": _band_rows(values, HOME_VALUE_BANDS, "B25075"),
        "interpretation": "Aggregate area-level ranges only; not a profile of any individual household and not evidence of the age, possessions, or value of items for sale.",
    }
