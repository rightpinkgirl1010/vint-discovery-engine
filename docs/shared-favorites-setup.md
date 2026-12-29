# Shared saved finds with GitHub Actions

## How saves work

The public list lives in data/favorites.json in this repository. No Cloudflare account, Worker, database, paid service, browser write token, or personal access token is used.

1. A visitor clicks a heart on a public listing.
2. Attic Radar opens a pre-filled GitHub issue for that save or removal.
3. The visitor signs in to GitHub (if needed) and selects **Create issue**.
4. The update-favorites workflow validates the listing ID against the public inventory, updates data/favorites.json in a Git commit, and dispatches the GitHub Pages deployment.
5. The workflow closes the request issue. The page refreshes the shared list after deployment.

The list is public and shared across visitors. Anyone with a GitHub account can request that an item be added or removed. Requests are visible in the repository briefly and automatically closed after processing.

## Important limits

- GitHub Pages is static hosting. It cannot securely write to its own repository on behalf of anonymous visitors.
- Visitors must have a GitHub account to submit a save/remove request. The website does not contain a write token.
- The heart click opens the request form; the visitor must confirm **Create issue**. The change appears after the workflow commits the file and Pages republishes.
- The public list is intentionally one shared list, not private per-user favorites.
- Only listings in the repository's public listing or featured inventory can be saved. Browser-only manual entries are not part of the public inventory and cannot be shared through this mechanism.
- The processor ignores blocked names (Sean/Sean John and Akademiks) and unknown item IDs.

## Files

- data/favorites.json: the current shared list of listing IDs.
- scripts/process_favorite_requests.py: validates requests, commits the file, and triggers Pages.
- .github/workflows/update-favorites.yml: processes new and queued requests.
- .github/workflows/deploy-pages.yml: republishes the site after the shared file changes.

## Testing

The repository tests cover request parsing, blocked/unknown listing IDs, save/remove behavior, and the frontend's GitHub issue request links.
