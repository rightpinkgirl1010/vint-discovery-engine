"""Curated local newspaper/classified discovery for the Frederick region."""
import datetime
import hashlib
import re
from html.parser import HTMLParser
from urllib.parse import quote_plus

import requests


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
        "region_query": "(Frederick OR \"Frederick County\" OR Thurmont OR Emmitsburg)",
        "note": "Local daily paper. Search indexed classified pages and sale notices; publisher site may restrict automated access.",
    },
    {
        "id": "herald-mail",
        "name": "Herald-Mail Classifieds",
        "url": "https://classifieds.gannettclassifieds.com/marketplace/hag",
        "search_domain": "classifieds.gannettclassifieds.com/marketplace/hag",
        "coverage": "Hagerstown, Washington County and nearby western Maryland",
        "region_query": "(Hagerstown OR \"Washington County\" OR Smithsburg OR Boonsboro)",
        "note": "Marketplace categories include Public Sale and Antiques & Collectibles.",
    },
    {
        "id": "carroll-county-times",
        "name": "Carroll County Times",
        "url": "https://www.carrollcountytimes.com/",
        "search_domain": "carrollcountytimes.com",
        "coverage": "Carroll County and the wider Frederick-area search region",
        "region_query": "(\"Carroll County\" OR Westminster OR Taneytown OR Manchester)",
        "note": "Use indexed classified pages and local sale notices; some historical archive content requires its own search interface.",
    },
    {
        "id": "hocomo-freddies",
        "name": "HoCoMo Freddie's Trading Post",
        "url": "https://www.hocomo.com/classifieds-hocomo",
        "search_domain": "hocomo.com",
        "coverage": "Frederick, Howard, Carroll and Montgomery counties",
        "region_query": "(Frederick OR Howard OR Carroll OR Montgomery OR \"Mt. Airy\" OR Sykesville)",
        "note": "Public classified page has item-by-item categories including antiques, collectibles, clothing, furniture and household goods.",
    },
    {
        "id": "catoctin-banner",
        "name": "The Catoctin Banner",
        "url": "https://thecatoctinbanner.com/classifieds/",
        "search_domain": "thecatoctinbanner.com",
        "coverage": "Northern Frederick County and nearby communities",
        "region_query": "(Thurmont OR Emmitsburg OR Cascade OR Sabillasville OR \"Frederick County\")",
        "note": "Public classified page includes For Sale and Yard Sales categories.",
    },
)


def collect_classified_searches():
    """Return four focused live-search passes for each local publisher."""
    rows = []
    for source in SOURCES:
        passes = []
        for label, terms in SEARCH_PASSES:
            query = f'site:{source["search_domain"]} ({terms}) {source["region_query"]}'
            passes.append({
                "label": label,
                "query": query,
                "url": "https://www.google.com/search?q=" + quote_plus(query),
            })
        rows.append({**source, "search_rounds": passes, "result_type": "live_search_links"})
    return rows


# Collect only item categories relevant to vintage and household-goods discovery.
# Weapon/firearm categories and unrelated regulated goods are deliberately omitted.
_ALLOWED_CATEGORIES = (
    "ANTIQUES", "COLLECTIBLES", "CLOTHING", "FURNITURE", "HOUSEHOLD ITEMS",
    "JEWELRY", "BOOKS & MAGAZINES", "CHILDREN'S CORNER", "HOBBIES",
    "ELECTRONICS & ENTERTAINMENT", "TOOLS & EQUIPMENT", "FIREPLACES & STOVES",
    "SEASONAL HOLIDAY ITEMS", "ARTS & CRAFTS", "BOARD & TABLE GAMES",
    "MISCELLANEOUS", "BICYCLES & ACCESSORIES",
)
_BLOCKED_ITEM = re.compile(
    r"\b(?:firearms?|guns?|rifles?|shotguns?|ammunition|knives?|switchblades?|"
    r"tasers?|pepper spray|vapes?|cigarettes?|alcohol|beer|wine|liquor)\b",
    re.I,
)
_CONTACT = re.compile(
    r"\b(?:call|text|leave (?:a )?message|email)\b.*$|"
    r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|"
    r"(?<!\w)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\w)",
    re.I,
)
_EXCLUDED_ITEM = re.compile(r"\bsean\b|\bakademiks\b", re.I)
_STREET_ADDRESS = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9.' -]{2,45}\s+"
    r"(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Court|Ct|Boulevard|Blvd|Pike|Highway|Hwy)\b",
    re.I,
)


def _clean_listing_text(value):
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip(" •*-")
    text = _CONTACT.sub("", text)\n    text = _STREET_ADDRESS.sub("[street address omitted]", text)\n    return text.strip(" ,;:-")[:650]


