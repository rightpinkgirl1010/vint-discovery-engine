"""Collects authorized marketplace search pages and feeds, matches photos, and writes data/listings.json."""
import concurrent.futures, datetime, hashlib, html, io, json, os, pathlib, re, sys, urllib.parse
import xml.etree.ElementTree as ET
import requests
from PIL import Image, ImageOps
import connectors
import vision
from matching import rank_pin_matches

FEEDBACK_API = "https://attic-radar-feedback-api.attic-radar-feedback.workers.dev/feedback"


def load_shared_feedback():
    """Fetch anonymous, shared visitor feedback. Failure leaves ranking unchanged."""
    try:
        response = requests.get(FEEDBACK_API, timeout=12, headers={"Cache-Control": "no-cache"})
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("feedback", []) if isinstance(payload, dict) else []
        overall, dimensions = {}, {}
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            key = str(row.get("listing_key") or "")
            if not key:
                continue
            stamp = str(row.get("created_at") or "")
            if row.get("kind") == "overall":
                prior = overall.get(key)
                if prior is None or stamp >= prior.get("_stamp", ""):
                    overall[key] = {"label": row.get("label"), "_stamp": stamp}
            elif row.get("kind") == "dimensions":
                pin_src = str(row.get("pin_src") or "")
                try:
                    wrong = json.loads(row.get("wrong_dimensions") or "[]")
                except (TypeError, ValueError):
                    wrong = []
                if not isinstance(wrong, list):
                    wrong = []
                target = key + "||" + pin_src
                prior = dimensions.get(target)
                if prior is None or stamp >= prior.get("_stamp", ""):
                    dimensions[target] = {"wrong": wrong, "note": str(row.get("note") or ""), "_stamp": stamp}
        for value in overall.values():
            value.pop("_stamp", None)
        for value in dimensions.values():
            value.pop("_stamp", None)
        print(f"Shared recommendation feedback loaded: {len(overall)} overall, {len(dimensions)} reference-specific.", flush=True)
        return {"overall": overall, "dimensions": dimensions}
    except Exception as exc:
        print("::warning::Shared feedback unavailable; existing Pinterest ranking is unchanged: " + str(exc)[:180], flush=True)
        return {}
from listing_filters import filter_ambiguous_bundles, filter_excluded_listings, is_excluded_reference
from pinterest.api import access_token, load_board_pins
from pinterest_pin_sync import category_for_path, board_section
from location.sales import (enrich_sale_events, load_sale_event_rows, save_geocoded_sale_events)
from historical_sales import collect_historical_sales
from location.public_sources import collect_public_sources
from shop_all import (TARGET_MATCHED, progress as shop_all_progress, balanced_match_batch,
                      pin_image_key, pinterest_match_progress, carry_match_results)

FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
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
        print(f"::warning::Refusing to replace {len(previous_data['listings'])} saved listings with an empty result; previous snapshot retained.", flush=True)
    listings, updated, shop_all, sales = connectors.preserve_snapshot_state(
        listings, updated, previous_data, shop_all=shop_all, sales=sales
    )
    listings, excluded_names = filter_excluded_listings(listings)
    if excluded_names:
        print(f"Excluded {excluded_names} listing(s) naming restricted brands/people from the saved inventory.", flush=True)
    sources = connectors.add_source_history(sources, previous_data.get("sources", []), NOW)
    data = {"updated": updated, "listings": listings, "sales": sales, "sources": sources}
    if shop_all is not None:
        data["shop_all"] = shop_all
    if error:
        data["error"] = error
    # Attach the standalone opportunity analyzer and optional local-event route
    # order to the real collected snapshot. Keep collection resilient if an
    # optional enrichment dependency is unavailable.
    try:
        from enrich_listings import enrich_payload
        data = enrich_payload(data, order_events=True)
        enriched_count = sum(
            1 for item in data.get("listings", [])
            if isinstance(item, dict) and isinstance(item.get("signals"), dict)
        )
        if enriched_count:
            print(f"Applied listing-signal analysis to {enriched_count} saved listings.", flush=True)
        routed_count = len(data.get("routed_sales", []))
        if routed_count:
            print(f"Prepared {routed_count} local sale route stop(s).", flush=True)
    except Exception as exc:
        print("::warning::Optional listing-signal/route enrichment unavailable:", str(exc)[:180], flush=True)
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


