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


# Only categories useful to vintage/home-goods discovery. In particular, firearm,
# weapon, hunting, and other unrelated categories are never collected.
_ALLOWED_CATEGORIES = (
    "ANTIQUES", "COLLECTIBLES", "CLOTHING", "FURNITURE", "HOUSEHOLD ITEMS",
    "JEWELRY", "BOOKS & MAGAZINES", "CHILDREN'S CORNER", "HOBBIES",
    "ELECTRONICS & ENTERTAINMENT", "TOOLS & EQUIPMENT", "FIREPLACES & STOVES",
    "SEASONAL HOLIDAY ITEMS", "ARTS & CRAFTS", "BOARD & TABLE GAMES",
    "MISCELLANEOUS", "BICYCLES & ACCESSORIES",
)
_BLOCKED_ITEM = __import__("re").compile(
    r"\\b(?:firearms?|guns?|rifles?|shotguns?|ammunition|knives?|switchblades?|"
    r"tasers?|pepper spray|vapes?|cigarettes?|alcohol|beer|wine|liquor)\\b",
    __import__("re").I,
)
_CONTACT = __import__("re").compile(
    r"\\b(?:call|text|leave (?:a )?message|email)\\b.*$|"
    r"\\b[\\w.+-]+@[\\w.-]+\\.[A-Za-z]{2,}\\b|"
    r"(?<!\\w)(?:\\+?1[ .-]?)?(?:\\(?\\d{3}\\)?[ .-]?)\\d{3}[ .-]\\d{4}(?!\\w)",
    __import__("re").I,
)


def _clean_listing_text(value):
    import re
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = re.sub(r"\\s+", " ", text).strip(" •*-")
    text = _CONTACT.sub("", text).strip(" ,;:-")
    return text[:650]


def parse_hocomo_classifieds(html):
    """Extract public item ads from allowed HoCoMo categories, excluding contacts."""
    from html.parser import HTMLParser
    import hashlib
    import re

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.heading_depth = 0
            self.item_depth = 0
            self.parts = []
            self.items = []
            self.headings = []

        def handle_starttag(self, tag, attrs):
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.heading_depth += 1
                if self.heading_depth == 1:
                    self.parts = []
            elif tag == "li":
                self.item_depth += 1
                if self.item_depth == 1:
                    self.parts = []

        def handle_data(self, data):
            if self.heading_depth or self.item_depth:
                self.parts.append(data)

        def handle_endtag(self, tag):
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self.heading_depth:
                self.heading_depth -= 1
                if self.heading_depth == 0:
                    self.headings.append(" ".join(self.parts))
            elif tag == "li" and self.item_depth:
                self.item_depth -= 1
                if self.item_depth == 0:
                    self.items.append(" ".join(self.parts))

    parser = Parser()
    parser.feed(str(html or ""))
    category = ""
    rows, seen = [], set()
    for raw in parser.items:
        clean = re.sub(r"\\s+", " ", raw).strip()
        # The publisher uses category headings followed by bullet-style item ads.
        # Track headings in source order by parsing the HTML stream below instead.
    # Re-parse events in document order so each ad inherits its preceding category.
    class OrderedParser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.capture = None
            self.depth = 0
            self.parts = []
            self.events = []
        def handle_starttag(self, tag, attrs):
            if self.capture is None and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.capture, self.depth, self.parts = "heading", 1, []
            elif self.capture is None and tag == "li":
                self.capture, self.depth, self.parts = "item", 1, []
            elif self.capture is not None:
                self.depth += 1
        def handle_data(self, data):
            if self.capture is not None:
                self.parts.append(data)
        def handle_endtag(self, tag):
            if self.capture is None:
                return
            self.depth -= 1
            if self.depth <= 0:
                self.events.append((self.capture, " ".join(self.parts)))
                self.capture, self.depth, self.parts = None, 0, []

    ordered = OrderedParser()
    ordered.feed(str(html or ""))
    for kind, raw in ordered.events:
        text = re.sub(r"\\s+", " ", raw).strip()
        if kind == "heading":
            upper = text.upper()
            match = next((name for name in _ALLOWED_CATEGORIES if upper.startswith(name)), None)
            category = match or ""
            continue
        if not category or len(text) < 18 or _BLOCKED_ITEM.search(text):
            continue
        if re.match(r"^(?:wanted|looking to buy|seeking|we buy|cash buyer)\\b", text, re.I):
            continue
        clean = _clean_listing_text(text)
        if len(clean) < 15:
            continue
        key_text = re.sub(r"[^a-z0-9]+", " ", clean.lower()).strip()
        key = hashlib.sha256((category + "|" + key_text).encode("utf-8")).hexdigest()[:20]
        if key in seen:
            continue
        seen.add(key)
        price = re.search(r"\\$\\s?\\d[\\d,]*(?:\\.\\d{2})?", text)
        title = re.split(r"[.!?](?:\\s|$)", clean, maxsplit=1)[0][:100]
        rows.append({
            "id": "hocomo:" + key,
            "title": title or category.title() + " classified ad",
            "description": clean,
            "category": category.title(),
            "price_text": price.group(0) if price else "",
            "source": "HoCoMo Freddie's Trading Post",
            "url": "https://www.hocomo.com/classifieds-hocomo",
            "lead_type": "classified_item",
            "verified_active": False,
            "location_verified": False,
            "contact_details_removed": True,
        })
    return rows[:200]


def collect_hocomo_classifieds():
    """Fetch the publisher's public classified page; fail closed if unavailable."""
    import datetime
    import requests

    url = "https://www.hocomo.com/classifieds-hocomo"
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "AtticRadar/1.0 (public classifieds discovery; https://github.com/rightpinkgirl1010/vint-discovery-engine)"},
            timeout=20,
        )
        response.raise_for_status()
        rows = parse_hocomo_classifieds(response.text)
        checked = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return rows, {
            "name": "HoCoMo Freddie's Trading Post classifieds",
            "status": "ok" if rows else "empty",
            "count": len(rows),
            "checked": checked,
            "message": f"{len(rows)} public item leads parsed from the publisher page. Ad dates and availability are not verified; confirm with the original publisher.",
        }
    except Exception as exc:
        return [], {
            "name": "HoCoMo Freddie's Trading Post classifieds",
            "status": "unavailable",
            "count": 0,
            "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "message": str(exc)[:180],
        }