class _OrderedClassifiedParser(HTMLParser):
    """Capture category headings and list items in document order."""
    _VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
                  "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self, item_tags=("li",)):
        super().__init__(convert_charrefs=True)
        self.item_tags = set(item_tags)
        self.capture = None
        self.stack = []
        self.parts = []
        self.events = []

    def handle_starttag(self, tag, attrs):
        if self.capture is None and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.capture, self.stack, self.parts = "heading", [tag], []
        elif self.capture is None and tag in self.item_tags:
            self.capture, self.stack, self.parts = "item", [tag], []
        elif self.capture is not None and tag not in self._VOID_TAGS:
            self.stack.append(tag)

    def handle_data(self, data):
        if self.capture is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.capture is None or tag not in self.stack:
            return
        index = len(self.stack) - 1 - self.stack[::-1].index(tag)
        del self.stack[index:]
        if not self.stack:
            self.events.append((self.capture, " ".join(self.parts)))
            self.capture, self.stack, self.parts = None, [], []


def parse_hocomo_classifieds(html):
    """Extract public item ads from allowed HoCoMo categories, excluding contacts."""
    parser = _OrderedClassifiedParser(item_tags=("li",))
    parser.feed(str(html or ""))
    category = ""
    rows, seen = [], set()
    for kind, raw in parser.events:
        text = re.sub(r"\s+", " ", raw).strip()
        if kind == "heading":
            upper = text.upper()
            category = next((name for name in _ALLOWED_CATEGORIES if upper.startswith(name)), "")
            continue
        if not category or len(text) < 18 or _BLOCKED_ITEM.search(text) or _EXCLUDED_ITEM.search(text):
            continue
        if re.match(r"^(?:wanted|looking to buy|seeking|we buy|cash buyer)\b", text, re.I):
            continue
        clean = _clean_listing_text(text)
        if len(clean) < 15:
            continue
        key_text = re.sub(r"[^a-z0-9]+", " ", clean.lower()).strip()
        key = hashlib.sha256((category + "|" + key_text).encode("utf-8")).hexdigest()[:20]
        if key in seen:
            continue
        seen.add(key)
        price = re.search(r"\$\s?\d+(?:,\d{3})*(?:\.\d{2})?", text)
        title = re.split(r"[.!?](?:\s|$)", clean, maxsplit=1)[0][:100]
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
        for row in rows:
            row["source_checked"] = checked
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


def parse_catoctin_classifieds(html):
    """Extract only For Sale and Yard Sale ads from the public Catoctin page."""
    parser = _OrderedClassifiedParser(item_tags=("p", "li"))
    parser.feed(str(html or ""))
    category = ""
    rows, seen = [], set()
    for kind, raw in parser.events:
        text = re.sub(r"\s+", " ", raw).strip()
        if kind == "heading":
            upper = text.upper()
            category = "YARD SALE" if upper.startswith(("YARD SALE", "YARD SALES")) else (
                "FOR SALE" if upper.startswith("FOR SALE") else ""
            )
            continue
        if not category or len(text) < 18 or _BLOCKED_ITEM.search(text) or _EXCLUDED_ITEM.search(text):
            continue
        if re.match(r"^(?:wanted|looking to buy|seeking|we buy|cash buyer)\b", text, re.I):
            continue
        clean = _clean_listing_text(text)
        if len(clean) < 15:
            continue
        key_text = re.sub(r"[^a-z0-9]+", " ", clean.lower()).strip()
        key = hashlib.sha256((category + "|" + key_text).encode("utf-8")).hexdigest()[:20]
        if key in seen:
            continue
        seen.add(key)
        price = re.search(r"\$\s?\d+(?:,\d{3})*(?:\.\d{2})?", text)
        title = re.split(r"[.!?](?:\s|$)", clean, maxsplit=1)[0][:100]
        rows.append({
            "id": "catoctin:" + key,
            "title": title or category.title() + " classified ad",
            "description": clean,
            "category": category.title(),
            "price_text": price.group(0) if price else "",
            "source": "The Catoctin Banner",
            "url": "https://thecatoctinbanner.com/classifieds/",
            "lead_type": "classified_item",
            "verified_active": False,
            "location_verified": False,
            "contact_details_removed": True,
        })
    return rows[:100]


def collect_catoctin_classifieds():
    """Fetch the publisher's public classifieds page; fail closed if unavailable."""
    url = "https://thecatoctinbanner.com/classifieds/"
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "AtticRadar/1.0 (public classifieds discovery; https://github.com/rightpinkgirl1010/vint-discovery-engine)"},
            timeout=20,
        )
        response.raise_for_status()
        rows = parse_catoctin_classifieds(response.text)
        checked = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for row in rows:
            row["source_checked"] = checked
        return rows, {
            "name": "The Catoctin Banner classifieds",
            "status": "ok" if rows else "empty",
            "count": len(rows),
            "checked": checked,
            "message": f"{len(rows)} public For Sale/Yard Sale leads parsed from the publisher page. Ad dates and availability are not verified.",
        }
    except Exception as exc:
        return [], {
            "name": "The Catoctin Banner classifieds",
            "status": "unavailable",
            "count": 0,
            "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "message": str(exc)[:180],
        }
