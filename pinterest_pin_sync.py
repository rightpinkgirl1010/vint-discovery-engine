#!/usr/bin/env python3
"""Zero-dependency Pinterest reference pin indexer for the approved Attic Radar sources."""
from __future__ import annotations
import argparse, hashlib, html, json, os, re, sys, tempfile, time
import urllib.error, urllib.parse, urllib.robotparser, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ALLOWED_RSS_URL = "https://www.pinterest.com/rightpinkgirl10/outfits.rss"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
CATEGORIES = ("Outfits", "On Top", "Bottom Bitches", "Bags Baby", "Twinkle Toes", "WrightCountryQue")

def decoded(value):
    text = str(value or "")
    for _ in range(5):
        newer = urllib.parse.unquote_plus(text)
        if newer == text: break
        text = newer
    return text.replace("\\", "/")

def excluded(value):
    normalized = re.sub(r"[^a-z0-9]+", " ", decoded(value).casefold()).strip()
    return bool(re.search(r"\bbaby\s+me\b", normalized))

def validate_rss_url(url):
    p = urllib.parse.urlsplit(url)
    if (p.scheme.lower() != "https" or p.netloc.lower() != "www.pinterest.com"
        or p.path != "/rightpinkgirl10/outfits.rss" or p.query or p.fragment
        or "feed.rss" in decoded(url).casefold()):
        raise ValueError("Only the scoped Outfits RSS URL is allowed: " + ALLOWED_RSS_URL)
    return ALLOWED_RSS_URL

def pin_id(value):
    value = decoded(value)
    for pattern in (r"_pinterest_(?:e1_)?(\d+)(?=\.[a-z0-9]+(?:$|[?#]))",
                    r"/pin/((?:e1_)?[A-Za-z0-9_-]{12,})(?:/|$|[?#])",
                    r"/pin/(\d+)(?:/|$|[?#])", r"(?:^|[?&])pin_id=(\d+)(?:&|$)",
                    r"(?:^|[^0-9])(\d{8,})(?:[^0-9]|$)"):
        m = re.search(pattern, value, re.I)
        if m: return m.group(1)
    return None

def category_for_path(path, root):
    """Return a category only for approved local boards and Pinterest accounts.

    Existing Pins/<board>/ folders are trusted board-scoped collections and may
    contain images directly. gallery-dl paths are also supported, but nested
    account folders must match the approved account for that board.
    """
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return None

    approved = {
        "outfits": "Outfits",
        "outfits web": "Outfits",
        "on top": "On Top",
        "bottom bitches": "Bottom Bitches",
        "bags baby": "Bags Baby",
        "twinkle toes": "Twinkle Toes",
        "wrightcountryque": "WrightCountryQue",
    }
    normalized = [re.sub(r"[_-]+", " ", part).casefold().strip() for part in parts]
    folded = [part.casefold() for part in parts]
    pinterest_index = folded.index("pinterest") if "pinterest" in folded else None

    # Direct images in one of the user's approved board folders are in scope.
    # If the folder contains a nested Pinterest path, enforce its account too.
    if normalized and normalized[0] in approved:
        category = approved[normalized[0]]
        if pinterest_index is not None:
            accounts = folded[pinterest_index + 1:]
            expected = "wrightcountryque" if category == "WrightCountryQue" else "rightpinkgirl10"
            if not accounts or accounts[0] != expected:
                return None
        return category

    # gallery-dl can place the username before or after the board directory.
    if pinterest_index is None:
        return None
    accounts = folded[pinterest_index + 1:]
    if not accounts:
        return None
    if accounts[0] == "wrightcountryque":
        return "WrightCountryQue"
    if accounts[0] != "rightpinkgirl10":
        return None

    candidates = normalized[:pinterest_index] + [
        re.sub(r"[_-]+", " ", part).casefold().strip()
        for part in accounts[1:]
    ]
    for candidate in candidates:
        if candidate in approved and approved[candidate] != "WrightCountryQue":
            return approved[candidate]
    return None
def board_section(category):
    """Map a trusted category to the Pinterest board and optional section."""
    if category == "WrightCountryQue":
        return "WrightCountryQue", ""
    if category == "Outfits":
        return "Outfits", ""
    if category in {"On Top", "Bottom Bitches", "Bags Baby", "Twinkle Toes"}:
        return "Outfits", category
    return None


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""): h.update(block)
    return h.hexdigest()

