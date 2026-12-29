/* Attic Radar UI v2 — Zero-dependency Editorial Enhancement Layer */
(function (root) {
  "use strict";

  var STORAGE_KEYS = {
    favorites: "attic-radar-favorites",
    feedback: "attic-radar-feedback",
    searchConfig: "attic-radar-search-config",
    fitMode: "attic-radar-fit-mode"
  };

  var TOTAL_ACTIVE_ITEMS = 283;

  var ICONS = {
    search: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
    heart: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/></svg>',
    info: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 10v6M12 7h.01"/></svg>',
    sliders: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4"/></svg>',
    frame: '<svg class="ar-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 9h6v6H9z"/></svg>'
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

  function enhanceImages() {
    if (typeof document === "undefined") return;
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

  function injectToolbarIfMissing() {
    if (typeof document === "undefined") return;
    if (document.querySelector(".ar-v2-toolbar")) return;

    var cfg = readJson(STORAGE_KEYS.searchConfig, {});
    var fitMode = readJson(STORAGE_KEYS.fitMode, "contain");
    var showBelow = Boolean(cfg.showBelowThreshold);

    var bar = document.createElement("div");
    bar.className = "ar-v2-toolbar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Attic Radar controls");
    bar.innerHTML =
      ICONS.search +
      '<input type="search" id="ar-v2-search" placeholder="Search listings, styles, makers…" value="' + escapeHtml(cfg.query || "") + '">' +
      '<select id="ar-v2-sort" aria-label="Sort listings">' +
        '<option value="opportunity">Sort: Opportunity</option>' +
        '<option value="match">Sort: Pinterest match</option>' +
        '<option value="price-asc">Sort: Price low–high</option>' +
        '<option value="price-desc">Sort: Price high–low</option>' +
      '</select>' +
      '<button type="button" id="ar-v2-fit-toggle" class="ar-toggle-pill' + (fitMode === "fill" ? " is-active" : "") + '">' +
        ICONS.frame + '<span>' + (fitMode === "fill" ? "Fill" : "Contain") + '</span>' +
      '</button>' +
      '<button type="button" id="ar-v2-below-toggle" class="ar-toggle-pill' + (showBelow ? " is-active" : "") + '" aria-pressed="' + showBelow + '">' +
        ICONS.sliders + '<span>Show below-threshold (' + TOTAL_ACTIVE_ITEMS + ')</span>' +
      '</button>' +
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

    if (cfg.sort) sortEl.value = cfg.sort;

    function saveConfig(patch) {
      var next = Object.assign({}, readJson(STORAGE_KEYS.searchConfig, {}), patch);
      writeJson(STORAGE_KEYS.searchConfig, next);
      root.dispatchEvent(new CustomEvent("attic-radar:config-change", { detail: next }));
    }

    function filterCards() {
      var q = (searchEl.value || "").trim().toLowerCase();
      var includeBelow = belowBtn.classList.contains("is-active");
      var cards = document.querySelectorAll("[data-listing-card], .listing-card, .item-card, .ar-v2-card");
      var visible = 0;
      for (var i = 0; i < cards.length; i++) {
        var card = cards[i];
        var text = (card.textContent || "").toLowerCase();
        var isBelow = card.classList.contains("is-below-threshold") || card.getAttribute("data-below-threshold") === "true";
        var show = (!q || text.indexOf(q) !== -1) && (includeBelow || !isBelow);
        card.style.display = show ? "" : "none";
        if (show) visible++;
      }
      var countEl = document.getElementById("ar-v2-count");
      if (countEl && cards.length > 0) {
        countEl.textContent = visible + " / " + (cards.length || TOTAL_ACTIVE_ITEMS) + " items";
      }
    }

    searchEl.addEventListener("input", function () {
      saveConfig({ query: searchEl.value });
      filterCards();
    });

    sortEl.addEventListener("change", function () {
      saveConfig({ sort: sortEl.value });
    });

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

    filterCards();
  }

  function renderCard(item) {
    var tier = getOpportunityTier(item.opportunityScore);
    var matchPct = item.matchScore != null ? Math.round(Number(item.matchScore) * (item.matchScore <= 1 ? 100 : 1)) : null;
    var below = Boolean(item.belowThreshold);
    var favs = readJson(STORAGE_KEYS.favorites, {});
    var isFav = Boolean(favs && favs[item.id]);

    return (
      '<article class="ar-v2-card' + (below ? " is-below-threshold" : "") + '" data-id="' + escapeHtml(item.id) + '" data-below-threshold="' + below + '">' +
        '<div class="ar-v2-media">' +
          '<div class="ar-pills">' +
            '<span class="ar-pill ' + tier.cls + '">' + escapeHtml(tier.label) + '</span>' +
            (matchPct != null ? '<span class="ar-pill ar-pill--match">' + escapeHtml(matchPct) + '% match</span>' : "") +
          '</div>' +
          '<img src="' + escapeHtml(safeUrl(item.imageUrl)) + '" alt="' + escapeHtml(item.title || "Listing image") + '" loading="lazy" decoding="async">' +
          '<button type="button" class="ar-fit-btn" data-action="toggle-card-fit">Contain / Fill</button>' +
        '</div>' +
        '<div class="ar-v2-body">' +
          '<h3 class="ar-v2-title">' + escapeHtml(item.title || "Untitled listing") + '</h3>' +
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
    enhanceImages();
    injectToolbarIfMissing();
  }

  var api = {
    STORAGE_KEYS: STORAGE_KEYS,
    TOTAL_ACTIVE_ITEMS: TOTAL_ACTIVE_ITEMS,
    escapeHtml: escapeHtml,
    safeUrl: safeUrl,
    isEmbedMode: isEmbedMode,
    getOpportunityTier: getOpportunityTier,
    renderCard: renderCard,
    enhanceExistingDom: enhanceExistingDom,
    getFavorites: function () { return readJson(STORAGE_KEYS.favorites, {}); },
    setFavorite: function (id, val) {
      var favs = readJson(STORAGE_KEYS.favorites, {});
      favs[id] = Boolean(val);
      writeJson(STORAGE_KEYS.favorites, favs);
      return favs;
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
