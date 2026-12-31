/*
 * Quick UX & Keyboard Shortcuts module for Attic Radar (vint-discovery-engine).
 * Standalone, zero-API-key, vanilla JS enhancement (no index.html edits needed).
 *
 * - `/` focuses the primary search bar (#searchInput, with fallbacks).
 * - `Esc` closes open modals/panels (#detailModal, #compareModal, #arNotificationsPanel).
 * - `1`-`6` switches primary tabs (ignoring inputs/textareas/selects/contenteditable & modifiers).
 * - Gentle, accessible aria-live toast feedback (self-injected CSS).
 * - Optional one-tap quick-filter pill helpers (category, board, clear filters).
 * - Touches ZERO localStorage keys.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.AtticRadarQuickUX = api;
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", function () { api.init(); }, { once: true });
      } else {
        api.init();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var STYLE_ID = "ar-quick-ux-styles";
  var TOAST_ID = "ar-quick-ux-toast";
  var TOAST_DEFAULT_MS = 1800;

  var PRIMARY_TABS = [
    { key: "1", view: "overview", label: "Discover" },
    { key: "2", view: "finds", label: "Shop all" },
    { key: "3", view: "matches", label: "Board matches" },
    { key: "4", view: "refs", label: "Pinterest refs" },
    { key: "5", view: "saved", label: "Saved finds" },
    { key: "6", view: "sales", label: "Local sales" },
  ];

  var DEFAULT_QUICK_FILTERS = [
    { label: "All", category: "all" },
    { label: "Handbags", category: "handbag" },
    { label: "Shoes", category: "shoe" },
    { label: "Clothing", category: "clothing" },
    { label: "Jewelry", category: "jewelry" },
    { label: "Other", category: "other" },
  ];

  var SEARCH_SELECTORS = [
    "#searchInput",
    "#marketQuickQuery",
    "#marketSearchFilter",
    'input[type="search"]',
  ];

  var MODAL_CLOSERS = [
    { container: "#detailModal", closeBtn: "#detailModal [data-close-detail], #detailModal .detail-close" },
    { container: "#compareModal", closeBtn: "#compareModal [data-close-compare], #compareModal .detail-close" },
    { container: "#arNotificationsPanel", closeBtn: "#arNotifClose, #arNotificationsPanel .ar-notif-close" },
  ];

  var state = {
    initialized: false,
    toastTimer: null,
    keydownHandler: null,
    options: { enableToasts: true, enableShortcuts: true, toastDuration: TOAST_DEFAULT_MS },
  };

  function isEditableElement(el) {
    if (!el || el.nodeType !== 1) return false;
    var tag = (el.tagName || "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (el.isContentEditable) return true;
    var role = typeof el.getAttribute === "function" ? el.getAttribute("role") : "";
    return role === "textbox" || role === "searchbox" || role === "combobox";
  }

  function hasModifier(event) {
    return Boolean(event && (event.ctrlKey || event.metaKey || event.altKey));
  }

  function isVisible(el) {
    if (!el || el.hidden) return false;
    if (typeof el.hasAttribute === "function" && el.hasAttribute("hidden")) return false;
    if (typeof el.getAttribute === "function" && el.getAttribute("aria-hidden") === "true") return false;
    if (el.classList && el.classList.contains("is-open")) return true;
    if (typeof window !== "undefined" && typeof window.getComputedStyle === "function") {
      var style = window.getComputedStyle(el);
      if (style.display === "none" || style.visibility === "hidden") return false;
    }
    return true;
  }

  function injectStyles(doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc || !doc.head || doc.getElementById(STYLE_ID)) return;
    var style = doc.createElement("style");
    style.id = STYLE_ID;
    style.textContent = [
      ".ar-quick-toast{position:fixed;left:50%;bottom:20px;transform:translate(-50%,10px);z-index:9999;max-width:min(90vw,360px);padding:8px 14px;border-radius:999px;background:rgba(24,24,27,.92);color:#fafafa;font:500 13px/1.35 system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.18);opacity:0;pointer-events:none;transition:opacity 180ms ease,transform 180ms ease;}",
      ".ar-quick-toast.is-visible{opacity:1;transform:translate(-50%,0);}",
      ".ar-quick-pills{display:flex;flex-wrap:wrap;gap:6px;align-items:center;}",
      ".ar-quick-pill{appearance:none;border:1px solid rgba(24,24,27,.16);background:#fff;color:#18181b;border-radius:999px;padding:5px 11px;font:500 12px/1.2 system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;cursor:pointer;transition:background-color 140ms ease,border-color 140ms ease,color 140ms ease;}",
      ".ar-quick-pill:hover{background:#f4f4f5;border-color:rgba(24,24,27,.3);}",
      ".ar-quick-pill:focus-visible{outline:2px solid #2563eb;outline-offset:2px;}",
      ".ar-quick-pill.is-active{background:#18181b;border-color:#18181b;color:#fff;}",
      "@media(prefers-reduced-motion:reduce){.ar-quick-toast,.ar-quick-pill{transition:none;}}",
    ].join("\n");
    doc.head.appendChild(style);
  }

  function showToast(message, durationMs) {
    if (!state.options.enableToasts || !message) return null;
    if (typeof document === "undefined" || !document.body) return null;
    injectStyles(document);
    var toast = document.getElementById(TOAST_ID);
    if (!toast) {
      toast = document.createElement("div");
      toast.id = TOAST_ID;
      toast.className = "ar-quick-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      toast.setAttribute("aria-atomic", "true");
      document.body.appendChild(toast);
    }
    toast.textContent = String(message);
    if (typeof toast.offsetHeight === "number") void toast.offsetHeight;
    toast.classList.add("is-visible");
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(function () {
      toast.classList.remove("is-visible");
      state.toastTimer = null;
    }, typeof durationMs === "number" ? durationMs : state.options.toastDuration);
    return toast;
  }

  function findSearchInput(doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    for (var i = 0; i < SEARCH_SELECTORS.length; i++) {
      var el = doc.querySelector(SEARCH_SELECTORS[i]);
      if (el && isVisible(el)) return el;
    }
    return doc.querySelector("#searchInput");
  }

  function focusSearch(doc) {
    var input = findSearchInput(doc);
    if (!input) return false;
    if (typeof input.focus === "function") input.focus({ preventScroll: false });
    if (typeof input.select === "function") input.select();
    showToast("Search focused (/)");
    return true;
  }

  function closeOpenModals(doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc) return false;
    var closedAny = false;
    for (var i = 0; i < MODAL_CLOSERS.length; i++) {
      var spec = MODAL_CLOSERS[i];
      var container = doc.querySelector(spec.container);
      if (!container || !isVisible(container)) continue;
      var closeBtn = doc.querySelector(spec.closeBtn);
      if (closeBtn && typeof closeBtn.click === "function") {
        closeBtn.click();
      } else {
        container.hidden = true;
        container.classList.remove("is-open");
      }
      closedAny = true;
    }
    if (!closedAny) {
      var fallback = doc.querySelector(".modal-backdrop:not([hidden]), [role='dialog'][aria-modal='true']:not([hidden])");
      if (fallback && isVisible(fallback)) {
        var btn = fallback.querySelector("[data-close-detail], [data-close-compare], .detail-close, button[aria-label^='Close']");
        if (btn && typeof btn.click === "function") btn.click();
        else fallback.hidden = true;
        closedAny = true;
      }
    }
    if (closedAny) showToast("Closed modal (Esc)");
    return closedAny;
  }

  function switchTabByIndex(index, doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc) return false;
    var tab = PRIMARY_TABS[index - 1];
    if (!tab) return false;
    var btn = doc.querySelector('nav.nav button[data-view="' + tab.view + '"]') ||
      doc.querySelector('button[data-view="' + tab.view + '"]');
    if (!btn || typeof btn.click !== "function") return false;
    btn.click();
    showToast("Switched to " + tab.label + " (" + tab.key + ")");
    return true;
  }

  function applyCategoryFilter(category, doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc || !category) return false;
    var btn = doc.querySelector('button.filter[data-category="' + category + '"]');
    if (!btn || typeof btn.click !== "function") return false;
    btn.click();
    showToast("Filter: " + (btn.textContent || category).trim());
    return true;
  }

  function applyBoardFilter(board, doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc) return false;
    var value = board == null ? "" : String(board);
    var btn = doc.querySelector('button.filter[data-board-filter="' + value + '"]');
    if (!btn || typeof btn.click !== "function") return false;
    btn.click();
    showToast("Board: " + (btn.textContent || value || "All boards").trim());
    return true;
  }

  function clearFilters(doc) {
    doc = doc || (typeof document !== "undefined" ? document : null);
    if (!doc) return false;
    var clearBtn = doc.querySelector("#clearFilters, button.clear-filters");
    if (clearBtn && typeof clearBtn.click === "function") {
      clearBtn.click();
      showToast("Filters cleared");
      return true;
    }
    return applyCategoryFilter("all", doc);
  }

  function createQuickFilterPills(container, filters, options) {
    if (typeof document === "undefined") return null;
    var target = typeof container === "string" ? document.querySelector(container) : container;
    if (!target) return null;
    injectStyles(document);
    options = options || {};
    var items = Array.isArray(filters) && filters.length ? filters : DEFAULT_QUICK_FILTERS;
    var bar = document.createElement("div");
    bar.className = "ar-quick-pills";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", options.ariaLabel || "Quick filters");
    items.forEach(function (item) {
      var pill = document.createElement("button");
      pill.type = "button";
      pill.className = "ar-quick-pill" + (item.active ? " is-active" : "");
      pill.textContent = item.label;
      pill.addEventListener("click", function () {
        var pills = bar.querySelectorAll(".ar-quick-pill");
        for (var j = 0; j < pills.length; j++) pills[j].classList.remove("is-active");
        pill.classList.add("is-active");
        if (typeof item.onClick === "function") item.onClick(item);
        else if (item.category) applyCategoryFilter(item.category);
        else if (Object.prototype.hasOwnProperty.call(item, "board")) applyBoardFilter(item.board);
        else if (item.action === "clear") clearFilters();
      });
      bar.appendChild(pill);
    });
    if (options.replace) target.innerHTML = "";
    target.appendChild(bar);
    return bar;
  }

  function handleKeydown(event) {
    if (!state.options.enableShortcuts || !event || event.defaultPrevented) return false;
    var key = event.key;
    if (key === "Escape") {
      var closed = closeOpenModals();
      if (closed) event.preventDefault();
      return closed;
    }
    if (hasModifier(event)) return false;
    var target = event.target || (typeof document !== "undefined" ? document.activeElement : null);
    if (isEditableElement(target)) return false;
    if (key === "/") {
      var focused = focusSearch();
      if (focused) event.preventDefault();
      return focused;
    }
    if (/^[1-6]$/.test(key)) {
      var switched = switchTabByIndex(Number(key));
      if (switched) event.preventDefault();
      return switched;
    }
    return false;
  }

  function init(options) {
    if (options && typeof options === "object") {
      if (typeof options.enableToasts === "boolean") state.options.enableToasts = options.enableToasts;
      if (typeof options.enableShortcuts === "boolean") state.options.enableShortcuts = options.enableShortcuts;
      if (typeof options.toastDuration === "number" && options.toastDuration > 0) state.options.toastDuration = options.toastDuration;
    }
    if (state.initialized || typeof document === "undefined") return api;
    injectStyles(document);
    state.keydownHandler = handleKeydown;
    document.addEventListener("keydown", state.keydownHandler);
    state.initialized = true;
    return api;
  }

  function destroy() {
    if (state.keydownHandler && typeof document !== "undefined") {
      document.removeEventListener("keydown", state.keydownHandler);
    }
    if (state.toastTimer) {
      clearTimeout(state.toastTimer);
      state.toastTimer = null;
    }
    state.keydownHandler = null;
    state.initialized = false;
  }

  var api = {
    PRIMARY_TABS: PRIMARY_TABS,
    DEFAULT_QUICK_FILTERS: DEFAULT_QUICK_FILTERS,
    init: init,
    destroy: destroy,
    handleKeydown: handleKeydown,
    isEditableElement: isEditableElement,
    focusSearch: focusSearch,
    closeOpenModals: closeOpenModals,
    switchTabByIndex: switchTabByIndex,
    showToast: showToast,
    applyCategoryFilter: applyCategoryFilter,
    applyBoardFilter: applyBoardFilter,
    clearFilters: clearFilters,
    createQuickFilterPills: createQuickFilterPills,
  };
  return api;
});


/* Load the optional Pinterest-led vintage handbag workspace without coupling it
   to the shared dashboard UI module. */
