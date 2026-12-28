"""Searches eBay, compares listing photos with your pins (CLIP), writes data/listings.json."""
import base64, datetime, io, json, os, pathlib, re, sys, urllib.parse
import xml.etree.ElementTree as ET
import requests
from PIL import Image, ImageOps

FEEDS = ["https://www.pinterest.com/rightpinkgirl10/outfits.rss"]
QUERIES = [
    "wu wear", "phat farm lot", "rocawear lot", "roca wear", "akademiks", "fubu vintage",
    "90s graphic tee lot", "y2k clothing lot", "designer shoe lot size 11", "shoe collection size 12",
    "vintage leather boots size 10", "old pocketbooks lot", "grandma purses lot",
    "vintage leather purse lot", "etienne aigner lot", "brighton handbag lot",
    "vintage coach bag", "dooney bourke lot", "vintage tapestry bag", "estate jewelry lot",
]
LOCAL = ["vintage clothing", "purse", "shoes size 11"]  # pickup within 50 mi of 21701
API = "https://api.ebay.com"
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
os.chdir(pathlib.Path(__file__).resolve().parent)  # paths below are relative to the repository
OUT = pathlib.Path("data/listings.json")


def write(listings, updated, error=None):
    OUT.parent.mkdir(exist_ok=True)
    data = {"updated": updated, "listings": listings}
    if error:
        data["error"] = error
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(OUT)


def fail(message):
    """Publish an empty, clearly marked file (never stale or made-up listings) and stop."""
    write([], None, "search failed")
    print("::error::" + message)
    print("0 listings found this run")
    sys.exit(1)


def rgb(source):
    return ImageOps.exif_transpose(Image.open(source)).convert("RGB")


def photo(url):
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return rgb(io.BytesIO(r.content))


def load_pins():
    pins = []
    for p in sorted(pathlib.Path("pins").rglob("*")):
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            try:
                pins.append({"src": urllib.parse.quote(p.as_posix()), "url": "", "img": rgb(p)})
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
                    pins.append({"src": m[1], "url": item.findtext("link") or "", "img": photo(m[1])})
                except Exception as e:
                    print("Pin photo skipped:", e)
    return pins


if not os.environ.get("EBAY_ID") or not os.environ.get("EBAY_SECRET"):
    fail("EBAY_ID and EBAY_SECRET are not set. Add them as GitHub Actions secrets.")
try:
    token = requests.post(
        f"{API}/identity/v1/oauth2/token",
        auth=(os.environ["EBAY_ID"].strip(), os.environ["EBAY_SECRET"].strip()),
        data={"grant_type": "client_credentials", "scope": f"{API}/oauth/api_scope"}, timeout=30,
    )
    token.raise_for_status()
    HEAD = {"Authorization": "Bearer " + token.json()["access_token"], "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"}
except requests.HTTPError:
    fail(f"eBay rejected the login ({token.status_code}): {token.text[:200]}")
except Exception as e:
    fail(f"Could not sign in to eBay: {e}")
# Only this run's results are published, so ended or sold items drop off the site.
found, succeeded, failed = {}, 0, 0


def search(q=None, img=None, local=False):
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
            params = {"q": q, "limit": 25, "sort": "newlyListed"}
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
        found[key] = {
            "id": key, "title": it["title"], "price": price, "ship": 0 if near else ship,
            "image": image, "url": it["itemWebUrl"], "platform": "eBay",
            "condition": it.get("condition", ""), "listed": it.get("itemCreationDate", ""),
            "offers": "BEST_OFFER" in it.get("buyingOptions", []),
            "local": near,
        }


pins = load_pins()
print(len(pins), "pins loaded")
for q in QUERIES:
    search(q)
for q in LOCAL:
    search(q, local=True)
for pin in pins[:80]:
    search(img=pin["img"])
print(succeeded, "searches succeeded,", failed, "failed")
if not succeeded:
    fail("No eBay search succeeded. See the errors above.")

if pins and found:
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("clip-ViT-B-32")
        pin_vectors = model.encode([p["img"] for p in pins], normalize_embeddings=True)
        rows = list(found.values())
        for start in range(0, len(rows), 64):  # small batches keep memory low
            batch, images = [], []
            for row in rows[start:start + 64]:
                try:
                    images.append(photo(row["image"]))
                    batch.append(row)
                except Exception as e:
                    print("Photo skipped:", e)
            if not images:
                continue
            scores = model.encode(images, normalize_embeddings=True) @ pin_vectors.T
            for row, s in zip(batch, scores):
                best = int(s.argmax())
                row["sim"] = round(float(s[best]), 3)
                if s[best] >= 0.74:
                    row["pin"], row["pinUrl"] = pins[best]["src"], pins[best]["url"]
    except Exception as e:
        print("::warning::Photo comparison failed; publishing listings without match scores:", e)

keep = sorted(found.values(), key=lambda x: x.get("sim", 0), reverse=True)
write(keep, NOW)
print(len(keep), "listings found this run")
