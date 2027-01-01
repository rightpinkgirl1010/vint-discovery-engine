# Attic Radar Cloudflare backend

The free Cloudflare Worker is already deployed:

- Worker: `attic-radar-api`
- URL: https://attic-radar-api.attic-radar-feedback.workers.dev
- KV binding: `ATTIC_KV`
- KV namespace ID: `6e3ed890d9384579952b14309d704fc8`
- Cron: `0 */6 * * *`
- R2: not enabled; image serving returns a clean 404 until an optional bucket is configured.

No paid APIs, Durable Objects, or billing are required. The existing `attic-radar-feedback-api` Worker and its D1 database are separate and are not modified by this backend.

## Deploy from Windows PowerShell

Open the existing repository folder:

```powershell
cd "$HOME\vint-discovery-engine"
node --version
npx --yes wrangler@4.45.0 login
npx --yes wrangler@4.45.0 whoami
npx --yes wrangler@4.45.0 kv namespace list
npx --yes wrangler@4.45.0 deploy
```

The namespace is already provisioned and its exact ID is in `wrangler.toml`. Do not run `kv namespace create ATTIC_KV` again; that would create a second namespace rather than use the existing shared data.

The website is configured to call the deployed Worker. The Cloudflare account token is never placed in the website or repository.

## Optional R2 image storage and bulk upload

R2 is intentionally not created or bound right now. The Worker already contains the `/pins/:board/:file` handler, and the website continues to use its existing committed local images. Only enable this optional section if you decide you need Worker-hosted image copies. Check the current Cloudflare Free allowance first; do not enable paid features.

Create the bucket:

```powershell
npx --yes wrangler@4.45.0 r2 bucket create attic-radar-pins
```

Then append this exact binding to `wrangler.toml`:

```toml
[[r2_buckets]]
binding = "PINS_R2"
bucket_name = "attic-radar-pins"
```

Upload every file under the existing `Pins\Outfits` directory in one PowerShell pass. Nested folder names are flattened into hyphenated filenames so the Worker image route remains `/pins/Outfits/:file`:

```powershell
$bucket = "attic-radar-pins"
$folder = Join-Path (Get-Location) "Pins\Outfits"
if (-not (Test-Path -LiteralPath $folder)) { throw "Pins\Outfits was not found in the repository folder." }

Get-ChildItem -LiteralPath $folder -File -Recurse | ForEach-Object {
    $relative = $_.FullName.Substring($folder.Length).TrimStart('\').Replace('\','-').Replace(' ','-')
    $key = "Outfits/$relative"
    $mime = switch ($_.Extension.ToLowerInvariant()) {
        ".jpg"  { "image/jpeg" }
        ".jpeg" { "image/jpeg" }
        ".png"  { "image/png" }
        ".webp" { "image/webp" }
        ".gif"  { "image/gif" }
        default { "application/octet-stream" }
    }
    npx --yes wrangler@4.45.0 r2 object put "$bucket/$key" --file="$($_.FullName)" --content-type "$mime"
    if ($LASTEXITCODE -ne 0) { throw "R2 upload failed: $($_.FullName)" }
}

npx --yes wrangler@4.45.0 deploy
```

The final deploy attaches the optional R2 binding. Without this binding, `GET /pins/Outfits/example.jpg` correctly returns 404.

## Personal trunk sync

The repository now includes a `/api/trunk` route. It uses the same 12+ character family code as Fit Passport and stores a separate Me/Sister trunk, timestamped status changes, saved hunts, and seen-listing IDs in the existing `ATTIC_KV` namespace. The code is committed to `main`; the currently deployed Worker must be updated before the route is available.

After deploying the latest `worker.js`, test with a disposable family code (do not use your real family code in a smoke test):

```powershell
$api = "https://attic-radar-api.attic-radar-feedback.workers.dev"
$code = "attic-radar-smoke-2027"
$body = @{ code = $code; doc = @{ changes = @{ Me = @{ "smoke-item" = @{ status = "Wanted"; t = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() } }; Sister = @{} }; items = @{}; hunts = @{ Me = @(); Sister = @() }; huntUpdated = @{ Me = 0; Sister = 0 }; seen = @{ Me = @(); Sister = @() } } } | ConvertTo-Json -Depth 8
Invoke-RestMethod -Method Post -Uri "$api/api/trunk" -ContentType "application/json" -Body $body
```

The family code is a bearer secret: anyone who knows it can access the corresponding shared trunk and Fit Passport data. KV is eventually consistent, so concurrent writes are merged by per-item timestamps but are not transactional.

## Smoke tests

```powershell
$api = "https://attic-radar-api.attic-radar-feedback.workers.dev"
```

1. Health:

```powershell
Invoke-RestMethod "$api/health"
```

2. Shared favorites read and toggle (run the POST twice to add then remove the test ID):

