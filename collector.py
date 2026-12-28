"""Searches eBay (if keys are set) and your feeds, compares photos with your pins, writes data/listings.json."""
import base64, concurrent.futures, datetime, hashlib, html, io, json, os, pathlib, re, sys, urllib.parse
import xml.etree.ElementTree as ET
import requests
from PIL import Image, ImageOps
import connectors
from matching import rank_pin_matches
from pinterest.api import load_board_pins
from location.sales import enrich_sale_events
from historical_sales import collect_historical_sales
from location.public_sources import collect_public_sources
from shop_all import TARGET_MATCHED, progress as shop_all_progress, next_search_page, balanced_match_batch

FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
# Broad, plain-language searches deliberately lead. Many good finds are listed
# by casual sellers who do not know the brand, model, era, or product name.
# Brand/model searches remain as a smaller supplement, not the discovery strategy.
QUERIES = [
    "estate sale clothing", "estate sale clothes", "estate cleanout",
    "house cleanout", "downsizing sale", "closet cleanout clothes",
    "closet purge", "wardrobe cleanout", "grandma clothes",
    "grandma purse", "grandma jewelry", "old clothes lot", "clothing lot",
    "clothes lot", "used clothing bundle", "womens clothes lot",
    "mens clothes lot", "preowned clothing bundle", "thrift lot clothing",
    "vintage clothing lot", "vintage accessories lot", "costume jewelry lot",
    "jewelry box lot", "old jewelry", "old purses lot", "purse lot",
    "handbag lot", "shoe lot", "old shoes", "vintage shoes", "boots lot",
    "denim lot", "sweater lot", "coat jacket lot", "90s clothes bundle",
    "y2k clothing bundle",
    "90s graphic tee lot", "vintage leather bag", "fubu vintage",
    "wu wear", "phat farm lot", "rocawear lot", "vintage coach bag",
    "dooney bourke purse", "etienne aigner purse",
    "vintage gothic clothing lot",
    "90s grunge clothing lot",
    "black velvet vintage dress",
    "vintage lace blouse",
    "Y2K faux fur jacket",
    "vintage military cargo jacket",
    "90s rave clothing",
    "cyber Y2K accessories",
    "vintage punk leather belt",
    "studded shoulder bag vintage",
    "Y2K metallic handbag",
    "vintage tapestry bag",
    "90s beaded handbag",
    "western leather boots vintage",
    "platform mary jane shoes",
    "vintage buckle boots",
    "90s skate shoes",
    "Adidas vintage track jacket",
    "Nike vintage windbreaker",
    "90s hip hop jersey",
    "vintage sportswear jacket",
    "graphic sweatshirt vintage",
    "90s oversized band tee",
    "vintage mesh long sleeve",
    "Y2K rhinestone cardigan",
    "vintage corset top",
    "90s satin slip skirt",
    "vintage plaid trousers",
    "Y2K cargo mini skirt",
    "vintage denim maxi skirt",
]
LOCAL = [
    "estate sale", "yard sale", "garage sale", "moving sale",
    "clothing lot", "vintage clothing", "old clothes", "purse",
    "jewelry", "shoes",
]  # pickup within 50 mi of 21701
API = "https://api.ebay.com"
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
os.chdir(pathlib.Path(__file__).resolve().parent)  # paths below are relative to the repository
OUT = pathlib.Path("data/listings.json")


