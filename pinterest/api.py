"""Read-only Pinterest API v5 importer for boards owned by the authorized account.

Provide PINTEREST_ACCESS_TOKEN as a GitHub Actions secret. The token is never
written to listing data or logs. Requests are opt-in and read-only.
"""
import os
import requests

API = "https://api.pinterest.com/v5"
EXCLUDED_SECTION_NAMES = {"baby me"}


def _request(path, token, params=None, timeout=25):
    response = requests.get(
        API + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
        params=params or {},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def _image_url(media):
    images = (media or {}).get("images") or {}
    preferred = ("originals", "orig", "1200x", "600x", "400x")
    for key in preferred:
        item = images.get(key)
        if isinstance(item, dict) and str(item.get("url", "")).startswith("https://"):
            return item["url"]
    candidates = [
        item.get("url") for item in images.values()
        if isinstance(item, dict) and str(item.get("url", "")).startswith("https://")
    ]
    return candidates[0] if candidates else ""


def _paged_items(path, token, limit):
    """Read a paginated Pinterest collection, respecting a hard per-collection cap."""
    items, bookmark = [], None
    while len(items) < limit:
        params = {"page_size": min(100, limit - len(items))}
        if bookmark:
            params["bookmark"] = bookmark
        payload = _request(path, token, params)
        page = payload.get("items") or []
        items.extend(page[:limit - len(items)])
        bookmark = payload.get("bookmark")
        if not bookmark or not page:
            break
    return items


def _pin_key(pin):
    return str(pin.get("id") or pin.get("link") or "")


def load_board_pins(token=None, max_boards=200, max_pins_per_board=3000, max_total_pins=3000):
    """Return up to 3,000 normalized reference pins, excluding the Baby Me section.

    Pinterest board sections are fetched individually so the Baby Me section can
    be excluded without discarding the user's other outfit-reference sections.
    Board-level pins are also read for unsectioned pins; duplicates are removed.
    """
    token = (token or os.getenv("PINTEREST_ACCESS_TOKEN", "")).strip()
    if not token:
        return []
    boards = _paged_items("/boards", token, max_boards)
    output, seen, global_excluded = [], set(), set()

    for board in boards:
        if len(output) >= max_total_pins:
            break
        board_id = str(board.get("id") or "")
        board_name = str(board.get("name") or "Pinterest")
        board_url = str(board.get("url") or "")
        board_slug = board_url.rstrip("/").rsplit("/", 1)[-1].casefold()
        # The user's Outfits board contains the clothing/accessory sections used
        # as style references. Ignore unrelated Pinterest boards on the account.
        if (not board_id or
                (board_name.strip().casefold() not in {"outfits", "outfit"}
                 and board_slug not in {"outfits", "outfit"})):
            continue

        section_items = []
        try:
            sections = _paged_items(f"/boards/{board_id}/sections", token, max_pins_per_board)
        except requests.HTTPError as exc:
            # Some older/limited board permissions may not expose sections.
            if getattr(exc.response, "status_code", None) != 404:
                raise
            sections = []

        for section in sections:
            section_id = str(section.get("id") or "")
            section_name = str(section.get("name") or "")
            if not section_id:
                continue
            section_pins = _paged_items(
                f"/boards/{board_id}/sections/{section_id}/pins",
                token, max_pins_per_board,
            )
            if section_name.strip().casefold() in EXCLUDED_SECTION_NAMES:
                global_excluded.update(_pin_key(pin) for pin in section_pins if _pin_key(pin))
            else:
                section_items.extend({**pin, "_section_name": section_name} for pin in section_pins)

        # Board-level endpoint also returns unsectioned pins. Deduplication below
        # protects against APIs/accounts that include section pins in this response.
        board_pins = _paged_items(f"/boards/{board_id}/pins", token, max_pins_per_board)
        candidates = section_items + board_pins
        board_seen = set()
        for pin in candidates:
            if len(output) >= max_total_pins:
                break
            key = _pin_key(pin)
            if key and (key in global_excluded or key in seen or key in board_seen):
                continue
            if key:
                board_seen.add(key)
            src = _image_url(pin.get("media"))
            if not src:
                continue
            output.append({
                "src": src,
                "url": str(pin.get("link") or ""),
                "board": board_name,
                "section": str(pin.get("_section_name") or ""),
                "title": str(pin.get("title") or ""),
                "description": str(pin.get("description") or ""),
                "pin_id": str(pin.get("id") or ""),
            })
            if key:
                seen.add(key)
    return output