```powershell
Invoke-RestMethod "$api/api/favorites"
Invoke-RestMethod -Method Post -Uri "$api/api/favorites/toggle" -ContentType "application/json" -Body '{"id":"smoke-test-attic-radar"}'
Invoke-RestMethod "$api/api/favorites"
```

3. Shared notification read state:

```powershell
Invoke-RestMethod "$api/api/notifications/read"
Invoke-RestMethod -Method Post -Uri "$api/api/notifications/read" -ContentType "application/json" -Body '{"ids":["smoke-test-notification"]}'
Invoke-RestMethod "$api/api/notifications/read"
Invoke-RestMethod -Method Post -Uri "$api/api/notifications/read" -ContentType "application/json" -Body '{"clear":true}'
```

4. Pull the five allowlisted public board RSS feeds and read the cached snapshot:

```powershell
Invoke-RestMethod -Method Post -Uri "$api/api/pinterest-rss/pull" -ContentType "application/json" -Body '{}'
Invoke-RestMethod "$api/api/pinterest-rss"
```

5. Optional image route (a clean 404 is expected because R2 is not enabled):

```powershell
Invoke-WebRequest "$api/pins/Outfits/not-configured.jpg"
```

## Dropbox Pinterest photo library

The Worker now includes a Dropbox OAuth bridge and photo endpoints. It uses the existing ATTIC_KV namespace; no R2 bucket is required.

Required non-secret Worker variables:

- DROPBOX_APP_KEY
- DROPBOX_REDIRECT_URI = https://attic-radar-api.attic-radar-feedback.workers.dev/api/dropbox/callback
- DROPBOX_IMPORT_PAGE_URL = https://rightpinkgirl1010.github.io/vint-discovery-engine/dropbox-import.html

Required Worker secrets:

- DROPBOX_APP_SECRET
- DROPBOX_IMPORT_TOKEN

Create a scoped Dropbox app with App folder access and enable only files.metadata.read, files.content.read, and files.content.write. Register the exact redirect URI above. See [DROPBOX_SETUP.md](DROPBOX_SETUP.md) for the complete setup and browser import steps.

Routes:

- GET /api/dropbox/status — reports whether the app is configured and authorized without exposing credentials.
- GET /api/dropbox/connect — starts OAuth; requires the import token in the Authorization header.
- GET /api/dropbox/callback — exchanges the authorization code and stores the refresh token in ATTIC_KV.
- POST /api/dropbox/upload?board=...&name=... — accepts one image at a time; requires the import token. Supported image files are limited to 25 MB each.
- GET /api/dropbox/pinterest-photos — lists images in the six approved board folders.
- GET /api/dropbox/image?path=... — streams an image from the approved Dropbox photo library.

The import tool is hosted at dropbox-import.html. Select the local Pins directory to copy supported images into the six board folders. SHA-256 hashes are used to skip repeats within the same board. Local files are not moved or deleted. Public image delivery is restricted to the six named board folders. The OAuth refresh token is kept in the existing KV namespace; the app secret and import token must be Cloudflare Worker secrets and must never be committed to Git.

## Pinterest collection rules

The Worker requests only these five board RSS URLs under `rightpinkgirl10`:

- `https://www.pinterest.com/rightpinkgirl10/outfits.rss`
- `https://www.pinterest.com/rightpinkgirl10/twinkle-toes.rss`
- `https://www.pinterest.com/rightpinkgirl10/bags-baby.rss`
- `https://www.pinterest.com/rightpinkgirl10/on-top.rss`
- `https://www.pinterest.com/rightpinkgirl10/bottom-bitches.rss`

It checks Pinterest's `robots.txt` before fetching. HTTP 401, 403, and 423 responses are skipped without retries. It does not access account-wide RSS, login-protected content, CAPTCHA pages, or anti-bot challenges. A failed board retains its previous good snapshot. The existing local `WrightCountryQue` reference folder remains handled by the static Pinterest manifest and is not fetched as an account-wide RSS feed.

## Shared favorites and notifications

The Worker stores the public favorites list and dismissed notification IDs in KV. The existing Firebase favorites document is read only as a one-time migration source when the KV favorites key is first initialized; subsequent saves and notification updates go to Cloudflare. The original Firebase document is not deleted or modified.

KV is eventually consistent and has no atomic read-modify-write transaction. The API validates IDs and caps the shared list at 1,000 favorites, but near-simultaneous writes can race. CORS is restricted to the published GitHub Pages origin and localhost development; CORS is not authentication.

## Current Pinterest RSS availability

A live pull on 2026-12-30 checked all five configured board paths and received `robots_disallowed` for each. Pinterest's current catch-all robots rule blocks this collector's user agent, so the Worker does not fetch those feeds. It reports the skip as a warning, preserves the last good snapshot, and continues the rest of the run. The current RSS snapshot is empty; local Pinterest reference images remain available. No Pinterestbot impersonation, login, CAPTCHA bypass, or alternate unscoped feed is attempted. RSS can populate only if Pinterest changes the applicable robots policy or explicitly authorizes this collector.
