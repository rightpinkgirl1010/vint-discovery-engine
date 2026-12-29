[CmdletBinding()]
param(
    [int]$RangeCap = 0,
    [string]$PinsRoot = "Pins"
)
$ErrorActionPreference = "Stop"
$GalleryDl = $null
$GalleryCommand = Get-Command "gallery-dl" -ErrorAction SilentlyContinue
if ($GalleryCommand) {
    $GalleryDl = $GalleryCommand.Source
} else {
    $KnownGalleryDl = "C:\Users\wrigh\anaconda3\Scripts\gallery-dl.exe"
    if (Test-Path -LiteralPath $KnownGalleryDl) { $GalleryDl = $KnownGalleryDl }
}
$Archive = Join-Path $PSScriptRoot "data\gallery-dl-download-archive.txt"
if (-not $GalleryDl -or -not (Test-Path -LiteralPath $GalleryDl)) {
    throw "gallery-dl.exe was not found. Install gallery-dl or add it to PATH."
}
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Archive) | Out-Null
$PinsPath = if ([System.IO.Path]::IsPathRooted($PinsRoot)) { $PinsRoot } else { Join-Path $PSScriptRoot $PinsRoot }
New-Item -ItemType Directory -Force -Path $PinsPath | Out-Null
$Targets = @(
    "https://www.pinterest.com/rightpinkgirl10/outfits/",
    "https://www.pinterest.com/rightpinkgirl10/twinkle-toes/",
    "https://www.pinterest.com/rightpinkgirl10/bags-baby/",
    "https://www.pinterest.com/rightpinkgirl10/on-top/",
    "https://www.pinterest.com/rightpinkgirl10/bottom-bitches/",
    "https://www.pinterest.com/wrightcountryque/"
)
foreach ($Url in $Targets) {
    $GalleryArgs = @(
        "--download-archive", $Archive,
        "--filter", "extension != 'mp4'",
        "--sleep-request", "1",
        "--retries", "2",
        "--directory", $PinsPath
    )
    if ($RangeCap -gt 0) { $GalleryArgs += @("--range", "1-$RangeCap") }
    $GalleryArgs += $Url
    Write-Host "Syncing allowed Pinterest source: $Url"
    & $GalleryDl @GalleryArgs
    if ($LASTEXITCODE -ne 0) { throw "gallery-dl exited with code $LASTEXITCODE for $Url. Stopping." }
}
Write-Host "Pinterest downloads complete. Run: python pinterest_pin_sync.py"
