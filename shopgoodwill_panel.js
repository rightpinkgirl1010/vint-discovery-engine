(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === "object") {
    root.ShopGoodwillPanel = api;
    if (typeof document !== "undefined" && typeof window !== "undefined") {
      const runAutoInit = function () {
        if (root && root.__sgwPanelAutoInitDone) return;
        if (root) root.__sgwPanelAutoInitDone = true;
        api.autoInit();
      };
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", runAutoInit, { once: true });
      } else {
        runAutoInit();
      }
    }
  }
})(typeof window !== "undefined" ? window : globalThis, function () {
  "use strict";

  const CATEGORIES = [
    "Denim",
    "Skirts & Boho",
    "Tops & Outerwear",
    "Bags & Shoes",
    "Accessories",
  ];

  const DEFAULT_FILES = [
    { file: "data/shopgoodwill_terms_denim.json", category: "Denim" },
    { file: "data/shopgoodwill_terms_skirts_boho.json", category: "Skirts & Boho" },
    { file: "data/shopgoodwill_terms_tops_outerwear.json", category: "Tops & Outerwear" },
    { file: "data/shopgoodwill_terms_bags_shoes.json", category: "Bags & Shoes" },
    { file: "data/shopgoodwill_terms_accessories.json", category: "Accessories" },
  ];

  const CATEGORY_ALIASES = {
    denim: "Denim",
    jeans: "Denim",
    "skirts & boho": "Skirts & Boho",
    "skirts and boho": "Skirts & Boho",
    skirts_boho: "Skirts & Boho",
    skirts: "Skirts & Boho",
    boho: "Skirts & Boho",
    "tops & outerwear": "Tops & Outerwear",
    "tops and outerwear": "Tops & Outerwear",
    tops_outerwear: "Tops & Outerwear",
    tops: "Tops & Outerwear",
    outerwear: "Tops & Outerwear",
    "bags & shoes": "Bags & Shoes",
    "bags and shoes": "Bags & Shoes",
    bags_shoes: "Bags & Shoes",
    bags: "Bags & Shoes",
    shoes: "Bags & Shoes",
    accessories: "Accessories",
    jewelry: "Accessories",
    scarves: "Accessories",
  };

  const SGW_SEARCH_BASE = "https://shopgoodwill.com/search?st=";
  const STYLE_ID = "sgw-panel-styles";
  const ROOT_ID = "sgw-launcher-root";
  const EXCLUDED_TERM_PATTERNS = [
    /\bsean\s+john\b/i,
    /\bsean\b/i,
    /\bakademiks\b/i,
    /\bbaby\s+me\b/i,
    /\bmystery\s+(?:box|bundle|lot|bag)s?\b/i,
    /\bsurprise\s+(?:box|bundle|lot|bag)s?\b/i,
    /\bgrab[\s-]?bags?\b/i,
  ];

  function isExcludedTerm(text) {
    const value = String(text || "");
    if (!value.trim()) return false;
    return EXCLUDED_TERM_PATTERNS.some((pattern) => pattern.test(value));
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function svgSearch() {
    return (
      '<svg class="sgw-icon" viewBox="0 0 24 24" width="16" height="16" fill="none" ' +
      'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="11" cy="11" r="7"></circle>' +
      '<line x1="16.65" y1="16.65" x2="21" y2="21"></line>' +
      "</svg>"
    );
  }

  function svgExternal() {
    return (
      '<svg class="sgw-icon sgw-icon-ext" viewBox="0 0 24 24" width="14" height="14" fill="none" ' +
      'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M14 4h6v6"></path>' +
      '<path d="M10 14L20 4"></path>' +
      '<path d="M20 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h4"></path>' +
      "</svg>"
    );
  }

  function svgTag() {
    return (
      '<svg class="sgw-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" ' +
      'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"></path>' +
      '<line x1="7" y1="7" x2="7.01" y2="7"></line>' +
      "</svg>"
    );
  }

  function svgClose() {
    return (
      '<svg class="sgw-icon" viewBox="0 0 24 24" width="14" height="14" fill="none" ' +
      'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<line x1="18" y1="6" x2="6" y2="18"></line>' +
      '<line x1="6" y1="6" x2="18" y2="18"></line>' +
      "</svg>"
    );
  }

  function svgInfo() {
    return (
      '<svg class="sgw-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" ' +
      'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="9"></circle>' +
      '<line x1="12" y1="11" x2="12" y2="16"></line>' +
      '<circle cx="12" cy="8" r="0.6" fill="currentColor" stroke="none"></circle>' +
      "</svg>"
    );
  }

  function normalizeCategory(raw, fallback) {
    const key = String(raw || "")
      .trim()
      .toLowerCase();
    if (key && CATEGORY_ALIASES[key]) {
      return CATEGORY_ALIASES[key];
    }
    const exact = CATEGORIES.find((c) => c.toLowerCase() === key);
    if (exact) {
      return exact;
    }
    if (fallback && CATEGORIES.indexOf(fallback) !== -1) {
      return fallback;
    }
    return "Accessories";
  }

  function buildSearchUrl(query, explicitUrl) {
    if (typeof explicitUrl === "string") {
      const trimmed = explicitUrl.trim();
      if (/^https:\/\/(www\.)?shopgoodwill\.com\//i.test(trimmed)) {
        return trimmed;
      }
    }
    const q = String(query || "").trim();
    return SGW_SEARCH_BASE + encodeURIComponent(q);
  }

  function normalizeEntry(entry, fallbackCategory, sourceFile) {
    if (typeof entry === "string") {
      const term = entry.trim();
      if (!term) return null;
      if (isExcludedTerm(term)) return null;
      return {
        label: term,
        query: term,
        category: normalizeCategory(fallbackCategory, "Accessories"),
        url: buildSearchUrl(term),
        notes: "",
        sourceFile: sourceFile || "",
      };
    }
    if (!entry || typeof entry !== "object") {
      return null;
    }
    const query = String(
      entry.query || entry.term || entry.search || entry.keyword || entry.label || entry.name || ""
    ).trim();
    const label = String(entry.label || entry.name || entry.title || query).trim();
    if (!query && !label) {
      return null;
    }
    const finalQuery = query || label;
    if (isExcludedTerm(label + " " + finalQuery + " " + String(entry.notes || entry.description || entry.hint || ""))) return null;
    return {
      label: label || finalQuery,
      query: finalQuery,
      category: normalizeCategory(entry.category || entry.group || entry.bucket, fallbackCategory),
      url: buildSearchUrl(finalQuery, entry.url),
      notes: String(entry.notes || entry.description || entry.hint || "").trim(),
      sourceFile: sourceFile || "",
    };
  }

  function extractEntries(payload, fallbackCategory, sourceFile) {
    const out = [];
    if (!payload) return out;

    const pushList = (list, cat) => {
      if (!Array.isArray(list)) return;
      for (let i = 0; i < list.length; i++) {
        const normalized = normalizeEntry(list[i], cat, sourceFile);
        if (normalized) out.push(normalized);
      }
    };

    if (Array.isArray(payload)) {
      pushList(payload, fallbackCategory);
      return out;
    }

    if (typeof payload !== "object") {
      return out;
    }

    const topCategory = payload.category || payload.group || fallbackCategory;

    if (Array.isArray(payload.terms)) {
      pushList(payload.terms, topCategory);
    } else if (Array.isArray(payload.items)) {
      pushList(payload.items, topCategory);
    } else if (Array.isArray(payload.searches)) {
      pushList(payload.searches, topCategory);
    } else if (payload.groups && typeof payload.groups === "object" && !Array.isArray(payload.groups)) {
      Object.keys(payload.groups).forEach((groupName) => {
        pushList(payload.groups[groupName], normalizeCategory(groupName, topCategory));
      });
    } else {
      Object.keys(payload).forEach((key) => {
        if (Array.isArray(payload[key]) && CATEGORY_ALIASES[key.trim().toLowerCase()]) {
          pushList(payload[key], normalizeCategory(key, topCategory));
        }
      });
    }

    return out;
  }

  function dedupeEntries(entries) {
    const seen = new Set();
    const unique = [];
    for (let i = 0; i < entries.length; i++) {
      const item = entries[i];
      const key = item.category.toLowerCase() + "::" + item.query.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      unique.push(item);
    }
    return unique;
  }

  function filterEntries(entries, query, category) {
    const q = String(query || "")
      .trim()
      .toLowerCase();
    const activeCat = category && category !== "All" ? normalizeCategory(category) : "All";
    return entries.filter((item) => {
      if (activeCat !== "All" && item.category !== activeCat) {
        return false;
      }
      if (!q) return true;
      const haystack = (item.label + " " + item.query + " " + item.category + " " + item.notes).toLowerCase();
      return haystack.indexOf(q) !== -1;
    });
  }

  function groupEntries(entries) {
    const grouped = {};
    CATEGORIES.forEach((cat) => {
      grouped[cat] = [];
    });
    entries.forEach((item) => {
      const cat = normalizeCategory(item.category);
      if (!grouped[cat]) grouped[cat] = [];
      grouped[cat].push(item);
    });
    return grouped;
  }

  function injectStyles() {
    if (typeof document === "undefined" || document.getElementById(STYLE_ID)) {
      return;
    }
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = [
      ".sgw-panel{font-family:var(--ar-sans,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif);",
      "background:var(--ar-surface,#fbf8f2);color:var(--ar-ink,#242320);",
      "border:1px solid var(--ar-border,#d9d0be);border-radius:var(--ar-radius,12px);",
      "box-shadow:var(--ar-shadow,0 2px 10px rgba(36,35,32,0.06));padding:18px 20px;margin:16px 0;}",
      ".sgw-header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px;margin-bottom:14px;}",
      ".sgw-eyebrow{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:700;letter-spacing:0.08em;",
      "text-transform:uppercase;color:var(--ar-olive,#2f412f);margin-bottom:4px;}",
      ".sgw-title{font-family:var(--ar-serif,Georgia,'Iowan Old Style',serif);font-size:1.35rem;line-height:1.2;margin:0;color:var(--ar-ink,#242320);}",
      ".sgw-subtitle{font-size:0.88rem;color:var(--ar-muted,#656055);margin:4px 0 0;}",
      ".sgw-controls{display:flex;flex-direction:column;gap:10px;margin-bottom:14px;}",
      ".sgw-search-row{display:flex;flex-wrap:wrap;align-items:center;gap:10px;}",
      ".sgw-search-wrap{position:relative;flex:1 1 240px;max-width:440px;}",
      ".sgw-search-wrap .sgw-icon{position:absolute;left:11px;top:50%;transform:translateY(-50%);color:var(--ar-muted,#656055);pointer-events:none;}",
      ".sgw-search{width:100%;box-sizing:border-box;padding:9px 34px 9px 35px;border-radius:999px;",
      "border:1px solid var(--ar-border,#d9d0be);background:#fffdf8;color:var(--ar-ink,#242320);font-size:0.9rem;outline:none;}",
      ".sgw-search:focus{border-color:var(--ar-olive,#2f412f);box-shadow:0 0 0 3px var(--ar-olive-soft,#e3e8df);}",
      ".sgw-clear{position:absolute;right:8px;top:50%;transform:translateY(-50%);display:inline-flex;align-items:center;justify-content:center;",
      "width:22px;height:22px;border:none;border-radius:999px;background:var(--ar-matte,#ede6d8);color:var(--ar-ink,#242320);cursor:pointer;padding:0;}",
      ".sgw-clear:hover{background:var(--ar-border,#d9d0be);}",
      ".sgw-count{font-size:0.82rem;color:var(--ar-muted,#656055);margin-left:auto;}",
      ".sgw-pills{display:flex;flex-wrap:wrap;gap:7px;}",
      ".sgw-pill{appearance:none;border:1px solid var(--ar-border,#d9d0be);background:var(--ar-bg,#f6f1e7);",
      "color:var(--ar-ink,#242320);border-radius:999px;padding:6px 12px;font-size:0.82rem;font-weight:600;cursor:pointer;",
      "transition:background-color .15s ease,border-color .15s ease,color .15s ease;}",
      ".sgw-pill:hover{border-color:var(--ar-olive,#2f412f);background:var(--ar-olive-soft,#e3e8df);}",
      ".sgw-pill[aria-pressed='true']{background:var(--ar-olive,#2f412f);border-color:var(--ar-olive,#2f412f);color:#fbf8f2;}",
      ".sgw-notice{display:flex;align-items:flex-start;gap:8px;background:var(--ar-amber-bg,#f3e6cb);",
      "color:var(--ar-amber-ink,#6e4f16);border:1px solid rgba(110,79,22,0.18);border-radius:10px;",
      "padding:9px 12px;font-size:0.83rem;line-height:1.4;margin-bottom:14px;}",
      ".sgw-notice .sgw-icon{flex:0 0 auto;margin-top:2px;}",
      ".sgw-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;}",
      ".sgw-group{background:#fffdf8;border:1px solid var(--ar-border,#d9d0be);border-radius:10px;padding:12px 14px;}",
      ".sgw-group-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;",
      "padding-bottom:7px;border-bottom:1px solid var(--ar-matte,#ede6d8);}",
      ".sgw-group-title{font-family:var(--ar-serif,Georgia,'Iowan Old Style',serif);font-size:1rem;margin:0;color:var(--ar-olive,#2f412f);}",
      ".sgw-group-count{font-size:0.75rem;font-weight:700;color:var(--ar-olive,#2f412f);background:var(--ar-olive-soft,#e3e8df);",
      "padding:2px 8px;border-radius:999px;}",
      ".sgw-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px;}",
      ".sgw-item{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 9px;",
      "border-radius:8px;background:var(--ar-surface,#fbf8f2);border:1px solid transparent;transition:border-color .15s ease,background-color .15s ease;}",
      ".sgw-item:hover{border-color:var(--ar-border,#d9d0be);background:var(--ar-bg,#f6f1e7);}",
      ".sgw-item-copy{min-width:0;display:flex;flex-direction:column;gap:2px;}",
      ".sgw-item-label{font-size:0.88rem;font-weight:600;color:var(--ar-ink,#242320);overflow-wrap:anywhere;}",
      ".sgw-item-note{font-size:0.76rem;color:var(--ar-muted,#656055);overflow-wrap:anywhere;}",
      ".sgw-launch{flex:0 0 auto;display:inline-flex;align-items:center;gap:5px;text-decoration:none;",
      "font-size:0.78rem;font-weight:700;color:#fbf8f2;background:var(--ar-olive,#2f412f);",
      "padding:6px 10px;border-radius:999px;white-space:nowrap;transition:background-color .15s ease;}",
      ".sgw-launch:hover{background:var(--ar-olive-hover,#3f543d);}",
      ".sgw-launch:focus-visible{outline:2px solid var(--ar-olive,#2f412f);outline-offset:2px;}",
      ".sgw-empty{background:var(--ar-bg,#f6f1e7);border:1px dashed var(--ar-border,#d9d0be);border-radius:10px;",
      "padding:18px 16px;text-align:center;color:var(--ar-muted,#656055);font-size:0.9rem;}",
      ".sgw-empty p{margin:0 0 10px;}",
      ".sgw-empty code{font-size:0.82rem;background:var(--ar-matte,#ede6d8);color:var(--ar-ink,#242320);padding:2px 6px;border-radius:4px;}",
      ".sgw-sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;}",
      "@media (max-width:600px){.sgw-panel{padding:14px;}.sgw-item{flex-direction:column;align-items:flex-start;}.sgw-launch{align-self:flex-start;}}",
    ].join("");
    document.head.appendChild(style);
  }

  async function loadTerms(options) {
    const opts = options || {};
    const fetchFn = opts.fetchFn || (typeof fetch === "function" ? fetch.bind(globalThis) : null);
    const sources = Array.isArray(opts.sources) && opts.sources.length > 0 ? opts.sources : DEFAULT_FILES;
    const loadedFiles = [];
    const missingFiles = [];
    const collected = [];

    if (Array.isArray(opts.data) && opts.data.length > 0) {
      collected.push.apply(collected, extractEntries(opts.data, undefined, "inline"));
      return {
        entries: dedupeEntries(collected),
        loadedFiles: ["inline"],
        missingFiles: [],
      };
    }

    if (!fetchFn) {
      return {
        entries: [],
        loadedFiles: [],
        missingFiles: sources.map((s) => (typeof s === "string" ? s : s.file)),
      };
    }

    const tasks = sources.map(async (source) => {
      const file = typeof source === "string" ? source : source.file;
      const category = typeof source === "string" ? undefined : source.category;
      const res = await fetchFn(file, { cache: "no-store" });
      if (!res || !res.ok) {
        return { ok: false, file };
      }
      const json = await res.json();
      return { ok: true, file, category, json };
    });

    const results = await Promise.allSettled(tasks);
    results.forEach((result, idx) => {
      const fallbackFile = typeof sources[idx] === "string" ? sources[idx] : sources[idx].file;
      if (result.status !== "fulfilled" || !result.value || !result.value.ok) {
        missingFiles.push(fallbackFile);
        return;
      }
      loadedFiles.push(result.value.file);
      const parsed = extractEntries(result.value.json, result.value.category, result.value.file);
      collected.push.apply(collected, parsed);
    });

    return {
      entries: dedupeEntries(collected),
      loadedFiles,
      missingFiles,
    };
  }

  function renderMarkup(state) {
    const filtered = filterEntries(state.entries, state.query, state.category);
    const grouped = groupEntries(filtered);
    const activeCategories =
      state.category === "All" ? CATEGORIES : CATEGORIES.filter((c) => c === state.category);

    const pillsHtml = ["All"]
      .concat(CATEGORIES)
      .map((cat) => {
        const isActive = state.category === cat;
        const count =
          cat === "All"
            ? state.entries.length
            : state.entries.filter((e) => e.category === cat).length;
        return (
          '<button type="button" class="sgw-pill" data-sgw-category="' +
          escapeHtml(cat) +
          '" aria-pressed="' +
          (isActive ? "true" : "false") +
          '">' +
          escapeHtml(cat) +
          (count > 0 ? " (" + count + ")" : "") +
          "</button>"
        );
      })
      .join("");

    let noticeHtml = "";
    if (state.loadedFiles.length > 0 && state.missingFiles.length > 0) {
      noticeHtml =
        '<div class="sgw-notice" role="status">' +
        svgInfo() +
        "<span>Loaded " +
        state.loadedFiles.length +
        " of " +
        (state.loadedFiles.length + state.missingFiles.length) +
        " term lists. Missing files are skipped gracefully until added.</span>" +
        "</div>";
    }

    let bodyHtml = "";
    if (state.entries.length === 0) {
      bodyHtml =
        '<div class="sgw-empty">' +
        "<p>No ShopGoodwill term files are available yet. Add JSON files under <code>data/shopgoodwill_terms_*.json</code> to populate the grouped launcher.</p>" +
        '<a class="sgw-launch" href="' +
        escapeHtml(buildSearchUrl("vintage")) +
        '" target="_blank" rel="noopener noreferrer">' +
        "<span>Open on ShopGoodwill</span>" +
        svgExternal() +
        "</a>" +
        "</div>";
    } else if (filtered.length === 0) {
      bodyHtml =
        '<div class="sgw-empty">' +
        "<p>No saved search terms match <strong>" +
        escapeHtml(state.query || state.category) +
        "</strong>.</p>" +
        '<a class="sgw-launch" href="' +
        escapeHtml(buildSearchUrl(state.query || "vintage")) +
        '" target="_blank" rel="noopener noreferrer">' +
        "<span>Search on ShopGoodwill</span>" +
        svgExternal() +
        "</a>" +
        "</div>";
    } else {
      const groupCards = activeCategories
        .filter((cat) => grouped[cat] && grouped[cat].length > 0)
        .map((cat) => {
          const itemsHtml = grouped[cat]
            .map(
              (item) =>
                '<li class="sgw-item">' +
                '<div class="sgw-item-copy">' +
                '<span class="sgw-item-label">' +
                escapeHtml(item.label) +
                "</span>" +
                (item.notes
                  ? '<span class="sgw-item-note">' + escapeHtml(item.notes) + "</span>"
                  : "") +
                "</div>" +
                '<a class="sgw-launch" href="' +
                escapeHtml(item.url) +
                '" target="_blank" rel="noopener noreferrer" aria-label="Open ' +
                escapeHtml(item.label) +
                ' on ShopGoodwill (opens in new tab)">' +
                "<span>Open on ShopGoodwill</span>" +
                svgExternal() +
                "</a>" +
                "</li>"
            )
            .join("");

          return (
            '<div class="sgw-group" data-sgw-group="' +
            escapeHtml(cat) +
            '">' +
            '<div class="sgw-group-head">' +
            '<h3 class="sgw-group-title">' +
            escapeHtml(cat) +
            "</h3>" +
            '<span class="sgw-group-count">' +
            grouped[cat].length +
            "</span>" +
            "</div>" +
            '<ul class="sgw-list">' +
            itemsHtml +
            "</ul>" +
            "</div>"
          );
        })
        .join("");
      bodyHtml = '<div class="sgw-groups">' + groupCards + "</div>";
    }

    return (
      '<section class="sgw-panel" aria-label="ShopGoodwill Search Launcher">' +
      '<div class="sgw-header">' +
      "<div>" +
      '<div class="sgw-eyebrow">' +
      svgTag() +
      "<span>ShopGoodwill Launcher</span>" +
      "</div>" +
      '<h2 class="sgw-title">ShopGoodwill Search Launcher</h2>' +
      '<p class="sgw-subtitle">Jump straight into curated ShopGoodwill searches grouped by wardrobe category.</p>' +
      "</div>" +
      "</div>" +
      '<div class="sgw-controls">' +
      '<div class="sgw-search-row">' +
      '<div class="sgw-search-wrap">' +
      '<label class="sgw-sr-only" for="sgw-panel-search">Filter ShopGoodwill search terms</label>' +
      svgSearch() +
      '<input id="sgw-panel-search" class="sgw-search" type="search" placeholder="Filter terms (e.g., Levi\'s, leather bag, wool coat)..." value="' +
      escapeHtml(state.query) +
      '" autocomplete="off" />' +
      (state.query
        ? '<button type="button" class="sgw-clear" data-sgw-clear="true" aria-label="Clear search">' +
          svgClose() +
          "</button>"
        : "") +
      "</div>" +
      '<span class="sgw-count" aria-live="polite">' +
      filtered.length +
      " of " +
      state.entries.length +
      " search " +
      (state.entries.length === 1 ? "link" : "links") +
      "</span>" +
      "</div>" +
      '<nav class="sgw-pills" aria-label="ShopGoodwill categories">' +
      pillsHtml +
      "</nav>" +
      "</div>" +
      noticeHtml +
      bodyHtml +
      "</section>"
    );
  }

  async function mount(container, options) {
    if (typeof document === "undefined") {
      return null;
    }
    const target = typeof container === "string" ? document.querySelector(container) : container;
    if (!target) {
      return null;
    }

    injectStyles();

    const loaded = await loadTerms(options);
    const state = {
      entries: loaded.entries,
      loadedFiles: loaded.loadedFiles,
      missingFiles: loaded.missingFiles,
      query: "",
      category: "All",
    };

    function update() {
      const prevInput = target.querySelector("#sgw-panel-search");
      const hadFocus = prevInput && document.activeElement === prevInput;
      const selStart = prevInput && typeof prevInput.selectionStart === "number" ? prevInput.selectionStart : null;

      target.innerHTML = renderMarkup(state);

      const input = target.querySelector("#sgw-panel-search");
      if (input) {
        input.addEventListener("input", function (event) {
          state.query = event.target.value || "";
          update();
        });
        if (hadFocus) {
          input.focus();
          if (selStart !== null && typeof input.setSelectionRange === "function") {
            input.setSelectionRange(selStart, selStart);
          }
        }
      }

      const clearBtn = target.querySelector("[data-sgw-clear]");
      if (clearBtn) {
        clearBtn.addEventListener("click", function () {
          state.query = "";
          update();
          const nextInput = target.querySelector("#sgw-panel-search");
          if (nextInput) nextInput.focus();
        });
      }

      const pills = target.querySelectorAll("[data-sgw-category]");
      pills.forEach(function (pill) {
        pill.addEventListener("click", function () {
          state.category = pill.getAttribute("data-sgw-category") || "All";
          update();
        });
      });
    }

    update();
    return {
      getState: function () {
        return {
          entries: state.entries.slice(),
          loadedFiles: state.loadedFiles.slice(),
          missingFiles: state.missingFiles.slice(),
          query: state.query,
          category: state.category,
        };
      },
      setQuery: function (nextQuery) {
        state.query = String(nextQuery || "");
        update();
      },
      setCategory: function (nextCategory) {
        state.category = nextCategory && nextCategory !== "All" ? normalizeCategory(nextCategory) : "All";
        update();
      },
    };
  }

  function getOrCreateContainer() {
    if (typeof document === "undefined") {
      return null;
    }
    const existing = document.getElementById(ROOT_ID);
    if (existing) {
      return existing;
    }
    if (!document.body) {
      return null;
    }
    const container = document.createElement("div");
    container.id = ROOT_ID;
    container.setAttribute("data-sgw-automount", "true");
    container.style.cssText =
      "max-width:1280px;margin:20px auto;padding:0 16px;box-sizing:border-box;clear:both;";

    const main = document.querySelector("main");
    const footer = document.querySelector("footer");
    if (main) {
      main.appendChild(container);
    } else if (footer && footer.parentNode === document.body) {
      document.body.insertBefore(container, footer);
    } else {
      document.body.appendChild(container);
    }
    return container;
  }

  function autoInit(options) {
    if (typeof document === "undefined") {
      return Promise.resolve(null);
    }
    if (document.querySelector("section.sgw-panel")) {
      return Promise.resolve(null);
    }
    const existingRoot = document.getElementById(ROOT_ID);
    if (existingRoot && existingRoot.getAttribute("data-sgw-mounted") === "true") {
      return Promise.resolve(null);
    }
    const container = getOrCreateContainer();
    if (!container) {
      return Promise.resolve(null);
    }
    container.setAttribute("data-sgw-mounted", "true");
    return mount(container, options).catch(function () {
      container.removeAttribute("data-sgw-mounted");
      return null;
    });
  }

  return {
    CATEGORIES: CATEGORIES.slice(),
    DEFAULT_FILES: DEFAULT_FILES.slice(),
    normalizeCategory,
    buildSearchUrl,
    extractEntries,
    dedupeEntries,
    filterEntries,
    groupEntries,
    loadTerms,
    renderMarkup,
    mount,
    autoInit,
    isExcludedTerm,
  };
});
