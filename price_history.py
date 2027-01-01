"""Track observed asking-price changes for active Attic Radar listings.

This is not a sold-comps or valuation engine. Only USD asking prices are compared.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import re
from decimal import Decimal, InvalidOperation
from typing import Any

EXCLUDED = re.compile(
    r"\b(?:sean(?:\s+john)?|akademiks|mystery|surprise\s+(?:box|bag|bundle|lot)|"
    r"grab[\s-]?bag|blind\s+(?:box|bag|bundle|lot)|unknown\s+(?:bundle|lot|bag|box))\b",
    re.I,
)
PRICE_RE = re.compile(r"(?<![A-Za-z])(?:\$\s*)?([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?![0-9])")
MAX_SNAPSHOTS = 60
MAX_DROP_EVENTS = 500
DROP_RETENTION_DAYS = 30


def parse_price(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            return None
        try:
            amount = Decimal(str(value))
        except InvalidOperation:
            return None
    else:
        raw = str(value).strip()
        matches = list(PRICE_RE.finditer(raw))
        # Ranges, bundles with multiple amounts, and "was/now" strings are ambiguous.
        if len(matches) != 1:
            return None
        try:
            amount = Decimal(matches[0].group(1).replace(",", ""))
        except InvalidOperation:
            return None
    if amount <= 0:
        return None
    return amount.quantize(Decimal("0.01"))


def _iso(value: dt.datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.timezone.utc)
    return value.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _time(value: Any) -> dt.datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def build_price_history(
    listings: list[dict[str, Any]],
    history_doc: dict[str, Any] | None = None,
    drops_doc: dict[str, Any] | None = None,
    now: dt.datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    now = now.astimezone(dt.timezone.utc)
    stamp = _iso(now)

    raw_records = (history_doc or {}).get("listings", {})
    records = dict(raw_records) if isinstance(raw_records, dict) else {}
    raw_drops = (drops_doc or {}).get("drops", [])
    drops = [dict(x) for x in raw_drops if isinstance(x, dict)] if isinstance(raw_drops, list) else []
    current_ids: set[str] = set()

    for item in listings if isinstance(listings, list) else []:
        if not isinstance(item, dict) or item.get("active") is False:
            continue
        item_id = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        if not item_id or not title or EXCLUDED.search(" ".join((title, str(item.get("brand") or ""), str(item.get("description") or "")))):
            continue
        currency = str(item.get("price_currency") or "").strip().upper()
        if currency != "USD":
            continue
        price = parse_price(item.get("price"))
        if price is None:
            continue

        current_ids.add(item_id)
        record = dict(records.get(item_id) or {})
        snapshots = record.get("history") if isinstance(record.get("history"), list) else []
        snapshots = [dict(x) for x in snapshots if isinstance(x, dict)]
        last = snapshots[-1] if snapshots else None
        previous = parse_price(last.get("price")) if last else None
        last_at = _time(last.get("at")) if last else None

        snapshot_due = (
            last is None
            or previous != price
            or last_at is None
            or (now - last_at).total_seconds() >= 24 * 60 * 60
        )
        if snapshot_due:
            snapshots.append({"at": stamp, "price": f"{price:.2f}", "currency": "USD"})
            snapshots = snapshots[-MAX_SNAPSHOTS:]

        if previous is not None and price < previous:
            amount = previous - price
            percent = (amount / previous * Decimal("100")) if previous else Decimal("0")
            drops.append({
                "id": item_id,
                "title": title,
                "source": str(item.get("platform") or item.get("source") or ""),
                "brand": str(item.get("brand") or ""),
                "category": str(item.get("category") or ""),
                "url": str(item.get("url") or item.get("link") or ""),
                "image": str(item.get("image") or ""),
                "old_price": f"{previous:.2f}",
                "new_price": f"{price:.2f}",
                "drop_amount": f"{amount:.2f}",
                "drop_percent": round(float(percent), 1),
                "currency": "USD",
                "detected_at": stamp,
            })

        record.update({
            "id": item_id,
            "title": title,
            "source": str(item.get("platform") or item.get("source") or ""),
            "brand": str(item.get("brand") or record.get("brand") or ""),
            "category": str(item.get("category") or record.get("category") or ""),
            "url": str(item.get("url") or item.get("link") or ""),
            "image": str(item.get("image") or record.get("image") or ""),
            "currency": "USD",
            "current_price": f"{price:.2f}",
            "first_seen": record.get("first_seen") or stamp,
            "last_seen": stamp,
            "history": snapshots,
        })
        prices = [parse_price(x.get("price")) for x in snapshots]
        valid_prices = [x for x in prices if x is not None]
        if valid_prices:
            record["lowest_observed"] = f"{min(valid_prices):.2f}"
            record["highest_observed"] = f"{max(valid_prices):.2f}"
        records[item_id] = record

    cutoff = now - dt.timedelta(days=DROP_RETENTION_DAYS)
    kept_drops = []
    seen_drop_keys = set()
    for event in sorted(drops, key=lambda x: str(x.get("detected_at") or "")):
        when = _time(event.get("detected_at"))
        if when is None or when < cutoff:
            continue
        key = (str(event.get("id")), str(event.get("old_price")), str(event.get("new_price")), str(event.get("detected_at")))
        if key in seen_drop_keys:
            continue
        seen_drop_keys.add(key)
        kept_drops.append(event)

    # Keep histories for temporarily missing listings, but cap total retained records.
    if len(records) > 20000:
        ordered = sorted(records.items(), key=lambda pair: str(pair[1].get("last_seen") or ""), reverse=True)
        records = dict(ordered[:20000])

    history_out = {
        "updated": stamp,
        "currency": "USD",
        "tracked_listings": len(records),
        "listings": records,
    }
    drops_out = {
        "updated": stamp,
        "retention_days": DROP_RETENTION_DAYS,
        "drops": kept_drops[-MAX_DROP_EVENTS:],
    }
    return history_out, drops_out


def main() -> int:
    data_dir = pathlib.Path("data")
    listings_path = data_dir / "listings.json"
    history_path = data_dir / "price_history.json"
    drops_path = data_dir / "price_drops.json"
    if not listings_path.exists():
        raise SystemExit("data/listings.json is missing")
    current = json.loads(listings_path.read_text(encoding="utf-8-sig"))
    listings = current.get("listings", []) if isinstance(current, dict) else current
    if not isinstance(listings, list):
        raise SystemExit("data/listings.json has no listings array")

    def read(path: pathlib.Path) -> dict[str, Any]:
        try:
            value = json.loads(path.read_text(encoding="utf-8-sig"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    history, drops = build_price_history(listings, read(history_path), read(drops_path))
    data_dir.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    drops_path.write_text(json.dumps(drops, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Tracked {history['tracked_listings']} USD listings; retained {len(drops['drops'])} price-drop events.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
