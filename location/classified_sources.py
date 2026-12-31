"""Frederick-area classified discovery.

The module polls only two publisher pages that expose public classified text:
HoCoMo's category index and The Catoctin Banner's public classifieds page.
Other publishers receive four targeted, date-bounded search links. No private
APIs, login bypass, CAPTCHA bypass, or anti-bot evasion is used.

Classified advertisements are leads, not confirmed sale events. Their posting
or collection date is never treated as an event date. No map coordinates are
invented, and personal phone/email contact details are stripped from snapshots.
"""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import quote_plus, urlsplit
from urllib.robotparser import RobotFileParser
import hashlib
import re
import time

import requests

USER_AGENT = "AtticRadar/1.0 (public classified discovery; https://github.com/rightpinkgirl1010/vint-discovery-engine)"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
TIMEOUT = 18
MAX_PAGE_BYTES = 4_000_000
MAX_LEADS_PER_SOURCE = 400

SOURCES = (
    {
        "id": "frederick-news-post",
        "name": "Frederick News-Post",
        "url": "https://www.fredericknewspost.com/",
        "search_domain": "fredericknewspost.com",
        "coverage": "Frederick County",
        "poll_url": None,
    },
    {
        "id": "herald-mail",
        "name": "Herald-Mail Classifieds",
        "url": "https://classifieds.gannettclassifieds.com/marketplace/hag",
        "search_domain": "classifieds.gannettclassifieds.com/marketplace/hag",
        "coverage": "Hagerstown, Washington County and western Maryland",
        "poll_url": None,
    },
    {
        "id": "carroll-county-times",
        "name": "Carroll County Times",
        "url": "https://www.carrollcountytimes.com/",
        "search_domain": "carrollcountytimes.com",
        "coverage": "Carroll County and the wider Frederick-area search region",
        "poll_url": None,
    },
    {
        "id": "hocomo-freddies",
        "name": "HoCoMo Freddie's Trading Post",
        "url": "https://www.hocomo.com/classifieds-hocomo",
        "search_domain": "hocomo.com",
        "coverage": "Frederick, Howard, Carroll and Montgomery counties",
        "poll_url": "https://www.hocomo.com/classifieds-hocomo",
    },
    {
        "id": "catoctin-banner",
        "name": "The Catoctin Banner",
        "url": "https://thecatoctinbanner.com/classifieds/",
        "search_domain": "thecatoctinbanner.com",
        "coverage": "Northern Frederick County and nearby communities",
        "poll_url": "https://thecatoctinbanner.com/classifieds/",
        "archive_url": "https://thecatoctinbanner.com/2026-back-issues/",
        "archive_label": "Open all 2026 monthly back issues",
    },
)

# Four separate passes per publisher: upcoming, last complete year, sale events,
# and vintage/household inventory. Date filters are explicit and regenerated
# at collection time rather than being frozen to a particular calendar year.
SEARCH_PASSES = (
    ("Upcoming 90 days", "upcoming"),
    ("Past 365 days (published/indexed)", "past_year"),
    ("Yard, garage, estate sales & auctions", "sale_events"),
    ("Antiques, vintage, furniture & household", "vintage_goods"),
)

