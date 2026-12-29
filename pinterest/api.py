"""Read-only Pinterest API v5 importer for boards owned by the authorized account.

Provide a Pinterest OAuth access token as a GitHub Actions secret. Supported
secret names are PINTEREST_ACCESS_TOKEN, PINTEREST_API_KEY_TOKEN, and
PINTREST_API_KEY_TOKEN. The token is never written to listing data or logs.
Requests are opt-in and read-only.
"""
import os
import time
import requests

API = "https://api.pinterest.com/v5"
EXCLUDED_SECTION_NAMES = {"baby me"}
TARGET_BOARD_NAMES = {"outfits", "twinkle toes", "bags baby", "on top", "bottom bitches"}


def _normalized_board_name(value):
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in str(value or "")).split())

TOKEN_ENV_VARS = (
    "PINTEREST_ACCESS_TOKEN",
    "PINTEREST_API_KEY_TOKEN",
    "PINTREST_API_KEY_TOKEN",
)
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
RETRY_ATTEMPTS = 5
AUTH_ERROR_STATUSES = {401, 403, 423}

def access_tokens():
    """Return every configured Actions token candidate, preserving secret priority."""
    candidates, seen = [], set()
    for name in TOKEN_ENV_VARS:
        value = os.getenv(name, "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        candidates.append((name, value))
    return candidates


def access_token():
    """Resolve the first configured token without exposing its value."""
    candidates = access_tokens()
    return candidates[0][1] if candidates else ""


def _request(path, token, params=None, timeout=25):
    for attempt in range(RETRY_ATTEMPTS):
        try:
            response = requests.get(
                API + path,
                headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
                params=params or {},
                timeout=timeout,
            )
            if response.status_code in RETRYABLE_STATUSES and attempt < RETRY_ATTEMPTS - 1:
                retry_after = response.headers.get("Retry-After", "")
                try:
                    delay = min(30.0, max(0.0, float(retry_after)))
                except ValueError:
                    delay = min(30.0, 2.0 ** attempt)
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.JSONDecodeError, ValueError):
            raise
        except requests.RequestException as exc:
            response = getattr(exc, "response", None)
            if attempt == RETRY_ATTEMPTS - 1 or (
                response is not None and response.status_code not in RETRYABLE_STATUSES
            ):
                raise
            time.sleep(1.0 * (attempt + 1))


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
    items, bookmark, seen_bookmarks = [], None, set()
    while len(items) < limit:
        params = {"page_size": min(100, limit - len(items))}
        if bookmark:
            params["bookmark"] = bookmark
        payload = _request(path, token, params)
        page = payload.get("items") or []
        items.extend(page[:limit - len(items)])
        bookmark = payload.get("bookmark")
        if not bookmark or not page or bookmark in seen_bookmarks:
            break
        seen_bookmarks.add(bookmark)
    return items


def _clean_pin_url(value):
    url = str(value or "").strip()
    return url if url.startswith(("http://", "https://")) else ""



def _pin_key(pin):
    if not isinstance(pin, dict):
        return ""
        
    return str(pin.get("id") or pin.get("link") or "").strip()


