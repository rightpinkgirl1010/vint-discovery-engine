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
