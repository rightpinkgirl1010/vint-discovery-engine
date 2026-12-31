(() => {
  'use strict';

  const READ_STORAGE_KEY = 'attic-radar-notifications-read';
  const FREDERICK_MD = { lat: 39.4143, lon: -77.4105 };
  const MAX_RADIUS_MILES = 50;
  const PREFS_STORAGE_KEY = 'attic-radar-notifications-prefs'; const NOTIFIED_PREFIX = 'notified:'; const MIN_MATCH_SCORE = 0.70; const HIGH_MATCH_SCORE = 0.80;
  const MAX_MATCH_ITEMS = 20;
  const MAX_FIND_ITEMS = 20;

  const DATA_URLS = {
    listings: 'data/listings.json',
    localSales: 'data/local_sales.json',
    geocodedSales: 'data/geocoded_sales.json',
    pinterestManifest: 'data/pinterest_manifest.json',
    pinterestRssCache: 'data/pinterest_rss_cache.json',
  };

  // Strict exclusion patterns (case-insensitive).
  // Baby Phat is explicitly ALLOWED — never filter on "baby" alone.
  const EXCLUDED_PATTERNS = [
    /\bsean\s+john\b/i,
    /\bsean\b/i,
    /\bakademiks\b/i,
    /\bbaby\s+me\b/i,
  ];

  const OPAQUE_BUNDLE_PATTERNS = [
    /\bmystery\s*(?:box|bag|bundle|lot|pack|parcel|crate)?\b/i,
    /\bsurprise\s*(?:box|bag|bundle|lot|pack|parcel|crate)?\b/i,
    /\bgrab[\s-]?bag\b/i,
    /\bblind\s*(?:box|bag|bundle|lot|pack)\b/i,
    /\bunknown\s*(?:bundle|lot|bag|box)\b/i,
    /\bunopened\s*(?:mystery|surprise|grab)\b/i,
  ];

  const TARGET_BRANDS = [
    { label: 'Baby Phat', re: /\bbaby\s+phat\b/i },
    { label: 'Dooney & Bourke', re: /\bdooney\s*(?:&|and)?\s*bourke\b/i },
    { label: 'Coach', re: /\bcoach\b/i },
    { label: 'Brighton', re: /\bbrighton\b/i },
    { label: 'Aigner', re: /\baigner\b/i },
    { label: 'Brahmin', re: /\bbrahmin\b/i },
    { label: 'Wu-Wear', re: /\bwu[\s-]?wear\b/i },
    { label: 'Phat Farm', re: /\bphat\s+farm\b/i },
    { label: 'Rocawear', re: /\brocawear\b/i },
    { label: 'FUBU', re: /\bfubu\b/i },
    { label: 'Ecko', re: /\becko(?:\s+unltd)?\b/i },
    { label: 'Coogi', re: /\bcoogi\b/i },
  ];

  const NEARBY_ZIPS_PREFIX_EXACT = new Set([
    '21701', '21702', '21703', '21704', '21705', '21709', '21710', '21711',
    '21713', '21714', '21716', '21717', '21718', '21719', '21720', '21722',
    '21723', '21727', '21733', '21734', '21737', '21738', '21740', '21742',
    '21754', '21755', '21756', '21757', '21758', '21759', '21762', '21769',
    '21770', '21771', '21773', '21774', '21775', '21776', '21777', '21778',
    '21779', '21780', '21783', '21784', '21787', '21788', '21790', '21791',
    '21792', '21793', '21794', '21797', '21798', '21048', '21157', '21158',
    '21102', '21074', '21042', '21043', '21044', '21045', '21046', '21029',
    '21036', '21163', '21104', '20871', '20872', '20874', '20876', '20877',
    '20878', '20879', '20882', '20886', '20850', '20851', '20852', '20853',
    '20854', '20855', '20841', '20842', '20837', '20838', '20839', '20832',
    '20833', '20814', '20815', '20817', '20895', '20901', '20902', '20903',
    '20904', '20905', '20906', '20175', '20176', '20132', '20141', '20147',
    '20148', '20164', '20165', '20166', '20170', '20171', '20190', '20191',
    '20194', '22030', '22031', '22032', '22033', '22042', '22043', '22044',
    '22101', '22102', '22180', '22181', '22182', '22312', '22304', '22314',
    '25414', '25425', '25428', '25430', '25438', '25442', '25443', '25401',
    '25404', '17325', '17320', '17331', '17340', '17350', '17268', '17257',
  ]);

  const NEARBY_CITY_RE = /\b(frederick|finksburg|westminster|hagerstown|urbana|new market|mt\.?\s*airy|mount airy|walkersville|thurmont|brunswick|middletown|damascus|clarksburg|germantown|gaithersburg|rockville|bethesda|silver spring|ellicott city|columbia|sykesville|eldersburg|taneytown|emmitsburg|leesburg|purcellville|lovettsville|ashburn|herndon|reston|alexandria|fairfax|charlestown|charles town|martinsburg|harpers ferry|shepherdstown|gettysburg|hanover|waynesboro)\b/i;

  function isExcludedText(parts) {
    const combined = parts
      .filter((v) => v !== null && v !== undefined)
      .map((v) => String(v))
      .join(' ');
    if (!combined.trim()) return false;
    for (const re of EXCLUDED_PATTERNS) {
      if (re.test(combined)) return true;
    }
    for (const re of OPAQUE_BUNDLE_PATTERNS) {
      if (re.test(combined)) return true;
    }
    return false;
  }

  function isExcludedItem(item) {
    if (!item || typeof item !== 'object') return true;
    return isExcludedText([
      item.title,
      item.brand,
      item.description,
      item.seller,
      item.seller_name,
      item.source,
      item.platform,
    ]);
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(url) {
    if (!url) return '';
    const s = String(url).trim();
    if (/^https?:\/\//i.test(s)) return s;
    return '';
  }

  function normalizeListingUrl(raw) { const valid = safeUrl(raw); if (!valid) return ''; try { const u = new URL(valid); u.hash = ''; u.hostname = u.hostname.toLowerCase().replace(/^www\./, ''); const drop = ['ref', 'referrer', 'fbclid', 'gclid', 'mc_cid', 'mc_eid', 'src']; for (const k of Array.from(u.searchParams.keys())) { const lk = k.toLowerCase(); if (lk.startsWith('utm_') || drop.includes(lk)) u.searchParams.delete(k); } const path = u.pathname.replace(/\/+$/, ''); const qs = u.searchParams.toString(); return `${u.protocol}//${u.hostname}${u.port ? ':' + u.port : ''}${path}${qs ? '?' + qs : ''}`; } catch { return valid.replace(/#.*$/, '').replace(/\/+$/, '').toLowerCase(); } } function extractListingImage(item) { if (!item || typeof item !== 'object') return ''; const keys = ['image', 'image_url', 'photo', 'photo_url', 'thumbnail', 'thumbnail_url', 'img', 'img_url']; for (const k of keys) { const val = safeUrl(item[k]); if (val) return val; } const arrKeys = ['images', 'image_urls', 'photos', 'thumbnails']; for (const k of arrKeys) { const arr = item[k]; if (Array.isArray(arr)) { for (const entry of arr) { const candidate = typeof entry === 'string' ? entry : (entry && (entry.url || entry.src || entry.image || entry.image_url)); const val = safeUrl(candidate); if (val) return val; } } } return ''; } function formatPrice(value, currency) {
    if (value === null || value === undefined || value === '') return '';
    const num = Number(String(value).replace(/[^0-9.-]/g, ''));
    if (!Number.isFinite(num) || num <= 0) return '';
    const code = (currency && /^[A-Z]{3}$/i.test(String(currency))) ? String(currency).toUpperCase() : 'USD';
    try {
      return new Intl.NumberFormat('en-US', { style: 'currency', currency: code, minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(num);
    } catch {
      return `$${num.toFixed(2)}`;
    }
  }

  function normalizeScore(raw) {
    const num = Number(raw);
    if (!Number.isFinite(num) || num < 0) return 0;
    if (num > 1 && num <= 100) return num / 100;
    if (num > 100) return 1;
    return num;
  }

  function getRawPinLabel(pin) { if (!pin) return 'Matched pin'; if (typeof pin === 'object') { if (pin.title && String(pin.title).trim()) return String(pin.title).trim(); const src = pin.src || pin.file || pin.url || ''; if (src) return getRawPinLabel(src); return pin.board || 'Matched pin'; } const s = String(pin); const tail = s.split('/').pop() || s; let decoded = tail; try { decoded = decodeURIComponent(tail); } catch { decoded = tail; } return decoded.replace(/\.(?:jpe?g|png|webp|gif)$/i, '').replace(/[-_]+/g, ' ').replace(/\s+/g, ' ').trim() || 'Matched pin'; } function prettifyPinLabel(raw) { if (!raw) return 'Matched pin'; let s = String(raw).replace(/([a-z])([A-Z])/g, '$1 $2').replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2').replace(/([a-zA-Z])(\d)/g, '$1 $2').replace(/(\d)([a-zA-Z])/g, '$1 $2').replace(/\s+/g, ' ').trim(); if (!s) return 'Matched pin'; if (s.length > 3 && (s === s.toLowerCase() || s === s.toUpperCase())) { s = s.toLowerCase().replace(/\b([a-z])/g, (m) => m.toUpperCase()); } return s; } function cleanPinName(pin) { return prettifyPinLabel(getRawPinLabel(pin)); } function _oldCleanPinName(pin) {
    if (!pin) return 'Matched pin';
    if (typeof pin === 'object') {
      if (pin.title && String(pin.title).trim()) return String(pin.title).trim();
      const src = pin.src || pin.file || pin.url || '';
      if (src) return cleanPinName(src);
      return pin.board || 'Matched pin';
    }
    const s = String(pin);
    const tail = s.split('/').pop() || s;
    let decoded = tail;
    try {
      decoded = decodeURIComponent(tail);
    } catch {
      decoded = tail;
    }
    return decoded
      .replace(/\.(?:jpe?g|png|webp|gif)$/i, '')
      .replace(/[-_]+/g, ' ')
      .trim() || 'Matched pin';
  }

  function haversineMiles(lat1, lon1, lat2, lon2) {
    const toRad = (deg) => (deg * Math.PI) / 180;
    const R = 3958.7613;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function isDateOnlyString(value) {
    return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value.trim());
  }

  function parseEventBound(value, isEnd) {
    if (!value) return null;
    const s = String(value).trim();
    if (isDateOnlyString(s)) {
      const [y, m, d] = s.split('-').map(Number);
      // Treat date-only bounds strictly as local calendar days without inventing midnight display times
      const dt = new Date(y, m - 1, d, isEnd ? 23 : 0, isEnd ? 59 : 0, isEnd ? 59 : 0);
      return { date: dt, dateOnly: true, raw: s };
    }
    const dt = new Date(s);
    if (Number.isNaN(dt.getTime())) return null;
    const hasTime = /T\d{2}:\d{2}/.test(s);
    return { date: dt, dateOnly: !hasTime, raw: s };
  }

  function formatCalendarDate(date) {
    return date.toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
    });
  }

  function formatCalendarDateWithYear(date) {    return date.toLocaleDateString('en-US', {      weekday: 'short',      month: 'short',      day: 'numeric',      year: 'numeric',    });  }  function formatSyncTimestamp(raw) {    if (!raw || typeof raw !== 'string') return '';    const trimmed = raw.trim();    if (!trimmed) return '';    const bound = parseEventBound(trimmed, false);    if (!bound) return trimmed;    return bound.dateOnly      ? formatCalendarDateWithYear(bound.date)      : `${formatCalendarDate(bound.date)}, ${formatClockTime(bound.date)}`;  }  function resolvePinterestSyncTimestamp(listingsData, manifestData, rssData) {    const shopAll = listingsData && listingsData.shop_all;    const pinConn = shopAll && shopAll.pinterest_connection;    const candidates = [      manifestData && manifestData.updated,      manifestData && manifestData.last_sync,      manifestData && manifestData.last_rss_sync,      rssData && rssData.updated,      rssData && rssData.synced_at,      pinConn && pinConn.last_sync,      listingsData && listingsData.updated,    ];    for (const c of candidates) {      if (typeof c === 'string' && c.trim()) return c.trim();    }    return null;  }  function formatClockTime(date) {
    return date.toLocaleTimeString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
    });
  }

  function formatEventWindow(startVal, endVal) {
    const start = parseEventBound(startVal, false);
    const end = parseEventBound(endVal, true);
    if (!start && !end) return 'Dates TBA';
    if (start && !end) {
      return start.dateOnly
        ? formatCalendarDate(start.date)
        : `${formatCalendarDate(start.date)}, ${formatClockTime(start.date)}`;
    }
    if (!start && end) {
      return end.dateOnly
        ? `Through ${formatCalendarDate(end.date)}`
        : `Through ${formatCalendarDate(end.date)}, ${formatClockTime(end.date)}`;
    }
    const sameDay =
      start.date.getFullYear() === end.date.getFullYear() &&
      start.date.getMonth() === end.date.getMonth() &&
      start.date.getDate() === end.date.getDate();

    if (start.dateOnly || end.dateOnly) {
      return sameDay
        ? formatCalendarDate(start.date)
        : `${formatCalendarDate(start.date)} – ${formatCalendarDate(end.date)}`;
    }
    if (sameDay) {
      return `${formatCalendarDate(start.date)}, ${formatClockTime(start.date)} – ${formatClockTime(end.date)}`;
    }
    return `${formatCalendarDate(start.date)} – ${formatCalendarDate(end.date)}`;
  }

  function formatCountdown(targetDate, nowDate) {
    const diffMs = targetDate.getTime() - nowDate.getTime();
    if (diffMs <= 0) return null;
    const totalMinutes = Math.floor(diffMs / 60000);
    const days = Math.floor(totalMinutes / (60 * 24));
    const hours = Math.floor((totalMinutes % (60 * 24)) / 60);
    const mins = totalMinutes % 60;
    if (days >= 1) return `${days}d ${hours}h`;
    if (hours >= 1) return `${hours}h ${mins}m`;
    return `${Math.max(1, mins)}m`;
  }

  function detectTargetBrands(text) {
    const hits = [];
    for (const brand of TARGET_BRANDS) {
      if (brand.re.test(text)) hits.push(brand.label);
    }
    return hits;
  }

  function detectShoeSizes(item) {
    const found = new Set();
    const sig = item && item.signals;
    if (sig && Array.isArray(sig.shoe_sizes)) {
      for (const s of sig.shoe_sizes) {
        const n = Number(s);
        if (Number.isFinite(n) && n >= 10 && n <= 12) found.add(n);
      }
    }
    const text = [item && item.title, item && item.description].filter(Boolean).join(' ');
    const re = /\b(?:us\s*|size\s+|sz\.?\s*)(10(?:\.5)?|11(?:\.5)?|12)\b/gi;
    let m;
    while ((m = re.exec(text)) !== null) {
      const n = Number(m[1]);
      if (Number.isFinite(n) && n >= 10 && n <= 12) found.add(n);
    }
    return Array.from(found).sort((a, b) => a - b);
  }

  function getOpportunityScore(item) {
    const signals = item && item.signals && typeof item.signals === 'object' ? item.signals : {};
    // Seller/lot signals are useful negotiation context, not evidence that a
    // listing is underpriced. Only verified sold-comparable output can create
    // a high-opportunity alert.
    if (signals.deal_confidence !== 'verified_sold_comps') return 0;
    const raw = signals.verified_deal_score;
    const n = Number(raw);
    if (!Number.isFinite(n) || n <= 0) return 0;
    return n <= 10 ? Math.round(n * 10) : Math.round(n);
  }

  function readDismissedSet() {
    try {
      const raw = window.localStorage.getItem(READ_STORAGE_KEY);
      if (!raw) return new Set();
      const parsed = JSON.parse(raw);
      return new Set(Array.isArray(parsed) ? parsed.map(String) : []);
    } catch {
      return new Set();
    }
  }

  function writeDismissedSet(set) {
    const ids = Array.from(set);
    try { window.localStorage.setItem(READ_STORAGE_KEY, JSON.stringify(ids)); } catch {}
    if (window.AtticRadarCloudflare && typeof window.AtticRadarCloudflare.syncReadIds === 'function') {
      window.AtticRadarCloudflare.syncReadIds(ids).catch((error) => console.warn('Shared notification state sync failed:', error));
    }
  }

  function readPrefs() { const defaults = { browserAlertsEnabled: false }; try { const raw = window.localStorage.getItem(PREFS_STORAGE_KEY); if (!raw) return defaults; const parsed = JSON.parse(raw); if (!parsed || typeof parsed !== 'object') return defaults; return { browserAlertsEnabled: parsed.browserAlertsEnabled === true }; } catch { return defaults; } } function writePrefs(prefs) { try { const next = { browserAlertsEnabled: Boolean(prefs && prefs.browserAlertsEnabled === true) }; window.localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(next)); } catch {} } function buildBrowserAlertCandidates(data, seenIds) { const seen = seenIds instanceof Set ? seenIds : new Set(Array.isArray(seenIds) ? seenIds.map(String) : []); const isSeen = (id) => seen.has(id) || seen.has(`${NOTIFIED_PREFIX}${id}`); const out = []; const matches = data && Array.isArray(data.matches) ? data.matches : []; for (const m of matches) { if (!m || !m.id || isSeen(m.id)) continue; if (m.qualified_visual_match !== true || m.image_reuse_warning === true) continue; const sc = normalizeScore(m.score); if (sc < HIGH_MATCH_SCORE) continue; out.push({ id: m.id, category: 'matches', score: sc, title: m.title || 'High-confidence Pinterest match', detail: m.detail || `${Math.floor(sc * 100)}% visual match`, url: safeUrl(m.url) }); } const sales = data && Array.isArray(data.sales) ? data.sales : []; for (const s of sales) { if (!s || !s.id || isSeen(s.id)) continue; const hasRelease = s.hasUpcomingRelease === true || Boolean(s.address_release_at || s.location_release_at); if (!hasRelease) continue; out.push({ id: s.id, category: 'sales', title: s.title || 'Upcoming local sale address release', detail: s.detail || 'Upcoming address release window', url: safeUrl(s.url) }); } return out; } function buildNotifications(payload, nowDate = new Date()) {
    const listingsData = payload.listings || null;
    const localSalesData = payload.localSales || null;
    const geocodedSalesData = payload.geocodedSales || null;
    const manifestData = payload.pinterestManifest || null;
    const rssData = payload.pinterestRssCache || null;
    const fetchErrors = payload.fetchErrors || [];

    const matches = [];
    const finds = [];
    const sales = [];
    const pipeline = [];

    const listings = (listingsData && Array.isArray(listingsData.listings))
      ? listingsData.listings
      : [];

    // 1. Strong Pinterest Matches & 2. Standout Finds / Target Hits
    for (const item of listings) {
      if (!item || item.active === false) continue;
      if (isExcludedItem(item)) continue;

      const id = String(item.id || item.url || item.title || '').trim();
      if (!id) continue;

      const title = String(item.title || 'Untitled listing').trim();
      const priceLabel = formatPrice(item.price, item.price_currency);
      const url = safeUrl(item.url);

      // Strong Pinterest matches (>= 70%)
      const pinMatches = Array.isArray(item.pinMatches) ? item.pinMatches : [];
      let bestPin = null;
      let bestScore = 0;

      for (const pm of pinMatches) {
        if (!pm || pm.qualified_visual_match !== true || pm.image_reuse_warning === true) continue;
        const sc = normalizeScore(pm.sim !== undefined ? pm.sim : pm.raw_sim);
        if (sc > bestScore) {
          bestScore = sc;
          bestPin = pm;
        }
      }
      if (!bestPin && item.qualified_visual_match === true && item.image_reuse_warning !== true && (item.sim !== undefined || item.visual_similarity !== undefined)) {
        const sc = normalizeScore(item.sim !== undefined ? item.sim : item.visual_similarity);
        if (sc >= MIN_MATCH_SCORE && item.pin) {
          bestScore = sc;
          bestPin = { src: item.pin, title: cleanPinName(item.pin), board: '' };
        }
      }

      if (bestPin && bestScore >= MIN_MATCH_SCORE) {
        const pct = Math.floor(bestScore * 100);
        const rawPinLabel = getRawPinLabel(bestPin); const pinLabel = prettifyPinLabel(rawPinLabel);
        const board = bestPin.board ? String(bestPin.board).trim() : '';
        matches.push({
          id: `match:${id}`,
          rawId: id,
          category: 'matches',
          score: bestScore,
          title,
          price: priceLabel,
          image: extractListingImage(item),
          isHighMatch: bestScore >= HIGH_MATCH_SCORE, qualified_visual_match: true, image_reuse_warning: false, badge: bestScore >= HIGH_MATCH_SCORE ? '80%+ MATCH' : `${pct}% MATCH`,
          detail: board ? `Pin: ${pinLabel} (${board})` : `Pin: ${pinLabel}`, detailTitle: rawPinLabel,
          url,
          searchHint: title,
          pinUrl: safeUrl(bestPin.url),
        });
      }

      // Standout Finds / Target Hits
      const brandHits = detectTargetBrands([item.title, item.brand, item.description].filter(Boolean).join(' '));
      const shoeSizes = detectShoeSizes(item);
      const oppScore = getOpportunityScore(item);
      const isHighOpp = oppScore >= 70;

      if (!(bestPin && bestScore >= MIN_MATCH_SCORE) && (isHighOpp || brandHits.length > 0 || shoeSizes.length > 0)) {
        const reasons = [];
        if (brandHits.length > 0) reasons.push(brandHits.slice(0, 2).join(', '));
        if (shoeSizes.length > 0) reasons.push(`US ${shoeSizes.join('/')}`);
        if (isHighOpp) reasons.push(`Opp ${oppScore}`);

        finds.push({
          id: `find:${id}`,
          rawId: id,
          category: 'finds',
          rank: (isHighOpp ? oppScore : 0) + (brandHits.length * 15) + (shoeSizes.length * 12),
          title,
          price: priceLabel,
          image: extractListingImage(item),
          badge: isHighOpp ? `Opp ${oppScore}` : (brandHits[0] || `US ${shoeSizes[0]}`),
          detail: (() => { const badgeVal = isHighOpp ? `Opp ${oppScore}` : (brandHits[0] || `US ${shoeSizes[0]}`); const badgeKey = String(badgeVal || '').trim().toLowerCase(); const cleaned = []; for (const seg of reasons) { if (String(seg).includes(',')) { const parts = String(seg).split(',').map((p) => p.trim()).filter((p) => p && p.toLowerCase() !== badgeKey); if (parts.length > 0) cleaned.push(parts.join(', ')); } else if (String(seg).trim().toLowerCase() !== badgeKey) { cleaned.push(String(seg).trim()); } } return cleaned.join(' · '); })(),
          url,
          searchHint: title,
        });
      }
    }

    matches.sort((a, b) => b.score - a.score);
    finds.sort((a, b) => b.rank - a.rank); const matchedUrlKeys = new Set(); const matchedRawIds = new Set(); const dedupedMatches = []; for (const m of matches) { const uk = normalizeListingUrl(m.url); if (uk && matchedUrlKeys.has(uk)) continue; if (uk) matchedUrlKeys.add(uk); if (m.rawId) matchedRawIds.add(m.rawId); dedupedMatches.push(m); } matches.splice(0, matches.length, ...dedupedMatches); const seenFindUrls = new Set(); const dedupedFinds = []; for (const f of finds) { const uk = normalizeListingUrl(f.url); if (uk && (matchedUrlKeys.has(uk) || seenFindUrls.has(uk))) continue; if (f.rawId && matchedRawIds.has(f.rawId)) continue; if (uk) seenFindUrls.add(uk); dedupedFinds.push(f); } finds.splice(0, finds.length, ...dedupedFinds);

    // 3. Nearby & Upcoming Local Sales (within ~50 mi of Frederick, MD 21701)
    const rawSales = [];
    if (localSalesData && Array.isArray(localSalesData.events)) rawSales.push(...localSalesData.events);
    if (geocodedSalesData && Array.isArray(geocodedSalesData.events)) rawSales.push(...geocodedSalesData.events);
    if (geocodedSalesData && Array.isArray(geocodedSalesData)) rawSales.push(...geocodedSalesData);
    if (listingsData && Array.isArray(listingsData.sales)) rawSales.push(...listingsData.sales);

    const seenSales = new Set();
    for (const ev of rawSales) {
      if (!ev || typeof ev !== 'object') continue;
      const saleId = String(ev.id || `${ev.title || ev.name || ''}|${ev.city || ''}|${ev.start || ev.start_date || ''}`).trim();
      if (!saleId || seenSales.has(saleId)) continue;
      seenSales.add(saleId);

      const title = String(ev.title || ev.name || 'Local estate sale').trim();
      const city = String(ev.city || '').trim();
      const state = String(ev.state || '').trim();
      const zip = String(ev.zip || ev.postal_code || '').trim();
      const locationSummary = [city, state].filter(Boolean).join(', ') + (zip ? ` ${zip}` : '');

      // Check radius (~50 mi of Frederick, MD)
      let distanceMi = null;
      const lat = Number(ev.latitude != null ? ev.latitude : ev.lat);
      const lon = Number(ev.longitude != null ? ev.longitude : ev.lon);
      if (Number.isFinite(lat) && Number.isFinite(lon) && (lat !== 0 || lon !== 0)) {
        distanceMi = haversineMiles(FREDERICK_MD.lat, FREDERICK_MD.lon, lat, lon);
        if (distanceMi > MAX_RADIUS_MILES) continue;
      } else {
        const zipMatch = zip && NEARBY_ZIPS_PREFIX_EXACT.has(zip.slice(0, 5));
        const cityMatch = NEARBY_CITY_RE.test(`${city} ${title}`);
        if (!zipMatch && !cityMatch) continue;
      }

      const startRaw = ev.start || ev.start_at || ev.start_date || ev.date || null;
      const endRaw = ev.end || ev.end_at || ev.end_date || startRaw;
      const startBound = parseEventBound(startRaw, false);
      const endBound = parseEventBound(endRaw, true);

      // Drop already-ended sales
      if (endBound && endBound.date.getTime() < nowDate.getTime()) continue;

      const isOngoing = Boolean(
        startBound && endBound &&
        startBound.date.getTime() <= nowDate.getTime() &&
        endBound.date.getTime() >= nowDate.getTime()
      );

      // Strictly respect address_withheld: never display street address when withheld
      const addressWithheld = Boolean(ev.address_withheld === true || !ev.address);
      const releaseRaw = ev.address_release_at || ev.location_release_at || null;
      let releaseNote = '';
      if (addressWithheld && releaseRaw) {
        const releaseBound = parseEventBound(releaseRaw, false);
        if (releaseBound && releaseBound.date.getTime() > nowDate.getTime()) {
          const cd = formatCountdown(releaseBound.date, nowDate);
          if (cd) {
            releaseNote = releaseBound.dateOnly
              ? `Address releases ${formatCalendarDateWithYear(releaseBound.date)} (${cd})`
              : `Address releases ${formatCalendarDateWithYear(releaseBound.date)}, ${formatClockTime(releaseBound.date)} (${cd})`;
          }
        } else if (releaseBound) {
          releaseNote = 'Address release window reached — check listing';
        }
      } else if (addressWithheld) {
        releaseNote = 'Street address withheld until released by organizer';
      }

      const distLabel = distanceMi !== null ? `${Math.round(distanceMi)} mi away` : 'Nearby (~50 mi area)';
      const windowLabel = formatEventWindow(startRaw, endRaw);
      const detailParts = [windowLabel];
      if (locationSummary.trim()) detailParts.push(locationSummary.trim());
      detailParts.push(distLabel);
      if (releaseNote) detailParts.push(releaseNote);

      const safePublicLocation = addressWithheld ? '' : (ev.address ? String(ev.address).trim() : '');

      sales.push({
        id: `sale:${saleId}`,
        rawId: saleId,
        category: 'sales',
        isOngoing,
        hasUpcomingRelease: Boolean(addressWithheld && releaseRaw && releaseNote && releaseNote.startsWith('Address releases ')), address_withheld: addressWithheld, address_release_at: (addressWithheld && releaseRaw && releaseNote && releaseNote.startsWith('Address releases ')) ? releaseRaw : null, sortTime: startBound ? startBound.date.getTime() : Number.MAX_SAFE_INTEGER,
        title,
        price: '',
        badge: isOngoing ? 'Live now' : (releaseNote && addressWithheld ? 'Address soon' : 'Upcoming'),
        detail: detailParts.join(' · '),
        location: safePublicLocation,
        url: safeUrl(ev.url || ev.source_url || ''),
      });
    }

    sales.sort((a, b) => {
      if (a.isOngoing !== b.isOngoing) return a.isOngoing ? -1 : 1;
      return a.sortTime - b.sortTime;
    });

    // 4. Pipeline / Source Alerts (subtle, honest — only when actually true)
    if (fetchErrors.length > 0) {
      pipeline.push({
        id: 'pipe:fetch-errors',
        title: 'Some data files could not be loaded',
        detail: `Unavailable: ${fetchErrors.join(', ')}. Showing available real data only.`,
      });
    }

    const shopAll = listingsData && listingsData.shop_all;
    const pinConn = shopAll && shopAll.pinterest_connection;
    if (pinConn && pinConn.api_status === 'error') {
      const code = pinConn.api_http_status ? `HTTP ${pinConn.api_http_status}` : 'error';
      pipeline.push({
        id: 'pipe:pinterest-api',
        title: `Pinterest API unavailable (${code})`,
        detail: `Using ${pinConn.local_references || 0} local reference photos instead.`,
      });
    }

    const localPhotoCount = manifestData
      ? Number(manifestData.local_reference_photos != null ? manifestData.local_reference_photos : (Array.isArray(manifestData.items) ? manifestData.items.length : 0))
      : null;
    if (localPhotoCount === 0) {
      pipeline.push({
        id: 'pipe:no-local-pins',
        title: '0 local Pinterest photos loaded',
        detail: 'Visual matching alerts rely on local reference photos in data/pinterest_manifest.json.',
      });
    }

    const rssCount = rssData && Array.isArray(rssData.items) ? rssData.items.length : 0;
    const manifestRssCount = manifestData && Number.isFinite(Number(manifestData.rss_pins)) ? Number(manifestData.rss_pins) : null;
    if (rssCount > 0 && manifestRssCount === 0) {
      pipeline.push({
        id: 'pipe:rss-sync-gap',
        title: `Pinterest RSS cache has ${rssCount} pins not yet in manifest`,
        detail: 'data/pinterest_manifest.json currently reports 0 rss_pins.',
      });
    }

    const sources = listingsData && Array.isArray(listingsData.sources) ? listingsData.sources : [];
    if (sources.length > 0) {
      const counts = { off: 0, partial: 0, error: 0, not_configured: 0 };
      for (const s of sources) {
        const st = String((s && s.status) || '').toLowerCase();
        if (st === 'off') counts.off += 1;
        else if (st === 'partial') counts.partial += 1;
        else if (st === 'error' || st === 'blocked') counts.error += 1;
        else if (st === 'not_configured') counts.not_configured += 1;
      }
      const parts = [];
      if (counts.error) parts.push(`${counts.error} error/blocked`);
      if (counts.partial) parts.push(`${counts.partial} partial`);
      if (counts.off) parts.push(`${counts.off} off`);
      if (counts.not_configured) parts.push(`${counts.not_configured} unconfigured`);
      if (parts.length > 0) {
        pipeline.push({
          id: 'pipe:sources-status',
          title: `Source status (${sources.length} total)`,
          detail: parts.join(' · '),
        });
      }
    }

    return {
      matches: matches.slice(0, MAX_MATCH_ITEMS), highMatches: matches.filter((m) => m.isHighMatch).slice(0, MAX_MATCH_ITEMS),
      finds: finds.slice(0, MAX_FIND_ITEMS),
      sales,
      pipeline,
      updated: (listingsData && listingsData.updated) || (localSalesData && localSalesData.updated) || null, pinterestSync: resolvePinterestSyncTimestamp(listingsData, manifestData, rssData), addressSoonCount: sales.filter((s) => s.hasUpcomingRelease).length,
    };
  }

  // Export pure helpers for Node-based verification tests without altering browser globals
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      READ_STORAGE_KEY,
      isExcludedItem,
      isExcludedText,
      detectTargetBrands,
      detectShoeSizes,
      formatEventWindow,
      isDateOnlyString,
      haversineMiles,
      cleanPinName,
      PREFS_STORAGE_KEY, HIGH_MATCH_SCORE, buildBrowserAlertCandidates, buildNotifications,
    };
    return;
  }

  if (typeof document === 'undefined' || typeof window === 'undefined') return;

  function injectStyles() {
    if (document.getElementById('ar-notif-styles')) return;
    const style = document.createElement('style');
    style.id = 'ar-notif-styles';
    style.textContent = `
      .ar-notif-btn {
        position: relative;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        cursor: pointer;
        white-space: nowrap;
      }
      .ar-notif-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 18px;
        height: 18px;
        padding: 0 5px;
        border-radius: 999px;
        background: var(--rose, #9e7169);
        color: #fffdf8;
        font-size: 11px;
        font-weight: 700;
        line-height: 1;
      }
      .ar-notif-badge[hidden] { display: none !important; } header.topbar .top-actions #arNotificationsBtn, header.topbar .top-actions #arNotificationsBtn.pill-btn, header.topbar .top-actions #arNotificationsBtn.pill-btn:last-child, .top-actions #arNotificationsBtn, .top-actions #arNotificationsBtn.pill-btn:last-child, #arNotificationsBtn.ar-notif-btn { position: relative; display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 13px; border-radius: 999px; border: 1px solid var(--line, #dfd8ca); background: var(--panel, #fffdf8); color: var(--ink, #29291f); font-family: 'DM Sans', system-ui, -apple-system, sans-serif; font-size: 13px; font-weight: 600; line-height: 1; cursor: pointer; white-space: nowrap; flex-shrink: 0; z-index: 2; box-shadow: 0 1px 2px rgba(46, 40, 28, 0.06); transition: background 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease; } header.topbar .top-actions #arNotificationsBtn:hover, #arNotificationsBtn.ar-notif-btn:hover { background: var(--paper, #f4f0e7); border-color: var(--olive-dark, #4e573d); box-shadow: 0 3px 10px rgba(46, 40, 28, 0.12); } #arNotificationsBtn svg { width: 16px; height: 16px; flex-shrink: 0; } #arNotificationsBtn.is-floating { position: fixed !important; bottom: 18px !important; right: 18px !important; top: auto !important; left: auto !important; z-index: 9989 !important; box-shadow: 0 8px 24px rgba(41, 41, 31, 0.22) !important; } .ar-notif-summary { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; padding: 8px 12px; background: #faf7f1; border-bottom: 1px solid var(--line, #dfd8ca); } .ar-notif-stat { background: #fffdf8; border: 1px solid var(--line, #dfd8ca); border-radius: 10px; padding: 6px 8px; display: flex; flex-direction: column; gap: 1px; min-width: 0; } .ar-notif-stat-label { font-size: 10px; font-weight: 600; color: var(--muted, #777568); text-transform: uppercase; letter-spacing: 0.03em; } .ar-notif-stat-value { font-size: 14px; font-weight: 700; color: var(--ink, #29291f); line-height: 1.2; } .ar-notif-stat-sub { font-size: 10px; color: var(--muted, #777568); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .ar-notif-chip.is-status { background: #f3ede6; color: #6e4e2e; } .ar-notif-panel { top: 0; right: 0; bottom: 0; width: min(440px, 100vw); max-height: 100vh; border-radius: 16px 0 0 16px; border-right: none; } @media (max-width: 760px) { header.topbar .top-actions #arNotificationsBtn, .top-actions #arNotificationsBtn, #arNotificationsBtn.ar-notif-btn { position: fixed !important; bottom: 18px !important; right: 18px !important; top: auto !important; left: auto !important; z-index: 9989 !important; box-shadow: 0 8px 24px rgba(41, 41, 31, 0.22) !important; } .ar-notif-panel { top: auto; bottom: 0; left: 0; right: 0; width: 100vw; max-height: 85vh; border-radius: 16px 16px 0 0; border-bottom: none; } }
      .ar-notif-backdrop {
        position: fixed;
        inset: 0;
        background: rgba(41, 41, 31, 0.22);
        z-index: 9990;
      }
      .ar-notif-backdrop[hidden] { display: none !important; }
      .ar-notif-panel {
        position: fixed;
        top: 0; bottom: 0;
        right: 0;
        width: min(440px, calc(100vw - 24px));
        max-height: calc(100vh - 32px);
        display: flex;
        flex-direction: column;
        background: var(--panel, #fffdf8);
        color: var(--ink, #29291f);
        border: 1px solid var(--line, #dfd8ca);
        border-radius: 16px;
        box-shadow: 0 18px 48px rgba(46, 40, 28, 0.16);
        z-index: 9991;
        overflow: hidden;
        font-family: 'DM Sans', system-ui, -apple-system, sans-serif;
      }
      .ar-notif-panel[hidden] { display: none !important; }
      .ar-notif-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 14px 16px 10px;
        border-bottom: 1px solid var(--line, #dfd8ca);
      }
      .ar-notif-title-wrap h2 {
        margin: 0;
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.2rem;
        line-height: 1.2;
      }
      .ar-notif-subtitle {
        font-size: 11px;
        color: var(--muted, #777568);
        margin-top: 2px;
      }
      .ar-notif-header-actions {
        display: flex;
        align-items: center;
        gap: 6px;
      }
      .ar-notif-text-btn {
        background: transparent;
        border: 1px solid var(--line, #dfd8ca);
        border-radius: 999px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 600;
        color: var(--ink, #29291f);
        cursor: pointer;
      }
      .ar-notif-text-btn:hover { background: var(--paper, #f4f0e7); }
      .ar-notif-close {
        background: transparent;
        border: none;
        color: var(--muted, #777568);
        font-size: 20px;
        line-height: 1;
        padding: 2px 6px;
        cursor: pointer;
        border-radius: 8px;
      }
      .ar-notif-close:hover { background: var(--paper, #f4f0e7); color: var(--ink, #29291f); }
      .ar-notif-tabs {
        display: flex;
        gap: 4px;
        padding: 8px 12px;
        border-bottom: 1px solid var(--line, #dfd8ca);
        overflow-x: auto;
        background: var(--paper, #f4f0e7);
      }
      .ar-notif-tab {
        border: 1px solid transparent;
        background: transparent;
        color: var(--muted, #777568);
        font-size: 12px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 999px;
        cursor: pointer;
        white-space: nowrap;
      }
      .ar-notif-tab[aria-selected="true"] {
        background: var(--olive-dark, #4e573d);
        color: #fffdf8;
      }
      .ar-notif-body {
        flex: 1 1 auto;
        overflow-y: auto;
        padding: 10px 12px;
        display: flex;
        flex-direction: column;
        gap: 8px;
      }
      .ar-notif-empty {
        padding: 28px 16px;
        text-align: center;
        color: var(--muted, #777568);
        font-size: 13px;
      }
      .ar-notif-item {
        border: 1px solid var(--line, #dfd8ca);
        border-radius: 12px;
        padding: 10px 12px;
        background: #ffffff;
        display: flex;
        flex-direction: column;
        gap: 5px;
        transition: opacity 0.15s ease;
      }
      .ar-notif-item.is-read { opacity: 0.62; }
      .ar-notif-item-top {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 8px;
      }
      .ar-notif-item-title {
        font-size: 13px;
        font-weight: 600;
        line-height: 1.3;
        color: var(--ink, #29291f);
      }
      .ar-notif-chip {
        flex-shrink: 0;
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.03em;
        padding: 2px 7px;
        border-radius: 999px;
        background: var(--paper, #f4f0e7);
        color: var(--olive-dark, #4e573d);
        border: 1px solid var(--line, #dfd8ca);
      }
      .ar-notif-chip.is-match { background: #eef2e7; color: #3d4a2f; } .ar-notif-chip.is-high-match { background: #2f5b3a; color: #fffdf8; border-color: #264a2f; } .ar-notif-alerts-bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; padding: 6px 12px; background: #f4f0e7; border-bottom: 1px solid var(--line, #dfd8ca); font-size: 11px; color: var(--muted, #777568); } .ar-notif-alerts-toggle { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; color: var(--ink, #29291f); cursor: pointer; } .ar-notif-alerts-toggle input { accent-color: var(--olive-dark, #4e573d); cursor: pointer; } .ar-notif-alerts-note { font-size: 10.5px; color: var(--muted, #777568); }
      .ar-notif-chip.is-sale { background: #f8f1e6; color: #7a5c28; }
      .ar-notif-chip.is-live { background: #f6e7e4; color: #7c3f36; }
      .ar-notif-thumb { width: 48px; height: 48px; border-radius: 8px; object-fit: cover; flex-shrink: 0; border: 1px solid var(--line, #dfd8ca); background: var(--paper, #f4f0e7); } .ar-notif-item-meta {
        font-size: 12px;
        color: var(--muted, #777568);
        line-height: 1.35;
      }
      .ar-notif-item-actions {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 2px;
      }
      .ar-notif-link {
        font-size: 11px;
        font-weight: 600;
        color: var(--olive-dark, #4e573d);
        text-decoration: none;
        background: none;
        border: none;
        padding: 0;
        cursor: pointer;
      }
      .ar-notif-link:hover { text-decoration: underline; }
      .ar-notif-dismiss {
        margin-left: auto;
        background: transparent;
        border: none;
        font-size: 11px;
        color: var(--muted, #777568);
        cursor: pointer;
        padding: 2px 4px;
      }
      .ar-notif-dismiss:hover { color: var(--ink, #29291f); text-decoration: underline; }
      .ar-notif-pipeline {
        border-top: 1px solid var(--line, #dfd8ca);
        background: var(--paper, #f4f0e7);
        padding: 8px 12px;
        font-size: 11px;
        color: var(--muted, #777568);
      }
      .ar-notif-pipeline summary {
        cursor: pointer;
        font-weight: 600;
        color: var(--ink, #29291f);
        user-select: none;
      }
      .ar-notif-pipeline ul {
        margin: 6px 0 0;
        padding-left: 16px;
      }
      .ar-notif-pipeline li { margin-bottom: 4px; }
      .ar-notif-footer {
        padding: 8px 12px;
        border-top: 1px solid var(--line, #dfd8ca);
        font-size: 10.5px;
        color: var(--muted, #777568);
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .ar-notif-reset {
        background: transparent;
        border: none;
        color: var(--olive-dark, #4e573d);
        font-size: 10.5px;
        font-weight: 600;
        cursor: pointer;
        padding: 0;
        text-decoration: underline;
      }
      @media (max-width: 520px) {
        .ar-notif-panel {
          top: 8px;
          right: 8px;
          left: 8px;
          width: auto;
          max-height: calc(100vh - 16px);
        }
      }
    `;
    document.head.appendChild(style);
  }

  async function fetchJsonSafe(url, fetchErrors) {
    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) {
        fetchErrors.push(`${url} (${res.status})`);
        return null;
      }
      return await res.json();
    } catch {
      fetchErrors.push(url);
      return null;
    }
  }

  function init() {
    if (document.getElementById('arNotificationsBtn')) return;
    injectStyles();

    const state = {
      data: { matches: [], highMatches: [], finds: [], sales: [], pipeline: [], updated: null, pinterestSync: null, addressSoonCount: 0 }, prefs: readPrefs(),
      tab: 'all',
      readIds: readDismissedSet(),
      loaded: false,
    };
    if (window.AtticRadarCloudflare && typeof window.AtticRadarCloudflare.loadReadState === 'function') {
      window.AtticRadarCloudflare.loadReadState().then((ids) => {
        state.readIds = new Set(Array.isArray(ids) ? ids.map(String) : []);
        renderList();
      }).catch((error) => console.warn('Could not load shared notification state:', error));
    }
    window.addEventListener('attic-radar:shared-read-state', (event) => {
      state.readIds = new Set(Array.isArray(event.detail) ? event.detail.map(String) : []);
      renderList();
    });

    // Inject Bell button into existing .top-actions without wrapping or modifying a[href="map.html"]
    const bellBtn = document.createElement('button');
    bellBtn.id = 'arNotificationsBtn';
    bellBtn.type = 'button';
    bellBtn.className = 'pill-btn ar-notif-btn';
    bellBtn.setAttribute('aria-label', 'Notifications');
    bellBtn.setAttribute('aria-expanded', 'false');
    bellBtn.setAttribute('aria-controls', 'arNotificationsPanel');
    bellBtn.innerHTML =
      '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>' +
      '<path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>' +
      '<span>Notifications</span>' +
      '<span class="ar-notif-badge" id="arNotifBadge" hidden>0</span>';

    function mountBellButton() {
      const existing = document.querySelectorAll('#arNotificationsBtn');
      existing.forEach((button) => {
        if (button !== bellBtn) button.remove();
      });

      const host =
        document.querySelector('header.topbar .top-actions') ||
        document.querySelector('.top-actions');

      if (host) {
        bellBtn.classList.remove('is-floating');
        bellBtn.style.position = '';
        bellBtn.style.top = '';
        bellBtn.style.right = '';
        bellBtn.style.bottom = '';
        bellBtn.style.zIndex = '';
        if (bellBtn.parentNode !== host) host.appendChild(bellBtn);
      } else if (document.body && bellBtn.parentNode !== document.body) {
        bellBtn.classList.add('is-floating');
        document.body.appendChild(bellBtn);
      } else {
        bellBtn.classList.add('is-floating');
      }
    }

    mountBellButton();

    let mountTimer = null;
    if (typeof MutationObserver !== 'undefined' && document.body) {
      const mountObserver = new MutationObserver(() => {
        if (mountTimer) return;
        mountTimer = setTimeout(() => {
          mountTimer = null;
          const host =
            document.querySelector('header.topbar .top-actions') ||
            document.querySelector('.top-actions');
          const shouldMove =
            !document.body.contains(bellBtn) ||
            (host && bellBtn.parentNode !== host) ||
            (!host && bellBtn.parentNode !== document.body);
          if (shouldMove) mountBellButton();
        }, 120);
      });

      mountObserver.observe(document.body, { childList: true, subtree: true });
      window.addEventListener('pagehide', () => {
        mountObserver.disconnect();
        if (mountTimer) clearTimeout(mountTimer);
      }, { once: true });
    }

    const backdrop = document.createElement('div');
    backdrop.className = 'ar-notif-backdrop';
    backdrop.hidden = true;

    const panel = document.createElement('aside');
    panel.id = 'arNotificationsPanel';
    panel.className = 'ar-notif-panel';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', 'Attic Radar notifications');
    panel.hidden = true;
    panel.innerHTML = `
      <div class="ar-notif-header">
        <div class="ar-notif-title-wrap">
          <h2>Notifications</h2>
          <div class="ar-notif-subtitle" id="arNotifSubtitle">Loading live site data…</div>
        </div>
        <div class="ar-notif-header-actions">
          <button type="button" class="ar-notif-text-btn" id="arNotifMarkAll">Mark all read</button>
          <button type="button" class="ar-notif-close" id="arNotifClose" aria-label="Close notifications">&times;</button>
        </div>
      </div>
      <div class="ar-notif-alerts-bar" id="arNotifAlertsBar"><label class="ar-notif-alerts-toggle"><input type="checkbox" id="arNotifBrowserToggle" /><span>Enable Browser Alerts</span></label><span class="ar-notif-alerts-note" id="arNotifAlertsNote">Off by default · 80%+ matches &amp; address releases</span></div><div class="ar-notif-summary" id="arNotifSummary" aria-label="Live signal summary"></div><div class="ar-notif-tabs" role="tablist" aria-label="Notification categories">
        <button type="button" class="ar-notif-tab" role="tab" data-tab="all" aria-selected="true">All</button>
        <button type="button" class="ar-notif-tab" role="tab" data-tab="high_matches" aria-selected="false">80%+ Matches</button><button type="button" class="ar-notif-tab" role="tab" data-tab="matches" aria-selected="false">Matches</button>
        <button type="button" class="ar-notif-tab" role="tab" data-tab="finds" aria-selected="false">Finds</button>
        <button type="button" class="ar-notif-tab" role="tab" data-tab="sales" aria-selected="false">Local sales</button><button type="button" class="ar-notif-tab" role="tab" data-tab="status" aria-selected="false">Status</button>
      </div>
      <div class="ar-notif-body" id="arNotifBody"></div>
      <div class="ar-notif-pipeline" id="arNotifPipeline" hidden></div>
      <div class="ar-notif-footer">
        <span>Read state is saved locally in this browser only.</span>
        <button type="button" class="ar-notif-reset" id="arNotifReset" hidden>Show read</button>
      </div>
    `;

    document.body.appendChild(backdrop);
    document.body.appendChild(panel);

    const badgeEl = bellBtn.querySelector('#arNotifBadge');
    const bodyEl = panel.querySelector('#arNotifBody');
    const subtitleEl = panel.querySelector('#arNotifSubtitle'); const summaryEl = panel.querySelector('#arNotifSummary'); const alertsToggleEl = panel.querySelector('#arNotifBrowserToggle'); const alertsNoteEl = panel.querySelector('#arNotifAlertsNote');
    const pipelineEl = panel.querySelector('#arNotifPipeline');
    const resetEl = panel.querySelector('#arNotifReset');
    const markAllEl = panel.querySelector('#arNotifMarkAll');
    const closeEl = panel.querySelector('#arNotifClose');

    function getAllPrimaryItems() {
      return [...state.data.matches, ...state.data.finds, ...state.data.sales];
    }

    function getItemsForTab(tab) {
      if (tab === 'high_matches') return state.data.highMatches || state.data.matches.filter((m) => m.isHighMatch); if (tab === 'matches') return state.data.matches;
      if (tab === 'finds') return state.data.finds;
      if (tab === 'sales') return state.data.sales; if (tab === 'status') return state.data.pipeline.map((p) => ({ id: p.id, category: 'status', title: p.title, badge: 'Status', detail: p.detail, price: '' }));
      return getAllPrimaryItems();
    }

    function updateBadgeAndTabs() {
      const all = getAllPrimaryItems();
      const unreadAll = all.filter((item) => !state.readIds.has(item.id)).length;
      badgeEl.textContent = unreadAll > 99 ? '99+' : String(unreadAll);
      badgeEl.hidden = unreadAll === 0;
      bellBtn.setAttribute('aria-label', unreadAll > 0 ? `Notifications (${unreadAll} unread)` : 'Notifications');

      const tabCounts = {
        all: state.data.matches.length + state.data.finds.length + state.data.sales.length,
        high_matches: (state.data.highMatches || state.data.matches.filter((m) => m.isHighMatch)).length, matches: state.data.matches.length,
        finds: state.data.finds.length,
        sales: state.data.sales.length, status: state.data.pipeline.length,
      };
      const tabLabels = {
        all: 'All',
        high_matches: '80%+ Matches', matches: 'Matches',
        finds: 'Finds',
        sales: 'Local sales', status: 'Status',
      };
      panel.querySelectorAll('.ar-notif-tab').forEach((btn) => {
        const t = btn.getAttribute('data-tab');
        btn.setAttribute('aria-selected', t === state.tab ? 'true' : 'false');
        btn.textContent = state.loaded ? `${tabLabels[t]} (${tabCounts[t]})` : tabLabels[t];
      });

      const hasRead = all.some((item) => state.readIds.has(item.id));
      resetEl.hidden = !hasRead;
      subtitleEl.textContent = state.loaded
        ? `${unreadAll} unread of ${all.length} real signals`
        : 'Loading live site data…';
    }

    function focusInSearch(hint) {
      const input = document.getElementById('searchInput');
      if (!input || !hint) return false;
      input.value = hint.slice(0, 60);
      input.dispatchEvent(new Event('input', { bubbles: true }));
      closePanel();
      input.focus();
      return true;
    }

    function renderPipeline() {
      if (!state.data.pipeline.length) {
        pipelineEl.hidden = true;
        pipelineEl.innerHTML = '';
        return;
      }
      pipelineEl.hidden = false;
      const itemsHtml = state.data.pipeline
        .map((p) => `<li><strong>${escapeHtml(p.title)}:</strong> ${escapeHtml(p.detail)}</li>`)
        .join('');
      pipelineEl.innerHTML = `
        <details>
          <summary>Pipeline &amp; source alerts (${state.data.pipeline.length})</summary>
          <ul>${itemsHtml}</ul>
        </details>
      `;
    }

    function renderList() {
      updateBadgeAndTabs();
      renderPipeline(); if (summaryEl) { if (!state.loaded) { summaryEl.innerHTML = ''; } else { const syncLabel = state.data.pinterestSync ? formatSyncTimestamp(state.data.pinterestSync) : 'Not reported'; const addrSoon = state.data.addressSoonCount || 0; const salesSub = addrSoon > 0 ? `${addrSoon} address soon` : 'Within ~50 mi'; const statusCount = state.data.pipeline.length; const highCount = (state.data.highMatches || state.data.matches.filter((m) => m.isHighMatch)).length; summaryEl.innerHTML = `<div class="ar-notif-stat"><span class="ar-notif-stat-label">80%+ Matches</span><span class="ar-notif-stat-value">${highCount}</span><span class="ar-notif-stat-sub" title="${escapeHtml(syncLabel)}">Sync: ${escapeHtml(syncLabel)}</span></div><div class="ar-notif-stat"><span class="ar-notif-stat-label">Finds</span><span class="ar-notif-stat-value">${state.data.finds.length}</span><span class="ar-notif-stat-sub">${state.data.matches.length} total ≥70% matches</span></div><div class="ar-notif-stat"><span class="ar-notif-stat-label">Local events</span><span class="ar-notif-stat-value">${state.data.sales.length}</span><span class="ar-notif-stat-sub">${escapeHtml(salesSub)}</span></div><div class="ar-notif-stat"><span class="ar-notif-stat-label">Collector status</span><span class="ar-notif-stat-value">${statusCount}</span><span class="ar-notif-stat-sub">${statusCount > 0 ? 'See Status tab' : 'All feeds OK'}</span></div>`; } }

      if (!state.loaded) {
        bodyEl.innerHTML = '<div class="ar-notif-empty">Checking listings, Pinterest matches, and local sales…</div>';
        return;
      }

      const items = getItemsForTab(state.tab);
      if (!items.length) {
        if (state.tab === 'high_matches') { const syncText = state.data.pinterestSync ? ` (latest Pinterest sync: ${escapeHtml(formatSyncTimestamp(state.data.pinterestSync))})` : ''; bodyEl.innerHTML = `<div class="ar-notif-empty">No qualified ≥80% Pinterest visual matches have synced yet${syncText}. Only verified matches with no image-reuse warnings appear here.</div>`; } else { bodyEl.innerHTML = '<div class="ar-notif-empty">No matching alerts in this tab right now.</div>'; }
        return;
      }

      bodyEl.innerHTML = items.map((item) => {
        const isRead = state.readIds.has(item.id);
        const chipClass = item.category === 'matches'
          ? (item.isHighMatch ? 'is-high-match' : 'is-match')
          : (item.category === 'status' ? 'is-status' : (item.isOngoing ? 'is-live' : (item.category === 'sales' ? 'is-sale' : '')));
        const titleLine = item.price
          ? `${escapeHtml(item.title)} — ${escapeHtml(item.price)}`
          : escapeHtml(item.title);

        const actions = [];
        if (item.url) {
          actions.push(`<a class="ar-notif-link" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">Open listing</a>`);
        }
        if (item.category === 'matches' || item.category === 'finds') {
          actions.push(`<button type="button" class="ar-notif-link" data-action="filter" data-hint="${escapeHtml(item.searchHint || '')}">Compare in feed</button>`);
        }
        if (item.category === 'sales') {
          actions.push('<button type="button" class="ar-notif-link" data-action="open-map">View sale map</button>');
        }
        if (item.pinUrl) {
          actions.push(`<a class="ar-notif-link" href="${escapeHtml(item.pinUrl)}" target="_blank" rel="noopener noreferrer">Pin</a>`);
        }

        const thumb = item.image ? `<img class="ar-notif-thumb" src="${escapeHtml(item.image)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : '';
        return `
          <article class="ar-notif-item${isRead ? ' is-read' : ''}" data-notif-id="${escapeHtml(item.id)}">
            <div class="ar-notif-item-top">
              ${thumb}
              <div class="ar-notif-item-title">${titleLine}</div>
              <span class="ar-notif-chip ${chipClass}">${escapeHtml(item.badge)}</span>
            </div>
            ${item.detail ? `<div class="ar-notif-item-meta"${item.detailTitle ? ` title="${escapeHtml(item.detailTitle)}"` : ''}>${escapeHtml(item.detail)}</div>` : ''}
            <div class="ar-notif-item-actions">
              ${actions.join('')}
              <button type="button" class="ar-notif-dismiss" data-action="toggle-read" data-id="${escapeHtml(item.id)}">${isRead ? 'Mark unread' : 'Dismiss'}</button>
            </div>
          </article>
        `;
      }).join(''); bodyEl.querySelectorAll('img.ar-notif-thumb').forEach((img) => img.addEventListener('error', () => img.remove(), { once: true }));
    }

    function openPanel() {
      panel.hidden = false;
      backdrop.hidden = false; panel.classList.add('is-open'); backdrop.classList.add('is-open');
      bellBtn.setAttribute('aria-expanded', 'true');
      renderList();
      closeEl.focus();
    }

    function closePanel() {
      panel.hidden = true;
      backdrop.hidden = true; panel.classList.remove('is-open'); backdrop.classList.remove('is-open');
      bellBtn.setAttribute('aria-expanded', 'false');
    }

    bellBtn.addEventListener('click', () => {
      if (panel.hidden) openPanel();
      else closePanel();
    });
    closeEl.addEventListener('click', closePanel);
    backdrop.addEventListener('click', closePanel);

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !panel.hidden) closePanel();
    });

    panel.querySelectorAll('.ar-notif-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.tab = btn.getAttribute('data-tab') || 'all';
        renderList();
      });
    });

    markAllEl.addEventListener('click', () => {
      for (const item of getAllPrimaryItems()) state.readIds.add(item.id);
      writeDismissedSet(state.readIds);
      renderList();
    });

    resetEl.addEventListener('click', () => {
      for (const k of Array.from(state.readIds)) { if (!String(k).startsWith(NOTIFIED_PREFIX)) state.readIds.delete(k); }
      writeDismissedSet(state.readIds);
      renderList();
    });

    bodyEl.addEventListener('click', (e) => {
      const target = e.target;
      if (!(target instanceof Element)) return;
      const actionBtn = target.closest('[data-action]');
      if (!actionBtn) return;
      const action = actionBtn.getAttribute('data-action');
      if (action === 'toggle-read') {
        const id = actionBtn.getAttribute('data-id');
        if (!id) return;
        if (state.readIds.has(id)) state.readIds.delete(id);
        else state.readIds.add(id);
        writeDismissedSet(state.readIds);
        renderList();
      } else if (action === 'filter') {
        const hint = actionBtn.getAttribute('data-hint') || '';
        focusInSearch(hint);
      } else if (action === 'open-map') {
        const existingMapLink = document.querySelector('a.map-quick-link[href="map.html"]');
        if (existingMapLink) existingMapLink.click();
        else window.location.href = 'map.html';
      }
    });

    async function loadData() {
      const fetchErrors = [];
      const [listings, localSales, geocodedSales, pinterestManifest, pinterestRssCache] = await Promise.all([
        fetchJsonSafe(DATA_URLS.listings, fetchErrors),
        fetchJsonSafe(DATA_URLS.localSales, fetchErrors),
        fetchJsonSafe(DATA_URLS.geocodedSales, fetchErrors),
        fetchJsonSafe(DATA_URLS.pinterestManifest, fetchErrors),
        fetchJsonSafe(DATA_URLS.pinterestRssCache, fetchErrors),
      ]);
      state.data = buildNotifications({
        listings,
        localSales,
        geocodedSales,
        pinterestManifest,
        pinterestRssCache,
        fetchErrors,
      });
      state.loaded = true; maybeFireBrowserAlerts();
      renderList();
    }

    function syncAlertsUi() { if (!alertsToggleEl || !alertsNoteEl) return; const supported = typeof Notification !== 'undefined'; if (!supported) { alertsToggleEl.checked = false; alertsToggleEl.disabled = true; alertsNoteEl.textContent = 'Browser alerts not supported here.'; return; } const perm = Notification.permission; if (perm === 'denied') { alertsToggleEl.checked = false; state.prefs.browserAlertsEnabled = false; writePrefs(state.prefs); alertsNoteEl.textContent = 'Blocked by browser settings (denied).'; return; } alertsToggleEl.disabled = false; alertsToggleEl.checked = Boolean(state.prefs.browserAlertsEnabled && perm === 'granted'); alertsNoteEl.textContent = alertsToggleEl.checked ? 'On · 80%+ matches & address releases' : 'Off by default · 80%+ matches & address releases'; } function maybeFireBrowserAlerts() { if (!state.prefs || state.prefs.browserAlertsEnabled !== true) return; if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return; const candidates = buildBrowserAlertCandidates(state.data, state.readIds); if (!candidates.length) return; let changed = false; for (const c of candidates) { const key = `${NOTIFIED_PREFIX}${c.id}`; if (state.readIds.has(key)) continue; try { new Notification(c.title, { body: c.detail, tag: c.id }); state.readIds.add(key); changed = true; } catch {} } if (changed) writeDismissedSet(state.readIds); } if (alertsToggleEl) { alertsToggleEl.addEventListener('change', async () => { if (!alertsToggleEl.checked) { state.prefs = { browserAlertsEnabled: false }; writePrefs(state.prefs); syncAlertsUi(); return; } if (typeof Notification === 'undefined') { syncAlertsUi(); return; } let perm = Notification.permission; if (perm === 'default' && typeof Notification.requestPermission === 'function') { try { perm = await Notification.requestPermission(); } catch { perm = 'denied'; } } state.prefs = { browserAlertsEnabled: perm === 'granted' }; writePrefs(state.prefs); syncAlertsUi(); if (perm === 'granted' && state.loaded) maybeFireBrowserAlerts(); }); } syncAlertsUi(); const refreshBtn = document.getElementById('refreshBtn');
    if (refreshBtn) {
      refreshBtn.addEventListener('click', () => {
        setTimeout(() => { loadData(); }, 400);
      });
    }

    loadData();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
