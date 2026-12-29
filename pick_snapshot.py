"""Keep an older Actions cache from replacing newer committed matching progress."""
import json
import pathlib
import shutil
import sys


def _load(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _stamp(data):
    shop_all = (data or {}).get("shop_all")
    progress = shop_all.get("pinterest_matching") if isinstance(shop_all, dict) else None
    if not isinstance(progress, dict):
        progress = {}
    checked = progress.get("checked")
    if checked:
        return 1, str(checked)
    return 0, str((data or {}).get("updated") or "")


def pick(committed_path, current_path):
    committed, current = _load(committed_path), _load(current_path)
    if not committed or not committed.get("listings"):
        return False
    if current and current.get("listings") and _stamp(committed) <= _stamp(current):
        return False

    if current and not committed.get("sales") and current.get("sales"):
        committed["sales"] = current["sales"]
        pathlib.Path(current_path).write_text(json.dumps(committed), encoding="utf-8")
    else:
        shutil.copyfile(committed_path, current_path)
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: pick_snapshot.py COMMITTED_PATH CURRENT_PATH")
    print("Using committed snapshot." if pick(*sys.argv[1:]) else "Keeping cached snapshot.")
