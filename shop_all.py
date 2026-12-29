"""Shop All qualification, freshness, and ranking rules."""
import datetime
import hashlib
from email.utils import parsedate_to_datetime

TARGET_MATCHED = 200
MIN_PINTEREST_MATCH = 0.50
ACTIVE_MAX_AGE_HOURS = 36


def visual_score(row):
    """Return the strongest corroborated, non-reused Pinterest match only."""
    scores = [
        float(match.get("sim", 0) or 0)
        for match in (row.get("pinMatches") or [])
        if isinstance(match, dict)
        and match.get("qualified_visual_match") is True
        and not match.get("image_reuse_warning")
    ]
    return max(0.0, min(1.0, max(scores, default=0.0)))

def _checked_at(value):
    if not value:
        return None
    try:
        stamp = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        try:
            stamp = parsedate_to_datetime(str(value))
        except (TypeError, ValueError, OverflowError):
            return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=datetime.timezone.utc)
    return stamp.astimezone(datetime.timezone.utc)


def is_active(row, now=None):
    """Only count listings freshly returned by a live source as active."""
    if row.get("active") is False:
        return False
    if row.get("availability_status") in {"sold", "ended", "removed", "unverified", "stale"}:
        return False
    checked = _checked_at(row.get("checked"))
    if checked is None:
        return row.get("active") is True
    now = now or datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    age = now.astimezone(datetime.timezone.utc) - checked
    return datetime.timedelta(0) <= age <= datetime.timedelta(hours=ACTIVE_MAX_AGE_HOURS)


def has_pinterest_match(row):
    qualifying_refs = [
        match for match in (row.get("pinMatches") or [])
        if isinstance(match, dict) and match.get("qualified_visual_match") is True
        and float(match.get("sim", 0) or 0) >= MIN_PINTEREST_MATCH
    ]
    return bool(qualifying_refs) and any(not match.get("image_reuse_warning") for match in qualifying_refs)


def annotate(row, now=None):
    row = dict(row)
    row["active"] = is_active(row, now)
    score = visual_score(row)
    row["visual_similarity"] = round(score, 3)
    row["shop_all_match_tier"] = (
        "pinterest" if row["active"] and score >= MIN_PINTEREST_MATCH and has_pinterest_match(row)
        else "search" if row["active"] and row.get("search_fit")
        else "unverified" if not row["active"]
        else "below_threshold"
    )
    return row


def progress(rows, now=None):
    current = [annotate(row, now) for row in rows]
    active = [row for row in current if row["active"]]
    matched = [row for row in active if row["shop_all_match_tier"] == "pinterest"]
    fallback = [row for row in active if row["shop_all_match_tier"] == "search"]
    return {
        "target": TARGET_MATCHED,
        "minimum_pinterest_match": MIN_PINTEREST_MATCH,
        "active_listings": len(active),
        "pinterest_matched_active": len(matched),
        "search_parameter_fallbacks": len(fallback),
        "remaining_to_target": max(0, TARGET_MATCHED - len(matched)),
        "target_met": len(matched) >= TARGET_MATCHED,
        "listings": current,
    }


def next_search_page(current_page, qualified_count):
    """Rotate deeper eBay pages so active results stay fresh after the target is met."""
    try:
        page = max(1, int(current_page))
    except (TypeError, ValueError):
        page = 1
    return 1 if page >= 35 else page + 1


def balanced_match_batch(rows, limit=600):
    """Spread each run's image-scoring budget across marketplaces and shop feeds."""
    if limit <= 0:
        return []
    groups = {}
    for row in rows:
        source = str(row.get("source") or row.get("platform") or "Other")
        groups.setdefault(source, []).append(row)
    selected = []
    sources = sorted(groups)
    while len(selected) < limit:
        added = False
        for source in sources:
            if groups[source] and len(selected) < limit:
                selected.append(groups[source].pop(0))
                added = True
        if not added:
            break
    return selected


def pin_image_key(image_url):
    """Fingerprint the exact listing-photo URL used by a Pinterest comparison."""
    if not image_url:
        return ""
    return hashlib.sha256(str(image_url).strip().encode("utf-8")).hexdigest()[:16]


def pinterest_match_progress(rows, reference_key, reference_count, batch_limit,
                             processed_this_run=0, checked=None):
    """Count listing photos completed against one stable Pinterest reference set."""
    photo_rows = [row for row in rows if row.get("image")]
    completed = []
    if reference_key and reference_count:
        completed = [
            row for row in photo_rows
            if row.get("pinKey") == reference_key
            and row.get("pinMatchImageKey") == pin_image_key(row.get("image"))
        ]
    total = len(photo_rows)
    processed = len(completed)
    pending = max(0, total - processed)
    status = (
        "no_photo_listings" if total == 0 else
        "waiting_for_pins" if not reference_key or not reference_count else
        "complete" if pending == 0 else "pending"
    )
    return {
        "status": status,
        "reference_key": reference_key or None,
        "reference_count": int(reference_count or 0),
        "photo_listings": total,
        "processed": processed,
        "pending": pending,
        "processed_this_run": int(processed_this_run or 0),
        "batch_limit": int(batch_limit or 0),
        "checked": checked,
    }


CARRIED_MATCH_FIELDS = (
    "sim", "visual_similarity", "pinMatches", "pin", "pinUrl", "pinKey", "pinMatchImageKey",
    "pinArchetypeMatches", "pinArchetypeKey", "pinArchetypeImageKey",
)


def carry_match_results(rows, previous):
    """Keep matching metadata when a refreshed listing still uses the same photo."""
    earlier = {row.get("id"): row for row in previous if row.get("id")}
    for row in rows:
        old = earlier.get(row.get("id"))
        if old and row.get("image") and old.get("image") == row.get("image"):
            row.update({key: old[key] for key in CARRIED_MATCH_FIELDS if key in old and key not in row})