def scan_local_images(root):
    root = Path(root)
    if not root.is_dir(): return []
    found, hashes, ids = [], set(), set()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.casefold() not in IMAGE_EXTENSIONS: continue
        rel = path.relative_to(root)
        if any(excluded(x) for x in (str(rel), path.name)): continue
        category = category_for_path(path, root)
        if not category: continue
        try: digest = sha256(path)
        except OSError: continue
        pid = pin_id(path.name)
        duplicate = digest in hashes or (pid is not None and pid in ids)
        hashes.add(digest)
        if pid: ids.add(pid)
        if duplicate: continue
        found.append({"id": pid or digest[:20], "pin_id": pid, "sha256": digest,
                      "category": category, "source": "pinterest-local",
                      "file": rel.as_posix(), "filename": path.name,
                      "image_url": None,
                      "url": f"https://www.pinterest.com/pin/{pid}/" if pid else None})
    return found

def parse_rss(xml_bytes):
    try: root = ET.fromstring(xml_bytes)
    except (ET.ParseError, ValueError): return []
    entries = []
    for item in root.iter():
        if item.tag.rsplit("}", 1)[-1].casefold() not in ("item", "entry"): continue
        fields = {}
        for child in list(item):
            key = child.tag.rsplit("}", 1)[-1].casefold()
            val = (child.text or "").strip()
            if key == "link": val = child.attrib.get("href") or val
            if key in ("title","link","description","pubdate","published","updated","guid","id") and val:
                fields[key] = val
        title = fields.get("title", "")
        link = fields.get("link") or fields.get("guid") or fields.get("id", "")
        desc = fields.get("description", "")
        if not link or any(excluded(v) for v in (title, link, desc, fields.get("guid",""), fields.get("id",""))):
            continue
        p = urllib.parse.urlsplit(link)
        if p.netloc and p.netloc.casefold() not in ("pinterest.com","www.pinterest.com"): continue
        pid = pin_id(link) or pin_id(fields.get("guid",""))
        if not pid: continue
        image_match = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)', html.unescape(desc), re.I)
        image_url = html.unescape(image_match.group(1)) if image_match else None
        if image_url and excluded(image_url):
            continue
        entries.append({"id":pid,"pin_id":pid,"category":"Outfits","source":"pinterest-rss",
                        "title":title,"url":link,"description":desc,"image_url":image_url,
                        "published":fields.get("pubdate") or fields.get("published") or fields.get("updated")})
    return entries