CATEGORY_ALIASES = {
    "ANTIQUES": "Antiques",
    "APPLIANCES": "Appliances",
    "ARTS & CRAFTS": "Arts & crafts",
    "ATHLETIC & EXERCISE EQUIPMENT": "Athletic & exercise equipment",
    "BICYCLES & ACCESSORIES": "Bicycles & accessories",
    "BOARD & TABLE GAMES": "Board & table games",
    "BOOKS & MAGAZINES": "Books & magazines",
    "CHILDREN'S CORNER": "Children's corner",
    "COLLECTIBLES": "Collectibles",
    "CLOTHING": "Clothing",
    "FURNITURE": "Furniture",
    "HOUSEHOLD ITEMS": "Household items",
    "MOVING, GARAGE & YARD SALES": "Moving, garage & yard sales",
    "MOVING GARAGE YARD SALES": "Moving, garage & yard sales",
    "JEWELRY": "Jewelry",
    "ELECTRONICS & ENTERTAINMENT": "Electronics & entertainment",
    "FARM & GARDEN": "Farm & garden",
    "FIREPLACES & STOVES": "Fireplaces & stoves",
    "HOBBIES": "Hobbies",
    "MUSICAL INSTRUMENTS": "Musical instruments",
    "POOL & PATIO": "Pool & patio",
    "SEASONAL HOLIDAY ITEMS": "Seasonal holiday items",
    "TOOLS & EQUIPMENT": "Tools & equipment",
    "MISCELLANEOUS": "Miscellaneous",
    "FOR SALE": "For sale",
    "YARD SALES": "Yard sales",
    "YARD SALE": "Yard sales",
    "WANTED": "Wanted",
}
KEEP_CATEGORIES = {
    "Antiques", "Appliances", "Arts & crafts", "Athletic & exercise equipment",
    "Bicycles & accessories", "Board & table games", "Books & magazines",
    "Children's corner", "Collectibles", "Clothing", "Furniture", "Household items",
    "Moving, garage & yard sales", "Jewelry", "Electronics & entertainment",
    "Farm & garden", "Fireplaces & stoves", "Hobbies", "Musical instruments",
    "Pool & patio", "Seasonal holiday items", "Tools & equipment", "Miscellaneous",
    "For sale", "Yard sales",
}
PHONE_RE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\w)")
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
EXCLUDE_AD_RE = re.compile(r"\b(firearms?|rifles?|pistols?|handguns?|ammunition|ammo|crossbows?|knives|swords?|tasers?|pepper spray)\b", re.I)
SPACE_RE = re.compile(r"\s+")


class _VisibleText(HTMLParser):
    """Small stdlib-only HTML text extractor; does not execute page scripts."""
    BLOCKS = {"p", "li", "br", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip_depth += 1
        if not self.skip_depth and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self):
        return "\n".join(
            line.strip() for line in "".join(self.parts).splitlines() if line.strip()
        )


def _robots_allows(url):
    """Fail closed on robots/network errors; 4xx means no robots policy exists."""
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    parser = RobotFileParser()
    parser.set_url(robots_url)
    try:
        response = requests.get(robots_url, headers=HEADERS, timeout=TIMEOUT)
        if response.status_code in (404, 410):
            return True
        response.raise_for_status()
        parser.parse(response.text.splitlines())
        return parser.can_fetch(USER_AGENT, url)
    except requests.RequestException:
        return False


def _fetch_html(url):
    if not _robots_allows(url):
        raise PermissionError("Publisher robots policy disallows this fetch or could not be checked.")
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True)
    response.raise_for_status()
    chunks, total = [], 0
    for chunk in response.iter_content(65536):
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_PAGE_BYTES:
            raise ValueError("Publisher page exceeded the 4 MB collection limit.")
        chunks.append(chunk)
    return b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")


def _clean_ad(text):
    text = PHONE_RE.sub("[contact details omitted]", text)
    text = EMAIL_RE.sub("[contact details omitted]", text)
    text = SPACE_RE.sub(" ", text).strip(" -*•|")
    return text[:520].strip()


def _category(line):
    normalized = re.sub(r"\s+", " ", line).strip(" :#*-").upper()
    normalized = re.sub(r"\s+-\s+(?:SEE .+|PREPAYMENT NOTICE.*|PREPAID CATEGORY.*)$", "", normalized)
    return CATEGORY_ALIASES.get(normalized)


