"""Collect public RSS/Atom research articles separately from product listings."""
import datetime
import hashlib
import json
import pathlib
import urllib.parse
import xml.etree.ElementTree as ET
import requests
import connectors

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = ROOT / "research_sources.json"
OUTPUT = ROOT / "data" / "research.json"
MAX_BYTES = 5_000_000


def _tag(element):
    return element.tag.rsplit("}", 1)[-1]


def _child_text(element, names):
    for child in element.iter():
        if _tag(child) in names and (child.text or "").strip():
            return (child.text or "").strip()
    return ""


def parse_articles(content, source, category):
    root = ET.fromstring(content)
    if _tag(root) not in ("rss", "feed", "RDF"):
        raise ValueError("not an RSS or Atom feed")
    articles = []
    for item in (node for node in root.iter() if _tag(node) in ("item", "entry")):
        title = _child_text(item, {"title"})
        link = ""
        for node in item.iter():
            if _tag(node) == "link":
                link = node.get("href", "") or (node.text or "").strip()
                if link:
                    break
        if not title or not link.startswith(("https://", "http://")):
            continue
        summary = _child_text(item, {"description", "summary", "content", "encoded"})
        published = _child_text(item, {"pubDate", "published", "updated", "date"})
        url = connectors.canonical(link)
        articles.append({
            "id": hashlib.sha256(url.encode()).hexdigest()[:24],
            "title": title,
            "url": url,
            "source": source,
            "category": category,
            "summary": summary[:700],
            "published": connectors.iso(published),
        })
    return articles


def collect():
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig")) if CONFIG.exists() else {"feeds": []}
    feeds = config.get("feeds", [])
    previous_payload = json.loads(OUTPUT.read_text(encoding="utf-8-sig")) if OUTPUT.exists() else {}
    previous = previous_payload.get("articles", []) if isinstance(previous_payload, dict) else previous_payload
    by_id = {x["id"]: x for x in previous if isinstance(x, dict) and x.get("id")}
    statuses = []
    for feed in feeds:
        name = str(feed.get("name") or "Unnamed research feed")
        status, message = "off", "Disabled in research_sources.json"
        if feed.get("enabled", True):
            try:
                url = feed["url"]
                if not url.startswith("https://"):
                    raise ValueError("feed URL must use HTTPS")
                if not connectors.allowed(url):
                    raise PermissionError("robots.txt does not allow automated reading")
                response = requests.get(url, headers={"User-Agent": connectors.AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"}, timeout=12)
                response.raise_for_status()
                if len(response.content) > MAX_BYTES:
                    raise ValueError("feed exceeds 5 MB")
                rows = parse_articles(response.content, name, str(feed.get("category") or "Research"))
                for row in rows:
                    by_id[row["id"]] = row
                status, message = "ok", f"{len(rows)} research articles in feed"
            except PermissionError as exc:
                status, message = "blocked", str(exc)[:200]
            except Exception as exc:
                status, message = "error", str(exc)[:200]
        statuses.append({"name": name, "category": feed.get("category", "Research"), "status": status, "count": sum(1 for x in by_id.values() if x.get("source") == name), "message": message, "checked": datetime.datetime.now(datetime.timezone.utc).isoformat()})
        print(f"Research feed {name}: {status}: {message}")
    articles = sorted(by_id.values(), key=lambda x: x.get("published") or "", reverse=True)[:1000]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_text(json.dumps({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(), "articles": articles, "sources": statuses}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(OUTPUT)
    return articles, statuses


if __name__ == "__main__":
    rows, statuses = collect()
    print(json.dumps({"researchArticles": len(rows), "sources": statuses}, indent=2))