PINTEREST_DIAGNOSTICS = {}


def load_pins():
    global PINTEREST_DIAGNOSTICS
    pins = []
    diagnostics = {
        "checked": NOW, "token_configured": False, "api_status": "not_checked",
        "api_pins_found": 0, "api_images_loaded": 0,
        "local_references": 0, "rss_references": 0, "api_error": None,
    }
    manifest_loaded = False
    manifest_local, manifest_rss = {}, []
    manifest_path = pathlib.Path("data/pinterest_manifest.json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not isinstance(manifest, dict):
            manifest = {}
        manifest_loaded = True
        for entry in manifest.get("local_reference_photos", []):
            if isinstance(entry, dict) and entry.get("file"):
                manifest_local[pathlib.PurePosixPath(str(entry["file"])).as_posix()] = entry
        manifest_rss = [entry for entry in manifest.get("rss_pins", []) if isinstance(entry, dict)]
    except (OSError, ValueError, TypeError):
        manifest = {}
    folders = [d for d in pathlib.Path(".").iterdir() if d.is_dir() and d.name.lower() == "pins"]
    for root_dir in sorted(folders):
      for p in sorted(root_dir.rglob("*")):
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            relative = p.relative_to(root_dir).as_posix()
            entry = manifest_local.get(relative)
            category = category_for_path(p, root_dir)
            if not category:
                continue
            decoded_path = urllib.parse.unquote(relative).casefold()
            if re.search(r"\bbaby[\s_-]+me\b", decoded_path):
                continue
            board, section = board_section(category) or (None, None)
            if not board:
                continue
            reference = {"src": urllib.parse.quote(p.as_posix()), "url": (entry or {}).get("url") or "",
                         "reference_source": "local", "board": board, "section": section,
                         "pin_id": (entry or {}).get("pin_id"), "sha256": (entry or {}).get("sha256"),
                         "title": (entry or {}).get("title") or re.sub(r"[_-]+", " ", p.stem)}
            if is_excluded_reference(reference):
                continue
            try:
                image = rgb(p)
                pins.append({**reference, "img": image, "fingerprint": image_fingerprint(image)})
            except Exception as e:
                print("Pin file skipped:", p, e)
    # RSS is fetched only by pinterest_pin_sync.py after robots.txt validation.
    # The cumulative manifest above is the sole RSS source for this matching run.
    for entry in manifest_rss:
        image_url = str(entry.get("image_url") or "").strip()
        if not image_url:
            continue
        reference = {"src": image_url, "url": entry.get("url") or "",
                     "reference_source": "rss", "board": entry.get("category") or "Outfits",
                     "section": "", "pin_id": entry.get("pin_id") or entry.get("id"),
                     "title": entry.get("title") or "", "description": entry.get("description") or ""}
        if is_excluded_reference(reference):
            continue
        try:
            image = photo(image_url)
            pins.append({**reference, "img": image, "fingerprint": image_fingerprint(image)})
        except Exception as e:
            print("Archived Pinterest RSS photo skipped:", reference.get("pin_id", ""), str(e)[:140])
    api_photo_count = 0
    token = access_token()
    diagnostics["token_configured"] = bool(token)
    diagnostics["local_references"] = sum(1 for pin in pins if pin.get("reference_source") == "local")
    diagnostics["rss_references"] = sum(1 for pin in pins if pin.get("reference_source") == "rss")
    if not token:
        diagnostics["api_status"] = "not_configured"
        print("No Pinterest API token; using per-board RSS + local Pins/ fallback.", flush=True)
    else:
        try:
    
            board_pins = load_board_pins(
                token=None,
                max_boards=100, max_pins_per_board=MAX_PIN_REFERENCES,
                max_total_pins=MAX_PIN_REFERENCES,
            )
            diagnostics["api_status"] = "authenticated"
            excluded_api_pins = sum(1 for pin in board_pins if is_excluded_reference(pin))
            board_pins = [pin for pin in board_pins if not is_excluded_reference(pin)]
            diagnostics["api_pins_found"] = len(board_pins)
            if excluded_api_pins:
                print(f"Excluded {excluded_api_pins} Pinterest reference(s) naming restricted brands/people.", flush=True)
            # Fetch reference photos concurrently with a strict cap. The previous
            # serial 3,000-photo loop could consume the entire Actions job before
            # the first website checkpoint was written.
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                pending = {pool.submit(photo, pin["src"]): pin for pin in board_pins}
                for future in concurrent.futures.as_completed(pending):
                    pin = pending[future]
                    try:
                        image = future.result()
                        pins.append({**pin, "reference_source": "api", "img": image, "fingerprint": image_fingerprint(image)})
                        api_photo_count += 1
                    except Exception as e:
                        print("Pinterest API image skipped:", pin.get("pin_id", ""), str(e)[:140])
            diagnostics["api_images_loaded"] = api_photo_count
            diagnostics["api_status"] = "connected" if api_photo_count else "authenticated_no_images"
            print(
                f"Loaded {api_photo_count}/{len(board_pins)} Pinterest API reference photos "
                f"(cap {MAX_PIN_REFERENCES}).",
                flush=True,
            )
        except requests.HTTPError as e:
            if token:
                status_code = getattr(getattr(e, "response", None), "status_code", None)
                diagnostics["api_status"] = "error"
                diagnostics["api_error"] = str(e)[:180]
                if status_code in {401, 403, 423}:
                    diagnostics["api_http_status"] = status_code
                    status_code != 401 and print(
                        f"Pinterest API returned HTTP {status_code}; skipping API v5 and "
                        "using per-board RSS + local Pins/ fallback.",
                        flush=True,
                    )
                else:
                    print(
                        "Pinterest API unavailable; using per-board RSS + local Pins/ fallback:",
                        str(e)[:240],
                        flush=True,
                    )
        except Exception as e:
            if token:
                diagnostics["api_status"] = "error"
                diagnostics["api_error"] = str(e)[:180]
                print(
                    "Pinterest API unavailable; using per-board RSS + local Pins/ fallback:",
                    str(e)[:240],
                    flush=True,
                )
    # Deduplicate identical images without discarding richer Pinterest metadata.
    unique, seen = [], {}
    for pin in pins:
        fingerprint = pin.get("fingerprint")
        if fingerprint and fingerprint in seen:
            prior = unique[seen[fingerprint]]
            for field in ("title", "description", "url", "section"):
                if not prior.get(field) and pin.get(field):
                    prior[field] = pin[field]
            sources = set(prior.get("reference_sources") or [prior.get("reference_source", "unknown")])
            sources.add(pin.get("reference_source", "unknown"))
            prior["reference_sources"] = sorted(sources)
            continue
        if fingerprint:
            seen[fingerprint] = len(unique)
        pin["reference_sources"] = [pin.get("reference_source", "unknown")]
        unique.append(pin)
    if len(unique) > MAX_PIN_REFERENCES:
        unique = unique[:MAX_PIN_REFERENCES]
    source_counts = {"local": 0, "rss": 0, "api": 0}
    for pin in unique:
        for source in pin.get("reference_sources", []):
            if source in source_counts:
                source_counts[source] += 1
    diagnostics["unique_reference_sources"] = source_counts
    diagnostics["unique_reference_count"] = len(unique)
    PINTEREST_DIAGNOSTICS = diagnostics
    print(f"Loaded {len(unique)} unique visual references from GitHub and Pinterest: {source_counts}.")
    return unique


try:
    _pin_match_batch_limit = int(os.environ.get("PIN_MATCH_BATCH_LIMIT", "240").strip() or "240")
except (TypeError, ValueError):
    _pin_match_batch_limit = 240
MATCH_LIMIT = min(max(1, _pin_match_batch_limit), 1000)
MAX_PIN_REFERENCES = 1500

STAGE = os.environ.get("COLLECT_STAGE", "all").strip().lower()
marketplace_search_succeeded = False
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
    # The marketplace checkpoint uses the lightweight archetype pass. Full image-to-image
    # reference downloads and CLIP ranking run in the separate slower matching workflow.
    pins = [] if STAGE == "marketplace" else load_pins()
    pins = sorted(pins, key=lambda pin: (
        str(pin.get("fingerprint") or ""),
        str(pin.get("src") or ""),
        str(pin.get("url") or ""),
        str(pin.get("title") or ""),
        str(pin.get("section") or ""),
    ))
    print(len(pins), "stable-sorted Pinterest pins loaded")
    match_sales = []
    if STAGE == "match":
        try:
            saved_snapshot = json.loads(OUT.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            raise SystemExit(f"Pinterest matching needs the saved listing snapshot: {exc}")
        sources = saved_snapshot.get("sources", [])
        match_sales = saved_snapshot.get("sales", [])
        listings = previous
        updated = previous_updated or NOW
        print(f"Pinterest-only mode: {len(listings)} saved listings; marketplace searches are skipped.", flush=True)
    else:
        try:
            feeds = connectors.load_config()
            feed_listings, feed_status = connectors.collect_feeds(feeds, previous, NOW)
        except Exception as exc:
            print("::error::sources.json could not be used:", exc)
            feed_listings = [x for x in previous if x["id"].startswith("f|")]
            feed_status = [{"name": "sources.json", "status": "error", "count": len(feed_listings),
                            "message": str(exc)[:200], "checked": NOW}]
        sources = list(feed_status)
    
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
    
        try:
            import marketplace_collectors
            raw_sources = json.loads(pathlib.Path("sources.json").read_text(encoding="utf-8-sig"))
            marketplace_listings, marketplace_status = marketplace_collectors.collect(raw_sources, previous, NOW)
        except Exception as exc:
            print("::warning::Marketplace page collection failed:", str(exc)[:200])
            marketplace_names = ("eBay", "Poshmark", "Mercari", "Vinted")
            marketplace_listings = [
                {**row, "active": False, "availability_status": "unverified"}
                for row in previous if row.get("source") in marketplace_names
            ]
            marketplace_status = [
                {"name": name, "status": "error",
                 "count": sum(1 for row in marketplace_listings if row.get("source") == name),
                 "message": str(exc)[:180], "checked": NOW}
                for name in marketplace_names
            ]
        sources.extend(marketplace_status)
        ebay_status = next((item for item in marketplace_status if item.get("name") == "eBay"), {})
        marketplace_search_succeeded = (
            depop_status.get("status") in {"ok", "partial"}
            or any(item.get("status") in {"ok", "partial"} for item in marketplace_status)
        )
    
        featured_listings, featured_status = load_featured()
        sources.append(featured_status)
        source_success = any(item.get("status") in {"ok", "partial"} for item in sources)
        updated = NOW if source_success or featured_listings else previous_updated
        listings = connectors.dedupe(feed_listings + depop_listings + marketplace_listings + featured_listings)
        listings, excluded_names = filter_excluded_listings(listings)
        if excluded_names:
            print(f"Excluded {excluded_names} listing(s) naming restricted brands/people before matching.", flush=True)
        listings, excluded_bundles = filter_ambiguous_bundles(listings)
        if excluded_bundles:
            print(f"Excluded {excluded_bundles} opaque mystery/ambiguous bundle listings from the combined inventory.", flush=True)
        try:
            source_config = json.loads(pathlib.Path("sources.json").read_text(encoding="utf-8-sig"))
            eligibility_policy = source_config.get("filters", {})
        except Exception:
            eligibility_policy = {}
        eligibility_policy = {**eligibility_policy, "shipping_cache_path": ".cache/shipping_cache.json"}
        before_policy_listings = listings
        listings, eligibility_counts = connectors.apply_listing_policy(listings, eligibility_policy)
        sources = connectors.reconcile_source_counts(sources, before_policy_listings, listings)
        listings = connectors.keep_liked(listings, before_policy_listings, previous, connectors.liked_ids())
        print(
            "Inventory eligibility: "
            f"{eligibility_counts['excluded_non_us_currency']} non-USD listings and "
            f"{eligibility_counts.get('excluded_unknown_currency', 0)} listings with unknown currency excluded; "
            f"{eligibility_counts['excluded_non_us_shipping']} listings without verified US shipping excluded; "
            f"{eligibility_counts.get('sold_confirmed', 0)} explicitly sold and "
            f"{eligibility_counts.get('unavailable_confirmed', 0)} unavailable listings removed; "
            f"{eligibility_counts.get('availability_not_checked', 0)} listings not status-checked; "
            f"{eligibility_counts['shipping_unknown']} unknown-shipping listings retained.",
            flush=True,
        )
    
    with_photo = [x for x in listings if x.get("image")]
    prior_pin_progress = previous_shop_all.get("pinterest_matching") or {}
    carry_match_results(listings, previous)
    pin_identity = "|".join(
        ":".join((p.get("src", ""), p.get("fingerprint", ""), p.get("title", ""),
                  p.get("description", ""), p.get("section", ""))) for p in pins
    )
    pin_key = hashlib.sha1(("product-identity-v13-visual-attributes|" + vision.signature() + "|" +
                            pin_identity).encode()).hexdigest()[:12] if pins else (
        prior_pin_progress.get("reference_key") if STAGE == "marketplace" else None
    )
    pin_reference_count = len(pins) if pins else (
        int(prior_pin_progress.get("reference_count", 0) or 0) if STAGE == "marketplace" else 0
    )
    selected_ids = set()
    processed_this_run = 0
    matching_error = None
    shared_feedback = load_shared_feedback() if STAGE == "match" else {}
    PIN_KINDS = dict(previous_shop_all.get("pin_kinds") or {})
    if pins and with_photo:
        try:
            from sentence_transformers import SentenceTransformer
            model = vision.prepare(SentenceTransformer("clip-ViT-B-32"))
            import pin_kinds
            from sentence_transformers import util as st_util
            PIN_KINDS.update(pin_kinds.apply(model, pins, PIN_KINDS, st_util))
            pin_key = hashlib.sha1(("product-identity-v13-visual-attributes|" + vision.signature(model.config) + "|" +
                                    pin_identity).encode()).hexdigest()[:12]
            pin_vectors = model.encode([p["img"] for p in pins], normalize_embeddings=True)
            vision.tag_pins(model, pins, pin_vectors)
            # Reuse earlier scores while the listing photo and the pin set are unchanged
            old = {x["id"]: x for x in previous if x.get("pinKey") == pin_key}
            todo = []
            for row in with_photo:
                was = old.get(row["id"])
                if (was and was.get("image") == row["image"]
                        and isinstance(was.get("pinMatches"), list)):
                    row.update({k: was[k] for k in
                                ("sim", "visual_similarity", "pinMatches", "pin", "pinUrl", "pinKey")
                                if k in was})
                    row["pinKey"] = pin_key
                    row["pinMatchImageKey"] = pin_image_key(row["image"])
                else:
                    for field in ("sim", "visual_similarity", "pinMatches", "pin", "pinUrl",
                                  "pinKey", "pinMatchImageKey"):
                        row.pop(field, None)
                    todo.append(row)
            with_photo = balanced_match_batch(todo, MATCH_LIMIT)
            selected_ids = {row.get("id") for row in with_photo}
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
                listing_vectors = model.encode(images, normalize_embeddings=True)
                scores = model.calibrate(listing_vectors @ pin_vectors.T)
                auxiliary_scores = vision.auxiliary_similarity(
                    images, [pin["img"] for pin in pins]
                )
                listing_tags = (model.tags(listing_vectors) if model.config.get("image_tags")
                                else [{} for _ in batch])
                for row, s, listing_image, tags, auxiliary_row in zip(
                        batch, scores, images, listing_tags, auxiliary_scores):
                    fingerprint = image_fingerprint(listing_image)
                    exact_indices = {
                        index for index, pin in enumerate(pins)
                        if pin.get("fingerprint") == fingerprint
                    }
                    matches = rank_pin_matches(
                        s, pins, limit=5, threshold=0.0,
                        listing=vision.fill(row, tags), exact_indices=exact_indices,
                        feedback=shared_feedback, listing_key=row.get("id"),
                        auxiliary_scores=auxiliary_row,
                    )
                    qualified_matches = [m for m in matches if m.get("qualified_visual_match") is True and not m.get("image_reuse_warning")]
                    row["sim"] = max((m["sim"] for m in qualified_matches), default=0.0)
                    row["visual_similarity"] = row["sim"]
                    row["pinMatches"] = qualified_matches
                    row["pinKey"] = pin_key
                    row["pinMatchImageKey"] = pin_image_key(row.get("image"))
                    row.pop("pin", None)
                    row.pop("pinUrl", None)
                    if qualified_matches:
                        top_src = str(qualified_matches[0].get("src") or "").strip()
                        top_url = str(qualified_matches[0].get("url") or "").strip()
                        if top_src:
                            row["pin"] = top_src
                        if top_url:
                            row["pinUrl"] = top_url                          
                print(
                    f"Visual matching progress: {min(start + len(batch), len(with_photo))}/"
                    f"{len(with_photo)} selected listing photos processed",
                    flush=True,
                )
            processed_this_run = sum(
                1 for row in with_photo
                if row.get("id") in selected_ids
                and row.get("pinKey") == pin_key
                and row.get("pinMatchImageKey") == pin_image_key(row.get("image"))
            )
            print(f"Pinterest batch saved: {processed_this_run}/{len(selected_ids)} selected photos completed.", flush=True)
        except Exception as e:
            print("::warning::Photo comparison failed; publishing listings without new match scores:", e)
            matching_error = str(e)[:180]
    
    # Re-score cached matches too: unchanged listing photos must still respond to new visitor feedback.
    if shared_feedback and pins:
        pins_by_src = {str(pin.get("src") or "").strip(): pin for pin in pins if pin.get("src")}
        feedback_rows = 0
        for row in listings:
            cached = row.get("pinMatches")
            if not isinstance(cached, list) or not cached:
                continue
            cached_pins, cached_scores, cached_auxiliary_scores = [], [], []
            for match in cached:
                if not isinstance(match, dict):
                    continue
                pin = pins_by_src.get(str(match.get("src") or "").strip())
                if pin is None:
                    continue
                cached_pins.append(pin)
                cached_scores.append(match.get("raw_sim", match.get("sim", 0)))
                cached_auxiliary_scores.append(
                    match.get("auxiliary_visual_similarity", match.get("raw_sim", match.get("sim", 0)))
                )
            if not cached_pins:
                continue
            reranked = rank_pin_matches(
                cached_scores, cached_pins, limit=5, threshold=0.0,
                listing=row, feedback=shared_feedback, listing_key=row.get("id"),
                auxiliary_scores=cached_auxiliary_scores,
            )
            qualified = [item for item in reranked
                         if item.get("qualified_visual_match") is True
                         and not item.get("image_reuse_warning")]
            row["pinMatches"] = qualified
            row["sim"] = max((item.get("sim", 0) for item in qualified), default=0.0)
            row["visual_similarity"] = row["sim"]
            row.pop("pin", None)
            row.pop("pinUrl", None)
            if qualified:
                if qualified[0].get("src"):
                    row["pin"] = qualified[0]["src"]
                if qualified[0].get("url"):
                    row["pinUrl"] = qualified[0]["url"]
            feedback_rows += 1
        print(f"Shared feedback applied to {feedback_rows} cached listing matches.", flush=True)

    shop_state = shop_all_progress(listings)
    if PIN_KINDS:
        import pin_kinds
        shop_state["pin_kinds"] = PIN_KINDS
        shop_state["pin_sections"] = {src: pin_kinds.KINDS[kind][1] for src, kind in PIN_KINDS.items()}
    if previous_shop_all.get("archetype_matching"):
        shop_state["archetype_matching"] = previous_shop_all["archetype_matching"]
    pin_progress = pinterest_match_progress(
        listings, pin_key, pin_reference_count, MATCH_LIMIT,
        processed_this_run=processed_this_run, checked=NOW,
    )
    shop_state["pinterest_matching"] = pin_progress
    if PINTEREST_DIAGNOSTICS:
        shop_state["pinterest_connection"] = PINTEREST_DIAGNOSTICS
    sources = [source for source in sources if source.get("name") != "Pinterest image matching"]
    sources.append({
        "name": "Pinterest image matching",
        "status": "error" if matching_error else "ok" if pin_progress["status"] == "complete" else (
            "partial" if pin_progress["status"] == "pending" else "unavailable"
        ),
        "count": pin_progress["processed"],
        "message": (
            f'{pin_progress["processed"]}/{pin_progress["photo_listings"]} listing photos matched; '
            f'{pin_progress["pending"]} still queued; {pin_progress["reference_count"]} reference photos loaded'
            + (f"; comparison failed: {matching_error}" if matching_error else "")
        ),
        "checked": NOW,
    })
    keep = sorted(shop_state.pop("listings"), key=lambda x: (
        bool(x.get("active")),
        x.get("shop_all_match_tier") == "pinterest",
        float(x.get("visual_similarity", 0) or 0),
        bool(x.get("search_fit")),
    ), reverse=True)
    if STAGE != "match":
        shop_state["search_strategy"] = "rotating authorized visible marketplace query batches"
        shop_state["search_expansion_status"] = (
            "target_met" if shop_state["target_met"] else
            "expanding" if marketplace_search_succeeded else "source_limited"
        )
    broken = [x["name"] for x in sources if x["status"] == "error"]
    # Publish a durable marketplace checkpoint before slower historical/public research.
    write(keep, updated, sources, sales=match_sales if STAGE == "match" else [], shop_all=shop_state)
    print(f"MARKETPLACE CHECKPOINT READY: {len(keep)} listings; {shop_state['pinterest_matched_active']}/{TARGET_MATCHED} active Pinterest matches at 50%+; research can continue.", flush=True)
    if matching_error and STAGE == "match" and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write("failed=true\n")
    if STAGE in {"marketplace", "match"}:
        raise SystemExit(1 if matching_error and STAGE == "match" else 0)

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
    # Preserve curated newspaper notices and manually verified public sale events
    # independently of the rolling archive collector cache.
    for seed_name in ("data/newspaper_sales_seed.json", "data/verified_local_sale_seeds.json"):
        seed_file = pathlib.Path(seed_name)
        if seed_file.exists():
            try:
                seed_archive = json.loads(seed_file.read_text(encoding="utf-8"))
                archive_by_id.update({x.get("id"): x for x in seed_archive.get("events", []) if x.get("id")})
            except Exception as seed_exc:
                print(f"::warning::Curated sale seed {seed_name} could not be loaded: {str(seed_exc)[:160]}")
    archive_by_id.update({x.get("id"): x for x in historical_events if x.get("id")})
    historical_events = list(archive_by_id.values())
    archive_file.parent.mkdir(exist_ok=True)
    archive_file.write_text(json.dumps({"updated": NOW, "events": historical_events}, ensure_ascii=False), encoding="utf-8")
except Exception as exc:
    print("::warning::Historical archive cache could not be updated:", str(exc)[:180])

# Include current local sale discoveries as well as archived and collector-discovered events.
local_sale_events = load_sale_event_rows("data/local_sales.json")
previous_geocoded = load_sale_event_rows("data/geocoded_sales.json")
event_by_id = {}
for row in [*historical_events, *local_sale_events, *sale_candidates]:
    key = row.get("id") or row.get("url") or row.get("title")
    if not key:
        continue
    event_by_id[key] = {**event_by_id.get(key, {}), **row}

# Keep a prior successful geocode when the event's published location has not changed.
location_fields = ("address", "street_address", "neighborhood", "neighbourhood",
                   "city", "state", "zip", "postal_code")
coordinate_fields = (
    "latitude", "longitude", "distance_miles", "within_search_radius",
    "geocode_status", "geocode_precision", "map_precision", "geocoder",
    "geocode_confidence", "matched_neighborhood", "geoid", "state_fips",
    "county_fips", "tract", "block_group",
)
for old in previous_geocoded:
    key = old.get("id") or old.get("url") or old.get("title")
    current = event_by_id.get(key)
    if not current or old.get("latitude") is None or old.get("longitude") is None:
        continue
    if all(old.get(field) == current.get(field) for field in location_fields):
        for field in coordinate_fields:
            if old.get(field) is not None:
                current[field] = old[field]

try:
    sale_events = enrich_sale_events(list(event_by_id.values()))
    save_geocoded_sale_events(sale_events, path="data/geocoded_sales.json", updated=NOW)
    print(
        f"Geocoded sale snapshot saved: {sum(1 for row in sale_events if row.get('latitude') is not None and row.get('longitude') is not None)}/{len(sale_events)} events have coordinates.",
        flush=True,
    )
except Exception as exc:
    print("::warning::Sale event geocoding/enrichment unavailable:", str(exc)[:180], flush=True)
    sale_events = list(event_by_id.values())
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