def write(listings, updated, sources, error=None, sales=None, shop_all=None):
    OUT.parent.mkdir(exist_ok=True)
    previous_data = {}
    if OUT.exists():
        try:
            previous_data = json.loads(OUT.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            print("::warning::Existing listings snapshot could not be read for empty-result protection:", str(exc)[:160])
    if not listings and previous_data.get("listings"):
        listings = connectors.preserve_last_good_listings(listings, previous_data["listings"])
        updated = previous_data.get("updated") or updated
        if shop_all is None:
            shop_all = previous_data.get("shop_all")
        print(f"::warning::Refusing to replace {len(listings)} saved listings with an empty result; previous snapshot retained.", flush=True)
    sources = connectors.add_source_history(sources, previous_data.get("sources", []), updated)
    data = {"updated": updated, "listings": listings, "sales": sales or [], "sources": sources}
    if shop_all is not None:
        data["shop_all"] = shop_all
    if error:
        data["error"] = error
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(OUT)


def read_previous():
    try:
        data = json.loads(OUT.read_text(encoding="utf-8-sig"))
        return (data.get("updated"), [x for x in data["listings"] if x.get("id") and x.get("url") and x.get("title")], data.get("shop_all") or {})
    except FileNotFoundError:
        return None, [], {}
    except Exception as e:
        print("::warning::Previous listings could not be read:", e)
        return None, [], {}


def recent(stamp, hours=24):
    try:
        then = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return datetime.datetime.now(datetime.timezone.utc) - then < datetime.timedelta(hours=hours)
    except (AttributeError, TypeError, ValueError):
        return False



def load_featured():
    """Load manually curated public listing snapshots and resolve missing photos."""
    path = pathlib.Path("data/featured.json")
    if not path.exists():
        return [], {"name": "Curated public listings", "status": "off", "count": 0,
                    "message": "No curated snapshot is configured.", "checked": NOW}
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = []
        for original in snapshot.get("listings", []):
            row = dict(original)
            if not (row.get("id") and row.get("title") and row.get("url")):
                continue
            if not row.get("image"):
                try:
                    page = requests.get(row["url"], headers={"User-Agent": "Mozilla/5.0 AtticRadar/1.0"},
                                        timeout=15)
                    if page.ok:
                        match = re.search(r'property="og:image"[^>]*content="([^"]+)', page.text, re.I)
                        if not match:
                            match = re.search(r'content="([^"]+)"[^>]*property="og:image"', page.text, re.I)
                        if match:
                            row["image"] = html.unescape(match.group(1))
                except Exception as exc:
                    print("Featured image lookup skipped:", row["id"], str(exc)[:120])
            row.setdefault("source", row.get("platform", "Curated listing"))
            row.setdefault("checked", snapshot.get("updated") or NOW)
            row["featured"] = True
            row["active"] = False
            row["availability_status"] = "unverified"
            row["search_fit"] = False
            rows.append(row)
        return rows, {"name": "Curated public listings", "status": "ok" if rows else "empty",
                      "count": len(rows),
                      "message": "Public listing snapshots; verify price and availability on the seller page.",
                      "checked": NOW}
    except Exception as exc:
        return [], {"name": "Curated public listings", "status": "error", "count": 0,
                    "message": str(exc)[:180], "checked": NOW}


def rgb(source):
    return ImageOps.exif_transpose(Image.open(source)).convert("RGB")


def photo(url):
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return rgb(io.BytesIO(r.content))


def image_fingerprint(image):
    """Stable visual fingerprint across common image re-encodings and dimensions."""
    thumb = ImageOps.contain(image.convert("RGB"), (32, 32))
    canvas = Image.new("RGB", (32, 32), "white")
    canvas.paste(thumb, ((32 - thumb.width) // 2, (32 - thumb.height) // 2))
    return hashlib.sha256(canvas.tobytes()).hexdigest()


def normalize_item_aspects(aspects):
    """Extract marketplace-provided product specs without guessing from pixels."""
    output = {}
    if isinstance(aspects, list):
        pairs = ((a.get("name"), a.get("value")) for a in aspects if isinstance(a, dict))
    elif isinstance(aspects, dict):
        pairs = aspects.items()
    else:
        pairs = ()
    for name, value in pairs:
        key = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")
        if not key or value is None:
            continue
        if isinstance(value, list):
            value = ", ".join(str(v) for v in value if v is not None)
        output[key] = str(value)[:180]
    return output


def apply_item_aspects(row, aspects):
    """Keep useful seller/catalog specifications alongside the listing for matching."""
    normalized = normalize_item_aspects(aspects)
    if normalized:
        row["item_aspects"] = normalized
        aliases = {
            "brand": ("brand", "manufacturer"),
            "model": ("model", "model_name", "style", "style_name"),
            "mpn": ("mpn", "manufacturer_part_number", "part_number"),
            "color": ("color", "colour"),
            "material": ("material", "upper_material", "fabric_type"),
            "size": ("size", "shoe_size", "clothing_size"),
        }
        for field, candidates in aliases.items():
            value = next((normalized[k] for k in candidates if normalized.get(k)), None)
            if value and not row.get(field):
                row[field] = value


def select_visual_search_pins(pins, limit=80):
    """Choose a balanced sample so image-search queries represent every board/section."""
    groups = {}
    for pin in pins:
        key = (str(pin.get("board") or ""), str(pin.get("section") or ""))
        groups.setdefault(key, []).append(pin)
    selected = []
    keys = sorted(groups)
    while len(selected) < limit:
        added = False
        for key in keys:
            if groups[key] and len(selected) < limit:
                selected.append(groups[key].pop(0))
                added = True
        if not added:
            break
    return selected


def load_pins():
    pins = []
    folders = [d for d in pathlib.Path(".").iterdir() if d.is_dir() and d.name.lower() == "pins"]
    for p in sorted(f for d in folders for f in d.rglob("*")):
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            try:
                image = rgb(p)
                pins.append({"src": urllib.parse.quote(p.as_posix()), "url": "",
                             "board": "Outfits",
                             "section": p.parts[1] if len(p.parts) > 2 else "",
                             "title": re.sub(r"[_-]+", " ", p.stem),
                             "img": image, "fingerprint": image_fingerprint(image)})
            except Exception as e:
                print("Pin file skipped:", p, e)
    for feed in FEEDS:  # best effort: Pinterest may return nothing
        try:
            r = requests.get(feed, timeout=20)
            r.raise_for_status()
            items = list(ET.fromstring(r.content).iter("item"))
        except Exception as e:
            print("Pinterest feed unavailable:", e)
            continue
        for item in items:
            m = re.search(r'src="([^"]+)"', item.findtext("description") or "")
            if m:
                try:
                    image = photo(m[1])
                    pins.append({"src": m[1], "url": item.findtext("link") or "",
                                 "board": "Pinterest feed", "img": image,
                                 "fingerprint": image_fingerprint(image)})
                except Exception as e:
                    print("Pin photo skipped:", e)
    try:
        board_pins = load_board_pins(
            max_boards=100, max_pins_per_board=MAX_PIN_REFERENCES,
            max_total_pins=MAX_PIN_REFERENCES,
        )
        # Fetch reference photos concurrently with a strict cap. The previous
        # serial 3,000-photo loop could consume the entire Actions job before
        # the first website checkpoint was written.
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            pending = {pool.submit(photo, pin["src"]): pin for pin in board_pins}
            for future in concurrent.futures.as_completed(pending):
                pin = pending[future]
                try:
                    image = future.result()
                    pins.append({**pin, "img": image, "fingerprint": image_fingerprint(image)})
                except Exception as e:
                    print("Pinterest API image skipped:", pin.get("pin_id", ""), str(e)[:140])
        print(f"Loaded {len(pins)} Pinterest API reference photos (cap {MAX_PIN_REFERENCES}).", flush=True)
    except Exception as e:
        print("Pinterest API unavailable:", str(e)[:200])
    # Deduplicate identical images without discarding richer Pinterest metadata.
    unique, seen = [], {}
    for pin in pins:
        fingerprint = pin.get("fingerprint")
        if fingerprint and fingerprint in seen:
            prior = unique[seen[fingerprint]]
            for field in ("title", "description", "url", "section"):
                if not prior.get(field) and pin.get(field):
                    prior[field] = pin[field]
            continue
        if fingerprint:
            seen[fingerprint] = len(unique)
        unique.append(pin)
    print(f"Loaded {len(unique)} unique visual references from GitHub and Pinterest.")
    return unique


def sign_in():
    """Returns (headers, problem). No keys is normal: eBay is then simply off."""
    if not os.environ.get("EBAY_ID") or not os.environ.get("EBAY_SECRET"):
        return None, None
    try:
        token = requests.post(
            f"{API}/identity/v1/oauth2/token",
            auth=(os.environ["EBAY_ID"].strip(), os.environ["EBAY_SECRET"].strip()),
            data={"grant_type": "client_credentials", "scope": f"{API}/oauth/api_scope"}, timeout=30,
        )
        if not token.ok:
            return None, f"eBay rejected the login ({token.status_code}): {token.text[:200]}"
        return {"Authorization": "Bearer " + token.json()["access_token"],
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"}, None
    except Exception as e:
        return None, f"Could not sign in to eBay: {e}"


HEAD, problem = sign_in()
# A successful eBay run replaces the old eBay results, so ended items drop off.
found, succeeded, failed = {}, 0, 0
search_more = set()


PAGE_SIZE = 200  # the most eBay returns in one call
MATCH_LIMIT = 240  # bounded hourly scoring; the remaining queue is picked up on later runs
MAX_PIN_REFERENCES = 500  # cap remote reference-image downloads so collection reaches its checkpoint


def search(q=None, img=None, local=False, page=0):
    global succeeded, failed
    url = f"{API}/buy/browse/v1/item_summary/"
    try:
        if img:
            small, buf = img.copy(), io.BytesIO()
            small.thumbnail((800, 800))
            small.save(buf, "JPEG")
            r = requests.post(url + "search_by_image", headers=HEAD, params={"limit": 10},
                              json={"image": base64.b64encode(buf.getvalue()).decode()}, timeout=30)
        else:
            params = {"q": q, "limit": PAGE_SIZE, "offset": page * PAGE_SIZE, "sort": "newlyListed"}
            if local:
                params["filter"] = ("deliveryOptions:{SELLER_ARRANGED_LOCAL_PICKUP},pickupCountry:US,"
                                    "pickupPostalCode:21701,pickupRadius:50,pickupRadiusUnit:mi")
            r = requests.get(url + "search", headers=HEAD, params=params, timeout=30)
        r.raise_for_status()
        items = r.json().get("itemSummaries", [])
    except Exception as e:
        failed += 1
        body = getattr(getattr(e, "response", None), "text", "")[:200]
        print("eBay error:", "image search" if img else q, e, body)
        return
    succeeded += 1
    for it in items:
        key = it.get("itemId")
        price = (it.get("price") or it.get("currentBidPrice") or {}).get("value")
        image = (it.get("image") or {}).get("imageUrl")
        if not (key and price and image and it.get("title") and it.get("itemWebUrl")):
            continue
        ship = (it.get("shippingOptions") or [{}])[0].get("shippingCost", {}).get("value")
        near = local or found.get(key, {}).get("local", False)
        row = found.setdefault(key, {})
        prior_queries = row.get("search_queries", [])
        if q and q not in prior_queries:
            prior_queries.append(q)
        found[key] = {
            **row, "id": key, "title": it["title"], "price": price, "ship": 0 if near else ship,
            "image": image, "url": it["itemWebUrl"], "platform": "eBay",
            "condition": it.get("condition", ""), "listed": it.get("itemCreationDate", ""),
            "offers": "BEST_OFFER" in it.get("buyingOptions", []),
            "local": near, "source": "eBay", "checked": NOW,
            "active": True, "availability_status": "active", "search_fit": True,
            "search_queries": prior_queries,
        }
        apply_item_aspects(found[key], it.get("localizedAspects") or it.get("itemSpecifics"))
    if q and not local and page == 0 and len(items) == PAGE_SIZE:
        search_more.add(q)
    return len(items) == PAGE_SIZE


STAGE = os.environ.get("COLLECT_STAGE", "all").strip().lower()
if STAGE == "research":
    try:
        checkpoint = json.loads(OUT.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise SystemExit(f"Research stage needs the marketplace checkpoint: {exc}")
    previous_updated = checkpoint.get("updated")
    previous = [x for x in checkpoint.get("listings", []) if x.get("id") and x.get("url") and x.get("title")]
    keep = previous
    updated = previous_updated or NOW
    sources = checkpoint.get("sources", [])
    previous_shop_all = checkpoint.get("shop_all") or {}
    broken = [x.get("name", "unknown source") for x in sources if x.get("status") == "error"]
else:
    previous_updated, previous, previous_shop_all = read_previous()
    pins = load_pins()
    print(len(pins), "pins loaded")
    if HEAD:
        # Refresh page one across every query and rotate one deeper result page each run.
        # This expands the pool until the 200-match goal is met, then keeps deeper pages fresh.
        for q in QUERIES:
            search(q, page=0)
        for q in LOCAL:
            search(q, local=True, page=0)
        extra_page = int(previous_shop_all.get("next_search_page", 1) or 1)
        if extra_page <= 35:
            for q in QUERIES:
                if q in search_more:
                    search(q, page=extra_page)
            print(f"Shop All expansion: checked eBay result page {extra_page + 1} for {len(search_more)} queries.", flush=True)
        # Use a board-balanced subset for eBay reverse-image search. The CLIP
        # comparison below still compares each listing against the full reference set.
        for pin in select_visual_search_pins(pins, limit=80):
            search(img=pin["img"])
        print(succeeded, "searches succeeded,", failed, "failed")
        if not succeeded:
            problem = "No eBay search succeeded. See the errors above."
    
    # eBay: fresh results if the search worked, otherwise keep the last ones for up to 24 hours
    updated = NOW if succeeded else previous_updated
    if succeeded:
        fresh_ebay_ids = set(found)
        ebay = list(found.values()) + [
            x for x in previous
            if x.get("id", "").startswith("v1|")
            and x.get("id") not in fresh_ebay_ids
            and recent(x.get("checked") or previous_updated, hours=36)
            and x.get("active") is not False
        ]
    else:
        ebay = [
            {**x, "active": False, "availability_status": "unverified"}
            for x in previous if x["id"].startswith("v1|") and recent(x.get("checked") or previous_updated)
        ]
    state = "ok" if succeeded and not failed else "partial" if succeeded else "error" if problem else "off"
    message = problem or (f"{failed} of {succeeded + failed} searches failed" if failed else
                          "Searched" if succeeded else "No API keys set; use the eBay search links")
    sources = [{"name": "eBay", "status": state, "count": len(ebay), "message": message, "checked": NOW}]
    if problem:
        print("::error::" + problem)
    
    try:
        feeds = connectors.load_config()
        feed_listings, feed_status = connectors.collect_feeds(feeds, previous, NOW)
    except Exception as e:  # a typo in sources.json must not erase anything
        print("::error::sources.json could not be used:", e)
        feed_listings = [x for x in previous if x["id"].startswith("f|")]
        feed_status = [{"name": "sources.json", "status": "error", "count": len(feed_listings),
                        "message": str(e)[:200], "checked": NOW}]
    sources += feed_status
    
    # Depop: enabled public-site collection, with last-good snapshot preservation.
    try:
        import depop
        raw_sources = json.loads(pathlib.Path("sources.json").read_text(encoding="utf-8-sig"))
        depop_config = raw_sources.get("depop", {}) if isinstance(raw_sources, dict) else {}
        depop_listings, depop_status = depop.collect(depop_config, previous, NOW)
    except Exception as exc:
        print("::warning::Depop collection failed:", str(exc)[:200])
        depop_listings = [row for row in previous if row.get("source") == "Depop"]
        depop_status = {
            "name": "Depop", "status": "error", "count": len(depop_listings),
            "message": str(exc)[:200], "checked": NOW,
        }
    sources.append(depop_status)
    
    # Poshmark, Mercari, and Vinted: bounded visible public-search collection.
    try:
        import marketplace_collectors
        raw_sources = json.loads(pathlib.Path("sources.json").read_text(encoding="utf-8-sig"))
        marketplace_listings, marketplace_status = marketplace_collectors.collect(raw_sources, previous, NOW)
    except Exception as exc:
        print("::warning::Additional marketplace collection failed:", str(exc)[:200])
        marketplace_listings = [row for row in previous if row.get("source") in {"Poshmark", "Mercari", "Vinted"}]
        marketplace_status = [
            {"name": name, "status": "error", "count": sum(1 for row in marketplace_listings if row.get("source") == name),
             "message": str(exc)[:180], "checked": NOW}
            for name in ("Poshmark", "Mercari", "Vinted")
        ]
    sources.extend(marketplace_status)

    # Paid collection providers (Scavio, Apify, SearchAPI and paid marketplace scrapers) are intentionally disabled.
    featured_listings, featured_status = load_featured()
    sources.append(featured_status)
    if featured_listings:
        updated = NOW
    listings = connectors.dedupe(ebay + feed_listings + depop_listings + marketplace_listings + featured_listings)
    
    with_photo = [x for x in listings if x.get("image")]
    if pins and with_photo:
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer("clip-ViT-B-32")
            pin_vectors = model.encode([p["img"] for p in pins], normalize_embeddings=True)
            # Reuse earlier scores while the listing photo and the pin set are unchanged
            pin_key = hashlib.sha1(("product-identity-v7|" + "|".join(
                ":".join((p.get("src", ""), p.get("fingerprint", ""), p.get("title", ""),
                          p.get("description", ""), p.get("section", ""))) for p in pins
            )).encode()).hexdigest()[:8]
            old = {x["id"]: x for x in previous if x.get("pinKey") == pin_key}
            todo = []
            for row in with_photo:
                was = old.get(row["id"])
                if was and was.get("image") == row["image"]:
                    row.update({k: was[k] for k in ("sim", "pinMatches", "pin", "pinUrl", "pinKey") if k in was})
                else:
                    todo.append(row)
            with_photo = balanced_match_batch(todo, MATCH_LIMIT)
            for start in range(0, len(with_photo), 64):  # small batches keep memory low
                batch_rows = with_photo[start:start + 64]
                batch, images = [], []
                # Fetch public shop photos concurrently with a small fixed worker pool.
                # This avoids hundreds of sequential network timeouts while keeping load bounded.
                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    pending = {pool.submit(photo, row["image"]): row for row in batch_rows}
                    for future in concurrent.futures.as_completed(pending):
                        row = pending[future]
                        try:
                            images.append(future.result())
                            batch.append(row)
                        except Exception as e:
                            print("Photo skipped:", row.get("id", ""), str(e)[:160], flush=True)
                        print(
                            f"Photo download progress: {min(start + len(batch) + sum(1 for f in pending if f.done() and f.exception() is not None), len(with_photo))}/"
                            f"{len(with_photo)} attempted",
                            flush=True,
                        )
                if not images:
                    continue
                scores = model.encode(images, normalize_embeddings=True) @ pin_vectors.T
                for row, s, listing_image in zip(batch, scores, images):
                    fingerprint = image_fingerprint(listing_image)
                    exact_indices = {
                        index for index, pin in enumerate(pins)
                        if pin.get("fingerprint") == fingerprint
                    }
                    matches = rank_pin_matches(
                        s, pins, limit=5, threshold=0.0,
                        listing=row, exact_indices=exact_indices,
                    )
                    row["sim"] = max((match["sim"] for match in matches), default=0.0)
                    row["visual_similarity"] = row["sim"]
                    row["pinMatches"] = matches
                    row["pinKey"] = pin_key
                    row.pop("pin", None)
                    row.pop("pinUrl", None)
                    if matches:
                        row["pin"], row["pinUrl"] = matches[0]["src"], matches[0]["url"]
                print(
                    f"Visual matching progress: {min(start + len(batch), len(with_photo))}/"
                    f"{len(with_photo)} listing photos processed",
                    flush=True,
                )
        except Exception as e:
            print("::warning::Photo comparison failed; publishing listings without new match scores:", e)
    
    shop_state = shop_all_progress(listings)
    keep = sorted(shop_state.pop("listings"), key=lambda x: (
        bool(x.get("active")),
        x.get("shop_all_match_tier") == "pinterest",
        float(x.get("visual_similarity", 0) or 0),
        bool(x.get("search_fit")),
    ), reverse=True)
    checked_page = int(previous_shop_all.get("next_search_page", 1) or 1)
    shop_state["search_page_checked"] = checked_page if HEAD else previous_shop_all.get("search_page_checked")
    shop_state["next_search_page"] = next_search_page(checked_page, shop_state["pinterest_matched_active"])
    shop_state["search_expansion_status"] = (
        "target_met" if shop_state["target_met"] else
        "expanding" if HEAD and checked_page <= 35 else
        "source_limited" if not HEAD else "search_depth_exhausted"
    )
    broken = [x["name"] for x in sources if x["status"] == "error"]
    # Publish a durable marketplace checkpoint before slower historical/public research.
    write(keep, updated, sources, sales=[], shop_all=shop_state)
    print(f"MARKETPLACE CHECKPOINT READY: {len(keep)} listings; {shop_state['pinterest_matched_active']}/{TARGET_MATCHED} active Pinterest matches at 50%+; research can continue.", flush=True)
    if STAGE == "marketplace":
        raise SystemExit(0)

# Research articles are independent of marketplace discovery and run after the first deploy.
try:
    import research
    research_articles, research_status = research.collect()
    print(len(research_articles), "research articles collected separately", flush=True)
except Exception as e:
    print("::warning::Research feed collection failed:", str(e)[:200], flush=True)
    research_articles, research_status = [], []

print("Starting historical sale archive lookup (bounded to four pages per archive index).", flush=True)
sale_candidates = [x for x in keep if x.get("event_type") or x.get("sale_date") or x.get("event_date")]
historical_events, archive_status = collect_historical_sales(NOW)
print(f"Historical archive lookup finished: {len(historical_events)} dated events.", flush=True)
sources.extend(archive_status)
try:
    archive_file = pathlib.Path("data/historical_sales.json")
    old_archive = json.loads(archive_file.read_text(encoding="utf-8")) if archive_file.exists() else {"events": []}
    archive_by_id = {x.get("id"): x for x in old_archive.get("events", []) if x.get("id")}
    # Preserve curated newspaper notices independently of the rolling collector cache.
    seed_file = pathlib.Path("data/newspaper_sales_seed.json")
    if seed_file.exists():
        seed_archive = json.loads(seed_file.read_text(encoding="utf-8"))
        archive_by_id.update({x.get("id"): x for x in seed_archive.get("events", []) if x.get("id")})
    archive_by_id.update({x.get("id"): x for x in historical_events if x.get("id")})
    historical_events = list(archive_by_id.values())
    archive_file.parent.mkdir(exist_ok=True)
    archive_file.write_text(json.dumps({"updated": NOW, "events": historical_events}, ensure_ascii=False), encoding="utf-8")
except Exception as exc:
    print("::warning::Historical archive cache could not be updated:", str(exc)[:180])
sale_events = enrich_sale_events(sale_candidates + historical_events)
# Free local/state parcel summaries, historic newspaper discoveries, and NWS forecast.
# Each provider fails independently; prior data is retained when a request fails.
try:
    print("Starting public-data integrations.", flush=True)
    public_data, public_status = collect_public_sources()
    print("Public-data integrations finished.", flush=True)
    sources.extend(public_status)
except Exception as exc:
    print("::warning::Public-data integrations unavailable:", str(exc)[:180])
    public_data = None
    sources.append({"name": "Free public-data integrations", "status": "unavailable",
                    "count": 0, "message": str(exc)[:180], "checked": NOW})

# Census housing context is collected independently of sale listings and never waits for a sale pin.
try:
    from location.property_context import collect_property_context
    print("Starting Census property-context refresh (12-second per-request timeout).", flush=True)
    property_context, property_status = collect_property_context()
    print("Census property-context refresh finished.", flush=True)
    from location.property_context import attach_sale_observations
    property_context = attach_sale_observations(property_context, sale_events)
    sources.append(property_status)
except Exception as exc:
    print("::warning::Census property context unavailable:", str(exc)[:180])
    property_context = None
print(len(sale_events), "sale events classified;", sum(1 for x in sale_events if x.get("latitude") is not None and x.get("longitude") is not None), "mapped")
write(keep, updated, sources, sales=sale_events, shop_all=previous_shop_all if STAGE == "research" else shop_state)
print(len(keep), "listings found this run")
if broken:
    print("::error::Failed sources: " + ", ".join(broken))
    sys.exit(1)