def merge_rss_cache(existing, incoming):
    if isinstance(existing, list):
        old = existing
    elif isinstance(existing, dict):
        old = existing.get("pins") or existing.get("items") or []
    else:
        old = []
    merged, seen = [], {}
    for item in list(old) + list(incoming):
        if not isinstance(item, dict):
            continue
        raw = dict(item)
        raw.setdefault("url", raw.get("pinUrl"))
        raw.setdefault("image_url", raw.get("src"))
        raw.setdefault("published", raw.get("pubDate"))
        raw.setdefault("feed_url", raw.get("feedUrl"))
        pid = str(raw.get("pin_id") or raw.get("id") or pin_id(raw.get("url") or "") or "").strip()
        metadata = " ".join(str(value) for value in raw.values())
        if not pid or excluded(metadata):
            continue
        normalized = dict(raw, id=pid, pin_id=pid, category="Outfits", source="pinterest-rss")
        desc = html.unescape(str(normalized.get("description") or ""))
        if not normalized.get("image_url"):
            match = re.search(r'<img\\b[^>]*\\bsrc=["\\']([^"\\']+)', desc, re.I)
            if match:
                normalized["image_url"] = html.unescape(match.group(1))
        if pid in seen:
            prior = merged[seen[pid]]
            for key, value in normalized.items():
                if prior.get(key) in (None, "") and value not in (None, ""):
                    prior[key] = value
            continue
        seen[pid] = len(merged)
        merged.append(normalized)
    return merged
def fetch_allowed_rss(url=ALLOWED_RSS_URL, timeout=20, user_agent="AtticRadarPinSync/1.0"):
    url = validate_rss_url(url)
    robots_url = "https://www.pinterest.com/robots.txt"
    opener = urllib.request.build_opener()
    try:
        with opener.open(urllib.request.Request(robots_url, headers={"User-Agent":user_agent}), timeout=timeout) as r:
            robots = r.read(1024*1024).decode("utf-8","replace")
    except urllib.error.HTTPError as e:
        if e.code in (401,403,423): raise PermissionError(f"robots.txt HTTP {e.code}; stopping") from e
        raise
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url); rp.parse(robots.splitlines())
    if not rp.can_fetch(user_agent, url): raise PermissionError("robots.txt disallows the scoped RSS URL; stopping")
    req = urllib.request.Request(url, headers={"User-Agent":user_agent,"Accept":"application/rss+xml, application/xml, text/xml"})
    try:
        with opener.open(req, timeout=timeout) as r: return r.read(8*1024*1024)
    except urllib.error.HTTPError as e:
        if e.code in (401,403,423): raise PermissionError(f"Pinterest RSS HTTP {e.code}; stopping") from e
        raise

def load_json(path, default):
    path = Path(path)
    if not path.exists(): return default
    try: return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as e:
        raise RuntimeError(f"Invalid existing JSON at {path}; refusing to overwrite it") from e

def atomic_write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name+".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as f:
            json.dump(value,f,ensure_ascii=False,indent=2,sort_keys=True); f.write("\n")
            f.flush(); os.fsync(f.fileno())
        os.replace(temp,path)
    except Exception:
        try: os.unlink(temp)
        except OSError: pass
        raise

def build_manifest(local, rss):
    items, seen = [], {}
    for item in local:
        normalized = dict(item)
        key = str(normalized.get("pin_id") or normalized.get("id") or normalized.get("sha256") or "")
        if not key or key in seen:
            continue
        normalized["categories"] = [normalized["category"]] if normalized.get("category") else []
        seen[key] = len(items)
        items.append(normalized)
    for item in rss:
        normalized = dict(item)
        key = str(normalized.get("pin_id") or normalized.get("id") or "")
        if not key:
            continue
        if key in seen:
            prior = items[seen[key]]
            categories = prior.setdefault("categories", [])
            category = normalized.get("category")
            if category and category not in categories:
                categories.append(category)
            for field in ("title", "description", "published", "image_url", "url", "feed_url"):
                if prior.get(field) in (None, "") and normalized.get(field) not in (None, ""):
                    prior[field] = normalized[field]
            prior["rss_metadata_available"] = True
            continue
        normalized["categories"] = [normalized["category"]] if normalized.get("category") else []
        seen[key] = len(items)
        items.append(normalized)
    cats = sorted({category for item in items for category in item.get("categories", []) if category})
    local_enriched = [item for item in items if item.get("source") == "pinterest-local"]
    return {"schema_version":1,"generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "allowed_rss_url":ALLOWED_RSS_URL,"local_reference_photos":local_enriched,"rss_pins":rss,"items":items,
            "summary":{"local_reference_photos":len(local),"rss_pins":len(rss),"categories":len(cats),"category_names":cats}}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pins",type=Path,default=Path("Pins"))
    p.add_argument("--cache",type=Path,default=Path("data/pinterest_rss_cache.json"))
    p.add_argument("--output",type=Path,default=Path("data/pinterest_manifest.json"))
    p.add_argument("--rss-url",default=ALLOWED_RSS_URL)
    p.add_argument("--skip-rss-fetch",action="store_true")
    p.add_argument("--timeout",type=int,default=20)
    a=p.parse_args(argv)
    try:
        validate_rss_url(a.rss_url)
        local=scan_local_images(a.pins)
        old=load_json(a.cache,[])
        incoming=[]; warning=None
        if not a.skip_rss_fetch:
            try: incoming=parse_rss(fetch_allowed_rss(a.rss_url,a.timeout))
            except PermissionError as e: warning=f"{e}; using existing archive"
            except urllib.error.HTTPError as e:
                warning=(f"HTTP 421 Misdirected Request (not HTTP 423 Locked); using existing archive"
                         if e.code==421 else f"HTTP {e.code}; using existing archive")
            except (urllib.error.URLError,RuntimeError,TimeoutError) as e:
                warning=f"RSS unavailable ({e}); using existing archive"
        cached=merge_rss_cache(old,incoming)
        if warning is None or not a.cache.exists(): atomic_write(a.cache,cached)
        manifest=build_manifest(local,cached); atomic_write(a.output,manifest)
        s=manifest["summary"]
        print(f"{s['local_reference_photos']} local reference photos · {s['rss_pins']} RSS pins · {s['categories']} categories")
        if warning: print("RSS sync skipped: "+warning,file=sys.stderr)
        return 0
    except (ValueError,RuntimeError,OSError) as e:
        print(f"ERROR: {e}",file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
