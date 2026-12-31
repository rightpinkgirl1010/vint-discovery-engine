# Cloudflare Free-Tier Sync Setup

We cannot deploy directly to your Cloudflare account on your behalf because it requires your personal Cloudflare login. Follow these steps locally inside `auction-worker/`:

## Quick 3-Step Deploy (Windows PowerShell)

1. Log in to Cloudflare once:
   ```powershell
   npx wrangler login
   ```
2. Run the included deploy script:
   ```powershell
   .\deploy.ps1
   ```
   It automatically:
   - Creates the `AUCTIONS` KV namespace
   - Writes the namespace ID into `wrangler.toml`
   - Deploys the Worker via `npx wrangler deploy` and prints your `https://*.workers.dev` URL
3. Connect the extension & dashboard:
   - Open the Auction Radar extension popup → **Sync & Dashboard (optional)**
   - Paste your `https://*.workers.dev` URL into **Cloudflare Sync URL**
   - Copy your auto-generated 64-hex **Sync Key** into the dashboard Settings

## Optional: Restrict CORS in Production

By default, `worker.js` sets `Access-Control-Allow-Origin: *` for quick setup. To lock it to your exact dashboard origin:

```powershell
npx wrangler secret put ALLOWED_ORIGIN
# Enter: https://your-dashboard.example.com
```