def load_board_pins(token=None, max_boards=200, max_pins_per_board=3000, max_total_pins=3000):
    """Return up to 3,000 normalized reference pins, excluding the Baby Me section.

    Pinterest board sections are fetched individually so the Baby Me section can
    be excluded without discarding the user's other outfit-reference sections.
    Board-level pins are also read for unsectioned pins; duplicates are removed.
    """
    candidates = [("explicit", token.strip())] if token and token.strip() else access_tokens()
    if not candidates:
        return []
    boards, token, accepted_name, auth_error = None, "", "", None
    for secret_name, candidate in candidates:
        try:
            boards = _paged_items("/boards", candidate, max_boards)
            token, accepted_name = candidate, secret_name
            break
        except requests.HTTPError as exc:
            response = getattr(exc, "response", None)
            if response is not None and response.status_code in AUTH_ERROR_STATUSES:
                auth_error = exc
                print(
                    f"Pinterest token in {secret_name} was rejected (HTTP {response.status_code}); "
                    "trying the next configured token.",
                    flush=True,
                )
                continue
            raise
    if not token:
        if auth_error:
            status_code = getattr(getattr(auth_error, "response", None), "status_code", None)
            print(
                f"Pinterest API returned HTTP {status_code}; skipping API v5 and "
                "using per-board RSS + local Pins/ fallback.",
                flush=True,
            )
            raise auth_error
        return []
    print(f"Pinterest accepted the {accepted_name} credential.", flush=True)
    # Import only the five explicitly requested reference boards. The
    # WrightCountryQue collection is handled through its dedicated local
    # Pins/ folder path, not by importing every board on the API account.
    selected = [
        board for board in boards
        if {_normalized_board_name(board.get("name")), _normalized_board_name(
            str(board.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
        )} & TARGET_BOARD_NAMES
    ]
    found_names = [str(board.get("name") or "") for board in selected]
    print(
        f"Pinterest API authenticated; account boards={len(boards)}, "
        f"target boards found={len(selected)}: {', '.join(found_names) or 'none'}",
        flush=True,
    )
    if not selected:
        raise LookupError(
            "Pinterest API authenticated but none of the configured original boards "
            "were found. Check the account and board names."
        )
    output, seen, global_excluded, board_batches = [], set(), set(), []

    for board in selected:
        board_id = str(board.get("id") or "")
        board_name = str(board.get("name") or "Pinterest")
        board_url = str(board.get("url") or "")
        board_slug = board_url.rstrip("/").rsplit("/", 1)[-1]
        board_names = {_normalized_board_name(board_name), _normalized_board_name(board_slug)}
        if not board_id or not (board_names & TARGET_BOARD_NAMES):
            continue
        print(f"Pinterest board selected: {board_name}", flush=True)

        section_items = []
        try:
            sections = _paged_items(f"/boards/{board_id}/sections", token, max_pins_per_board)
        except requests.HTTPError as exc:
            # Some older/limited board permissions may not expose sections.
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code == 403:
                print(
                    f"Pinterest board sections endpoint returned HTTP 403; skipping without bypassing access controls.",
                    flush=True,
                )
            elif status_code != 404:
                raise exc
            sections = []

        for section in sections:
            section_id = str(section.get("id") or "")
            section_name = str(section.get("name") or "")
            if not section_id:
                continue
            try:
                section_pins = _paged_items(
                    f"/boards/{board_id}/sections/{section_id}/pins",
                    token, max_pins_per_board,
                )
            except requests.HTTPError as exc:
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code == 403:
                    print(
                        f"Pinterest section pins endpoint returned HTTP 403; skipping without bypassing access controls.",
                        flush=True,
                    )
                elif status_code != 404:
                    raise exc
                continue
            if _normalized_board_name(section_name) in EXCLUDED_SECTION_NAMES or section_name.strip().casefold() in EXCLUDED_SECTION_NAMES:
                global_excluded.update(_pin_key(pin) for pin in section_pins if _pin_key(pin))
            else:
                section_items.extend({**pin, "_section_name": section_name} for pin in section_pins)

        # Board-level endpoint also returns unsectioned pins. Deduplication below
        # protects against APIs/accounts that include section pins in this response.
        try:
            board_pins = _paged_items(f"/boards/{board_id}/pins", token, max_pins_per_board)
        except requests.HTTPError as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code == 403:
                print(
                    f"Pinterest board pins endpoint returned HTTP 403; skipping without bypassing access controls.",
                    flush=True,
                )
            elif status_code != 404:
                raise exc
            board_pins = []
        board_batches.append((board_name, section_items + board_pins))

    for board_name, candidates in board_batches:
        if len(output) >= max_total_pins:
            break
        board_seen = set()
        for pin in candidates:
            if not isinstance(pin, dict):
                continue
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
                "url": _clean_pin_url(pin.get("link")),                
                "board": board_name,
                "section": str(pin.get("_section_name") or ""),
                "title": str(pin.get("title") or "").strip(),
                "description": str(pin.get("description") or "").strip(),
                "pin_id": str(pin.get("id") or "").strip(),
            })
            if key:
                seen.add(key)
    print(
        f"Pinterest import complete: {len(output)} image references from "
        f"{len(selected)} requested reference boards.",
        flush=True,
    )
    if not output:
        raise LookupError(
            "Pinterest API authenticated and found the original boards, "
            "but returned no usable pin images."
        )
    return output