(function () {
  "use strict";
  function ensureVintageBagRadar() {
    if (typeof document === "undefined" || !document.body ||
        document.documentElement.dataset.arVintageBagRadarLoaded) return;
    if (!document.querySelector("#collection .market-panel")) return;
    document.documentElement.dataset.arVintageBagRadarLoaded = "loading";
    if (!document.querySelector('link[data-ar-vintage-bag-css]')) {
      var style = document.createElement("link");
      style.rel = "stylesheet";
      style.href = "vintage_bag_radar.css";
      style.setAttribute("data-ar-vintage-bag-css", "1");
      document.head.appendChild(style);
    }
    var script = document.createElement("script");
    script.src = "vintage_bag_radar.js";
    script.async = true;
    script.onload = function () { document.documentElement.dataset.arVintageBagRadarLoaded = "ready"; };
    script.onerror = function () {
      delete document.documentElement.dataset.arVintageBagRadarLoaded;
      if (window.console && window.console.warn) window.console.warn("Vintage bag radar could not be loaded.");
    };
    document.body.appendChild(script);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ensureVintageBagRadar, {once:true});
  } else {
    ensureVintageBagRadar();
  }
})();
if (typeof document !== "undefined" && !document.querySelector('script[src="pinterest_match_ui.js"]')) { (document.body || document.head).appendChild(Object.assign(document.createElement("script"), { src: "pinterest_match_ui.js", async: true })); }
