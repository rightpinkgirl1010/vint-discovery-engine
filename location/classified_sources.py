"""Curated local newspaper/classified discovery links for the Frederick region.

These are live, source-restricted search links, not scraped or verified listings.
Each publisher gets four focused search passes. Visitors open the source/search
result and verify availability, location, price, and contact details themselves.
"""
from urllib.parse import quote_plus


SEARCH_PASSES = (
    ("Yard & garage sales", '"yard sale" OR "garage sale"'),
    ("Estate sales & auctions", '"estate sale" OR auction OR "public sale"'),
    ("Antiques & vintage", 'antiques OR collectibles OR vintage OR furniture'),
    ("Household goods & rummage", '"household goods" OR rummage OR "moving sale" OR "for sale"'),
)

SOURCES = (
    {
        "id": "frederick-news-post",
        "name": "Frederick News-Post",
        "url": "https://www.fredericknewspost.com/",
        "search_domain": "fredericknewspost.com",
        "coverage": "Frederick County",
        "note": "Local daily paper. Search indexed classified pages and sale notices; publisher site may restrict automated access.",
    },
    {
        "id": "herald-mail",
        "name": "Herald-Mail Classifieds",
        "url": "https://classifieds.gannettclassifieds.com/marketplace/hag",
        "search_domain": "classifieds.gannettclassifieds.com/marketplace/hag",
        "coverage": "Hagerstown, Washington County and nearby western Maryland",
        "note": "Marketplace categories include Public Sale and Antiques & Collectibles.",
    },
    {
        "id": "carroll-county-times",
        "name": "Carroll County Times",
        "url": "https://www.carrollcountytimes.com/",
        "search_domain": "carrollcountytimes.com",
        "coverage": "Carroll County and the wider Frederick-area search region",
        "note": "Use indexed classified pages and local sale notices; some historical archive content requires its own search interface.",
    },
    {
        "id": "hocomo-freddies",
        "name": "HoCoMo Freddie's Trading Post",
        "url": "https://www.hocomo.com/hocomofreddies",
        "search_domain": "hocomo.com",
        "coverage": "Frederick, Howard, Carroll and Montgomery counties",
        "note": "Regional free-classified publication; check current issue and online classifieds.",
    },
    {
        "id": "catoctin-banner",
        "name": "The Catoctin Banner",
        "url": "https://thecatoctinbanner.com/classifieds/",
        "search_domain": "thecatoctinbanner.com",
        "coverage": "Northern Frederick County and nearby communities",
        "note": "Public classified page includes For Sale and Yard Sales categories.",
    },
)


def collect_classified_searches():
    """Return four focused live-search passes for each local publisher."""
    rows = []
    for source in SOURCES:
        passes = []
        for label, terms in SEARCH_PASSES:
            query = f'site:{source["search_domain"]} ({terms}) (Frederick OR Maryland)'
            passes.append({
                "label": label,
                "query": query,
                "url": "https://www.google.com/search?q=" + quote_plus(query),
            })
        rows.append({**source, "search_rounds": passes, "result_type": "live_search_links"})
    return rows
