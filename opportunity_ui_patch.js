/*
 * opportunity_ui_patch.js
 * Zero-dependency frontend upgrade module for rightpinkgirl1010/vint-discovery-engine.
 *
 * Enhances index.html with:
 *   - Opportunity score (0-100) computation & visual badge rendering
 *   - Negotiation tags (estate cleanout, long_listed >= 30 days, below p25 comp, etc.)
 *   - Side-by-side Pinterest comparison modal backed by dupe_matcher.py + sold_comps.py
 *   - ?embed=1 Notion compact embed mode preservation
 *   - Strict XSS HTML escaping & URL sanitization
 *   - Preservation of localStorage keys:
 *       'attic-radar-favorites'
 *       'attic-radar-feedback'
 *       'attic-radar-search-config'
 */
(function (root, factory) {
  "use strict";
  const api = factory(root);
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === "object") {
    root.AtticRadarOpportunityUI = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : typeof window !== "undefined" ? window : this, function (globalScope) {
  "use strict";

  const STORAGE_KEYS = Object.freeze({
    favorites: "attic-radar-favorites",
    feedback: "attic-radar-feedback",
    searchConfig: "attic-radar-search-config",
  });

  const STYLE_ELEMENT_ID = "attic-radar-opportunity-ui-styles";
  const MODAL_ELEMENT_ID = "attic-radar-comparison-modal";
  const LONG_LISTED_DAYS_THRESHOLD = 30;
  const MS_PER_DAY = 86400000;

  let activeEscapeHandler = null;
  let lastFocusedElement = null;

  /**
   * Escape untrusted text for safe HTML text/attribute interpolation.
   * @param {unknown} value
   * @returns {string}
   */
  function escapeHtml(value) {
    if (value === null || value === undefined) {
      return "";
    }
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;")
      .replace(/`/g, "&#96;");
  }

  /**
   * Validate and sanitize URLs to prevent javascript:/data:/vbscript: injection.
   * Allows http:, https:, and safe relative paths (/..., ./..., ../...).
   * @param {unknown} rawUrl
   * @returns {string}
   */
  function safeUrl(rawUrl) {
    if (typeof rawUrl !== "string") {
      return "";
    }
    const trimmed = rawUrl.trim();
    if (!trimmed) {
      return "";
    }
    // Strip ASCII control characters and leading whitespace tricks
    const normalized = trimmed.replace(/[\u0000-\u001F\u007F]/g, "");
    if (/^(\/|\.\/|\.\.\/)/.test(normalized) && !/^\/\//.test(normalized)) {
      return normalized;
    }
    try {
      const parsed = new URL(normalized);
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
      return "";
    } catch (_err) {
      return "";
    }
  }

  /**
   * Clamp a numeric value strictly to [min, max].
   * @param {number} value
   * @param {number} min
   * @param {number} max
   * @returns {number}
   */
  function clamp(value, min, max) {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      return min;
    }
    return Math.min(max, Math.max(min, value));
  }

  /**
   * Safely coerce a finite number from mixed input (number or numeric string like "$125.00").
   * @param {unknown} value
   * @returns {number|null}
   */
  function toNumber(value) {
    if (typeof value === "number" && Number.isFinite(value)) {
      return value;
    }
    if (typeof value === "string") {
      const cleaned = value.replace(/[$,\s]/g, "");
      if (!cleaned) {
        return null;
      }
      const parsed = Number(cleaned);
      return Number.isFinite(parsed) ? parsed : null;
    }
    return null;
  }

  /**
   * Format a numeric price safely in USD (or specified currency symbol).
   * @param {unknown} value
   * @param {string} [currency="USD"]
   * @returns {string}
   */
  function formatPrice(value, currency) {
    const num = toNumber(value);
    if (num === null) {
      return "—";
    }
    const code = typeof currency === "string" && /^[A-Z]{3}$/.test(currency) ? currency : "USD";
    try {
      return new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: code,
        maximumFractionDigits: num % 1 === 0 ? 0 : 2,
      }).format(num);
    } catch (_err) {
      return "$" + num.toFixed(num % 1 === 0 ? 0 : 2);
    }
  }

  /**
   * Detect Notion ?embed=1 mode from a query string or window.location.search.
   * @param {string} [searchString]
   * @returns {boolean}
   */
  function isEmbedMode(searchString) {
    const raw =
      typeof searchString === "string"
        ? searchString
        : globalScope && globalScope.location && typeof globalScope.location.search === "string"
          ? globalScope.location.search
          : "";
    if (!raw) {
      return false;
    }
    try {
      const params = new URLSearchParams(raw.startsWith("?") ? raw : "?" + raw);
      return params.get("embed") === "1";
    } catch (_err) {
      return /(?:^\?|&)embed=1(?:&|$)/.test(raw);
    }
  }

  /**
   * Apply embed-mode class to document.documentElement and document.body when ?embed=1 is active.
   * @param {string} [searchString]
   * @returns {boolean}
   */
  function applyEmbedMode(searchString) {
    const active = isEmbedMode(searchString);
    if (globalScope && globalScope.document) {
      const doc = globalScope.document;
      if (doc.documentElement && doc.documentElement.classList) {
        doc.documentElement.classList.toggle("attic-embed-mode", active);
      }
      if (doc.body && doc.body.classList) {
        doc.body.classList.toggle("attic-embed-mode", active);
      }
    }
    return active;
  }

  /**
   * Resolve localStorage safely without crashing in sandboxed/private iframes (e.g., Notion embed).
   * @returns {Storage|null}
   */
  function getStorage() {
    try {
      if (globalScope && globalScope.localStorage) {
        return globalScope.localStorage;
      }
    } catch (_err) {
      return null;
    }
    return null;
  }

  /**
   * Read JSON value from one of the preserved localStorage keys.
   * @param {string} key
   * @param {*} fallback
   * @returns {*}
   */
  function readStorage(key, fallback) {
    const storage = getStorage();
    if (!storage) {
      return fallback;
    }
    try {
      const raw = storage.getItem(key);
      if (raw === null || raw === undefined || raw === "") {
        return fallback;
      }
      return JSON.parse(raw);
    } catch (_err) {
      return fallback;
    }
  }

  /**
   * Write JSON value to one of the preserved localStorage keys.
   * @param {string} key
   * @param {*} value
   * @returns {boolean}
   */
  function writeStorage(key, value) {
    const storage = getStorage();
    if (!storage) {
      return false;
    }
    try {
      storage.setItem(key, JSON.stringify(value));
      return true;
    } catch (_err) {
      return false;
    }
  }

  function getFavorites() {
    const data = readStorage(STORAGE_KEYS.favorites, []);
    if (Array.isArray(data)) {
      return data;
    }
    if (data && typeof data === "object") {
      return Object.keys(data).filter(function (k) {
        return Boolean(data[k]);
      });
    }
    return [];
  }

  function isFavorite(listingId) {
    if (!listingId) {
      return false;
    }
    const id = String(listingId);
    const data = readStorage(STORAGE_KEYS.favorites, []);
    if (Array.isArray(data)) {
      return data.map(String).includes(id);
    }
    if (data && typeof data === "object") {
      return Boolean(data[id]);
    }
    return false;
  }

  function toggleFavorite(listingId) {
    if (!listingId) {
      return false;
    }
    const id = String(listingId);
    const existing = readStorage(STORAGE_KEYS.favorites, []);
    if (Array.isArray(existing)) {
      const next = existing.map(String);
      const idx = next.indexOf(id);
      let added = false;
      if (idx >= 0) {
        next.splice(idx, 1);
      } else {
        next.push(id);
        added = true;
      }
      writeStorage(STORAGE_KEYS.favorites, next);
      return added;
    }
    if (existing && typeof existing === "object") {
      const nextObj = Object.assign({}, existing);
      const added = !nextObj[id];
      if (added) {
        nextObj[id] = true;
      } else {
        delete nextObj[id];
      }
      writeStorage(STORAGE_KEYS.favorites, nextObj);
      return added;
    }
    writeStorage(STORAGE_KEYS.favorites, [id]);
    return true;
  }

  function getFeedbackMap() {
    const data = readStorage(STORAGE_KEYS.feedback, {});
    return data && typeof data === "object" && !Array.isArray(data) ? data : {};
  }

  function recordFeedback(listingId, value) {
    if (!listingId) {
      return null;
    }
    const id = String(listingId);
    const map = Object.assign({}, getFeedbackMap());
    if (value === null || value === undefined || value === "") {
      delete map[id];
    } else {
      map[id] = String(value);
    }
    writeStorage(STORAGE_KEYS.feedback, map);
    return map[id] || null;
  }

  function getSearchConfig() {
    const cfg = readStorage(STORAGE_KEYS.searchConfig, null);
    return cfg && typeof cfg === "object" && !Array.isArray(cfg) ? cfg : {};
  }

  /**
   * Normalize structured output from sold_comps.py.
   * Accepts nested listing.sold_comps / listing.comps_summary or flat fields.
   * @param {object} listing
   * @returns {object}
   */
  function normalizeSoldComps(listing) {
    const src = listing && typeof listing === "object" ? listing : {};
    const compsObj =
      (src.sold_comps && typeof src.sold_comps === "object" && !Array.isArray(src.sold_comps)
        ? src.sold_comps
        : null) ||
      (src.comps_summary && typeof src.comps_summary === "object" ? src.comps_summary : null) ||
      src;

    const p25 = toNumber(compsObj.p25 !== undefined ? compsObj.p25 : compsObj.p25_price);
    const p50 = toNumber(
      compsObj.p50 !== undefined
        ? compsObj.p50
        : compsObj.median !== undefined
          ? compsObj.median
          : compsObj.median_price
    );
    const p75 = toNumber(compsObj.p75 !== undefined ? compsObj.p75 : compsObj.p75_price);
    const sampleSize = toNumber(
      compsObj.sample_size !== undefined
        ? compsObj.sample_size
        : compsObj.count !== undefined
          ? compsObj.count
          : compsObj.n
    );
    const price = toNumber(src.price !== undefined ? src.price : src.list_price);
    const belowP25Flag = Boolean(
      compsObj.below_p25 ||
        compsObj.below_p25_comp ||
        src.below_p25 ||
        src.below_p25_comp ||
        (price !== null && p25 !== null && p25 > 0 && price <= p25)
    );
    const discountVsMedianPct =
      compsObj.discount_pct_vs_median !== undefined
        ? toNumber(compsObj.discount_pct_vs_median)
        : price !== null && p50 !== null && p50 > 0
          ? Math.round(((p50 - price) / p50) * 100)
          : null;

    const compsList = Array.isArray(compsObj.comps)
      ? compsObj.comps
      : Array.isArray(src.sold_comps)
        ? src.sold_comps
        : [];

    return {
      p25: p25,
      p50: p50,
      p75: p75,
      sampleSize: sampleSize !== null ? Math.max(0, Math.round(sampleSize)) : compsList.length,
      currency: compsObj.currency || src.currency || "USD",
      belowP25: belowP25Flag,
      discountVsMedianPct: discountVsMedianPct,
      comps: compsList.slice(0, 6),
    };
  }

  /**
   * Normalize structured output from listing_signals.py.
   * @param {object} listing
   * @param {number} [nowMs]
   * @returns {object}
   */
  function normalizeListingSignals(listing, nowMs) {
    const src = listing && typeof listing === "object" ? listing : {};
    const sigObj =
      (src.listing_signals && typeof src.listing_signals === "object"
        ? src.listing_signals
        : null) ||
      (src.signals_data && typeof src.signals_data === "object" ? src.signals_data : null) ||
      {};

    const rawTags = [];
    const candidateArrays = [
      sigObj.tags,
      sigObj.signal_tags,
      sigObj.signals,
      src.signal_tags,
      src.negotiation_tags,
      src.signals,
    ];
    candidateArrays.forEach(function (arr) {
      if (Array.isArray(arr)) {
        arr.forEach(function (item) {
          if (typeof item === "string") {
            rawTags.push(item.toLowerCase().trim());
          } else if (item && typeof item === "object" && (item.id || item.tag || item.name || item.code)) {
            rawTags.push(String(item.id || item.tag || item.name || item.code).toLowerCase().trim());
          }
        });
      }
    });

    const haystack = [src.title, src.description, sigObj.matched_text]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();

    // Days listed calculation
    let daysListed = toNumber(
      sigObj.days_listed !== undefined
        ? sigObj.days_listed
        : sigObj.listed_days !== undefined
          ? sigObj.listed_days
          : sigObj.age_days !== undefined
            ? sigObj.age_days
            : src.days_listed !== undefined
              ? src.days_listed
              : src.listed_days
    );
    if (daysListed === null && (src.listed_at || sigObj.listed_at || src.created_at)) {
      const parsedDate = Date.parse(src.listed_at || sigObj.listed_at || src.created_at);
      if (Number.isFinite(parsedDate)) {
        const refNow = typeof nowMs === "number" && Number.isFinite(nowMs) ? nowMs : Date.now();
        daysListed = Math.max(0, Math.floor((refNow - parsedDate) / MS_PER_DAY));
      }
    }

    const estateCleanout = Boolean(
      sigObj.estate_cleanout ||
        sigObj.is_estate_cleanout ||
        src.estate_cleanout ||
        rawTags.some(function (t) {
          return t === "estate_cleanout" || t === "estate cleanout" || t.includes("estate");
        }) ||
        /\bestate\s+(clean[\s-]?out|sale|liquidation|clear[\s-]?out)\b/.test(haystack)
    );

    const longListed = Boolean(
      sigObj.long_listed ||
        sigObj.is_long_listed ||
        src.long_listed ||
        rawTags.some(function (t) {
          return t === "long_listed" || t === "long-listed" || t === "stale_listing";
        }) ||
        (daysListed !== null && daysListed >= LONG_LISTED_DAYS_THRESHOLD)
    );

    const priceDrop = Boolean(
      sigObj.price_drop ||
        sigObj.has_price_drop ||
        src.price_drop ||
        rawTags.includes("price_drop") ||
        rawTags.includes("price drop")
    );

    const negotiable = Boolean(
      sigObj.negotiable ||
        sigObj.open_to_offers ||
        src.negotiable ||
        rawTags.includes("negotiable") ||
        rawTags.includes("obo") ||
        /\b(obo|or best offer|open to offers|make an offer)\b/.test(haystack)
    );

    const movingSale = Boolean(
      sigObj.moving_sale ||
        src.moving_sale ||
        rawTags.includes("moving_sale") ||
        /\bmoving\s+sale\b|\bmust\s+sell\b/.test(haystack)
    );

    return {
      estateCleanout: estateCleanout,
      longListed: longListed,
      daysListed: daysListed !== null ? Math.max(0, Math.floor(daysListed)) : null,
      priceDrop: priceDrop,
      negotiable: negotiable,
      movingSale: movingSale,
      rawTags: rawTags,
    };
  }

  /**
   * Normalize structured output from dupe_matcher.py.
   * @param {object} listing
   * @param {object} [explicitMatch]
   * @returns {object|null}
   */
  function normalizeDupeMatch(listing, explicitMatch) {
    const src = listing && typeof listing === "object" ? listing : {};
    let candidate = explicitMatch && typeof explicitMatch === "object" ? explicitMatch : null;
    if (!candidate) {
      if (src.dupe_match && typeof src.dupe_match === "object") {
        candidate = src.dupe_match;
      } else if (src.pinterest_match && typeof src.pinterest_match === "object") {
        candidate = src.pinterest_match;
      } else if (Array.isArray(src.dupe_matches) && src.dupe_matches.length > 0) {
        candidate = src.dupe_matches[0];
      } else if (Array.isArray(src.matches) && src.matches.length > 0) {
        candidate = src.matches[0];
      }
    }
    if (!candidate || typeof candidate !== "object") {
      return null;
    }

    const rawScore = toNumber(
      candidate.match_score !== undefined
        ? candidate.match_score
        : candidate.similarity !== undefined
          ? candidate.similarity
          : candidate.score
    );
    let scorePct = null;
    if (rawScore !== null) {
      scorePct = rawScore <= 1 && rawScore >= 0 ? Math.round(rawScore * 100) : Math.round(rawScore);
      scorePct = clamp(scorePct, 0, 100);
    }

    const reasons = Array.isArray(candidate.match_reasons)
      ? candidate.match_reasons.filter(Boolean).map(String)
      : Array.isArray(candidate.reasons)
        ? candidate.reasons.filter(Boolean).map(String)
        : candidate.reason
          ? [String(candidate.reason)]
          : [];

    const styleTags = Array.isArray(candidate.style_tags)
      ? candidate.style_tags.filter(Boolean).map(String)
      : [];

    return {
      title: String(candidate.pinterest_title || candidate.title || "Pinterest Reference"),
      imageUrl: safeUrl(
        candidate.pinterest_image_url || candidate.image_url || candidate.thumbnail_url || ""
      ),
      pinUrl: safeUrl(candidate.pinterest_url || candidate.pin_url || candidate.url || ""),
      boardName: String(candidate.board_name || candidate.board || ""),
      estRetailPrice: toNumber(candidate.est_retail_price !== undefined ? candidate.est_retail_price : candidate.retail_price),
      scorePct: scorePct,
      tier: String(candidate.dupe_tier || candidate.tier || ""),
      styleTags: styleTags.slice(0, 6),
      reasons: reasons.slice(0, 5),
    };
  }

  /**
   * Extract normalized negotiation tags from listing_signals.py and sold_comps.py outputs.
   * @param {object} listing
   * @param {object} [options]
   * @returns {Array<{id: string, label: string, tone: string, tooltip: string}>}
   */
  function extractNegotiationTags(listing, options) {
    const opts = options && typeof options === "object" ? options : {};
    const signals = normalizeListingSignals(listing, opts.nowMs);
    const comps = normalizeSoldComps(listing);
    const tags = [];
    const seen = new Set();

    function pushTag(id, label, tone, tooltip) {
      if (!seen.has(id)) {
        seen.add(id);
        tags.push({ id: id, label: label, tone: tone, tooltip: tooltip });
      }
    }

    if (signals.estateCleanout) {
      pushTag(
        "estate_cleanout",
        "Estate cleanout",
        "urgent",
        "Seller signal indicates an estate cleanout or liquidation—higher negotiation flexibility."
      );
    }

    if (signals.longListed) {
      const label =
        signals.daysListed !== null && signals.daysListed >= LONG_LISTED_DAYS_THRESHOLD
          ? "Long-listed (" + signals.daysListed + "d)"
          : "Long-listed 30d+";
      pushTag(
        "long_listed",
        label,
        "leverage",
        "Listed for at least 30 days; sellers are often more receptive to reasonable offers."
      );
    }

    if (comps.belowP25) {
      const extra =
        comps.discountVsMedianPct !== null && comps.discountVsMedianPct > 0
          ? " (" + comps.discountVsMedianPct + "% below median)"
          : "";
      pushTag(
        "below_p25_comp",
        "Below P25 comp",
        "value",
        "Ask price is at or below the 25th percentile of sold comps" + extra + "."
      );
    }

    if (signals.priceDrop) {
      pushTag("price_drop", "Price drop", "leverage", "Listing price has been reduced.");
    }

    if (signals.movingSale) {
      pushTag("moving_sale", "Moving sale", "urgent", "Seller mentions a moving sale or deadline.");
    }

    if (signals.negotiable) {
      pushTag("negotiable", "Open to offers", "neutral", "Listing invites negotiation or OBO.");
    }

    return tags;
  }

  /**
   * Compute a normalized 0-100 opportunity score combining sold_comps, listing_signals, and dupe_matcher.
   * @param {object} listing
   * @param {object} [options]
   * @returns {{score: number, tier: string, tierClass: string, breakdown: object, reasons: string[]}}
   */
  function computeOpportunityScore(listing, options) {
    const src = listing && typeof listing === "object" ? listing : {};
    const opts = options && typeof options === "object" ? options : {};
    const comps = normalizeSoldComps(src);
    const signals = normalizeListingSignals(src, opts.nowMs);
    const dupe = normalizeDupeMatch(src, opts.dupeMatch);
    const price = toNumber(src.price !== undefined ? src.price : src.list_price);
    const reasons = [];

    // 1. Price vs. Sold Comps (0-45 pts)
    let priceVsComps = 0;
    if (comps.belowP25) {
      priceVsComps = 40;
      if (comps.discountVsMedianPct !== null && comps.discountVsMedianPct >= 35) {
        priceVsComps = 45;
      } else if (comps.discountVsMedianPct !== null && comps.discountVsMedianPct >= 20) {
        priceVsComps = 43;
      }
      reasons.push("Priced at or below P25 sold comp");
    } else if (price !== null && comps.p50 !== null && comps.p50 > 0) {
      if (price <= comps.p50) {
        const ratio = (comps.p50 - price) / comps.p50;
        priceVsComps = Math.round(24 + clamp(ratio * 40, 0, 14));
        reasons.push("Priced below median sold comp");
      } else if (comps.p75 !== null && price <= comps.p75) {
        priceVsComps = 14;
      } else {
        priceVsComps = 6;
      }
    }

    // 2. Negotiation Signals (0-30 pts)
    let negotiationSignals = 0;
    if (signals.estateCleanout) {
      negotiationSignals += 12;
      reasons.push("Estate cleanout signal");
    }
    if (signals.longListed) {
      const daysBonus =
        signals.daysListed !== null && signals.daysListed >= 60
          ? 12
          : signals.daysListed !== null && signals.daysListed >= 45
            ? 11
            : 10;
      negotiationSignals += daysBonus;
      reasons.push(
        signals.daysListed !== null
          ? "Listed " + signals.daysListed + " days (>= 30)"
          : "Long-listed >= 30 days"
      );
    }
    if (signals.priceDrop) {
      negotiationSignals += 5;
      reasons.push("Recent price drop");
    }
    if (signals.movingSale) {
      negotiationSignals += 4;
      reasons.push("Moving sale urgency");
    }
    if (signals.negotiable) {
      negotiationSignals += 3;
    }
    negotiationSignals = clamp(negotiationSignals, 0, 30);

    // 3. Pinterest Dupe Match (0-25 pts)
    let dupeScore = 0;
    if (dupe && dupe.scorePct !== null) {
      dupeScore = Math.round((dupe.scorePct / 100) * 25);
      if (dupe.scorePct >= 75) {
        reasons.push("High Pinterest dupe match (" + dupe.scorePct + "%)");
      }
    }

    const computedTotal = clamp(Math.round(priceVsComps + negotiationSignals + dupeScore), 0, 100);
    const hasExplicitInputs =
      priceVsComps > 0 || negotiationSignals > 0 || dupeScore > 0;
    const precomputed = toNumber(src.opportunity_score);
    const finalScore =
      precomputed !== null && !hasExplicitInputs
        ? clamp(Math.round(precomputed), 0, 100)
        : computedTotal;

    let tier = "Watchlist";
    let tierClass = "opp-tier-watch";
    if (finalScore >= 80) {
      tier = "Hot Find";
      tierClass = "opp-tier-hot";
    } else if (finalScore >= 60) {
      tier = "Strong Value";
      tierClass = "opp-tier-strong";
    } else if (finalScore >= 40) {
      tier = "Solid Lead";
      tierClass = "opp-tier-solid";
    }

    return {
      score: finalScore,
      tier: tier,
      tierClass: tierClass,
      breakdown: {
        priceVsComps: priceVsComps,
        negotiationSignals: negotiationSignals,
        dupeMatch: dupeScore,
      },
      reasons: reasons,
    };
  }

  /**
   * Render XSS-safe HTML for the 0-100 opportunity score badge.
   * @param {object} scoreResult
   * @returns {string}
   */
  function renderScoreBadge(scoreResult) {
    const res = scoreResult && typeof scoreResult === "object" ? scoreResult : computeOpportunityScore({});
    const score = clamp(Math.round(toNumber(res.score) || 0), 0, 100);
    const tier = escapeHtml(res.tier || "Watchlist");
    const tierClass = /^(opp-tier-hot|opp-tier-strong|opp-tier-solid|opp-tier-watch)$/.test(res.tierClass)
      ? res.tierClass
      : "opp-tier-watch";

    return (
      '<div class="attic-opp-badge ' +
      tierClass +
      '" role="status" aria-label="Opportunity score ' +
      score +
      ' out of 100, ' +
      tier +
      '">' +
      '<span class="attic-opp-score">' +
      score +
      '<small>/100</small></span>' +
      '<span class="attic-opp-meta">' +
      '<span class="attic-opp-tier">' +
      tier +
      "</span>" +
      '<span class="attic-opp-bar" aria-hidden="true">' +
      '<span class="attic-opp-bar-fill" style="width:' +
      score +
      '%"></span>' +
      "</span>" +
      "</span>" +
      "</div>"
    );
  }

  /**
   * Render XSS-safe HTML pills for negotiation tags.
   * @param {Array<object>} tags
   * @returns {string}
   */
  function renderNegotiationTags(tags) {
    if (!Array.isArray(tags) || tags.length === 0) {
      return "";
    }
    const items = tags
      .map(function (tag) {
        if (!tag || typeof tag !== "object") {
          return "";
        }
        const tone = /^(urgent|leverage|value|neutral)$/.test(tag.tone) ? tag.tone : "neutral";
        const label = escapeHtml(tag.label || "");
        const tooltip = escapeHtml(tag.tooltip || tag.label || "");
        const idAttr = escapeHtml(tag.id || "");
        if (!label) {
          return "";
        }
        return (
          '<span class="attic-neg-tag attic-neg-' +
          tone +
          '" data-tag-id="' +
          idAttr +
          '" title="' +
          tooltip +
          '">' +
          label +
          "</span>"
        );
      })
      .filter(Boolean);

    if (items.length === 0) {
      return "";
    }
    return '<div class="attic-neg-tags" role="list" aria-label="Negotiation signals">' + items.join("") + "</div>";
  }

  /**
   * Build accessible side-by-side Pinterest comparison modal HTML.
   * @param {object} listing
   * @param {object} [dupeMatch]
   * @param {object} [options]
   * @returns {string}
   */
  function buildComparisonModalMarkup(listing, dupeMatch, options) {
    const src = listing && typeof listing === "object" ? listing : {};
    const opts = options && typeof options === "object" ? options : {};
    const scoreResult = computeOpportunityScore(src, { dupeMatch: dupeMatch, nowMs: opts.nowMs });
    const tags = extractNegotiationTags(src, { nowMs: opts.nowMs });
    const comps = normalizeSoldComps(src);
    const dupe = normalizeDupeMatch(src, dupeMatch);
    const embedActive = opts.embed !== undefined ? Boolean(opts.embed) : isEmbedMode();

    const listingId = escapeHtml(src.id || "");
    const listingTitle = escapeHtml(src.title || "Untitled vintage listing");
    const listingPrice = escapeHtml(formatPrice(src.price !== undefined ? src.price : src.list_price, comps.currency));
    const listingImg = safeUrl(src.image_url || src.image || src.thumbnail_url || "");
    const listingUrl = safeUrl(src.url || src.listing_url || "");
    const listingSource = escapeHtml(src.source || src.marketplace || "Listing");
    const fav = isFavorite(src.id);

    const listingImageHtml = listingImg
      ? '<img src="' + escapeHtml(listingImg) + '" alt="' + listingTitle + '" loading="lazy" />'
      : '<div class="attic-compare-placeholder">No listing image</div>';

    const listingLinkHtml = listingUrl
      ? '<a class="attic-compare-link" href="' +
        escapeHtml(listingUrl) +
        '" target="_blank" rel="noopener noreferrer">View original listing</a>'
      : "";

    let pinColumnHtml;
    if (dupe) {
      const pinTitle = escapeHtml(dupe.title);
      const pinBoard = dupe.boardName ? '<div class="attic-compare-sub">Board: ' + escapeHtml(dupe.boardName) + "</div>" : "";
      const pinScore =
        dupe.scorePct !== null
          ? '<span class="attic-pin-match-pill">' + dupe.scorePct + "% match</span>"
          : "";
      const pinRetail =
        dupe.estRetailPrice !== null
          ? '<div class="attic-compare-sub">Est. retail: ' + escapeHtml(formatPrice(dupe.estRetailPrice, comps.currency)) + "</div>"
          : "";
      const pinImageHtml = dupe.imageUrl
        ? '<img src="' + escapeHtml(dupe.imageUrl) + '" alt="' + pinTitle + '" loading="lazy" />'
        : '<div class="attic-compare-placeholder">No reference image</div>';
      const pinReasonsHtml =
        dupe.reasons.length > 0
          ? '<ul class="attic-pin-reasons">' +
            dupe.reasons
              .map(function (r) {
                return "<li>" + escapeHtml(r) + "</li>";
              })
              .join("") +
            "</ul>"
          : "";
      const pinTagsHtml =
        dupe.styleTags.length > 0
          ? '<div class="attic-pin-style-tags">' +
            dupe.styleTags
              .map(function (t) {
                return '<span class="attic-style-chip">' + escapeHtml(t) + "</span>";
              })
              .join("") +
            "</div>"
          : "";
      const pinLinkHtml = dupe.pinUrl
        ? '<a class="attic-compare-link" href="' +
          escapeHtml(dupe.pinUrl) +
          '" target="_blank" rel="noopener noreferrer">Open Pinterest reference</a>'
        : "";

      pinColumnHtml =
        '<div class="attic-compare-pane">' +
        '<div class="attic-compare-pane-head"><span>Pinterest Inspiration</span>' +
        pinScore +
        "</div>" +
        '<div class="attic-compare-media">' +
        pinImageHtml +
        "</div>" +
        '<h3 class="attic-compare-item-title">' +
        pinTitle +
        "</h3>" +
        pinBoard +
        pinRetail +
        pinTagsHtml +
        pinReasonsHtml +
        pinLinkHtml +
        "</div>";
    } else {
      pinColumnHtml =
        '<div class="attic-compare-pane attic-compare-empty">' +
        '<div class="attic-compare-pane-head"><span>Pinterest Inspiration</span></div>' +
        '<div class="attic-compare-placeholder">No Pinterest dupe match attached to this listing yet.</div>' +
        "</div>";
    }

    const compsStripHtml =
      '<div class="attic-comps-strip" aria-label="Sold comparables summary">' +
      '<div class="attic-comp-stat"><span>P25</span><strong>' +
      escapeHtml(formatPrice(comps.p25, comps.currency)) +
      "</strong></div>" +
      '<div class="attic-comp-stat"><span>Median (P50)</span><strong>' +
      escapeHtml(formatPrice(comps.p50, comps.currency)) +
      "</strong></div>" +
      '<div class="attic-comp-stat"><span>P75</span><strong>' +
      escapeHtml(formatPrice(comps.p75, comps.currency)) +
      "</strong></div>" +
      '<div class="attic-comp-stat"><span>Comps</span><strong>' +
      escapeHtml(String(comps.sampleSize)) +
      "</strong></div>" +
      "</div>";

    return (
      '<div class="attic-compare-backdrop' +
      (embedActive ? " attic-embed-mode" : "") +
      '" data-attic-modal-backdrop="true">' +
      '<div class="attic-compare-dialog" role="dialog" aria-modal="true" aria-labelledby="attic-compare-heading">' +
      '<div class="attic-compare-header">' +
      '<div>' +
      '<h2 id="attic-compare-heading">Side-by-Side Comparison</h2>' +
      renderScoreBadge(scoreResult) +
      "</div>" +
      '<button type="button" class="attic-compare-close" data-attic-close="true" aria-label="Close comparison modal">&times;</button>' +
      "</div>" +
      '<div class="attic-compare-grid">' +
      '<div class="attic-compare-pane">' +
      '<div class="attic-compare-pane-head"><span>' +
      listingSource +
      '</span><span class="attic-compare-price">' +
      listingPrice +
      "</span></div>" +
      '<div class="attic-compare-media">' +
      listingImageHtml +
      "</div>" +
      '<h3 class="attic-compare-item-title">' +
      listingTitle +
      "</h3>" +
      renderNegotiationTags(tags) +
      '<div class="attic-compare-actions">' +
      '<button type="button" class="attic-fav-btn' +
      (fav ? " is-active" : "") +
      '" data-attic-fav-id="' +
      listingId +
      '" aria-pressed="' +
      (fav ? "true" : "false") +
      '">' +
      (fav ? "Saved" : "Save favorite") +
      "</button>" +
      listingLinkHtml +
      "</div>" +
      "</div>" +
      pinColumnHtml +
      "</div>" +
      compsStripHtml +
      '<div class="attic-compare-breakdown">' +
      "<span>Price vs. Comps: <strong>" +
      scoreResult.breakdown.priceVsComps +
      "/45</strong></span>" +
      "<span>Negotiation: <strong>" +
      scoreResult.breakdown.negotiationSignals +
      "/30</strong></span>" +
      "<span>Dupe Match: <strong>" +
      scoreResult.breakdown.dupeMatch +
      "/25</strong></span>" +
      "</div>" +
      "</div>" +
      "</div>"
    );
  }

  /**
   * Inject minimal, scoped CSS once (idempotent).
   */
  function injectStyles() {
    if (!globalScope || !globalScope.document || !globalScope.document.head) {
      return;
    }
    const doc = globalScope.document;
    if (doc.getElementById(STYLE_ELEMENT_ID)) {
      return;
    }
    const style = doc.createElement("style");
    style.id = STYLE_ELEMENT_ID;
    style.textContent = [
      ".attic-opp-badge{display:inline-flex;align-items:center;gap:8px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid transparent;background:#f4f4f5;color:#18181b;}",
      ".attic-opp-score{font-size:14px;font-variant-numeric:tabular-nums;}",
      ".attic-opp-score small{font-size:10px;opacity:.7;margin-left:1px;}",
      ".attic-opp-meta{display:flex;flex-direction:column;gap:2px;min-width:68px;}",
      ".attic-opp-tier{font-size:10px;line-height:1.1;text-transform:uppercase;letter-spacing:.03em;}",
      ".attic-opp-bar{display:block;height:4px;border-radius:999px;background:rgba(0,0,0,.1);overflow:hidden;}",
      ".attic-opp-bar-fill{display:block;height:100%;background:currentColor;}",
      ".opp-tier-hot{background:#ecfdf5;color:#065f46;border-color:#a7f3d0;}",
      ".opp-tier-strong{background:#eff6ff;color:#1e40af;border-color:#bfdbfe;}",
      ".opp-tier-solid{background:#fefce8;color:#854d0e;border-color:#fef08a;}",
      ".opp-tier-watch{background:#f4f4f5;color:#52525b;border-color:#e4e4e7;}",
      ".attic-neg-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;}",
      ".attic-neg-tag{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;border:1px solid transparent;}",
      ".attic-neg-urgent{background:#fff1f2;color:#9f1239;border-color:#fecdd3;}",
      ".attic-neg-leverage{background:#fffbeb;color:#92400e;border-color:#fde68a;}",
      ".attic-neg-value{background:#ecfdf5;color:#065f46;border-color:#a7f3d0;}",
      ".attic-neg-neutral{background:#f4f4f5;color:#3f3f46;border-color:#e4e4e7;}",
      ".attic-compare-backdrop{position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.58);display:flex;align-items:center;justify-content:center;padding:16px;}",
      ".attic-compare-dialog{width:100%;max-width:860px;max-height:92vh;overflow-y:auto;background:#ffffff;color:#18181b;border-radius:14px;box-shadow:0 20px 50px rgba(0,0,0,.22);padding:18px;font-family:system-ui,-apple-system,sans-serif;}",
      ".attic-compare-header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px;}",
      ".attic-compare-header h2{margin:0 0 6px;font-size:18px;}",
      ".attic-compare-close{border:none;background:#f4f4f5;color:#18181b;width:32px;height:32px;border-radius:8px;font-size:20px;line-height:1;cursor:pointer;}",
      ".attic-compare-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;}",
      ".attic-compare-pane{border:1px solid #e4e4e7;border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:8px;background:#fafafa;}",
      ".attic-compare-pane-head{display:flex;justify-content:space-between;align-items:center;font-size:12px;font-weight:600;color:#52525b;}",
      ".attic-compare-price{font-size:14px;color:#18181b;font-weight:700;}",
      ".attic-compare-media{aspect-ratio:4/3;border-radius:8px;overflow:hidden;background:#e4e4e7;display:flex;align-items:center;justify-content:center;}",
      ".attic-compare-media img{width:100%;height:100%;object-fit:cover;}",
      ".attic-compare-placeholder{font-size:12px;color:#71717a;text-align:center;padding:16px;}",
      ".attic-compare-item-title{margin:0;font-size:15px;line-height:1.35;}",
      ".attic-compare-sub{font-size:12px;color:#52525b;}",
      ".attic-pin-match-pill{background:#fdf2f8;color:#9d174d;border:1px solid #fbcfe8;border-radius:999px;padding:2px 8px;font-size:11px;}",
      ".attic-pin-style-tags{display:flex;flex-wrap:wrap;gap:4px;}",
      ".attic-style-chip{font-size:11px;padding:2px 6px;border-radius:6px;background:#e4e4e7;color:#27272a;}",
      ".attic-pin-reasons{margin:0;padding-left:18px;font-size:12px;color:#3f3f46;}",
      ".attic-compare-actions{display:flex;align-items:center;gap:10px;margin-top:auto;}",
      ".attic-fav-btn{border:1px solid #d4d4d8;background:#ffffff;color:#18181b;border-radius:8px;padding:6px 12px;font-size:12px;font-weight:600;cursor:pointer;}",
      ".attic-fav-btn.is-active{background:#fce7f3;border-color:#f9a8d4;color:#9d174d;}",
      ".attic-compare-link{font-size:12px;color:#1d4ed8;text-decoration:none;font-weight:600;}",
      ".attic-comps-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:14px;padding:10px;border-radius:10px;background:#f4f4f5;}",
      ".attic-comp-stat{display:flex;flex-direction:column;font-size:11px;color:#52525b;}",
      ".attic-comp-stat strong{font-size:14px;color:#18181b;}",
      ".attic-compare-breakdown{display:flex;flex-wrap:wrap;gap:14px;margin-top:10px;font-size:12px;color:#52525b;}",
      ".attic-embed-mode .attic-non-embed{display:none!important;}",
      ".attic-embed-mode .attic-compare-dialog{padding:12px;max-width:760px;}",
    ].join("\n");
    doc.head.appendChild(style);
  }

  /**
   * Close and remove the side-by-side comparison modal if open.
   */
  function closeComparisonModal() {
    if (!globalScope || !globalScope.document) {
      return;
    }
    const doc = globalScope.document;
    const existing = doc.getElementById(MODAL_ELEMENT_ID);
    if (existing && existing.parentNode) {
      existing.parentNode.removeChild(existing);
    }
    if (activeEscapeHandler) {
      doc.removeEventListener("keydown", activeEscapeHandler);
      activeEscapeHandler = null;
    }
    if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
      try {
        lastFocusedElement.focus();
      } catch (_err) {
        /* ignore focus restoration error */
      }
      lastFocusedElement = null;
    }
  }

  /**
   * Mount and open the accessible side-by-side Pinterest comparison modal.
   * @param {object} listing
   * @param {object} [dupeMatch]
   * @param {object} [options]
   */
  function openComparisonModal(listing, dupeMatch, options) {
    if (!globalScope || !globalScope.document || !globalScope.document.body) {
      return null;
    }
    injectStyles();
    closeComparisonModal();
    const doc = globalScope.document;
    lastFocusedElement = doc.activeElement || null;

    const wrapper = doc.createElement("div");
    wrapper.id = MODAL_ELEMENT_ID;
    wrapper.innerHTML = buildComparisonModalMarkup(listing, dupeMatch, options);
    doc.body.appendChild(wrapper);

    wrapper.addEventListener("click", function (event) {
      const target = event.target;
      if (!target) {
        return;
      }
      if (target.getAttribute && target.getAttribute("data-attic-modal-backdrop") === "true") {
        closeComparisonModal();
        return;
      }
      if (target.closest && target.closest('[data-attic-close="true"]')) {
        closeComparisonModal();
        return;
      }
      const favBtn = target.closest ? target.closest("[data-attic-fav-id]") : null;
      if (favBtn) {
        const id = favBtn.getAttribute("data-attic-fav-id");
        const added = toggleFavorite(id);
        favBtn.classList.toggle("is-active", added);
        favBtn.setAttribute("aria-pressed", added ? "true" : "false");
        favBtn.textContent = added ? "Saved" : "Save favorite";
      }
    });

    activeEscapeHandler = function (event) {
      if (event.key === "Escape") {
        closeComparisonModal();
      }
    };
    doc.addEventListener("keydown", activeEscapeHandler);

    const closeBtn = wrapper.querySelector('[data-attic-close="true"]');
    if (closeBtn && typeof closeBtn.focus === "function") {
      closeBtn.focus();
    }
    return wrapper;
  }

  /**
   * Non-destructively enhance an existing listing card DOM element with badge, tags, and compare button.
   * @param {HTMLElement} cardEl
   * @param {object} listing
   * @param {object} [options]
   * @returns {object|null}
   */
  function enhanceCard(cardEl, listing, options) {
    if (!cardEl || !listing || !globalScope || !globalScope.document) {
      return null;
    }
    if (cardEl.getAttribute && cardEl.getAttribute("data-opp-enhanced") === "true") {
      return null;
    }
    const doc = globalScope.document;
    const scoreResult = computeOpportunityScore(listing, options);
    const tags = extractNegotiationTags(listing, options);

    const slot = doc.createElement("div");
    slot.className = "attic-opportunity-slot";
    slot.innerHTML = renderScoreBadge(scoreResult) + renderNegotiationTags(tags);

    const compareBtn = doc.createElement("button");
    compareBtn.type = "button";
    compareBtn.className = "attic-fav-btn attic-compare-trigger";
    compareBtn.textContent = "Compare to Pin";
    compareBtn.addEventListener("click", function (event) {
      event.stopPropagation();
      openComparisonModal(listing, options && options.dupeMatch, options);
    });
    slot.appendChild(compareBtn);

    cardEl.appendChild(slot);
    if (cardEl.setAttribute) {
      cardEl.setAttribute("data-opp-enhanced", "true");
    }
    return scoreResult;
  }

  /**
   * Initialize module on index.html load.
   * @param {object} [options]
   */
  function init(options) {
    injectStyles();
    const embedActive = applyEmbedMode(options && options.search);
    return {
      embedMode: embedActive,
      storageKeys: STORAGE_KEYS,
    };
  }

  return {
    STORAGE_KEYS: STORAGE_KEYS,
    LONG_LISTED_DAYS_THRESHOLD: LONG_LISTED_DAYS_THRESHOLD,
    escapeHtml: escapeHtml,
    safeUrl: safeUrl,
    formatPrice: formatPrice,
    isEmbedMode: isEmbedMode,
    applyEmbedMode: applyEmbedMode,
    readStorage: readStorage,
    writeStorage: writeStorage,
    getFavorites: getFavorites,
    isFavorite: isFavorite,
    toggleFavorite: toggleFavorite,
    getFeedbackMap: getFeedbackMap,
    recordFeedback: recordFeedback,
    getSearchConfig: getSearchConfig,
    normalizeSoldComps: normalizeSoldComps,
    normalizeListingSignals: normalizeListingSignals,
    normalizeDupeMatch: normalizeDupeMatch,
    extractNegotiationTags: extractNegotiationTags,
    computeOpportunityScore: computeOpportunityScore,
    renderScoreBadge: renderScoreBadge,
    renderNegotiationTags: renderNegotiationTags,
    buildComparisonModalMarkup: buildComparisonModalMarkup,
    injectStyles: injectStyles,
    openComparisonModal: openComparisonModal,
    closeComparisonModal: closeComparisonModal,
    enhanceCard: enhanceCard,
    init: init,
  };
});
