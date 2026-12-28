"""Honest marketplace capabilities and supported search-link construction."""
from urllib.parse import quote_plus

MARKETPLACES = ("eBay", "Etsy", "Ruby Lane", "Chairish", "1stDibs", "Depop", "Mercari", "Vinted")
CATALOG = {
    "eBay": {"search":"https://www.ebay.com/sch/i.html?_nkw={q}", "automatic":True, "credentials":False, "method":"Authorized rendered search-page collector (Playwright)", "fallback":"search_link", "blocker":"The collector stops on access challenges and preserves the last successful snapshot."},
    "Etsy": {"search":"https://www.etsy.com/search?q={q}", "automatic":False, "credentials":True, "method":"Official Open API available to approved applications", "fallback":"search_link", "blocker":"Etsy API credentials and cross-marketplace aggregation approval are not confirmed."},
    "Ruby Lane": {"search":"https://www.rubylane.com/search?search={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No permitted public product feed or API is confirmed."},
    "Chairish": {"search":"https://www.chairish.com/search?q={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No authorized feed or partnership access is confirmed."},
    "1stDibs": {"search":"https://www.1stdibs.com/search/?q={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No authorized integration or public feed is confirmed."},
    "Depop": {"search":"https://www.depop.com/search/?q={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No authorized public API or feed is confirmed."},
    "Mercari": {"search":"https://www.mercari.com/search/?keyword={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No authorized public API or feed is confirmed."},
    "Vinted": {"search":"https://www.vinted.com/catalog?search_text={q}", "automatic":False, "credentials":False, "method":"Search link and manual URL import", "fallback":"search_link", "blocker":"No authorized public API or feed is confirmed."},
}

def search_url(marketplace, query):
    spec = CATALOG.get(marketplace)
    if not spec:
        return None
    return spec["search"].format(q=quote_plus(str(query).strip()))

def get_capabilities(marketplace):
    spec = CATALOG[marketplace]
    return {
        "marketplace": marketplace,
        "searchAvailable": True,
        "automaticCollectionAvailable": bool(spec["automatic"]),
        "manualImportAvailable": True,
        "authenticationRequired": bool(spec["credentials"]),
        "lastSuccessfulCollection": None,
        "status": "automatic_collection" if spec["automatic"] and not spec["credentials"] else ("credentials_required" if spec["automatic"] else "search_link_only"),
        "fallback": spec["fallback"],
    }
