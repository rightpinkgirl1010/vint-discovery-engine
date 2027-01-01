import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import './extractors.js';

const ex = globalThis.AuctionRadarExtractors;
const __dirname = path.dirname(fileURLToPath(import.meta.url));

function makeMockDoc({ selectors = {}, lists = {}, jsonLd = [], metas = {}, bodyText = '' } = {}) {
  return {
    body: { textContent: bodyText },
    querySelector(sel) {
      if (Object.prototype.hasOwnProperty.call(selectors, sel)) return selectors[sel];
      const metaMatch = sel.match(/^meta\[property="([^"]+)"\]$/);
      if (metaMatch && metas[metaMatch[1]]) {
        const val = metas[metaMatch[1]];
        return { content: val, getAttribute: n => (n === 'content' ? val : null) };
      }
      return null;
    },
    querySelectorAll(sel) {
      if (sel === 'script[type="application/ld+json"]') {
        return jsonLd.map(obj => ({ textContent: JSON.stringify(obj) }));
      }
      return lists[sel] || [];
    }
  };
}

function makeRow(thText, tdText) {
  return {
    querySelector(sel) {
      if (sel === 'th') return { textContent: thText };
      if (sel === 'td') return { textContent: tdText };
      return null;
    }
  };
}

test('ShopGoodwill #287066069: title, bid, handling+calculated shipping, PT end time, backslash og:image', () => {
  const doc = makeMockDoc({
    selectors: {
      '#itemblock h1': { textContent: 'Vintage Brass Lamp #287066069' },
      'app-bidding-control .row.mb-2 .col-4.text-right > h3': { textContent: '$24.50' },
      'app-image-gallery div.image-gallery img.sr-only': null
    },
    lists: {
      'app-item-info-tab table.table-borderless.table-sm tr': [
        makeRow('Handling Price:', '$2.99'),
        makeRow('Shipping Price:', 'Calculated'),
        makeRow('Ends On:', '12/31/2026 05:26:00 PM PT')
      ],
      '#p-tabpanel-2, app-shipping-tab': [
        { textContent: 'Estimated Shipping: FedEx Ground $14.57 to 21701' }
      ]
    },
    metas: {
      'og:image': 'https://buyerapi.shopgoodwill.com\\images\\287066069\\main.jpg'
    }
  });

  const now = Date.UTC(2026, 11, 31, 0, 0, 0);
  const res = ex.extractListing(doc, 'https://shopgoodwill.com/item/287066069?utm_source=x', now);
  assert.equal(res.site, 'shopgoodwill');
  assert.equal(res.url, 'https://shopgoodwill.com/item/287066069');
  assert.equal(res.title, 'Vintage Brass Lamp #287066069');
  assert.equal(res.price, '$24.50');
  assert.equal(res.handling, '$2.99');
  assert.equal(res.shippingEstimate, '$14.57');
  assert.equal(res.shipping, '$17.56');
  assert.equal(res.total, '$42.06');
  // 12/31/2026 05:26:00 PM PST (UTC-8) === 2027-01-01T01:26:00.000Z
  assert.equal(new Date(res.end).toISOString(), '2027-01-01T01:26:00.000Z');
  assert.equal(res.image, 'https://buyerapi.shopgoodwill.com/images/287066069/main.jpg');
});

test('ShopGoodwill fallback: countdown span in app-bidding-control', () => {
  const doc = makeMockDoc({
    selectors: {
      '#itemblock h1': { textContent: 'Test Lot' },
      'app-bidding-control .row.mb-2 .col-4.text-right > h3': { textContent: '$12.00' },
      'app-bidding-control .border-top.border-bottom.py-2.medium.mb-4 span': { textContent: '19h 38m' }
    }
  });
  const now = 1_700_000_000_000;
  const res = ex.extractListing(doc, 'https://shopgoodwill.com/item/123', now);
  assert.equal(res.end, now + (19 * 3600 + 38 * 60) * 1000);
});