def parse_classified_page(html_text, source, page_url, observed_at=None):
    """Extract sale-relevant public classified ads without making sale-date claims."""
    parser = _VisibleText()
    parser.feed(html_text or "")
    lines = parser.text().splitlines()
    observed_at = observed_at or datetime.now(timezone.utc).isoformat()
    active_category = ""
    rows, seen = [], set()
    for raw in lines:
        line = SPACE_RE.sub(" ", raw).strip()
        if not line:
            continue
        possible = _category(line)
        if possible:
            active_category = possible
            continue
        if len(line) < 24:
            continue
        if active_category not in KEEP_CATEGORIES:
            continue
        if EXCLUDE_AD_RE.search(line):
            continue
        cleaned = _clean_ad(line)
        if len(cleaned) < 24 or cleaned.casefold().startswith(("click on a category", "to place a classified")):
            continue
        digest = hashlib.sha256((source["id"] + "|" + active_category + "|" + cleaned.casefold()).encode("utf-8")).hexdigest()[:20]
        if digest in seen:
            continue
        seen.add(digest)
        rows.append({
            "id": "classified:" + source["id"] + ":" + digest,
            "title": f"{active_category}: {cleaned[:105]}",
            "description": cleaned,
            "category": active_category,
            "source": source["name"],
            "source_url": page_url,
            "url": page_url,
            "observed_at": observed_at,
            "publication_date": None,
            "sale_date": None,
            "event_date": None,
            "event_type": "classified_lead",
            "discovery_type": "publisher_classified",
            "historical": False,
            "sale_date_verified": False,
            "map_eligible": False,
        })
        if len(rows) >= MAX_LEADS_PER_SOURCE:
            break
    return rows


def build_search_rounds(source, today=None):
    today = today or date.today()
    tomorrow = today + timedelta(days=1)
    upcoming_end = today + timedelta(days=90)
    past_start = today - timedelta(days=365)
    month_window = " OR ".join(
        date(today.year + (today.month - 1 + offset) // 12,
             (today.month - 1 + offset) % 12 + 1, 1).strftime("%B %Y")
        for offset in range(3)
    )
    query_sets = (
        f'(estate sale OR yard sale OR garage sale OR auction) ("{today.year}" OR {month_window}) after:{today.isoformat()} before:{upcoming_end.isoformat()}',
        f'(estate sale OR yard sale OR garage sale OR auction OR "public sale") after:{past_start.isoformat()} before:{tomorrow.isoformat()}',
        '(yard sale OR garage sale OR estate sale OR moving sale OR auction OR "public sale")',
        '(antiques OR vintage OR collectibles OR furniture OR "household goods" OR clothing)',
    )
    rounds = []
    for (label, _), terms in zip(SEARCH_PASSES, query_sets):
        query = f'site:{source["search_domain"]} {terms} (Frederick OR Maryland)'
        rounds.append({
            "label": label,
            "query": query,
            "url": "https://www.google.com/search?q=" + quote_plus(query),
        })
    return rounds


def collect_classified_sources(today=None):
    """Poll permitted publisher pages and return manual searches for all five papers."""
    checked = datetime.now(timezone.utc).isoformat()
    sources, leads, errors = [], [], []
    for source in SOURCES:
        item = {
            **source,
            "search_rounds": build_search_rounds(source, today=today),
            "poll_status": "search_links_only",
            "lead_count": 0,
            "checked": checked,
        }
        if source.get("poll_url"):
            try:
                page = _fetch_html(source["poll_url"])
                found = parse_classified_page(page, source, source["poll_url"], checked)
                leads.extend(found)
                item["poll_status"] = "ok" if found else "ok_no_matching_ads"
                item["lead_count"] = len(found)
            except Exception as exc:
                item["poll_status"] = "blocked_or_unavailable"
                item["poll_message"] = str(exc)[:180]
                errors.append(f'{source["name"]}: {str(exc)[:120]}')
            # Two requests per publisher (robots + page); be polite between sources.
            time.sleep(1)
        sources.append(item)
    return leads, sources, {
        "name": "Frederick-area newspaper & classified discovery",
        "status": "ok" if leads else ("partial" if any(x["poll_status"] == "search_links_only" for x in sources) else "unavailable"),
        "count": len(leads),
        "search_count": sum(len(x["search_rounds"]) for x in sources),
        "message": (
            f"{len(leads)} public classified leads collected from permitted publisher pages; "
            "20 date-aware manual searches are available across five publishers. "
            "Classified leads are not confirmed sale events or map pins."
        ),
        "checked": checked,
        "errors": errors[:5],
    }
