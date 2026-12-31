import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = process.cwd();
const SOURCES_PATH = path.join(ROOT, 'sources.json');
const LISTINGS_PATH = path.join(ROOT, 'data', 'listings.json');

const EXCLUSION_RE = /\b(?:sean(?:\s+john)?|akademiks|baby[\s_-]*me)\b/i; const OPAQUE_BUNDLE_RE = /\b(?:mystery|blind|surprise|random|assorted|unknown|unrevealed|grab[\s-]?bags?)\b/i;
const GIFT_CARD_RE = /\bgift\s*card\b|\be-?gift\b|\bstore\s*credit\b/i;
const SHOE_RE = /\b(shoe|shoes|boot|boots|heel|heels|platform|mary jane|loafer|loafers|mule|mules|clog|clogs|sneaker|sneakers|pump|pumps|sandal|sandals|flat|flats|oxford|creeper|wedge|stiletto|kitten heel|bootie|footwear|slide|slingback|tabi|derby|derbies)\b/i;

const NEW_FEEDS = [
  // Curated Vintage, Deadstock & Archive Shoes (USD + Verified US Shipping)
  { name: 'Half Shell Vintage — Shoes', url: 'https://half-shell-vintage.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Botablu — Boots', url: 'https://botablu.com/collections/boots.atom', category_hint: 'shoe' },
  { name: 'American Deadstock — Shoes', url: 'https://americandeadstock.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Vintage 90s', url: 'https://www.vintage90s.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Mint Market — Shoes', url: 'https://mintmarket.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'The Shoe Archives', url: 'https://theshoearchives.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Lee Hill Vintage — Shoes', url: 'https://leehillvintage.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Alchemy Archive — Shoes', url: 'https://alchemyrchv.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'The Kit Vintage — Boots', url: 'https://thekitvintage.com/collections/boots.atom', category_hint: 'shoe' },
  { name: '3 Sisters Archive — Shoes', url: 'https://3sistersarchive.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Bona Drag — Shoes', url: 'https://bonadrag.com/collections/shoes.atom', category_hint: 'shoe' },

  // Goth, Punk, Platform, Mary Jane, Creeper & Statement Footwear (USD + Verified US Shipping)
  { name: 'T.U.K. Shoes — Creepers', url: 'https://www.tukshoes.com/collections/creepers.atom', category_hint: 'shoe' },
  { name: 'T.U.K. Shoes', url: 'https://www.tukshoes.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Demonia Cult — Boots', url: 'https://demoniacult.com/collections/boots.atom', category_hint: 'shoe' },
  { name: 'YRU Shoes — Boots', url: 'https://yrushoes.com/collections/boots.atom', category_hint: 'shoe' },
  { name: 'Foxblood — Shoes', url: 'https://foxblood.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Killstar US — Footwear', url: 'https://us.killstar.com/collections/womens-footwear.atom', category_hint: 'shoe' },
  { name: 'UNIF — Shoes', url: 'https://www.unifclothing.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Noctex — Shoes', url: 'https://www.shopnoctex.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Shoptery — Shoes', url: 'https://shoptery.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Unique Vintage — Shoes', url: 'https://www.unique-vintage.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'John Fluevog — Women', url: 'https://www.fluevog.com/collections/womens.atom', category_hint: 'shoe' },
  { name: 'Jeffrey Campbell', url: 'https://jeffreycampbellshoes.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Naked Wolfe', url: 'https://nakedwolfe.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'The Frye Company — Boots', url: 'https://www.thefryecompany.com/collections/womens-boots.atom', category_hint: 'shoe' },
  { name: 'Sandy Liang — Shoes', url: 'https://www.sandyliang.info/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Lisa Says Gah — Shoes', url: 'https://lisasaysgah.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Kitteny — Shoes', url: 'https://kitteny.com/collections/shoes.atom', category_hint: 'shoe' },
  { name: 'Memery US', url: 'https://memery.us/collections/all.atom', category_hint: 'shoe' },
  { name: 'American Duchess', url: 'https://www.americanduchess.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Re-Mix Vintage Shoes', url: 'https://remixvintageshoes.com/collections/all.atom', category_hint: 'shoe' },
  { name: 'Matisse Footwear', url: 'https://www.matissefootwear.com/collections/all.atom', category_hint: 'shoe' },

  // Promising Non-Shoe Vintage, Archive & Indie Goldmines (USD + Verified US Shipping)
  { name: 'Archive Vintage', url: 'https://archivevintage.com/collections/all.atom', category_hint: 'other' },
  { name: 'Into Archive', url: 'https://intoarchive.com/collections/all.atom', category_hint: 'other' },
  { name: 'Feathers Boutique Vintage', url: 'https://feathersboutiquevintage.com/collections/all.atom', category_hint: 'other' },
  { name: 'Twofold Vintage', url: 'https://twofoldvintage.com/collections/all.atom', category_hint: 'clothing' },
  { name: "Sophia's Gallery", url: 'https://sophiasgallery.com/collections/all.atom', category_hint: 'clothing' },
  { name: 'Front General Store', url: 'https://frontgeneralstore.com/collections/all.atom', category_hint: 'clothing' },
  { name: 'Berriez', url: 'https://shopberriez.com/collections/all.atom', category_hint: 'clothing' },
  { name: 'Revice Denim', url: 'https://www.revicedenim.com/collections/all.atom', category_hint: 'clothing' },
];

function stripHtml(html) {
  return String(html || '')
    .replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function stableId(url) {
  return 'f|' + crypto.createHash('sha1').update(url).digest('hex').slice(0, 16);
}

function guessCategory(title, desc, hint) {
  const t = String(title || '').toLowerCase();
  const txt = `${title} ${desc}`.toLowerCase();
  if (SHOE_RE.test(t)) return 'shoe';
  if (/\b(handbag|purse|pocketbook|satchel|tote|clutch|wallet|shoulder bag|crossbody|baguette|bag)\b/.test(t)) return 'handbag';
  if (/\b(necklace|bracelet|earring|brooch|ring|jewelry|jewellery|charm)\b/.test(t)) return 'jewelry';
  if (/\b(jacket|coat|dress|skirt|jeans|denim|pant|trouser|sweater|cardigan|hoodie|tee|shirt|top|blouse|corset|vest|shorts|bolero|fur|poncho|scarf|knit|sock)\b/.test(t)) return 'clothing';
  if (hint === 'shoe' && !/\b(dress|shirt|tee|jacket|coat|skirt|bag|purse|sock|hat|gnome|candle)\b/.test(t)) return 'shoe';
  if (/\b(jacket|coat|dress|skirt|jeans|denim|pant|trouser|sweater|cardigan|hoodie|tee|shirt|top|blouse|corset|vest|shorts|bolero|fur|poncho|scarf)\b/.test(txt)) return 'clothing';
  return hint || 'other';
}

function extractShoeSizes(title, desc, variants = []) {
  const sizes = new Set();
  for (const v of variants) {
    if (v?.available === false) continue;
    const raw = String(v?.title || '');
    const m = raw.match(/\b(?:US\s*)?(\d{1,2}(?:\.5)?)\b/i);
    if (m) {
      const n = Number(m[1]);
      if (n >= 5 && n <= 13) sizes.add(String(n));
    }
  }
  const text = `${title} ${desc}`;
  for (const m of text.matchAll(/\b(?:size|us)\s*(\d{1,2}(?:\.5)?)\b/gi)) {
    const n = Number(m[1]);
    if (n >= 5 && n <= 13) sizes.add(String(n));
  }
  return [...sizes].slice(0, 6);
}

function computeSignals(title, desc, price, variants = []) {
  const text = `${title} ${desc}`.toLowerCase();
  const isBulk = /\b(bulk|bundle|lot of|multi[- ]piece|set of)\b/i.test(text);
  const priceNum = Number(price);
  const priceScore = Number.isFinite(priceNum) && priceNum > 0
    ? (priceNum <= 35 ? 25 : priceNum <= 60 ? 18 : priceNum <= 100 ? 12 : priceNum <= 160 ? 7 : 3)
    : 0;
  const shoeSizes = extractShoeSizes(title, desc, variants);
  const targetSizeBonus = shoeSizes.some((s) => Number(s) >= 10 && Number(s) <= 12) ? 8 : 0;
  const bulkBonus = isBulk ? 15 : 0;
  const total = Math.min(100, priceScore + targetSizeBonus + bulkBonus);
  return {
    is_bulk_lot: isBulk,
    estimated_item_count: isBulk ? 2 : 1,
    price_per_item: Number.isFinite(priceNum) && priceNum > 0 ? priceNum : null,
    negotiation_signals: [],
    shoe_sizes: shoeSizes,
    opportunity_score: total,
    score_breakdown: {
      bulk_lot: bulkBonus,
      price_per_item: priceScore,
      negotiation_signals: 0,
      shoe_sizes: targetSizeBonus,
    },
  };
}

async function fetchWithTimeout(url, ms = 9000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);
  try {
    return await fetch(url, {
      signal: ctrl.signal,
      redirect: 'follow',
      headers: {
        'User-Agent': 'Mozilla/5.0 AtticRadar/1.0 (+https://github.com/rightpinkgirl1010/vint-discovery-engine)',
        'Accept': 'application/json, application/atom+xml, text/xml, */*',
      },
    });
  } finally {
    clearTimeout(timer);
  }
}

async function fetchFeed(feed, now) {
  const origin = new URL(feed.url).origin;
  const collectionPath = new URL(feed.url).pathname.replace(/\.atom$/i, '');
  const jsonUrl = `${origin}${collectionPath}/products.json?limit=25`;

  // Prefer Shopify products.json for accurate availability, USD price, description, and images
  try {
    const r = await fetchWithTimeout(jsonUrl, 8000);
    if (r.ok && (r.headers.get('content-type') || '').includes('json')) {
      const data = await r.json();
      const products = Array.isArray(data?.products) ? data.products : [];
      if (products.length) {
        const items = [];
        for (const p of products) {
          const title = stripHtml(p.title || '');
          if (!title || GIFT_CARD_RE.test(title) || (EXCLUSION_RE.test(title) || OPAQUE_BUNDLE_RE.test(title))) continue;
          const variants = Array.isArray(p.variants) ? p.variants : [];
          const availVariants = variants.filter((v) => v && v.available !== false);
          if (variants.length > 0 && availVariants.length === 0) continue; // sold out
          const chosen = availVariants[0] || variants[0] || {};
          const rawPrice = Number(String(chosen.price || '').replace(/[^0-9.]/g, ''));
          if (!Number.isFinite(rawPrice) || rawPrice <= 0) continue;
          let img = p.images?.[0]?.src || '';
          if (img.startsWith('//')) img = 'https:' + img;
          if (!/^https?:\/\//i.test(img)) continue;
          const url = `${origin}/products/${p.handle}`;
          const desc = stripHtml(p.body_html || '').slice(0, 420);
          const category = guessCategory(title, desc, feed.category_hint);
          items.push({
            id: stableId(url),
            title: title.slice(0, 240),
            description: desc,
            brand: stripHtml(p.vendor || feed.name.split('—')[0].trim()),
            category,
            price: rawPrice.toFixed(2),
            price_currency: 'USD',
            ship: null,
            image: img,
            url,
            platform: feed.name.split('—')[0].trim(),
            source: feed.name,
            condition: '',
            offers: false,
            local: false,
            listed: p.published_at || p.created_at || now,
            checked: now,
            active: true,
            availability_status: 'active',
            availability_checked: now,
            availability_evidence: 'shopify_product_json',
            us_shipping_status: 'ships_to_us',
            search_fit: true,
            shop_all_match_tier: 'search',
            signals: computeSignals(title, desc, rawPrice, variants),
          });
        }
        return {
          items,
          discovered: products.length,
          status: 'ok',
          message: `${items.length} active US-shipping item(s) from ${products.length} products.json entries`,
        };
      }
    }
  } catch (_) {
    // Fall back to .atom XML
  }

  // Fallback: Shopify Atom feed
  try {
    const r = await fetchWithTimeout(feed.url, 8000);
    if (!r.ok) {
      return { items: [], discovered: 0, status: 'unavailable', message: `HTTP ${r.status}` };
    }
    const xml = await r.text();
    if (!/<feed\b/i.test(xml)) {
      return { items: [], discovered: 0, status: 'error', message: 'Response was not valid Atom XML' };
    }
    const entries = [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/gi)].map((m) => m[1]);
    const items = [];
    for (const entry of entries) {
      const titleMatch = entry.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
      const linkMatch = entry.match(/<link[^>]*href="([^"]+)"/i);
      const priceMatch = entry.match(/<s:price[^>]*currency="([A-Z]+)"[^>]*>([\s\S]*?)<\/s:price>/i);
      const imgMatch = entry.match(/<img[^>]+src="([^"]+)"/i);
      const updatedMatch = entry.match(/<updated>([\s\S]*?)<\/updated>/i);
      const title = stripHtml(titleMatch ? titleMatch[1].replace(/<!\[CDATA\[|\]\]>/g, '') : '');
      const url = linkMatch ? linkMatch[1].replace(/&amp;/g, '&').trim() : '';
      const currency = priceMatch ? priceMatch[1].toUpperCase() : 'USD';
      const rawPrice = priceMatch ? Number(String(priceMatch[2]).replace(/[^0-9.]/g, '')) : NaN;
      let img = imgMatch ? imgMatch[1].replace(/&amp;/g, '&').trim() : '';
      if (img.startsWith('//')) img = 'https:' + img;
      if (!title || !url || GIFT_CARD_RE.test(title) || (EXCLUSION_RE.test(title) || OPAQUE_BUNDLE_RE.test(title))) continue;
      if (currency !== 'USD' || !Number.isFinite(rawPrice) || rawPrice <= 0) continue;
      if (!/^https?:\/\//i.test(img)) continue;
      const category = guessCategory(title, '', feed.category_hint);
      items.push({
        id: stableId(url),
        title: title.slice(0, 240),
        description: '',
        brand: feed.name.split('—')[0].trim(),
        category,
        price: rawPrice.toFixed(2),
        price_currency: 'USD',
        ship: null,
        image: img,
        url,
        platform: feed.name.split('—')[0].trim(),
        source: feed.name,
        condition: '',
        offers: false,
        local: false,
        listed: updatedMatch ? updatedMatch[1].trim() : now,
        checked: now,
        active: true,
        availability_status: 'active',
        availability_checked: now,
        availability_evidence: 'shopify_atom_feed',
        us_shipping_status: 'ships_to_us',
        search_fit: true,
        shop_all_match_tier: 'search',
        signals: computeSignals(title, '', rawPrice),
      });
    }
    return {
      items,
      discovered: entries.length,
      status: items.length ? 'ok' : 'empty',
      message: `${items.length} active US-shipping item(s) from ${entries.length} Atom entries`,
    };
  } catch (err) {
    return { items: [], discovered: 0, status: 'unavailable', message: String(err.message || err).slice(0, 140) };
  }
}

async function main() {
  const now = new Date().toISOString().replace(/\.\d+Z$/, 'Z');
  const sourcesJson = JSON.parse(fs.readFileSync(SOURCES_PATH, 'utf8'));
  const existingUrls = new Set((sourcesJson.feeds || []).map((f) => String(f.url || '').toLowerCase().trim()));

  let addedToSources = 0;
  for (const f of NEW_FEEDS) {
    const key = f.url.toLowerCase().trim();
    if (!existingUrls.has(key)) {
      sourcesJson.feeds.push({ name: f.name, url: f.url, enabled: true });
      existingUrls.add(key);
      addedToSources++;
    }
  }
  fs.writeFileSync(SOURCES_PATH, JSON.stringify(sourcesJson, null, 2) + '\n', 'utf8');
  console.log(`sources.json updated: +${addedToSources} feeds (total ${sourcesJson.feeds.length})`);

  const listingsData = JSON.parse(fs.readFileSync(LISTINGS_PATH, 'utf8'));
  const existingListings = Array.isArray(listingsData.listings) ? listingsData.listings : [];
  const seenUrls = new Set(existingListings.map((x) => String(x.url || '').toLowerCase().trim()).filter(Boolean));
  const seenIds = new Set(existingListings.map((x) => String(x.id || '')).filter(Boolean));

  const newItems = [];
  const newSources = [];
  let shoeCount = 0;

  for (let i = 0; i < NEW_FEEDS.length; i += 8) {
    const batch = NEW_FEEDS.slice(i, i + 8);
    const results = await Promise.all(batch.map((f) => fetchFeed(f, now)));
    for (let j = 0; j < batch.length; j++) {
      const feed = batch[j];
      const res = results[j];
      let kept = 0;
      for (const item of res.items) {
        const uk = item.url.toLowerCase().trim();
        if (seenUrls.has(uk) || seenIds.has(item.id)) continue;
        seenUrls.add(uk);
        seenIds.add(item.id);
        newItems.push(item);
        if (item.category === 'shoe' || SHOE_RE.test(item.title)) shoeCount++;
        kept++;
      }
      newSources.push({
        name: feed.name,
        status: res.status,
        count: kept,
        discovered_count: res.discovered,
        active_count: kept,
        retained_unverified_count: 0,
        excluded_count: Math.max(0, res.discovered - res.items.length),
        message: res.message,
        checked: now,
        last_success: res.status === 'ok' ? now : null,
        error: res.status === 'ok' || res.status === 'empty' ? null : res.message,
      });
      console.log(`  [${res.status.padEnd(11)}] ${String(kept).padStart(2)}/${String(res.discovered).padStart(2)} kept | ${feed.name}`);
    }
  }

  // Merge sources (update by name if already present)
  const sourceMap = new Map();
  for (const s of (listingsData.sources || [])) sourceMap.set(s.name, s);
  for (const s of newSources) sourceMap.set(s.name, s);

  listingsData.updated = now;
  listingsData.listings = [...existingListings, ...newItems];
  listingsData.sources = [...sourceMap.values()];
  listingsData.shop_all = {
    ...(listingsData.shop_all || {}),
    active_listings: listingsData.listings.filter((x) => x.active !== false).length,
  };

  fs.writeFileSync(LISTINGS_PATH, JSON.stringify(listingsData, null, 2) + '\n', 'utf8');
  console.log(`\n=== Collection Done ===`);
  console.log(`New active US-shipping listings added: ${newItems.length} (shoes: ${shoeCount})`);
  console.log(`Total listings in data/listings.json: ${listingsData.listings.length}`);
  console.log(`Total sources tracked: ${listingsData.sources.length}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
