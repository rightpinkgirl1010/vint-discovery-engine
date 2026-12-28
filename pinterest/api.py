"""Read-only Pinterest API v5 importer for boards owned by the authorized account.

Provide PINTEREST_ACCESS_TOKEN as a GitHub Actions secret. The token is never
written to listing data or logs. Requests are opt-in and read-only.
"""
import os
import requests

API = "https://api.pinterest.com/v5"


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


def load_board_pins(token=None, max_boards=200, max_pins_per_board=300, max_total_pins=1000):
    """Return normalized board pin image records; no writes or token persistence."""
    token = (token or os.getenv("PINTEREST_ACCESS_TOKEN", "")).strip()
    if not token:
        return []
    boards, bookmark = [], None
    while len(boards) < max_boards:
        params = {"page_size": min(100, max_boards - len(boards))}
        if bookmark:
            params["bookmark"] = bookmark
        payload = _request("/boards", token, params)
        boards.extend(payload.get("items") or [])
        bookmark = payload.get("bookmark")
        if not bookmark:
            break
    output = []
    for board in boards[:max_boards]:
        if len(output) >= max_total_pins:
            break
        board_id = str(board.get("id") or "")
        board_name = str(board.get("name") or "Pinterest")
        if not board_id:
            continue
        bookmark = None
        count = 0
        while count < max_pins_per_board:
            params = {"page_size": min(100, max_pins_per_board - count, max_total_pins - len(output))}
            if bookmark:
                params["bookmark"] = bookmark
            payload = _request(f"/boards/{board_id}/pins", token, params)
            pins = payload.get("items") or []
            for pin in pins:
                if len(output) >= max_total_pins:
                    break
                src = _image_url(pin.get("media"))
                if src:
                    output.append({
                        "src": src,
                        "url": str(pin.get("link") or ""),
                        "board": board_name,
                        "title": str(pin.get("title") or ""),
                        "description": str(pin.get("description") or ""),
                        "pin_id": str(pin.get("id") or ""),
                    })
            count += len(pins)
            bookmark = payload.get("bookmark")
            if not bookmark or not pins:
                break
    return output
