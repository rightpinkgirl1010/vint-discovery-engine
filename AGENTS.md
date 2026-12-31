# AGENTS.md — Read First Before Editing This Repository

> **STOP / READ FIRST**
> - **ALWAYS STAY UP TO DATE FIRST:** Before planning or making any edits, every AI agent and contributor MUST check the latest `main` branch commits, open PRs, and current CI status (never rely on stale memory, old snapshots, or assumed branch state). Whenever a PR merges or a major feature/status changes (e.g., an item moves from "Still missing" to "In the build"), update the checklist/status in `AGENTS.md` in that same PR so the next agent always has the live truth.
> - **`attic-radar-two` is the active Attic Radar spec.**
> - **`auction-radar/` v9 (commit `d7ff109`) is already on `main`.**
> - **Do NOT overwrite, rename, delete, or regress working features.**
> - **Do NOT push breaking changes directly to `main`.** Always create a feature branch, open a PR, and keep CI checks (`tests`, `feature-tests`, `change-oversight`) green. Never force-push or bypass CI.

## Standing Product Rules

- **Free / zero-cost stack only:** No paid APIs and no Cloudflare R2.
- **No emojis in UI:** Keep all interface labels, buttons, tags, and messages emoji-free.
- **Color-dot user attribution only:** Use `ownerColor` color dots for per-user attribution; do **not** add text name labels or name inputs.
- **Separate `localStorage` keys:** Keep storage namespaces isolated; do not mix or collide keys across features or workspaces.
- **Listing exclusions:** Exclude `Sean John`, `Akademiks`, and mystery listings.
- **Pinterest board scoping:** Keep Pinterest boards strictly scoped; exclude `baby me`, `feed.rss`, and `rightpinkgirl1010`.
- **Respect `robots.txt`:** Do **not** scrape ShopGoodwill.

## Already in the Build (Do NOT Break)

- Radar view, closest matches, and list view
- Reference pin beside each find with photo and link
- Search + price / bags / shoes / clothes filters + clear
- Sales by direction and distance from Frederick
- Trunk statuses (`Wanted` / `Watching` / `Bought` / `Passed`)
- Hide + undo fling
- Saved searches + new-match flags
- Discord alerts
- Notion export
- Sister separation + file share
- Face-off comparison
- Brand exclusions
- Free / zero-cost stack and no-emoji UI

## Priority Missing Items (In Order)

1. Automatic syncing between sisters
2. Easy size & fit settings — **actively in progress** (Passport apparel fit intelligence, FORMA/ClosetLint size matching profiles, regex fixes, and fit tests; check latest `main`/PRs before touching `passport.js`, `pin_kinds.py`, `tests/test_passport.py`, or any size/fit code)
3. Price drops & history
4. Photo/link matching & model recognition
5. Background/desktop alerts
6. Goodwill & marketplace searches
7. Route planner, estate research & newspaper archive finds
8. Claimed status
9. Source health & feed status
10. Polished live-site tab wiring (including fixing the Playwright sidebar height viewport failure on `button[data-board="bags"]` in `tests/test_frontend_buttons.py` and adding a back-link to `../index.html` in `auction-radar/index.html`)

## UX Bar

- Easy for newcomers to understand immediately
- Few buttons and low visual clutter
- Calm and comfortable for hours of shopping
- Responsive and helpful when nothing matches
- Creative and intentional (avoid generic AI slop)
