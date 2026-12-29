# Saved finds and optional public shared list

## Default behavior: browser-local saved finds (PR #88)

By default, Attic Radar stores saved finds locally in your browser using `localStorage`.

- **Zero Cloudflare setup required:** Save/Unsave buttons work immediately without a favorites API, D1 database, or Cloudflare Worker.
- **Cross-tab sync:** Open tabs in the same browser stay in sync automatically via the browser's native `storage` event.
- **Persistence:** Saved listing IDs persist across refreshes and browser restarts on the same browser and device.
- **Scope:** Because the default list is browser-local, it does **not** sync across separate browsers, devices, or unrelated visitors.

No API configuration checks, network polling, or remote service waits are active in the default frontend flow.

## Optional Cloudflare D1 shared list

If you later choose to run a public shared list across all visitors and devices, this repository also retains the optional Cloudflare D1 + Worker setup (`worker/favorites.mjs`). Note that the current default frontend does not call this Worker unless reconnected to it.

If enabled, the optional shared list is intentionally public and editable: anyone who visits the public website can add or remove a saved item. Do not use it for private notes or personal information.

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
