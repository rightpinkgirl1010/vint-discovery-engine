import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { webcrypto } from 'node:crypto';
import { fileURLToPath } from 'node:url';

import {
  categorizeItem,
  countByCategory,
  compareAuctions,
  generateSyncKey,
  splitPopupTabs
} from './categories.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..');

test('categorizeItem classifies all 6 categories + Other accurately', () => {
  assert.equal(categorizeItem({ title: 'Vintage Leather Tote Bag' }), 'Bags');
  assert.equal(categorizeItem({ title: 'Canvas Weekender Duffle' }), 'Bags');
  assert.equal(categorizeItem({ title: 'Y2K Coach Shoulder Bag' }), 'Purse');
  assert.equal(categorizeItem({ title: 'Juicy Couture Daydreamer Purse' }), 'Purse');
  assert.equal(categorizeItem({ title: '925 Sterling Silver Locket Necklace' }), 'Jewelry');
  assert.equal(categorizeItem({ title: 'Vintage Gold Watch Cuff' }), 'Jewelry');
  assert.equal(categorizeItem({ title: 'Estate Lot of 5 Vintage Rings' }), 'Bundles');
  assert.equal(categorizeItem({ title: 'Mystery Box Reselling Bundle' }), 'Bundles');
  assert.equal(categorizeItem({ title: 'Vintage Lace Trim & Beadwork Craft Supplies' }), 'Craft');
  assert.equal(categorizeItem({ title: 'Hand Crochet Quilt Yarn Destash' }), 'Craft');
  assert.equal(categorizeItem({ title: 'Rocawear Baggy Denim Jeans 36"' }), 'Clothes');
  assert.equal(categorizeItem({ title: 'Black Velvet Blazer Dress' }), 'Clothes');
  assert.equal(categorizeItem({ title: 'Mid Century Ceramic Vase' }), 'Other');
});

test('categorizeItem avoids substring false positives and honors manual override', () => {
  assert.equal(categorizeItem({ title: 'Spring Meadow Painting' }), 'Other');
  assert.equal(categorizeItem({ title: 'Laptop Stand Aluminum' }), 'Other');
  assert.equal(categorizeItem({ title: 'Cabbage Patch Collectible' }), 'Other');
  assert.equal(categorizeItem({ title: 'Vintage Leather Tote Bag', category: 'Craft' }), 'Craft');
});

test('countByCategory tallies live items per category', () => {
  const counts = countByCategory([
    { title: 'Leather Tote Bag' },
    { title: 'Silver Ring' },
    { title: 'Estate Lot of Beads' },
    { title: 'Denim Jacket' },
    { title: 'Coach Purse' },
    { title: 'Crochet Yarn' },
    { title: 'Deleted Bag', deleted: true }
  ]);
  assert.equal(counts.All, 6);
  assert.equal(counts.Bags, 1);
  assert.equal(counts.Jewelry, 1);
  assert.equal(counts.Bundles, 1);
  assert.equal(counts.Clothes, 1);
  assert.equal(counts.Purse, 1);
  assert.equal(counts.Craft, 1);
  assert.equal(counts.Other, 0);
});

