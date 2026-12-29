# Saved finds and optional public shared list

## Frontend behavior

The frontend reads `data/favorites_config.json` at startup.

- If `api_url` contains the deployed Worker base URL, the frontend loads `GET /api/favorites`, writes add/remove changes with `POST /api/favorites`, refreshes after writes, on tab focus, and periodically while the page is open.
- The public list is shared by all visitors and is intentionally editable by anyone. It is not a private per-user list.
- If the Worker URL is empty, the site uses browser-local `localStorage` and labels the scope as device-only.
- If a Worker URL is configured but the Worker is unreachable, saves are paused. The frontend does not silently create a private local copy that looks like a shared save.
- Imported saved IDs from the dashboard are sent to the same Worker when shared mode is active.


### One-time GitHub setup (optional)

The `deploy-public-favorites` workflow creates the D1 database, applies its migration, deploys the `attic-radar-favorites` Worker, writes the Worker URL into `data/favorites_config.json`, and asks GitHub Pages to redeploy.

In the repository, open **Settings → Secrets and variables → Actions** and add these two repository secrets:

- `CLOUDFLARE_ACCOUNT_ID`: the Cloudflare account ID.
- `CLOUDFLARE_API_TOKEN`: an account-scoped API token.

The token needs permission to manage D1 databases, deploy Worker scripts, and read the account's Workers subdomain. Keep the token in GitHub Secrets. Never put it in `index.html`, any other public file, or a chat message.

After both secrets are saved, open **Actions → deploy-public-favorites → Run workflow** once. Later changes to the Worker files deploy automatically from `main`.

### Worker configuration (`worker/favorites.mjs`)

- `DB`: Cloudflare D1 database binding storing the `favorites` table (required for `/api/health` and `/api/favorites`; the Worker returns HTTP `503` if missing).
- `ALLOWED_ORIGINS`: Optional comma-separated list of allowed CORS origins. Defaults to the project's GitHub Pages origin (`rightpinkgirl1010.github.io` over HTTPS); requests from unlisted `Origin` headers receive HTTP `403`.

### How to check the optional shared Worker

1. Open the Actions run named **deploy-public-favorites**. It should finish successfully.
2. Open **Actions → deploy-pages** and confirm the Pages deployment succeeds.
3. Verify the Worker `/api/health` endpoint responds with HTTP `200` and `{ "ok": true, ... }`.

### Optional shared-list limits

There is no sign-in or per-person saved list in the optional D1 Worker. A visitor can remove any item from the shared list.

The D1 database uses Cloudflare's free usage allowance when used within its limits. Cloudflare publishes the current allowances and any overage terms in its D1 pricing documentation.
