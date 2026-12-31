// Shared DOM extractors for ShopGoodwill, eBay, Depop, and generic listing pages.
// Classic-script safe (no ES `export` syntax) so it works identically in:
//   - MV3 content_scripts (`js: ["extractors.js", "content.js"]`)
//   - popup.js (`chrome.scripting.executeScript({ files: ["extractors.js"] })`)
//   - Node.js tests (`import "./extractors.js"` -> reads `globalThis.AuctionRadarExtractors`)
(function (root) {
  'use strict';

  const TZ_MAP = {
    PT: 'America/Los_Angeles',
    PST: 'America/Los_Angeles',
    PDT: 'America/Los_Angeles',
    ET: 'America/New_York',
    EST: 'America/New_York',
    EDT: 'America/New_York',
    CT: 'America/Chicago',
    CST: 'America/Chicago',
    CDT: 'America/Chicago',
    MT: 'America/Denver',
    MST: 'America/Denver',
    MDT: 'America/Denver',
    UTC: 'UTC',
    GMT: 'UTC'
  };

  function isSafeHttpUrl(url) {
    if (typeof url !== 'string') return false;
    try {
      return /^https?:$/.test(new URL(url.trim()).protocol);
    } catch {
      return false;
    }
  }

  function isSafeImageUrl(url) {
    return typeof url === 'string' && /^https?:|^data:image\//i.test(url.trim());
  }

  function normalizeImageUrl(url) {
    if (typeof url !== 'string') return '';
    const cleaned = url.trim().replace(/\\/g, '/');
    return isSafeImageUrl(cleaned) ? cleaned : '';
  }

  function normalizeListingUrl(rawUrl) {
    if (!isSafeHttpUrl(rawUrl)) return null;
    const u = new URL(rawUrl.trim());
    u.hash = '';
    for (const k of [...u.searchParams.keys()]) {
      if (/^(utm_|fbclid|gclid)/i.test(k)) u.searchParams.delete(k);
    }
    return u.href;
  }

  function parseMoney(text) {
    if (text === null || text === undefined) return null;
    const t = String(text).trim();
    if (!t) return null;
    if (/^free(\s+shipping)?$/i.test(t)) return 0;
    const m = t.match(/\$\s*(\d[\d,]*(?:\.\d{1,2})?)/) || t.match(/^(\d[\d,]*(?:\.\d{1,2})?)$/);
    if (!m) return null;
    const val = Number(m[1].replace(/,/g, ''));
    return Number.isFinite(val) ? val : null;
  }

  function formatUsd(val) {
    return Number.isFinite(val) ? '$' + val.toFixed(2) : '';
  }

  function parseStamp(s) {
    if (typeof s !== 'string') return null;
    const trimmed = s.trim();
    if (!/T\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)$/i.test(trimmed)) return null;
    const t = Date.parse(trimmed);
    return Number.isFinite(t) ? t : null;
  }

  function zoneOffsetMs(t, zone) {
    const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
      timeZone: zone, hourCycle: 'h23',
      year: 'numeric', month: 'numeric', day: 'numeric',
      hour: 'numeric', minute: 'numeric', second: 'numeric'
    }).formatToParts(t).map(x => [x.type, +x.value]));
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(t / 1000) * 1000;
  }

  function wallToUtc(wall, zone) {
    if (typeof wall !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(wall.trim())) return null;
    const w = Date.parse(wall.trim() + 'Z');
    if (!Number.isFinite(w)) return null;
    try {
      const hits = [-864e5, 864e5]
        .map(d => w - zoneOffsetMs(w + d, zone))
        .filter(t => Number.isFinite(t) && t + zoneOffsetMs(t, zone) === w);
      return hits.length ? Math.min(...hits) : null;
    } catch {
      return null;
    }
  }

  // Parses e.g. "12/31/2026 05:26:00 PM PT" or "12/31/2026 5:26 PM EST"
  function parseUsZoneDate(text) {
    if (typeof text !== 'string') return null;
    const m = text.trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)\s+([A-Z]{2,3})$/i);
    if (!m) return null;
    const month = String(+m[1]).padStart(2, '0');
    const day = String(+m[2]).padStart(2, '0');
    const year = m[3];
    let hour = +m[4];
    const min = m[5];
    const sec = m[6] || '00';
    const ap = m[7].toUpperCase();
    const abbr = m[8].toUpperCase();
    const zone = TZ_MAP[abbr];
    if (!zone) return null;
    if (ap === 'PM' && hour < 12) hour += 12;
    if (ap === 'AM' && hour === 12) hour = 0;
    const wall = `${year}-${month}-${day}T${String(hour).padStart(2, '0')}:${min}:${sec}`;
    // Fixed standard/daylight abbreviations have deterministic offsets when needed,
    // while PT/ET/CT/MT use full IANA DST resolution via wallToUtc.
    return wallToUtc(wall, zone);
  }

  // Parses relative countdowns like "6d 21h", "19h 38m", "4m 12s", "1d 2h 3m 4s"
  function parseRelativeDuration(text, now) {
    if (typeof text !== 'string') return null;
    const m = text.match(/(?:(\d+)\s*d\b)?[\s,]*(?:(\d+)\s*h\b)?[\s,]*(?:(\d+)\s*m\b)?[\s,]*(?:(\d+)\s*s\b)?/i);
    if (!m || (!m[1] && !m[2] && !m[3] && !m[4])) return null;
    const ms =
      (+(m[1] || 0) * 86400 +
        +(m[2] || 0) * 3600 +
        +(m[3] || 0) * 60 +
        +(m[4] || 0)) * 1000;
    if (ms <= 0) return null;
    return Number.isFinite(now) ? now + ms : Date.now() + ms;
  }

  function formatLeft(end, now) {
    const tNow = Number.isFinite(now) ? now : Date.now();
    if (!Number.isFinite(end)) return 'Time unknown';
    const s = Math.ceil((end - tNow) / 1000);
    if (s <= 0) return 'Ended';
    const d = Math.floor(s / 86400), h = Math.floor(s / 3600) % 24, m = Math.floor(s / 60) % 60;
    return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m ${s % 60}s`;
  }

  function textOf(el) {
    return el && typeof el.textContent === 'string' ? el.textContent.trim() : '';
  }

  function metaContent(doc, property) {
    const el = doc.querySelector(`meta[property="${property}"]`);
    const content = el?.content ?? el?.getAttribute?.('content');
    return typeof content === 'string' ? content.trim() : '';
  }

  function parseJsonLd(doc) {
    const nodes = [];
    const scripts = doc.querySelectorAll?.('script[type="application/ld+json"]') || [];
    for (const s of scripts) {
      try {
        const parsed = JSON.parse(s.textContent);
        if (Array.isArray(parsed)) nodes.push(...parsed);
        else if (parsed && typeof parsed === 'object') nodes.push(parsed);
      } catch {}
    }
    return nodes;
  }

  function walkJsonLd(nodes, visitor) {
    const visit = o => {
      if (!o || typeof o !== 'object') return;
      if (Array.isArray(o)) {
        for (const item of o) visit(item);
        return;
      }
      visitor(o);
      for (const v of Object.values(o)) visit(v);
    };
    for (const n of nodes) visit(n);
  }

  function firstOffer(product) {
    if (!product?.offers) return null;
    return Array.isArray(product.offers) ? product.offers[0] : product.offers;
  }

  function firstImageFromLd(ldNode) {
    const img = ldNode?.image;
    if (typeof img === 'string') return img;
    if (Array.isArray(img) && img.length) {
      const first = img[0];
      if (typeof first === 'string') return first;
      if (first && typeof first.url === 'string') return first.url;
    }
    if (img && typeof img.url === 'string') return img.url;
    return '';
  }

  function findGenericEnd(doc, ldNodes, now) {
    // 1) <time datetime="...">
    const times = doc.querySelectorAll?.('time[datetime]') || [];
    for (const el of times) {
      const dt = el.getAttribute?.('datetime') || el.dateTime;
      const t = parseStamp(dt);
      if (t !== null) return t;
    }
    // 2) JSON-LD endDate / availabilityEnds / validThrough
    let ldEnd = null;
    walkJsonLd(ldNodes, o => {
      if (ldEnd !== null) return;
      for (const key of ['endDate', 'availabilityEnds', 'validThrough']) {
        if (o[key]) {
          const parsed = parseStamp(String(o[key]));
          if (parsed !== null) {
            ldEnd = parsed;
            return;
          }
        }
      }
    });
    if (ldEnd !== null) return ldEnd;

    // 3) Visible countdown text anywhere in body
    const bodyText = textOf(doc.body);
    if (bodyText) {
      const m = bodyText.match(/(?:time left|ends in|ending in)\s*:?\s*((?:\d+\s*[dD]\s*)?(?:\d+\s*[hH]\s*)?(?:\d+\s*[mM]\s*)?(?:\d+\s*[sS])?)/i);
      if (m && m[1] && m[1].trim()) {
        const rel = parseRelativeDuration(m[1], now);
        if (rel !== null) return rel;
      }
    }
    return null;
  }

  function extractShopGoodwill(doc, ldNodes, now) {
    const out = { site: 'shopgoodwill', title: '', price: '', shipping: '', handling: '', shippingEstimate: '', end: null, endText: '', image: '', meta: {} };

    // Title: #itemblock h1 (fallback og:title)
    out.title = textOf(doc.querySelector('#itemblock h1')) || metaContent(doc, 'og:title') || textOf(doc.querySelector('title'));

    // Price: app-bidding-control .row.mb-2 .col-4.text-right > h3 (fallback JSON-LD offers.price)
    const bidText = textOf(doc.querySelector('app-bidding-control .row.mb-2 .col-4.text-right > h3'));
    let priceVal = parseMoney(bidText);
    if (priceVal === null) {
      walkJsonLd(ldNodes, o => {
        if (priceVal !== null) return;
        if (o.offers) {
          const offer = firstOffer(o);
          const p = parseMoney(offer?.price ?? offer?.lowPrice);
          if (p !== null) priceVal = p;
        } else if (o.price !== undefined) {
          const p = parseMoney(o.price);
          if (p !== null) priceVal = p;
        }
      });
    }
    if (priceVal !== null) out.price = formatUsd(priceVal);

    // Handling, Shipping, and Ends On from info table
    let handlingVal = null;
    let baseShipVal = null;
    const rows = doc.querySelectorAll?.('app-item-info-tab table.table-borderless.table-sm tr') || [];
    for (const tr of rows) {
      const th = textOf(tr.querySelector('th'));
      const td = textOf(tr.querySelector('td'));
      if (!th) continue;
      if (/handling price/i.test(th)) {
        const v = parseMoney(td);
        if (v !== null) handlingVal = v;
      } else if (/shipping price/i.test(th)) {
        const v = parseMoney(td);
        if (v !== null) baseShipVal = v;
      } else if (/ends on/i.test(th) && td) {
        out.endText = td;
        const parsed = parseUsZoneDate(td) ?? parseStamp(td);
        if (parsed !== null) out.end = parsed;
      }
    }

    // Calculated shipping estimate after user clicks "Get Estimate"
    let estShipVal = null;
    const shipTabs = doc.querySelectorAll?.('#p-tabpanel-2, app-shipping-tab') || [];
    for (const tab of shipTabs) {
      const txt = textOf(tab);
      if (!txt) continue;
      // Match explicit dollar values inside the shipping estimate panel
      const matches = [...txt.matchAll(/\$\s*(\d[\d,]*(?:\.\d{2}))/g)];
      for (const m of matches) {
        const v = Number(m[1].replace(/,/g, ''));
        if (Number.isFinite(v) && v >= 0) {
          estShipVal = v;
          break;
        }
      }
      if (estShipVal !== null) break;
    }

    if (handlingVal !== null) out.handling = formatUsd(handlingVal);
    if (estShipVal !== null) out.shippingEstimate = formatUsd(estShipVal);

    const shipComponent = estShipVal !== null ? estShipVal : baseShipVal;
    if (shipComponent !== null && handlingVal !== null) {
      out.shipping = formatUsd(shipComponent + handlingVal);
    } else if (shipComponent !== null) {
      out.shipping = formatUsd(shipComponent);
    } else if (handlingVal !== null) {
      out.shipping = formatUsd(handlingVal);
    }

    // Fallback End Time: countdown span inside app-bidding-control
    if (out.end === null) {
      const cdText = textOf(doc.querySelector('app-bidding-control .border-top.border-bottom.py-2.medium.mb-4 span'));
      const parsed = parseRelativeDuration(cdText, now);
      if (parsed !== null) {
        out.end = parsed;
        out.endText = cdText;
      }
    }
    if (out.end === null) out.end = findGenericEnd(doc, ldNodes, now);

    // Image: gallery sr-only img (fallback og:image with backslash fix)
    const galImg = doc.querySelector('app-image-gallery div.image-gallery img.sr-only');
    const rawImg = galImg?.getAttribute?.('src') || galImg?.src || metaContent(doc, 'og:image');
    out.image = normalizeImageUrl(rawImg);

    return out;
  }

  function extractEbay(doc, ldNodes, now) {
    const out = { site: 'ebay', title: '', price: '', shipping: '', end: null, endText: '', image: '', meta: {} };

    // Title
    out.title =
      textOf(doc.querySelector('[data-testid="x-item-title"] h1.x-item-title__mainTitle > span.ux-textspans--BOLD')) ||
      textOf(doc.querySelector('h1')) ||
      metaContent(doc, 'og:title');

    // Current Bid preferred over BIN / JSON-LD
    let priceVal = parseMoney(textOf(doc.querySelector('[data-testid="x-bid-price"] [data-testid="x-price-primary"] span.x-price-primary__price')));
    if (priceVal === null) {
      priceVal = parseMoney(textOf(doc.querySelector('[data-testid="x-bin-price"] [data-testid="x-price-primary"] span.x-price-primary__price')) ||
        textOf(doc.querySelector('[data-testid="x-bin-price"]')));
    }
    if (priceVal === null) {
      walkJsonLd(ldNodes, o => {
        if (priceVal !== null) return;
        const offer = firstOffer(o);
        if (offer) {
          const p = parseMoney(offer.price ?? offer.lowPrice);
          if (p !== null) priceVal = p;
        }
      });
    }
    if (priceVal !== null) out.price = formatUsd(priceVal);

    // Shipping
    const shipText = textOf(doc.querySelector('.ux-labels-values--shipping .ux-labels-values__values-content span.ux-textspans--BOLD'));
    let shipVal = parseMoney(shipText);
    if (shipVal === null) {
      walkJsonLd(ldNodes, o => {
        if (shipVal !== null) return;
        const offer = firstOffer(o);
        const sd = offer?.shippingDetails;
        const rate = (Array.isArray(sd) ? sd[0] : sd)?.shippingRate?.value;
        if (rate !== undefined) {
          const p = parseMoney(rate);
          if (p !== null) shipVal = p;
        }
      });
    }
    if (shipVal !== null) out.shipping = formatUsd(shipVal);

    // End time
    const timerText =
      textOf(doc.querySelector('[data-testid="x-end-time"] span.ux-timer__time-left')) ||
      textOf(doc.querySelector('[data-testid="ux-timer_timer"]'));
    if (timerText) {
      out.endText = timerText;
      const rel = parseRelativeDuration(timerText, now);
      if (rel !== null) out.end = rel;
      else {
        const parsed = parseStamp(timerText);
        if (parsed !== null) out.end = parsed;
      }
    }
    if (out.end === null) out.end = findGenericEnd(doc, ldNodes, now);

    // Image
    const activeImg = doc.querySelector('.ux-image-carousel-item.active img.img-scale-down');
    let rawImg = activeImg?.getAttribute?.('src') || activeImg?.src || metaContent(doc, 'og:image');
    if (!rawImg) {
      walkJsonLd(ldNodes, o => {
        if (!rawImg) rawImg = firstImageFromLd(o);
      });
    }
    out.image = normalizeImageUrl(rawImg);

    return out;
  }

  function extractDepop(doc, ldNodes, now) {
    const out = { site: 'depop', title: '', price: '', shipping: '', end: null, endText: '', image: '', meta: {} };

    let product = null;
    walkJsonLd(ldNodes, o => {
      if (product) return;
      const t = o['@type'];
      if (t === 'Product' || (Array.isArray(t) && t.includes('Product'))) product = o;
    });

    if (product) {
      out.title = typeof product.name === 'string' ? product.name.trim() : '';
      const brand = typeof product.brand === 'string' ? product.brand : product.brand?.name;
      if (brand) out.meta.brand = String(brand).trim();
      const offer = firstOffer(product);
      if (offer) {
        const p = parseMoney(offer.price ?? offer.lowPrice);
        if (p !== null) out.price = formatUsd(p);
        if (offer.priceCurrency) out.meta.currency = String(offer.priceCurrency).trim();
        if (offer.itemCondition) out.meta.condition = String(offer.itemCondition).split('/').pop().trim();
      }
      out.image = normalizeImageUrl(firstImageFromLd(product));
    }

    // Primary attributes: Size / Condition / Brand
    const attrEls = doc.querySelectorAll?.('[data-testid="productPrimaryAttributes"] > p') || [];
    if (attrEls[0] && textOf(attrEls[0])) out.meta.size = textOf(attrEls[0]);
    if (attrEls[1] && textOf(attrEls[1])) out.meta.condition = out.meta.condition || textOf(attrEls[1]);
    if (attrEls[2] && textOf(attrEls[2])) out.meta.brand = out.meta.brand || textOf(attrEls[2]);

    if (!out.title) out.title = metaContent(doc, 'og:title') || textOf(doc.querySelector('h1'));
    if (!out.image) out.image = normalizeImageUrl(metaContent(doc, 'og:image'));
    out.end = findGenericEnd(doc, ldNodes, now);

    return out;
  }

  function extractGeneric(doc, ldNodes, now) {
    const out = { site: 'generic', title: '', price: '', shipping: '', end: null, endText: '', image: '', meta: {} };
    walkJsonLd(ldNodes, o => {
      if (!out.price && (o.price !== undefined || o.lowPrice !== undefined)) {
        const p = parseMoney(o.price ?? o.lowPrice);
        if (p !== null) out.price = formatUsd(p);
      }
      if (!out.shipping && o.shippingRate !== undefined) {
        const r = (Array.isArray(o.shippingRate) ? o.shippingRate[0] : o.shippingRate)?.value;
        const p = parseMoney(r);
        if (p !== null) out.shipping = formatUsd(p);
      }
    });
    out.title = metaContent(doc, 'og:title') || textOf(doc.querySelector('title'));
    out.image = normalizeImageUrl(metaContent(doc, 'og:image'));
    out.end = findGenericEnd(doc, ldNodes, now);
    return out;
  }

  function extractListing(doc, rawUrl, now = Date.now()) {
    const urlStr = typeof rawUrl === 'string' ? rawUrl : '';
    const ldNodes = parseJsonLd(doc);
    let host = '';
    try { host = new URL(urlStr).hostname.toLowerCase(); } catch {}

    let result;
    if (/(^|\.)shopgoodwill\.com$/.test(host)) result = extractShopGoodwill(doc, ldNodes, now);
    else if (/(^|\.)ebay\.com$/.test(host)) result = extractEbay(doc, ldNodes, now);
    else if (/(^|\.)depop\.com$/.test(host)) result = extractDepop(doc, ldNodes, now);
    else result = extractGeneric(doc, ldNodes, now);

    result.url = normalizeListingUrl(urlStr);
    const p = parseMoney(result.price);
    const s = parseMoney(result.shipping);
    result.total = p !== null && s !== null ? formatUsd(p + s) : (p !== null ? formatUsd(p) : '');
    result.category = categorizeItem(result);
    return result;
  }


  const ITEM_CATEGORIES = ['Bags', 'Purse', 'Jewelry', 'Bundles', 'Craft', 'Clothes', 'Other'];
  const CATEGORY_RULES = [
    ['Bundles', /\b(bundle|bundles|lot|lots|bulk|mystery box|wholesale|grab bag|multi-piece|set of|estate lot|reselling lot)\b/i],
    ['Purse', /\b(purse|purses|clutch|clutches|wallet|wallets|wristlet|wristlets|handbag|handbags|pocketbook|shoulder bag|baguette|daydreamer)\b/i],
    ['Bags', /\b(bag|bags|tote|totes|backpack|backpacks|duffle|duffel|satchel|crossbody|weekender|luggage|hobo|messenger)\b/i],
    ['Jewelry', /\b(ring|rings|necklace|necklaces|bracelet|bracelets|earring|earrings|brooch|pendant|locket|charm|charms|sterling|silver|gold|watch|watches|cuff|choker)\b/i],
    ['Craft', /\b(craft|crafts|fabric|yarn|beads|beadwork|sewing|embroidery|lace trim|buttons|quilt|quilting|crochet|knit|knitting|vintage fabric|supply|supplies|rhinestone trim)\b/i],
    ['Clothes', /\b(dress|dresses|skirt|skirts|jeans|denim|pants|shorts|jorts|shirt|shirts|top|tops|cami|camisole|blouse|sweater|cardigan|hoodie|jacket|coat|blazer|vest|romper|jumpsuit|boots|boot|shoes|shoe|heels|loafers|sneakers|hat|hats|scarf|belt)\b/i]
  ];

  function categorizeItem(item) {
    if (item && typeof item.category === 'string' && ITEM_CATEGORIES.includes(item.category)) {
      return item.category;
    }
    const haystack = `${item?.title || ''} ${item?.url || ''} ${item?.note || ''} ${item?.event || ''}`.replace(/[-_/]+/g, ' ');
    for (const [cat, re] of CATEGORY_RULES) {
      if (re.test(haystack)) return cat;
    }
    return 'Other';
  }

  root.AuctionRadarExtractors = {
    ITEM_CATEGORIES,
    categorizeItem,
    TZ_MAP,
    isSafeHttpUrl,
    isSafeImageUrl,
    normalizeImageUrl,
    normalizeListingUrl,
    parseMoney,
    formatUsd,
    parseStamp,
    wallToUtc,
    parseUsZoneDate,
    parseRelativeDuration,
    formatLeft,
    extractShopGoodwill,
    extractEbay,
    extractDepop,
    extractGeneric,
    extractListing
  };
})(typeof globalThis !== 'undefined' ? globalThis : this);