test('compareAuctions supports all 6 sort modes', () => {
  const items = [
    { title: 'Silver Ring', price: '$10.00', shipping: '$25.00', end: 300, updated: 1 },
    { title: 'Leather Tote Bag', price: '$20.00', shipping: '$5.00', end: 100, updated: 3 },
    { title: 'Denim Skirt', price: '$15.00', shipping: 'Free', end: 200, updated: 2 }
  ];

  const byEnd = [...items].sort((a, b) => compareAuctions('Ending soonest', a, b));
  assert.deepEqual(byEnd.map(x => x.title), ['Leather Tote Bag', 'Denim Skirt', 'Silver Ring']);

  const byTotalAsc = [...items].sort((a, b) => compareAuctions('Total price: Low → High', a, b));
  assert.deepEqual(byTotalAsc.map(x => x.title), ['Denim Skirt', 'Leather Tote Bag', 'Silver Ring']);

  const byTotalDesc = [...items].sort((a, b) => compareAuctions('Total price: High → Low', a, b));
  assert.deepEqual(byTotalDesc.map(x => x.title), ['Silver Ring', 'Leather Tote Bag', 'Denim Skirt']);

  const byBidAsc = [...items].sort((a, b) => compareAuctions('Bid price: Low → High', a, b));
  assert.deepEqual(byBidAsc.map(x => x.title), ['Silver Ring', 'Denim Skirt', 'Leather Tote Bag']);

  const byRecent = [...items].sort((a, b) => compareAuctions('Recently saved', a, b));
  assert.deepEqual(byRecent.map(x => x.title), ['Leather Tote Bag', 'Denim Skirt', 'Silver Ring']);

  const byCat = [...items].sort((a, b) => compareAuctions('Category A→Z', a, b));
  assert.deepEqual(byCat.map(x => x.title), ['Leather Tote Bag', 'Denim Skirt', 'Silver Ring']);
});

test('generateSyncKey produces unique 64-char lowercase hex keys', () => {
  const k1 = generateSyncKey(webcrypto);
  const k2 = generateSyncKey(webcrypto);
  assert.match(k1, /^[0-9a-f]{64}$/);
  assert.match(k2, /^[0-9a-f]{64}$/);
  assert.notEqual(k1, k2);
});

test('splitPopupTabs separates Saved (N) and Upcoming (M) cleanly', () => {
  const now = 1_000_000;
  const map = {
    'https://a.test': { url: 'https://a.test', title: 'Ended Ring', end: now - 5000 },
    'https://b.test': { url: 'https://b.test', title: 'Soon Bag', end: now + 10_000 },
    'https://c.test': { url: 'https://c.test', title: 'Later Purse', end: now + 90_000 },
    'https://d.test': { url: 'https://d.test', title: 'No End Craft', end: null },
    'https://e.test': { url: 'https://e.test', title: 'Deleted Lot', end: now + 2000, deleted: true },
    'bad': null
  };
  const { saved, upcoming } = splitPopupTabs(map, now);
  assert.equal(saved.length, 4);
  assert.equal(upcoming.length, 2);
  assert.deepEqual(upcoming.map(x => x.title), ['Soon Bag', 'Later Purse']);
  assert.deepEqual(saved.map(x => x.title), ['Ended Ring', 'Soon Bag', 'Later Purse', 'No End Craft']);
});

test('v3/v8 static integration and shared-module sync checks', () => {
  const popupHtml = fs.readFileSync(path.join(rootDir, 'extension/popup.html'), 'utf8');
  assert.match(popupHtml, /Open Saved Items/);
  assert.match(popupHtml, /Copy Export JSON/);
  assert.match(popupHtml, /tabSaved/);
  assert.match(popupHtml, /tabUpcoming/);
  assert.match(popupHtml, /Cloudflare Sync URL/);

  const dashHtml = fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/index.html'), 'utf8');
  assert.match(dashHtml, /id="cats"/);
  assert.match(dashHtml, /Total price: Low → High/);
  assert.match(dashHtml, /Category A→Z/);

  const deployPs1 = fs.readFileSync(path.join(rootDir, 'auction-worker/deploy.ps1'), 'utf8');
  assert.match(deployPs1, /wrangler kv namespace create AUCTIONS/);
  assert.match(deployPs1, /wrangler deploy/);

  const readmeCf = fs.readFileSync(path.join(rootDir, 'auction-worker/README_CLOUDFLARE.md'), 'utf8');
  assert.match(readmeCf, /ALLOWED_ORIGIN/);

  assert.equal(
    fs.readFileSync(path.join(rootDir, 'extension/categories.js'), 'utf8'),
    fs.readFileSync(path.resolve(rootDir, '..', 'auction-radar/categories.js'), 'utf8')
  );
});
