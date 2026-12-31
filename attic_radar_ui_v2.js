/* Attic Radar UI v2 — Zero-dependency Editorial Enhancement Layer (Polish Pass) */
(function (root) {
  "use strict";

  var STORAGE_KEYS = {
    favorites: "attic-radar-favorites",
    feedback: "attic-radar-feedback",
    searchConfig: "attic-radar-search-config",
    toolbarPrefs: "attic-radar-toolbar-prefs",
    fitMode: "attic-radar-fit-mode"
  };

  var TOTAL_ACTIVE_ITEMS = 286;

  var PRESERVED_BRANDS = {
    allsaints: "AllSaints",
    mcqueen: "McQueen",
    iphone: "iPhone",
    ipad: "iPad",
    ipod: "iPod",
    ebay: "eBay",
    macbook: "MacBook",
    youtube: "YouTube",
    tiktok: "TikTok",
    airpods: "AirPods",
    playstation: "PlayStation"
  };

  var ICONS = {
    search: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
    heart: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/></svg>',
    info: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 10v6M12 7h.01"/></svg>',
    sliders: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4"/></svg>',
    frame: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 9h6v6H9z"/></svg>',
    mapPin: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-6-5.3-6-10a6 6 0 1 1 12 0c0 4.7-6 10-6 10z"/><circle cx="12" cy="11" r="2.2"/></svg>',
    download: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m0 0l-4-4m4 4l4-4M5 19h14"/></svg>',
    upload: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20V9m0 0l-4 4m4-4l4 4M5 5h14"/></svg>',
    spark: '<svg class="ar-icon ar-glyph-svg" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/></svg>'
  };

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(raw) {
    if (!raw) return "#";
    try {
      var u = new URL(String(raw), "https://example.com");
      return u.protocol === "http:" || u.protocol === "https:" ? u.href : "#";
    } catch (_) {
      return "#";
    }
  }

  function humanizeTitle(raw) {
    if (!raw) return "";
    return String(raw).replace(/\b([A-Za-z][A-Za-z0-9'\u2019]*)\b/g, function (token) {
      var key = token.toLowerCase();
      if (PRESERVED_BRANDS[key]) return PRESERVED_BRANDS[key];
      if (token.indexOf("'") !== -1 || token.indexOf("\u2019") !== -1) return token;
      return token
        .replace(/([a-z])([A-Z])/g, "$1 $2")
        .replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2");
    });
  }

  function prettifyPinLabel(raw) {
    if (!raw) return "";
    var ACRONYMS = {
      USA: 1, UK: 1, EU: 1, NY: 1, LA: 1,
      XL: 1, XS: 1, XXL: 1, LV: 1, CDG: 1, DIY: 1
    };
    var s = String(raw).replace(/\s+/g, " ").trim();
    if (!s) return "";
    s = s
      .replace(/([a-z])([A-Z])/g, "$1 $2")
      .replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2");
    return s.replace(/\b([A-Za-z0-9'\u2019]+)\b/g, function (token) {
      var key = token.toLowerCase();
      if (PRESERVED_BRANDS[key]) return PRESERVED_BRANDS[key];
      if (token.indexOf("'") !== -1 || token.indexOf("\u2019") !== -1) return token;
      if (/\d/.test(token)) return token;
      var upper = token.toUpperCase();
      if (ACRONYMS[upper]) return upper;
      return token.charAt(0).toUpperCase() + token.slice(1).toLowerCase();
    });
  }
  
  function isEmbedMode(search) {
    var qs = typeof search === "string"
      ? search
      : (root.location ? root.location.search : "");
    return new URLSearchParams(qs).get("embed") === "1";
  }

  function readJson(key, fallback) {
    try {
      if (!root.localStorage) return fallback;
      var raw = root.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function writeJson(key, value) {
    try {
      if (root.localStorage) root.localStorage.setItem(key, JSON.stringify(value));
    } catch (_) { /* storage unavailable */ }
  }

  function countFavorites(favs) {
    if (!favs) return 0;
    if (Array.isArray(favs)) return favs.length;
    if (typeof favs === "object") {
      var count = 0;
      var keys = Object.keys(favs);
      for (var i = 0; i < keys.length; i++) {
        if (favs[keys[i]]) count++;
      }
      return count;
    }
    return 0;
  }

  function exportFavoritesJson() {
    var data = readJson(STORAGE_KEYS.favorites, {});
    return JSON.stringify(data, null, 2);
  }

  function importFavoritesJson(rawJson) {
    var parsed = JSON.parse(rawJson);
    if (!parsed || typeof parsed !== "object") {
      throw new Error("Invalid favorites JSON payload");
    }
    var existing = readJson(STORAGE_KEYS.favorites, {});
    var merged;
    if (Array.isArray(parsed)) {
      merged = Array.isArray(existing) ? existing.slice() : [];
      for (var i = 0; i < parsed.length; i++) {
        if (merged.indexOf(parsed[i]) === -1) merged.push(parsed[i]);
      }
    } else {
      merged = (!Array.isArray(existing) && existing && typeof existing === "object")
        ? Object.assign({}, existing)
        : {};
      var keys = Object.keys(parsed);
      for (var k = 0; k < keys.length; k++) {
        var id = keys[k];
        if (parsed[id]) merged[id] = parsed[id];
      }
    }
    writeJson(STORAGE_KEYS.favorites, merged);
    updateSavedBadge();
    var importedIds = Array.isArray(merged)
      ? merged.map(String)
      : Object.keys(merged).filter(function (id) { return Boolean(merged[id]); });
    if (root.dispatchEvent && typeof root.CustomEvent === "function") {
      root.dispatchEvent(new CustomEvent("attic-radar:import-favorites", { detail: importedIds }));
    }
    return merged;
  }

  function updateSavedBadge() {
    if (typeof document === "undefined") return;
    var el = document.getElementById("ar-v2-saved-count");
    if (el) el.textContent = "Saved (" + countFavorites(readJson(STORAGE_KEYS.favorites, {})) + ")";
  }

  function getOpportunityTier(score) {
    var n = Number(score) || 0;
    if (n >= 75) return { label: "High " + n, cls: "ar-pill--high" };
    if (n >= 50) return { label: "Good " + n, cls: "ar-pill--mid" };
    return { label: "Score " + n, cls: "ar-pill--low" };
  }

  function collapseDuplicateChrome() {
    if (typeof document === "undefined") return;
    var headers = document.querySelectorAll("header");
    if (headers.length > 1) {
      for (var i = 1; i < headers.length; i++) {
        headers[i].classList.add("ar-duplicate-hidden");
      }
    }
    var filterBars = document.querySelectorAll(".board-filters, [data-board-filters]");
    if (filterBars.length > 1) {
      for (var j = 1; j < filterBars.length; j++) {
        filterBars[j].classList.add("ar-duplicate-hidden");
      }
    }
  }

  function enhanceCardTitles() {
    if (typeof document === "undefined") return;
    var nodes = document.querySelectorAll(
      ".listing-card h2, .listing-card h3, .item-card h2, .item-card h3, " +
      ".card h2, .card h3, .listing-title, .item-title, .ar-v2-title"
    );
    for (var i = 0; i < nodes.length; i++) {
      var text = nodes[i].textContent;
      var fixed = humanizeTitle(text);
      if (fixed && fixed !== text) nodes[i].textContent = fixed;
    }
  }

  function enhancePinLabels() {
    if (typeof document === "undefined") return;
    var nodes = document.querySelectorAll(".pin-match b");
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var raw = el.getAttribute("data-raw-label");
      if (raw === null) {
        raw = (el.textContent || "").trim();
        if (!raw) continue;
        el.setAttribute("data-raw-label", raw);
        el.setAttribute("title", raw);
      } else if (!raw) {
        continue;
      }
      var pretty = prettifyPinLabel(raw);
      if (pretty && el.textContent !== pretty) {
        el.textContent = pretty;
      }
    }
  }
  
  function reconcileCardBadges() {
    if (typeof document === "undefined") return;
    var cards = document.querySelectorAll("[data-listing-card], .listing-card, .item-card, .card, .ar-v2-card");
    for (var i = 0; i < cards.length; i++) {
      var badges = cards[i].querySelectorAll(".badge, .pill, .tag, .match-badge, .score-badge, .ar-pill, span");
      var hasVisualScore = false;
      var belowNodes = [];
      for (var j = 0; j < badges.length; j++) {
        var b = badges[j];
        if (b.children.length > 1) continue;
        var t = (b.textContent || "").trim().toLowerCase();
        if (/visual\s+match\s+score\s*[:\u00b7]?\s*\d+%/.test(t)) {
          hasVisualScore = true;
        } else if (/search\s+match\s*[\u00b7\-:]?\s*below\s+50%/.test(t)) {
          belowNodes.push(b);
        }
      }
      if (hasVisualScore && belowNodes.length > 0) {
        for (var k = 0; k < belowNodes.length; k++) {
          belowNodes[k].classList.add("ar-badge-reconciled");
        }
      }
    }
  }

  function replaceMissingGlyphs() {
    if (typeof document === "undefined" || !document.body) return;
    var walker = document.createTreeWalker(document.body, 4 /* NodeFilter.SHOW_TEXT */);
    var matches = [];
    var node;
    while ((node = walker.nextNode())) {
      if (/[\u25AF\uFFFD]/.test(node.nodeValue)) matches.push(node);
    }
    for (var i = 0; i < matches.length; i++) {
      var txtNode = matches[i];
      var parent = txtNode.parentNode;
      if (!parent || parent.tagName === "SCRIPT" || parent.tagName === "STYLE") continue;
      var parts = txtNode.nodeValue.split(/[\u25AF\uFFFD]+/);
      var frag = document.createDocumentFragment();
      for (var p = 0; p < parts.length; p++) {
        if (parts[p]) frag.appendChild(document.createTextNode(parts[p]));
        if (p < parts.length - 1) {
          var holder = document.createElement("span");
          holder.innerHTML = ICONS.spark;
          frag.appendChild(holder.firstChild);
        }
      }
      parent.replaceChild(frag, txtNode);
    }
  }

  function enhanceImages() {
    if (typeof document === "undefined") return;
    var cardImgs = document.querySelectorAll(
      ".ar-v2-media img, .listing-card > .photo > img, .item-card > .photo > img, .card > .photo > img"
    );
    for (var c = 0; c < cardImgs.length; c++) {
      var cImg = cardImgs[c];
      if (c < 6) {
        cImg.setAttribute("loading", "eager");
        if (cImg.getAttribute("fetchpriority") !== "high") {
          cImg.setAttribute("fetchpriority", "high");
        }
      } else if (!cImg.getAttribute("loading")) {
        cImg.setAttribute("loading", "lazy");
      }
      if (!cImg.getAttribute("decoding")) cImg.setAttribute("decoding", "async");
      var container = cImg.closest ? cImg.closest(".ar-v2-media, .photo") : null;
      if (container) {
        if (cImg.complete && cImg.naturalWidth > 0) {
          container.classList.remove("is-img-loading");
        } else if (!cImg.getAttribute("data-ar-shimmer-bound")) {
          cImg.setAttribute("data-ar-shimmer-bound", "1");
          container.classList.add("is-img-loading");
          (function (box) {
            var done = function () { box.classList.remove("is-img-loading"); };
            cImg.addEventListener("load", done, { once: true });
            cImg.addEventListener("error", done, { once: true });
          })(container);
        }
      }
    }
    
    var imgs = document.querySelectorAll("img");
    for (var i = 0; i < imgs.length; i++) {
      if (!imgs[i].getAttribute("loading")) imgs[i].setAttribute("loading", "lazy");
      if (!imgs[i].getAttribute("decoding")) imgs[i].setAttribute("decoding", "async");
    }
  }

  function applyFitMode(mode) {
    if (typeof document === "undefined" || !document.body) return;
    var isFill = mode === "fill";
    document.body.classList.toggle("ar-fit-fill", isFill);
    writeJson(STORAGE_KEYS.fitMode, isFill ? "fill" : "contain");
  }

  function triggerDownload(filename, content) {
    try {
      var blob = new Blob([content], { type: "application/json" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (_) { /* ignore */ }
  }

  function injectToolbarIfMissing() {
    if (typeof document === "undefined") return;
    if (document.querySelector(".ar-v2-toolbar")) return;

    var cfg = readJson(STORAGE_KEYS.toolbarPrefs, {});
    var initialPrimarySearch = document.getElementById("searchInput");
    var initialQuery = initialPrimarySearch ? (initialPrimarySearch.value || "") : "";
    if (cfg.query && cfg.query !== initialQuery) {
      writeJson(STORAGE_KEYS.toolbarPrefs, Object.assign({}, cfg, { query: initialQuery }));
    }
    var fitMode = readJson(STORAGE_KEYS.fitMode, "contain");
    var showBelow = cfg.showBelowThreshold === true;
    var savedCount = countFavorites(readJson(STORAGE_KEYS.favorites, []));
    var hasMapLink = Boolean(document.querySelector('a[href="map.html"]'));
    var mapControlHtml = hasMapLink
      ? '<button type="button" id="ar-v2-map-pill" class="ar-map-pill" data-href="map.html">' + ICONS.mapPin + '<span>Local Map &amp; Events</span></button>'
      : '<a class="ar-map-pill" href="map.html">' + ICONS.mapPin + '<span>Local Map &amp; Events</span></a>';

    var bar = document.createElement("div");
    bar.className = "ar-v2-toolbar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Attic Radar controls");
    bar.innerHTML =
      ICONS.search +
      '<input type="search" id="ar-v2-search" placeholder="Search listings, styles, makers…" value="' + escapeHtml(initialQuery) + '">' +
      '<select id="ar-v2-sort" aria-label="Sort listings">' +
        '<option value="match">Sort: Pinterest match</option>' +
        '<option value="deal">Sort: Best deals</option>' +
        '<option value="newest">Sort: Newest</option>' +
        '<option value="opportunity">Sort: Opportunity</option>' +
        '<option value="price-asc">Sort: Price low–high</option>' +
        '<option value="price-desc">Sort: Price high–low</option>' +
      '</select>' +
      mapControlHtml +
      '<button type="button" id="ar-v2-fit-toggle" class="ar-toggle-pill' + (fitMode === "fill" ? " is-active" : "") + '">' +
        ICONS.frame + '<span>' + (fitMode === "fill" ? "Fill" : "Contain") + '</span>' +
      '</button>' +
      '<button type="button" id="ar-v2-below-toggle" class="ar-toggle-pill' + (showBelow ? " is-active" : "") + '" aria-pressed="' + showBelow + '">' +
        ICONS.sliders + '<span>Show below-threshold (' + TOTAL_ACTIVE_ITEMS + ')</span>' +
      '</button>' +
      '<span class="ar-saved-group" role="group" aria-label="Saved finds backup">' +
        '<span class="ar-saved-badge">' + ICONS.heart + '<span id="ar-v2-saved-count">Saved (' + savedCount + ')</span></span>' +
        '<button type="button" id="ar-v2-export-favs" class="ar-saved-action" title="Export Saved Finds JSON">' + ICONS.download + '<span>Export</span></button>' +
        '<button type="button" id="ar-v2-import-favs" class="ar-saved-action" title="Import Saved Finds JSON">' + ICONS.upload + '<span>Import</span></button>' +
        '<input type="file" id="ar-v2-import-input" accept="application/json,.json" hidden>' +
      '</span>' +
      '<span class="ar-count-badge" id="ar-v2-count">' + TOTAL_ACTIVE_ITEMS + ' active items</span>';

    var host = document.querySelector("header") || document.body.firstElementChild;
    if (host && host.parentNode) {
      host.parentNode.insertBefore(bar, host.nextSibling);
    } else {
      document.body.insertBefore(bar, document.body.firstChild);
    }

    var searchEl = document.getElementById("ar-v2-search");
    var sortEl = document.getElementById("ar-v2-sort");
    var fitBtn = document.getElementById("ar-v2-fit-toggle");
    var belowBtn = document.getElementById("ar-v2-below-toggle");
    var exportBtn = document.getElementById("ar-v2-export-favs");
    var importBtn = document.getElementById("ar-v2-import-favs");
    var importInput = document.getElementById("ar-v2-import-input");
    var mapBtn = document.getElementById("ar-v2-map-pill");
    if (mapBtn) {
      mapBtn.addEventListener("click", function () {
        if (root.location) root.location.href = "map.html";
      });
    }

    if (cfg.sort) sortEl.value = cfg.sort;

    function saveConfig(patch) {
      var next = Object.assign({}, readJson(STORAGE_KEYS.toolbarPrefs, {}), patch);
      writeJson(STORAGE_KEYS.toolbarPrefs, next);
      root.dispatchEvent(new CustomEvent("attic-radar:config-change", { detail: next }));
    }

    function filterCards() {
      var q = (searchEl.value || "").trim().toLowerCase();
      var includeBelow = belowBtn.classList.contains("is-active");
      var cards = document.querySelectorAll(
        "#recentGrid .card, #allGrid .card, #matchesGrid .card, #savedGrid .card, #salesGrid .card, [data-listing-card], .listing-card, .item-card, .ar-v2-card"
      );
      var visible = 0;
      var belowCount = 0;
      var recentVisible = 0;
      for (var i = 0; i < cards.length; i++) {
        var card = cards[i];
        var inProtectedGrid = Boolean(card.closest && card.closest("#savedGrid, #salesGrid"));
        var text = (card.textContent || "").toLowerCase();
        var isBelow = card.classList.contains("is-below-threshold") || card.getAttribute("data-below-threshold") === "true";
        if (isBelow && card.closest(".view.active")) belowCount++;
        var show = (!q || text.indexOf(q) !== -1) && (includeBelow || !isBelow || inProtectedGrid);
        if (show) { card.hidden = false; card.style.removeProperty("display"); } else { card.hidden = true; card.style.setProperty("display", "none", "important"); }
        if (show && card.closest(".view.active")) visible++;
        if (show && card.closest && card.closest("#recentGrid")) recentVisible++;
      }
      var countEl = document.getElementById("ar-v2-count");
      if (countEl) countEl.textContent = visible + " shown on this page";
      var belowLabel = belowBtn.querySelector("span");
      if (belowLabel) belowLabel.textContent = (includeBelow ? "Showing" : "Show") + " below-threshold (" + belowCount + ")";
      var recentCountEl = document.getElementById("recentCount");
      if (recentCountEl) {
        var rcMatch = (recentCountEl.textContent || "").match(/^Showing\s+([\d,]+)\s+of\s+([\d,]+)\s+matching\s+finds/i);
        if (rcMatch) {
          var nextRecentText = "Showing " + recentVisible + " of " + rcMatch[2] + " matching finds";
          if (recentCountEl.textContent !== nextRecentText) recentCountEl.textContent = nextRecentText;
        }
      }
    }

    var primarySearch = document.getElementById("searchInput");
    searchEl.addEventListener("input", function () {
      saveConfig({ query: searchEl.value });
      if (primarySearch) {
        primarySearch.value = searchEl.value;
        primarySearch.dispatchEvent(new Event("input", { bubbles: true }));
      }
      filterCards();
    });

    if (primarySearch) {
      root.addEventListener("input", function (evt) {
        if (evt && evt.target === primarySearch && searchEl.value !== primarySearch.value) {
          searchEl.value = primarySearch.value;
          saveConfig({ query: searchEl.value });
          filterCards();
        }
      });
    }

    var sortMap = {
      opportunity: "score",
      match: "pinterest",
      deal: "deal",
      newest: "newest",
      "price-asc": "price-low",
      "price-desc": "price-high"
    };
    var primarySort = document.getElementById("sortSelect");
    if (cfg.sort && sortMap[cfg.sort] && primarySort) {
      primarySort.value = sortMap[cfg.sort];
    } var reverseSortMap = { score: "opportunity", pinterest: "match", deal: "deal", newest: "newest", "price-low": "price-asc", "price-high": "price-desc" };
    function parseCardPrice(card) { var el = card.querySelector(".price, .ar-v2-price"); var txt = el ? (el.textContent || "").replace(/,/g, "") : ""; var m = txt.match(/-?\d+(?:\.\d+)?/); var v = m ? parseFloat(m[0]) : NaN; return isFinite(v) ? v : Infinity; } function parseCardOpportunity(card) { var badge = card.querySelector(".opp-badge"); var m = badge ? (badge.textContent || "").match(/(\d+(?:\.\d+)?)\s*\/\s*100/) : null; if (!m) m = (card.textContent || "").match(/Opportunity\s+(\d+(?:\.\d+)?)/i); var v = m ? parseFloat(m[1]) : NaN; return isFinite(v) ? v : -1; }
    function parseCardMatchScore(card) { var els = card.querySelectorAll(".tag, .pin-match, .ar-pill--match"); var best = -1; for (var i = 0; i < els.length; i++) { var m = (els[i].textContent || "").match(/(\d+(?:\.\d+)?)\s*%/); if (m) { var v = parseFloat(m[1]); if (isFinite(v) && v > best) best = v; } } return best; } function parseCardDealScore(card) { var m = parseCardMatchScore(card); var p = parseCardPrice(card); var opp = parseCardOpportunity(card); return 0.65 * (m > 0 ? Math.min(1, m / 100) : 0) + 0.25 * (p === Infinity ? 0.08 : 1 / (1 + Math.max(0, p) / 100)) + 0.10 * (opp > 0 ? Math.min(1, opp / 100) : 0); } function parseCardDate(card) { var ts = Date.parse(card.getAttribute("data-listed") || card.getAttribute("data-date") || ""); return isFinite(ts) ? ts : 0; }
    function compareCards(a, b, mode) { var ai = Number(a.dataset.arOrigIdx || 0); var bi = Number(b.dataset.arOrigIdx || 0); if (mode === "price-asc") { var pa = parseCardPrice(a), pb = parseCardPrice(b); if (pa !== pb) return pa === Infinity ? 1 : (pb === Infinity ? -1 : pa - pb); return ai - bi; } if (mode === "price-desc") { var pa2 = parseCardPrice(a), pb2 = parseCardPrice(b); if (pa2 !== pb2) return pa2 === Infinity ? 1 : (pb2 === Infinity ? -1 : pb2 - pa2); return ai - bi; } if (mode === "opportunity") { var oa = parseCardOpportunity(a), ob = parseCardOpportunity(b); if (oa !== ob) return ob - oa; return ai - bi; } if (mode === "match") { var ma = parseCardMatchScore(a), mb = parseCardMatchScore(b); if (ma !== mb) return mb - ma; var oa2 = parseCardOpportunity(a), ob2 = parseCardOpportunity(b); if (oa2 !== ob2) return ob2 - oa2; return ai - bi; } if (mode === "deal") { var da = parseCardDealScore(a), db = parseCardDealScore(b); if (da !== db) return db - da; return ai - bi; } var ta = parseCardDate(a), tb = parseCardDate(b); if (ta !== tb) return tb - ta; return ai - bi; }
    var observer = null; var isApplyingSort = false; var gridIds = ["recentGrid", "allGrid", "matchesGrid", "savedGrid", "salesGrid"]; function observeGrids() { if (!observer) return; gridIds.forEach(function (id) { var grid = document.getElementById(id); if (grid) observer.observe(grid, { childList: true, subtree: true }); }); } function applyCardSort() { if (isApplyingSort) return; isApplyingSort = true; try { if (observer) observer.disconnect(); var sortIds = primarySort ? ["recentGrid", "matchesGrid"] : ["recentGrid", "matchesGrid", "allGrid"]; var mode = sortEl.value || "newest"; sortIds.forEach(function (id) { var grid = document.getElementById(id); if (!grid) return; var cards = Array.prototype.slice.call(grid.querySelectorAll(":scope > .card, :scope > .ar-v2-card")); if (cards.length < 2) return; for (var i = 0; i < cards.length; i++) { if (cards[i].dataset.arOrigIdx == null) cards[i].dataset.arOrigIdx = String(i); } var sorted = cards.slice().sort(function (a, b) { return compareCards(a, b, mode); }); var changed = false; for (var j = 0; j < sorted.length; j++) { if (sorted[j] !== cards[j]) { changed = true; break; } } if (changed) { for (var k = 0; k < sorted.length; k++) grid.appendChild(sorted[k]); var moreBtn = grid.querySelector(":scope > button[data-more]"); if (moreBtn) grid.appendChild(moreBtn); } }); } finally { observeGrids(); isApplyingSort = false; } }
    sortEl.addEventListener("change", function () {
      saveConfig({ sort: sortEl.value });
      if (primarySort && sortMap[sortEl.value]) {
        primarySort.value = sortMap[sortEl.value];
        primarySort.dispatchEvent(new Event("change", { bubbles: true }));
      } applyCardSort(); filterCards();
    }); if (primarySort) { root.addEventListener("change", function (evt) { if (evt && evt.target === primarySort && reverseSortMap[primarySort.value] && sortEl.value !== reverseSortMap[primarySort.value]) { sortEl.value = reverseSortMap[primarySort.value]; saveConfig({ sort: sortEl.value }); applyCardSort(); filterCards(); } }); }

    fitBtn.addEventListener("click", function () {
      var nextFill = !document.body.classList.contains("ar-fit-fill");
      applyFitMode(nextFill ? "fill" : "contain");
      fitBtn.classList.toggle("is-active", nextFill);
      fitBtn.querySelector("span").textContent = nextFill ? "Fill" : "Contain";
    });

    belowBtn.addEventListener("click", function () {
      var next = !belowBtn.classList.contains("is-active");
      belowBtn.classList.toggle("is-active", next);
      belowBtn.setAttribute("aria-pressed", String(next));
      saveConfig({ showBelowThreshold: next });
      filterCards();
    });

    exportBtn.addEventListener("click", function () {
      triggerDownload("attic-radar-favorites.json", exportFavoritesJson());
    });

    importBtn.addEventListener("click", function () {
      importInput.value = "";
      importInput.click();
    });

    importInput.addEventListener("change", function (evt) {
      var file = evt.target && evt.target.files ? evt.target.files[0] : null;
      if (!file || !root.FileReader) return;
      var reader = new FileReader();
      reader.onload = function () {
        try {
          importFavoritesJson(String(reader.result || "{}"));
        } catch (_) { /* ignore malformed JSON */ }
      };
      reader.readAsText(file);
    });

    root.addEventListener("storage", function (evt) {
      if (!evt || evt.key === STORAGE_KEYS.favorites) updateSavedBadge(); }); root.addEventListener("attic-radar:favorites-updated", function () { updateSavedBadge();
    });
    applyCardSort();
    filterCards();
    document.addEventListener("click", function () {
      setTimeout(function () {
        if (primarySearch && searchEl.value !== primarySearch.value) {
          searchEl.value = primarySearch.value;
          saveConfig({ query: searchEl.value });
        }
        filterCards();
      }, 0);
    });
    if (typeof MutationObserver !== "undefined") {
      var grids = ["recentGrid", "allGrid", "matchesGrid", "savedGrid", "salesGrid"];
      var gridEnhancePending = false; observer = new MutationObserver(function () { if (isApplyingSort) return; applyCardSort(); filterCards(); if (gridEnhancePending) return; gridEnhancePending = true; setTimeout(function () { gridEnhancePending = false; enhancePinLabels(); enhanceImages(); }, 0); }); observeGrids();
      grids.forEach(function (id) {
        var grid = document.getElementById(id);
        /* handled by observeGrids() */
      });
    }
  }

  function renderCard(item) {
    var tier = getOpportunityTier(item.opportunityScore);
    var matchPct = item.matchScore != null ? Math.round(Number(item.matchScore) * (item.matchScore <= 1 ? 100 : 1)) : null;
    var below = Boolean(item.belowThreshold);
    var favs = readJson(STORAGE_KEYS.favorites, []);
    var isFav = Array.isArray(favs) ? favs.includes(item.id) : Boolean(favs && favs[item.id]);
    var cleanTitle = humanizeTitle(item.title || "Untitled listing");

    return (
      '<article class="ar-v2-card' + (below ? " is-below-threshold" : "") + '" data-id="' + escapeHtml(item.id) + '" data-below-threshold="' + below + '">' +
        '<div class="ar-v2-media">' +
          '<div class="ar-pills">' +
            '<span class="ar-pill ' + tier.cls + '">' + escapeHtml(tier.label) + '</span>' +
            (matchPct != null ? '<span class="ar-pill ar-pill--match">' + escapeHtml(matchPct) + '% match</span>' : "") +
          '</div>' +
          '<img src="' + escapeHtml(safeUrl(item.imageUrl)) + '" alt="' + escapeHtml(cleanTitle) + '" loading="lazy" decoding="async">' +
          '<button type="button" class="ar-fit-btn" data-action="toggle-card-fit">Contain / Fill</button>' +
        '</div>' +
        '<div class="ar-v2-body">' +
          '<h3 class="ar-v2-title">' + escapeHtml(cleanTitle) + '</h3>' +
          '<div class="ar-v2-meta">' +
            '<span class="ar-v2-price">' + escapeHtml(item.price || "") + '</span>' +
            '<span>' + escapeHtml(item.source || "") + '</span>' +
          '</div>' +
          '<div class="ar-v2-actions">' +
            '<a class="ar-v2-btn ar-v2-btn--primary" href="' + escapeHtml(safeUrl(item.url)) + '" target="_blank" rel="noopener noreferrer">View</a>' +
            '<button type="button" class="ar-v2-btn' + (isFav ? " is-active" : "") + '" data-action="favorite" data-id="' + escapeHtml(item.id) + '">' + ICONS.heart + '</button>' +
          '</div>' +
        '</div>' +
      '</article>'
    );
  }

  function enhanceExistingDom() {
    if (typeof document === "undefined" || !document.body) return;
    if (isEmbedMode()) document.body.classList.add("ar-embed-mode");
    applyFitMode(readJson(STORAGE_KEYS.fitMode, "contain"));
    collapseDuplicateChrome();
    enhanceCardTitles(); enhancePinLabels();
    reconcileCardBadges();
    replaceMissingGlyphs();
    enhanceImages();
    injectToolbarIfMissing();
    updateSavedBadge();
    if (document.getElementById("searchInput")) {
      document.body.classList.add("ar-has-primary-search");
    }
    if (document.querySelector('a.map-quick-link[href="map.html"]')) {
      document.body.classList.add("ar-has-primary-map");
    }
    syncActiveView();
    if (!enhanceExistingDom._viewSyncBound) {
      enhanceExistingDom._viewSyncBound = true;
      document.addEventListener("click", function (ev) {
        var target = ev.target && ev.target.closest ? ev.target.closest("[data-view]") : null;
        if (target) setTimeout(syncActiveView, 0);
      });
      if (typeof MutationObserver !== "undefined") {
        var viewEls = document.querySelectorAll(".view");
        var observer = new MutationObserver(syncActiveView);
        for (var i = 0; i < viewEls.length; i++) {
          observer.observe(viewEls[i], { attributes: true, attributeFilter: ["class"] });
        }
      }
    }
  }

  function syncActiveView() {
    if (typeof document === "undefined" || !document.body) return;
    var active = document.querySelector(".view.active");
    var activeId = active && active.id ? active.id : "overview";
    document.body.dataset.activeView = activeId;
  }

  var api = {
    STORAGE_KEYS: STORAGE_KEYS,
    TOTAL_ACTIVE_ITEMS: TOTAL_ACTIVE_ITEMS,
    PRESERVED_BRANDS: PRESERVED_BRANDS,
    escapeHtml: escapeHtml,
    safeUrl: safeUrl,
    humanizeTitle: humanizeTitle,
    isEmbedMode: isEmbedMode,
    getOpportunityTier: getOpportunityTier,
    countFavorites: countFavorites,
    exportFavoritesJson: exportFavoritesJson,
    importFavoritesJson: importFavoritesJson,
    reconcileCardBadges: reconcileCardBadges,
    replaceMissingGlyphs: replaceMissingGlyphs,
    renderCard: renderCard,
    enhanceExistingDom: enhanceExistingDom,
    getFavorites: function () { return readJson(STORAGE_KEYS.favorites, {}); },
    setFavorite: function (id, val) {
      var favs = readJson(STORAGE_KEYS.favorites, []);
      var list = Array.isArray(favs)
        ? favs.map(String)
        : Object.keys(favs || {}).filter(function (key) { return Boolean(favs[key]); });
      list = list.filter(function (value) { return value !== String(id); });
      if (val) list.push(String(id));
      writeJson(STORAGE_KEYS.favorites, list);
      updateSavedBadge();
      if (root.dispatchEvent && typeof root.CustomEvent === "function") {
        root.dispatchEvent(new CustomEvent("attic-radar:import-favorites", { detail: list }));
      }
      return list;
    },
    getFeedback: function () { return readJson(STORAGE_KEYS.feedback, {}); },
    setFeedback: function (id, val) {
      var fb = readJson(STORAGE_KEYS.feedback, {});
      fb[id] = val;
      writeJson(STORAGE_KEYS.feedback, fb);
      return fb;
    },
    getSearchConfig: function () { return readJson(STORAGE_KEYS.searchConfig, {}); },
    setSearchConfig: function (cfg) {
      writeJson(STORAGE_KEYS.searchConfig, cfg || {});
      return cfg;
    }
  };

  root.AtticRadarUIv2 = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", enhanceExistingDom);
    } else {
      enhanceExistingDom();
    }
  }
})(typeof window !== "undefined" ? window : globalThis);
