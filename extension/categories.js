// Shared automatic category detection, sorting helpers, and sync-key generator.
export const FILTER_CATEGORIES = ['All', 'Bags', 'Purse', 'Jewelry', 'Bundles', 'Craft', 'Clothes', 'Other'];
export const ITEM_CATEGORIES = ['Bags', 'Purse', 'Jewelry', 'Bundles', 'Craft', 'Clothes', 'Other'];

const RULES = [
  ['Bundles', /\b(bundle|bundles|lot|lots|bulk|mystery box|wholesale|grab bag|multi-piece|set of|estate lot|reselling lot)\b/i],
  ['Purse', /\b(purse|purses|clutch|clutches|wallet|wallets|wristlet|wristlets|handbag|handbags|pocketbook|shoulder bag|baguette|daydreamer)\b/i],
  ['Bags', /\b(bag|bags|tote|totes|backpack|backpacks|duffle|duffel|satchel|crossbody|weekender|luggage|hobo|messenger)\b/i],
  ['Jewelry', /\b(ring|rings|necklace|necklaces|bracelet|bracelets|earring|earrings|brooch|pendant|locket|charm|charms|sterling|silver|gold|watch|watches|cuff|choker)\b/i],
  ['Craft', /\b(craft|crafts|fabric|yarn|beads|beadwork|sewing|embroidery|lace trim|buttons|quilt|quilting|crochet|knit|knitting|vintage fabric|supply|supplies|rhinestone trim)\b/i],
  ['Clothes', /\b(dress|dresses|skirt|skirts|jeans|denim|pants|shorts|jorts|shirt|shirts|top|tops|cami|camisole|blouse|sweater|cardigan|hoodie|jacket|coat|blazer|vest|romper|jumpsuit|boots|boot|shoes|shoe|heels|loafers|sneakers|hat|hats|scarf|belt)\b/i]
];

export function categorizeItem(item = {}) {
  if (item && typeof item.category === 'string' && ITEM_CATEGORIES.includes(item.category)) {
    return item.category;
  }
  const haystack = `${item?.title || ''} ${item?.url || ''} ${item?.note || ''} ${item?.event || ''}`
    .replace(/[-_/]+/g, ' ');
  for (const [category, re] of RULES) {
    if (re.test(haystack)) return category;
  }
  return 'Other';
}

export function countByCategory(items = []) {
  const counts = { All: 0, Bags: 0, Purse: 0, Jewelry: 0, Bundles: 0, Craft: 0, Clothes: 0, Other: 0 };
  for (const item of items) {
    if (!item || typeof item !== 'object' || item.deleted) continue;
    counts.All += 1;
    const cat = categorizeItem(item);
    counts[cat] = (counts[cat] || 0) + 1;
  }
  return counts;
}

export function parseBidNum(v) {
  const t = String(v ?? '').trim();
  if (/^free(\s+shipping)?$/i.test(t)) return 0;
  return /^\$?\s*\d[\d,]*(\.\d+)?$/.test(t) ? +t.replace(/[^\d.]/g, '') : null;
}

export function itemTotalPrice(a) {
  const price = parseBidNum(a?.price) ?? 0;
  const ship = parseBidNum(a?.shipping) ?? 0;
  return price + ship;
}

export function compareAuctions(mode, a, b) {
  switch (mode) {
    case 'Total price: Low → High':
      return itemTotalPrice(a) - itemTotalPrice(b);
    case 'Total price: High → Low':
      return itemTotalPrice(b) - itemTotalPrice(a);
    case 'Bid price: Low → High':
    case 'Lowest price':
      return (parseBidNum(a?.price) ?? 0) - (parseBidNum(b?.price) ?? 0);
    case 'Highest price':
      return (parseBidNum(b?.price) ?? 0) - (parseBidNum(a?.price) ?? 0);
    case 'Recently saved':
      return (b?.updated || 0) - (a?.updated || 0);
    case 'Category A→Z':
      return categorizeItem(a).localeCompare(categorizeItem(b)) || ((a?.end || 9e15) - (b?.end || 9e15));
    case 'Ending soonest':
    default:
      return (a?.end || 9e15) - (b?.end || 9e15);
  }
}

export function generateSyncKey(cryptoObj = globalThis.crypto) {
  if (!cryptoObj || typeof cryptoObj.getRandomValues !== 'function') {
    throw new Error('Secure random generator unavailable');
  }
  const bytes = new Uint8Array(32);
  cryptoObj.getRandomValues(bytes);
  return [...bytes].map(x => x.toString(16).padStart(2, '0')).join('');
}

export function splitPopupTabs(itemsMap = {}, now = Date.now()) {
  const list = Object.values(itemsMap && typeof itemsMap === 'object' ? itemsMap : {})
    .filter(a => a && typeof a === 'object' && !a.deleted);
  const byEnd = (a, b) => (Number.isFinite(a.end) ? a.end : 9e15) - (Number.isFinite(b.end) ? b.end : 9e15);
  const saved = [...list].sort(byEnd);
  const upcoming = list.filter(a => Number.isFinite(a.end) && a.end > now).sort(byEnd);
  return { saved, upcoming };
}

export const OWNER_COLORS = {
  coral: '#f08a7e',
  amber: '#e3b765',
  mint: '#7bc48a',
  sky: '#7cb7e8',
  lavender: '#b89ce8'
};
export const OWNER_COLOR_KEYS = Object.keys(OWNER_COLORS);

export function resolveOwnerColor(value) {
  if (typeof value !== 'string') return '';
  const v = value.trim().toLowerCase();
  if (Object.prototype.hasOwnProperty.call(OWNER_COLORS, v)) return OWNER_COLORS[v];
  if (/^#[0-9a-f]{6}$/.test(v)) return v;
  return '';
}

export function pickDefaultOwnerColor(cryptoObj = globalThis.crypto) {
  if (cryptoObj && typeof cryptoObj.getRandomValues === 'function') {
    const arr = new Uint8Array(1);
    cryptoObj.getRandomValues(arr);
    return OWNER_COLOR_KEYS[arr[0] % OWNER_COLOR_KEYS.length];
  }
  return OWNER_COLOR_KEYS[Math.floor(Math.random() * OWNER_COLOR_KEYS.length)];
}
