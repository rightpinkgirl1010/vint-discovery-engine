#!/usr/bin/env python3
"""Apply public Attic Radar favorite requests to a Git-backed JSON file."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MARKER = "<!-- attic-radar-favorite-request:v1 -->"
MAX_IDS_PER_REQUEST = 100
MAX_ID_LENGTH = 1024
BLOCKED = re.compile(r"\bsean\b|\bakademiks\b", re.IGNORECASE)
API = "https://api.github.com"


def _get_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("listings", "items", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def public_listing_ids(root: Path = ROOT) -> set[str]:
    """Return IDs that may be saved by a public visitor."""
    result: set[str] = set()
    for filename in ("data/listings.json", "data/featured.json"):
        path = root / filename
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for item in _get_items(payload):
            title = str(item.get("title") or item.get("name") or item.get("item_title") or "")
            description = str(item.get("description") or item.get("summary") or "")
            brand = str(item.get("brand") or item.get("maker") or item.get("manufacturer") or "")
            if BLOCKED.search(" ".join((title, description, brand))):
                continue
            value = next(
                (item.get(key) for key in ("id", "listing_id", "item_id", "url", "listing_url")
                 if item.get(key) not in (None, "")),
                title,
            )
            if value is not None:
                candidate = str(value)
                if candidate and len(candidate) <= MAX_ID_LENGTH:
                    result.add(candidate)
    return result


def parse_request(body: str | None) -> tuple[str, list[str]]:
    """Parse the marked JSON request from an issue body."""
    if not isinstance(body, str) or len(body) > 12000 or MARKER not in body:
        raise ValueError("This issue is not an Attic Radar save/remove request.")
    tail = body.split(MARKER, 1)[1].strip()
    json_line = next((line.strip() for line in tail.splitlines() if line.strip()), "")
    payload = json.loads(json_line)
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("The request format is not supported.")
    action = payload.get("action")
    if action not in ("save", "remove"):
        raise ValueError("The request action must be save or remove.")
    ids = payload.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > MAX_IDS_PER_REQUEST:
        raise ValueError(f"Include between 1 and {MAX_IDS_PER_REQUEST} listing IDs.")
    clean: list[str] = []
    for value in ids:
        if not isinstance(value, str) or not value or len(value) > MAX_ID_LENGTH:
            raise ValueError("A listing ID is invalid.")
        if value.strip() != value or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("A listing ID contains invalid characters.")
        if value not in clean:
            clean.append(value)
    return action, clean


def apply_request(
    favorites: set[str],
    action: str,
    ids: list[str],
    allowed_ids: set[str],
) -> tuple[set[str], list[str], list[str], bool]:
    """Apply only known listing IDs; removals are also allowed for existing IDs."""
    updated = set(favorites)
    accepted: list[str] = []
    rejected: list[str] = []
    for item_id in ids:
        if item_id not in allowed_ids and item_id not in updated:
            rejected.append(item_id)
            continue
        accepted.append(item_id)
        if action == "save":
            updated.add(item_id)
        else:
            updated.discard(item_id)
    return updated, accepted, rejected, updated != favorites


def api_request(token: str, repo: str, method: str, path: str, payload: Any = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        f"{API}/repos/{repo}/{path.lstrip('/')}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "attic-radar-git-favorites",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else None
    except HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:800]
        raise RuntimeError(f"GitHub API {method} {path} returned HTTP {error.code}: {detail}") from error
    except URLError as error:
        raise RuntimeError(f"GitHub API request failed: {error}") from error


def list_open_issues(token: str, repo: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        query = urlencode({"state": "open", "per_page": 100, "page": page})
        batch = api_request(token, repo, "GET", f"issues?{query}") or []
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an unexpected issues response.")
        items.extend(
            issue for issue in batch
            if isinstance(issue, dict) and "pull_request" not in issue
        )
        if len(batch) < 100:
            return items
        page += 1
        if page > 30:
            raise RuntimeError("Stopped after 30 pages of open issues for safety.")


def commit_favorites(ids: set[str], path: Path) -> None:
    payload = {
        "version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ids": sorted(ids),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    commands = (
        ["git", "config", "user.name", "github-actions[bot]"],
        ["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"],
        ["git", "add", "data/favorites.json"],
    )
    for command in commands:
        subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet", "--", "data/favorites.json"],
        cwd=ROOT, check=False,
    )
    if staged.returncode == 0:
        return
    if staged.returncode != 1:
        raise RuntimeError("Could not inspect the staged favorites file.")
    subprocess.run(
        ["git", "commit", "-m", "Update Attic Radar shared saved finds"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    subprocess.run(
        ["git", "push", "origin", "HEAD:main"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )


def dispatch_pages(token: str, repo: str) -> None:
    api_request(
        token, repo, "POST", "actions/workflows/deploy-pages.yml/dispatches", {"ref": "main"}
    )


def finish_issue(token: str, repo: str, issue_number: int, comment: str) -> None:
    api_request(token, repo, "POST", f"issues/{issue_number}/comments", {"body": comment})
    api_request(
        token, repo, "PATCH", f"issues/{issue_number}",
        {"state": "closed", "state_reason": "completed"},
    )


def request_result_note(
    action: str,
    accepted: list[str],
    rejected: list[str],
    before: set[str],
) -> str:
    """Describe actual changes, not merely valid IDs in a repeated request."""
    if action == "save":
        changed_ids = [item_id for item_id in accepted if item_id not in before]
        if changed_ids:
            note = f"Added to the public saved-finds list: {len(changed_ids)} item(s)."
        elif accepted:
            note = "No change was needed; all requested items are already in the public saved-finds list."
        else:
            note = "No changes were made because none of the submitted IDs belong to the current public inventory or saved list."
    else:
        changed_ids = [item_id for item_id in accepted if item_id in before]
        if changed_ids:
            note = f"Removed from the public saved-finds list: {len(changed_ids)} item(s)."
        elif accepted:
            note = "No change was needed; none of the requested items were in the public saved-finds list."
        else:
            note = "No changes were made because none of the submitted IDs belong to the current public inventory or saved list."
    if rejected:
        note += f" Rejected {len(rejected)} unknown or unavailable item ID(s)."
    return note


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not token or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required.", file=sys.stderr)
        return 2

    favorite_path = ROOT / "data" / "favorites.json"
    current: set[str] = set()
    if favorite_path.is_file():
        try:
            existing = json.loads(favorite_path.read_text(encoding="utf-8"))
            values = existing.get("ids", []) if isinstance(existing, dict) else []
            if isinstance(values, list):
                current = {str(value) for value in values if isinstance(value, str) and value}
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Could not read favorites file: {error}") from error

    allowed_ids = public_listing_ids()
    issues = sorted(
        list_open_issues(token, repo),
        key=lambda item: (str(item.get("created_at") or ""), int(item.get("number") or 0)),
    )
    pending: list[tuple[dict[str, Any], str]] = []
    rejected_requests: list[tuple[dict[str, Any], str]] = []
    updated = set(current)
    changed = False

    for issue in issues:
        body = issue.get("body") or ""
        if MARKER not in body:
            continue
        try:
            action, ids = parse_request(body)
            before_request = set(updated)
            updated, accepted, rejected, did_change = apply_request(updated, action, ids, allowed_ids)
            changed = changed or did_change
            note = request_result_note(action, accepted, rejected, before_request)
            pending.append((issue, note))
        except (ValueError, json.JSONDecodeError) as error:
            rejected_requests.append((issue, f"No saved-find changes were made: {error}"))

    if not pending and not rejected_requests:
        print("No open Attic Radar favorite requests.")
        return 0

    if changed:
        commit_favorites(updated, favorite_path)
        print(f"Committed {len(updated)} shared saved-find ID(s) to data/favorites.json.")
        dispatch_pages(token, repo)
        print("Requested a GitHub Pages redeployment.")
    else:
        print("No shared favorites changes were needed; skipped the GitHub Pages redeployment.")

    for issue, note in pending:
        finish_issue(
            token, repo, int(issue["number"]),
            "Attic Radar processed this request. " + note
            + "\n\nThe shared list is stored in data/favorites.json. "
              "The website will show the update after GitHub Pages redeploys.",
        )
    for issue, note in rejected_requests:
        finish_issue(token, repo, int(issue["number"]), note)
    print(f"Closed {len(pending) + len(rejected_requests)} processed request issue(s).")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Favorite request processing failed: {error}", file=sys.stderr)
        raise
