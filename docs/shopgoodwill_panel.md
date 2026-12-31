# `shopgoodwill_panel.js` Integration & Test Note

`shopgoodwill_panel.js` is a standalone, pure vanilla JS helper module that renders a searchable, category-filterable **ShopGoodwill Search Launcher** grouped into:

- **Denim**
- **Skirts & Boho**
- **Tops & Outerwear**
- **Bags & Shoes**
- **Accessories**

It was intentionally kept standalone with **no edits to `index.html`** to avoid merge conflicts with active UI PRs.

## Key Design Notes

- **Zero `localStorage` collision:** Does not read or write `localStorage`.
- **Styling:** Matches Attic Radar's `--ar-olive`, `--ar-surface`, `--ar-bg`, `--ar-border`, `--ar-ink`, `--ar-muted`, `--ar-serif`, and `--ar-sans` tokens with warm editorial fallbacks.
- **Accessibility:** Uses `aria-hidden="true"` inline SVGs for UI icons, `aria-pressed` on category filter pills, `aria-live="polite"` on result counts, and labeled search controls.
- **Graceful missing-file handling:** Fetches `data/shopgoodwill_terms_*.json` via `Promise.allSettled`. Missing or invalid JSON files never throw; partial loads show a muted status notice, and if no term files exist yet, a clean empty state renders with a fallback ShopGoodwill search link.

## Expected JSON Files

By default, `loadTerms()` checks:

- `data/shopgoodwill_terms_denim.json`
- `data/shopgoodwill_terms_skirts_boho.json`
- `data/shopgoodwill_terms_tops_outerwear.json`
- `data/shopgoodwill_terms_bags_shoes.json`
- `data/shopgoodwill_terms_accessories.json`

Each file may be an array of strings, an array of `{ label, query, category, notes, url }` objects, or an object with `terms` / `items` / `searches` / `groups`.

## Minimal Wiring Snippet (After Active PRs Settle)

```html
<div id="sgw-launcher-root"></div>
<script defer src="shopgoodwill_panel.js"></script>
<script>
  window.addEventListener("DOMContentLoaded", function () {
    if (window.ShopGoodwillPanel) {
      window.ShopGoodwillPanel.mount("#sgw-launcher-root");
    }
  });
</script>
```

## Quick Verification

- Syntax check: `node --check shopgoodwill_panel.js`
- Missing-JSON check: Mounting on a page with no `data/shopgoodwill_terms_*.json` files renders the fallback state with no console errors.
- Category & search check: Passing `{ data: [...] }` to `ShopGoodwillPanel.mount("#sgw-launcher-root", { data })` verifies live filtering, category pill switching, clear button reset, and `https://shopgoodwill.com/search?st=...` links.
