"""New top Pinterest matches and price drops of 10%+, as an RSS feed and an optional Discord message."""
import email.utils
import html
import json
import os
import pathlib

import requests

DATA = pathlib.Path(__file__).with_name("data")
TOP_SCORE, DROP = 0.8, 0.9


def read(name):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def price(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def find(listings, history):
    """Return (key, headline, listing) for everything worth an alert."""
    for row in listings:
        url = str(row.get("url") or "")
        if row.get("active") is False or not url.startswith("https://"):
            continue
        now = price(row.get("price"))
        best = max((price(m.get("sim")) for m in row.get("pinMatches") or []
                    if m.get("qualified_visual_match")), default=0)
        if best >= TOP_SCORE:
            yield f"match|{row.get('id')}", f"{best:.0%} match · ${now:.0f} · {row.get('title')}", row
        was = max((price(o.get("price")) for o in history.get(row.get("id"), [])), default=0)
        if now and was and now <= was * DROP:
            yield f"drop|{row.get('id')}|{now:.2f}", f"Down to ${now:.0f} from ${was:.0f} · {row.get('title')}", row


def rss(items):
    entries = "".join(
        f"<item><title>{html.escape(i['title'])}</title><link>{html.escape(i['url'])}</link>"
        f"<guid isPermaLink=\"false\">{html.escape(i['key'])}</guid><pubDate>{i['date']}</pubDate></item>"
        for i in items)
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Attic Radar alerts</title>'
            "<link>https://rightpinkgirl1010.github.io/vint-discovery-engine/</link>"
            f"<description>Top matches and price drops</description>{entries}</channel></rss>")


def main(post=requests.post):
    state = read("alerts_state.json")
    first = not state
    seen = set(state.get("seen", []))
    history = {**read("bag_price_history.json").get("items", {}), **read("shoe_price_history.json").get("items", {})}
    now = email.utils.formatdate(usegmt=True)
    new = [{"key": key, "title": title, "url": row["url"], "date": now}
           for key, title, row in find(read("listings.json").get("listings", []), history) if key not in seen]
    if not new and not first:
        print("Nothing new.")
        return False
    items = (new + state.get("items", []))[:50]
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "")
    sent = {i["key"] for i in new}
    if webhook and not first:  # the first run only fills the feed, to avoid a flood
        batch = new[:10]
        text = "\n".join(f"• {i['title'][:120]}\n<{i['url']}>" for i in batch)
        try:
            post(webhook, json={"content": text[:2000], "allowed_mentions": {"parse": []}}, timeout=15).raise_for_status()
            sent = {i["key"] for i in batch}  # the rest go out next run
        except Exception as exc:
            print("::warning::Discord post failed:", type(exc).__name__)
            sent = set()
    (DATA / "alerts.xml").write_text(rss(items), encoding="utf-8")
    (DATA / "alerts_state.json").write_text(json.dumps({"seen": sorted(seen | sent)[-5000:], "items": items}), encoding="utf-8")
    print(f"{len(new)} new alerts.")
    return True


if __name__ == "__main__":
    main()
