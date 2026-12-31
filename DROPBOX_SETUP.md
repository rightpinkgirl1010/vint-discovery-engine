# Dropbox photo library setup

Attic Radar uses the existing free Cloudflare Worker as a private Dropbox API bridge. The browser never receives the Dropbox app secret or refresh token. R2 is not used.

## What this adds

- Dropbox OAuth authorization using a scoped Dropbox app.
- Private refresh-token storage in the existing ATTIC_KV namespace.
- Six fixed board folders under /Attic Radar/Pinterest Photos/.
- Browser-based folder import from the local Pins directory.
- Duplicate detection by SHA-256 within each board.
- Public, read-only image delivery through the existing Worker for the six board folders.
- The Pinterest refs gallery merges Dropbox images with the existing local manifest.

The app can access only its own Dropbox app folder, not your other Dropbox files. In Dropbox, the photo library will appear under Apps/[your Dropbox app name]/Attic Radar/Pinterest Photos/. Choose Attic Radar Photos as the app name if it is available. The four ZIP archives already at the Dropbox root remain outside the app folder and are untouched.

The importer accepts JPG, JPEG, PNG, WebP, GIF, and AVIF files up to 25 MB each. It never deletes or changes local originals. The folder picker should select the local Pins directory, not the whole user profile.

## 1. Create a Dropbox app

Open https://www.dropbox.com/developers/apps and create an app with:

- API: Scoped access
- Access: App folder
- App name: Attic Radar Photos (or another available name)

In the app's Permissions tab, enable only:

- files.metadata.read
- files.content.read
- files.content.write

Click Submit to save the permissions.

In the app's Settings tab, add this exact OAuth redirect URI:

https://attic-radar-api.attic-radar-feedback.workers.dev/api/dropbox/callback

Copy the app key and app secret. Do not paste the app secret into GitHub, this repository, or a chat message.

## 2. Configure Cloudflare

The Worker must have these non-secret variables:

| Variable | Value |
|---|---|
| DROPBOX_APP_KEY | App key from Dropbox App Console |
| DROPBOX_REDIRECT_URI | https://attic-radar-api.attic-radar-feedback.workers.dev/api/dropbox/callback |
| DROPBOX_IMPORT_PAGE_URL | https://rightpinkgirl1010.github.io/vint-discovery-engine/dropbox-import.html |

Add these as Worker secrets, not plain variables:

- DROPBOX_APP_SECRET — app secret from Dropbox.
- DROPBOX_IMPORT_TOKEN — a new random token used to authorize the private import page.

In Cloudflare, open Workers & Pages → attic-radar-api → Settings → Variables and Secrets. Add the app key and the two secrets. Do not put secrets in wrangler.toml or GitHub. If you later deploy with Wrangler, also add DROPBOX_APP_KEY to the [vars] section of wrangler.toml; a config-based deploy can replace dashboard variables that are not in the file. The app key is not a secret.

To generate a strong import token in Windows PowerShell:

    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $DROPBOX_IMPORT_TOKEN = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
    Set-Clipboard $DROPBOX_IMPORT_TOKEN

Keep the token in your clipboard while adding it as the DROPBOX_IMPORT_TOKEN Worker secret. The import page asks for this token each time and does not save it in browser storage.

After adding the variables and secrets, deploy the updated Worker code. Keep the existing ATTIC_KV binding and six-hour Cron Trigger. Do not create another KV namespace and do not activate R2.

## 3. Authorize Dropbox and import the boards

1. Open https://rightpinkgirl1010.github.io/vint-discovery-engine/dropbox-import.html.
2. Paste the import token and choose Connect Dropbox.
3. Approve the requested Dropbox permissions.
4. Return to the importer and re-enter the import token.
5. Choose the local Pins folder.
6. Review the detected board counts, then choose Upload selected board photos.
7. Leave the tab open until the upload finishes.
8. Choose Verify uploaded photos. The count is read back from Dropbox, not inferred from the upload progress.

Only these six boards are accepted:

- Outfits
- Twinkle Toes
- Bags Baby
- On Top
- Bottom Bitches
- WrightCountryQue

The importer skips non-image files, unrelated folders, Baby Me, Sean/Sean John, Akademiks, and mystery/surprise/grab-bag material. Baby Phat is not excluded.

## 4. How the site reads the photos

The public gallery asks the Worker for the file list. Image requests are restricted to the six approved Dropbox board folders. The Worker uses its private refresh token to fetch image bytes from Dropbox. The browser never receives Dropbox credentials.

Dropbox image requests are cached by the browser for a limited period. New uploads may take a short time to appear in an already-open gallery; reload the page after verification.

## Troubleshooting

- App credentials are not configured: add the app key and app secret to the Worker.
- Import access is not configured: add DROPBOX_IMPORT_TOKEN as a Worker secret.
- Invalid state / token error: confirm the redirect URI matches exactly in Dropbox App Console, then retry Connect.
- No images detected: choose the top-level Pins directory and confirm the six board folders are inside it.
- Some files ignored: the importer only accepts the six approved board paths and supported image formats.
- Upload failed: check Dropbox storage quota and retry failed files. SHA-256 duplicate detection skips already uploaded images in the same board.

The four ZIP archive parts in Dropbox remain untouched. The importer copies image files from the local board folders into the organized board directories. Images in these folders are delivered publicly by the website Worker, so upload only images you own or have permission to display publicly. Do not put private or restricted images in the public photo library.