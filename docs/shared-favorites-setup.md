# Public shared saved finds

Attic Radar's saved hearts use one public list for every visitor. The list is stored in Cloudflare D1 and served through the `attic-radar-favorites` Worker. The site does not use browser storage for saved finds.

This list is intentionally public and editable: anyone who visits the public website can add or remove a saved item. Do not use it for private notes or personal information.

## One-time GitHub setup

The deployment workflow creates the D1 database, applies its migration, deploys the Worker, writes the Worker URL into `data/favorites_config.json`, and asks GitHub Pages to redeploy.

In the repository, open **Settings → Secrets and variables → Actions** and add these two repository secrets:

- `CLOUDFLARE_ACCOUNT_ID`: the Cloudflare account ID.
- `CLOUDFLARE_API_TOKEN`: an account-scoped API token.

The token needs permission to manage D1 databases, deploy Worker scripts, and read the account's Workers subdomain. Keep the token in GitHub Secrets. Never put it in `index.html`, any other public file, or a chat message.

After both secrets are saved, open **Actions → deploy-public-favorites → Run workflow** once. A successful run will deploy the API, publish its URL, and start a Pages deployment. Later changes to the Worker files deploy automatically from `main`.

## How to check it

1. Open the Actions run named **deploy-public-favorites**. It should finish successfully.
2. Open **Actions → deploy-pages** and confirm the Pages deployment succeeds.
3. Open the live Attic Radar website in two separate browsers or devices.
4. Heart a listing in the first browser. Refresh the second browser; the same heart should appear.
5. Remove the heart in the second browser. Refresh the first; it should disappear.

The site refreshes the shared list when it opens, when its tab regains focus, and about every 20 seconds while visible.

## Public-list behavior and limits

There is no sign-in or per-person saved list. A visitor can remove any item from the shared list. This is the requested public behavior, not an access-control system.

The D1 database uses Cloudflare's free usage allowance when used within its limits. Cloudflare publishes the current allowances and any overage terms in its [D1 pricing documentation](https://developers.cloudflare.com/d1/platform/pricing/). No payment is required to add this feature's code, but the Cloudflare account's plan and usage limits still apply.

If Cloudflare deployment secrets are missing, the website will keep shared hearts disabled rather than silently saving them only on one device.
