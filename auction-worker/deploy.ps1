# Auction Radar — Cloudflare Free-Tier Deploy (3 Steps)
# NOTE: Run this locally in PowerShell after logging into your own Cloudflare account.
#       We cannot deploy to your Cloudflare account automatically without your login.

$ErrorActionPreference = "Stop"

Write-Host "=== Step 1/3: Create AUCTIONS KV namespace ===" -ForegroundColor Cyan
$kvOut = npx wrangler kv namespace create AUCTIONS 2>&1 | Out-String
Write-Host $kvOut

if ($kvOut -match 'id\s*=\s*"([0-9a-f]{32})"') {
    $kvId = $Matches[1]
    Write-Host "Found KV namespace ID: $kvId" -ForegroundColor Green
} else {
    Write-Error "Could not extract KV namespace ID from wrangler output. Run 'npx wrangler login' first or paste the ID manually into wrangler.toml."
    exit 1
}

Write-Host "=== Step 2/3: Update wrangler.toml with KV ID ===" -ForegroundColor Cyan
$tomlPath = Join-Path $PSScriptRoot "wrangler.toml"
$toml = Get-Content $tomlPath -Raw
$toml = $toml -replace 'id\s*=\s*"[^"]+"', "id = `"$kvId`""
Set-Content -Path $tomlPath -Value $toml -NoNewline
Write-Host "Updated $tomlPath" -ForegroundColor Green

Write-Host "=== Step 3/3: Deploy Cloudflare Worker ===" -ForegroundColor Cyan
$deployOut = npx wrangler deploy 2>&1 | Out-String
Write-Host $deployOut

if ($deployOut -match '(https://[a-zA-Z0-9.-]+\.workers\.dev)') {
    $workerUrl = $Matches[1]
    Write-Host ""
    Write-Host "Deployed successfully!" -ForegroundColor Green
    Write-Host "Worker URL: $workerUrl" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Next:"
    Write-Host "  1. Open the Auction Radar extension popup -> 'Sync & Dashboard'"
    Write-Host "  2. Paste $workerUrl into 'Cloudflare Sync URL'"
    Write-Host "  3. Copy your auto-generated Sync Key into your dashboard Settings"
} else {
    Write-Host "Deploy finished. Copy your *.workers.dev URL from the output above." -ForegroundColor Yellow
}