test('eBay Auction+BIN: prefers bid price ($20.00) over BIN ($35.00) and JSON-LD', () => {
  const doc = makeMockDoc({
    selectors: {
      '[data-testid="x-item-title"] h1.x-item-title__mainTitle > span.ux-textspans--BOLD': { textContent: 'Sony Walkman WM-F10' },
      '[data-testid="x-bid-price"] [data-testid="x-price-primary"] span.x-price-primary__price': { textContent: 'US $20.00' },
      '[data-testid="x-bin-price"]': { textContent: 'US $35.00' },
      '.ux-labels-values--shipping .ux-labels-values__values-content span.ux-textspans--BOLD': { textContent: '$7.40' },
      '[data-testid="x-end-time"] span.ux-timer__time-left': { textContent: '6d 21h' },
      '.ux-image-carousel-item.active img.img-scale-down': { src: 'https://i.ebayimg.com/images/g/abc/s-l1600.jpg' }
    },
    jsonLd: [{
      '@type': 'Product',
      offers: {
        price: 35.00,
        shippingDetails: [{ shippingRate: { value: 12.00 } }]
      }
    }]
  });
  const now = 1_700_000_000_000;
  const res = ex.extractListing(doc, 'https://www.ebay.com/itm/1234567890?fbclid=xyz', now);
  assert.equal(res.site, 'ebay');
  assert.equal(res.url, 'https://www.ebay.com/itm/1234567890');
  assert.equal(res.price, '$20.00');
  assert.equal(res.shipping, '$7.40');
  assert.equal(res.total, '$27.40');
  assert.equal(res.end, now + (6 * 86400 + 21 * 3600) * 1000);
  assert.equal(res.image, 'https://i.ebayimg.com/images/g/abc/s-l1600.jpg');
});

test('eBay Free shipping maps to $0.00', () => {
  const doc = makeMockDoc({
    selectors: {
      'h1': { textContent: 'Camera Lens' },
      '[data-testid="x-bin-price"] [data-testid="x-price-primary"] span.x-price-primary__price': { textContent: '$99.00' },
      '.ux-labels-values--shipping .ux-labels-values__values-content span.ux-textspans--BOLD': { textContent: 'Free' }
    }
  });
  const res = ex.extractListing(doc, 'https://www.ebay.com/itm/999', 1_700_000_000_000);
  assert.equal(res.shipping, '$0.00');
  assert.equal(res.total, '$99.00');
});

test('Depop: extracts JSON-LD Product + primary attributes (Size 36", Rocawear, $50.00)', () => {
  const doc = makeMockDoc({
    jsonLd: [{
      '@type': 'Product',
      name: 'Rocawear Baggy Denim Jeans',
      brand: { name: 'Rocawear' },
      image: ['https://media-photos.depop.com/b1/rocawear.jpg'],
      offers: {
        price: '50.00',
        priceCurrency: 'USD',
        itemCondition: 'https://schema.org/UsedCondition'
      }
    }],
    lists: {
      '[data-testid="productPrimaryAttributes"] > p': [
        { textContent: 'Size 36"' },
        { textContent: 'Good' },
        { textContent: 'Rocawear' }
      ]
    }
  });
  const res = ex.extractListing(doc, 'https://www.depop.com/products/seller-rocawear-jeans/', 1_700_000_000_000);
  assert.equal(res.site, 'depop');
  assert.equal(res.title, 'Rocawear Baggy Denim Jeans');
  assert.equal(res.price, '$50.00');
  assert.equal(res.meta.brand, 'Rocawear');
  assert.equal(res.meta.size, 'Size 36"');
  assert.equal(res.meta.currency, 'USD');
  assert.equal(res.meta.condition, 'UsedCondition');
  assert.equal(res.image, 'https://media-photos.depop.com/b1/rocawear.jpg');
});

test('Generic fallback: <time datetime> and visible countdown text', () => {
  const docTime = makeMockDoc({
    lists: {
      'time[datetime]': [{ getAttribute: () => '2027-02-01T15:00:00Z' }]
    },
    metas: { 'og:title': 'Estate Sale Watch' }
  });
  const r1 = ex.extractListing(docTime, 'https://example.org/watch/1', 1_700_000_000_000);
  assert.equal(r1.end, Date.UTC(2027, 1, 1, 15, 0, 0));

  const docText = makeMockDoc({
    bodyText: 'Auction Lot #42 — Time left: 2h 15m 30s — Place your bid now!',
    metas: { 'og:title': 'Lot 42' }
  });
  const now = 1_700_000_000_000;
  const r2 = ex.extractListing(docText, 'https://example.org/lot/42', now);
  assert.equal(r2.end, now + (2 * 3600 + 15 * 60 + 30) * 1000);
});

test('manifest.json and content.js enforce minimal matches and closed Shadow DOM', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, 'manifest.json'), 'utf8'));
  assert.equal(manifest.version, '0.5.0');
  assert.equal(manifest.content_scripts.length, 1);
  const cs = manifest.content_scripts[0];
  assert.deepEqual(cs.matches, [
    'https://shopgoodwill.com/item/*',
    'https://www.ebay.com/itm/*',
    'https://www.depop.com/products/*'
  ]);
  assert.ok(!cs.matches.includes('<all_urls>'));
  assert.deepEqual(cs.js, ['extractors.js', 'content.js']);

  const contentSrc = fs.readFileSync(path.join(__dirname, 'content.js'), 'utf8');
  assert.match(contentSrc, /attachShadow\(\{\s*mode:\s*'closed'\s*\}\)/);
  assert.ok(!contentSrc.includes('innerHTML'));
  assert.match(contentSrc, /opacity:\s*0\.65/);
});
