/*
 * Attic Radar Phase 2 — Deal Intelligence (standalone, non-invasive)
 * 1. One-tap eBay Completed/Sold Comps & Terapeak Product Research links
 * 2. "Days sitting" / Offer Readiness badge
 * 3. Two-person Claimed / Watching / Pass coordination + "Hide claimed/sold" toggle
 *
 * Exposes window.AtticRadarDealIntel (and CommonJS module.exports in Node tests).
 */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.AtticRadarDealIntel = api;
    if (root.document && typeof root.document.addEventListener === "function") {
      if (root.document.readyState === "loading") {
        root.document.addEventListener("DOMContentLoaded", () => api.init());
      } else {
        api.init();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const STORAGE_KEY = "attic-radar-deal-status";
  const HIDE_CLAIMED_KEY = "attic-radar-hide-claimed";
  const PROFILE_KEY = "ar-profile";
  const EVENT_UPDATED = "attic-radar:deal-status-updated";
  const FAVORITES_EVENT = "attic-radar:favorites-updated";
  const STATUS_VALUES = ["claimed", "watching", "pass"];
  const STATUS_LABELS = {
    claimed: "Claimed",
    watching: "Watching",
    pass: "Pass",
  };
  const NEGATIVE_KEYWORDS = ["-replica", "-inspired", "-dustbag", "-charm", "-box"];
  const DATE_FIELDS = ["first_seen", "listed_at", "created_at", "date", "listed", "checked"];
  const DAY_MS = 86400000;

  const NOISE_RE = /\b(nwt|nwot|bnwt|bnib|euc|guc|vguc|nib|authentic|100%|guaranteed|rare|htf|hard\s+to\s+find|sold\s+out|listing|bundle|free\s+shipping|ships\s+free|offers\s+welcome|price\s+drop|reduced|obo|look|wow|gorgeous|stunning|cute|lovely|beautiful)\b/gi;
  const SIZE_RE = /\b(size|sz)\s*[:#]?\s*(xxs|xs|s|m|l|xl|xxl|xxxl|os|one\s+size|\d{1,2}(\.\d)?[a-z]?)\b/gi;

  const state = {
    initialized: false,
    statuses: {},
    hideClaimed: false,
    itemIndex: new Map(),
    urlIndex: new Map(),
    observer: null,
    enhanceTimer: null,
    remoteAvailable: null,
  };

  function safeStorageGet(key) {
    try {
      return root && root.localStorage ? root.localStorage.getItem(key) : null;
    } catch (_) {
      return null;
    }
  }

  function safeStorageSet(key, value) {
    try {
      if (root && root.localStorage) {
        root.localStorage.setItem(key, value);
        return true;
      }
    } catch (_) {
      // Ignore storage quota or privacy-mode errors.
    }
    return false;
  }

  function getApiBase() {
    const raw = (root && root.ATTIC_RADAR_API_URL) || "";
    return typeof raw === "string" ? raw.trim().replace(/\/+$/, "") : "";
  }

  function getActivePerson() {
    const raw = safeStorageGet(PROFILE_KEY);
    if (!raw) return "Me";
    const trimmed = String(raw).trim();
    if (!trimmed) return "Me";
    if (trimmed[0] === "{") {
      try {
        const parsed = JSON.parse(trimmed);
        const name = parsed && (parsed.name || parsed.person || parsed.label || parsed.id);
        if (name && String(name).trim()) return String(name).trim().slice(0, 32);
      } catch (_) {
        // Fall through to plain string handling.
      }
    }
    return trimmed.replace(/^["']|["']$/g, "").slice(0, 32) || "Me";
  }

  function normalizeCompQuery(item) {
    const input = typeof item === "string" ? { title: item } : item || {};
    const brand = String(input.brand || "").trim();
    const model = String(input.model || "").trim();
    const title = String(input.title || "").trim();

    let combined = title || [brand, model].filter(Boolean).join(" ");
    if (brand && combined && !combined.toLowerCase().includes(brand.toLowerCase())) {
      combined = brand + " " + combined;
    }
    if (model && combined && !combined.toLowerCase().includes(model.toLowerCase())) {
      combined = combined + " " + model;
    }

    combined = combined
      .replace(/[\u2600-\u27BF\uD83C-\uDBFF\uDC00-\uDFFF]/g, " ")
      .replace(NOISE_RE, " ")
      .replace(SIZE_RE, " ")
      .replace(/[|•·*~!@#$%^&()+=\[\]{};:"'<>?,/\\]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();

    // Deduplicate consecutive or repeated tokens (case-insensitive) and cap length.
    const seen = new Set();
    const tokens = [];
    for (const tok of combined.split(" ")) {
      if (!tok) continue;
      if (tok.startsWith("-")) continue;
      const key = tok.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      tokens.push(tok);
      if (tokens.length >= 10) break;
    }

    const cleaned = tokens.join(" ").trim();
    return cleaned.slice(0, 96).trim();
  }

  function buildCompQueryWithNegatives(item) {
    const base = normalizeCompQuery(item);
    if (!base) return "";
    return [base].concat(NEGATIVE_KEYWORDS).join(" ");
  }

  function buildEbaySoldUrl(item) {
    const query = buildCompQueryWithNegatives(item);
    if (!query) return "";
    const params = new URLSearchParams({
      _nkw: query,
      LH_Sold: "1",
      LH_Complete: "1",
      _sop: "13",
    });
    return "https://www.ebay.com/sch/i.html?" + params.toString();
  }

  function buildTerapeakUrl(item) {
    const query = buildCompQueryWithNegatives(item);
    if (!query) return "";
    const params = new URLSearchParams({
      marketplace: "EBAY-US",
      keywords: query,
      dayRange: "90",
      tabName: "SOLD",
    });
    return "https://www.ebay.com/sh/research?" + params.toString();
  }

  function parseTimestamp(value) {
    if (value === null || value === undefined || value === "") return null;
    if (typeof value === "number" && Number.isFinite(value)) {
      if (value <= 0) return null;
      return value < 1e12 ? value * 1000 : value;
    }
    const raw = String(value).trim();
    if (!raw) return null;
    if (/^\d{10,13}$/.test(raw)) {
      const n = Number(raw);
      return raw.length === 10 ? n * 1000 : n;
    }
    const parsed = Date.parse(raw);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function resolveListingDate(item) {
    if (!item || typeof item !== "object") return null;
    for (const field of DATE_FIELDS) {
      const ts = parseTimestamp(item[field]);
      if (ts !== null) return { field, timestamp: ts };
    }
    return null;
  }

  function computeDaysSitting(item, nowMs) {
    const resolved = resolveListingDate(item);
    if (!resolved) return null;
    const ref = typeof nowMs === "number" && Number.isFinite(nowMs) ? nowMs : Date.now();
    const diff = ref - resolved.timestamp;
    if (!Number.isFinite(diff) || diff < -DAY_MS) return null;
    return Math.max(0, Math.floor(diff / DAY_MS));
  }

  function getSittingBadge(item, nowMs) {
    const days = computeDaysSitting(item, nowMs);
    if (days === null) return null;
    if (days >= 30) {
      return { days, label: "Sitting " + days + "d · Offer target", level: "offer-target" };
    }
    if (days >= 14) {
      return { days, label: "Sitting " + days + "d", level: "sitting" };
    }
    if (days < 3) {
      return { days, label: "New · <3d", level: "fresh" };
    }
    return { days, label: "Listed " + days + "d", level: "recent" };
  }

  function loadStatusesFromStorage() {
    const raw = safeStorageGet(STORAGE_KEY);
    if (!raw) return {};
    try {
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
      const cleaned = {};
      for (const [id, entry] of Object.entries(parsed)) {
        if (!id || !entry || typeof entry !== "object") continue;
        const st = String(entry.status || "").toLowerCase();
        if (!STATUS_VALUES.includes(st)) continue;
        cleaned[String(id)] = {
          status: st,
          by: String(entry.by || "Me").slice(0, 32),
          updatedAt: String(entry.updatedAt || ""),
        };
      }
      return cleaned;
    } catch (_) {
      return {};
    }
  }

  function persistStatuses(statuses) {
    state.statuses = statuses;
    safeStorageSet(STORAGE_KEY, JSON.stringify(statuses));
  }

  function dispatchEvent(name, detail) {
    try {
      if (root && typeof root.dispatchEvent === "function" && typeof root.CustomEvent === "function") {
        root.dispatchEvent(new root.CustomEvent(name, { detail }));
      }
    } catch (_) {
      // Ignore in minimal environments.
    }
  }

  function getItemStatus(id) {
    if (!id) return null;
    return state.statuses[String(id)] || null;
  }

  function setItemStatus(id, status, options) {
    const key = String(id || "").trim();
    if (!key) return null;
    const opts = options || {};
    const nextStatuses = Object.assign({}, state.statuses);
    const normalized = status ? String(status).toLowerCase() : "";

    let nextEntry = null;
    if (!normalized) {
      delete nextStatuses[key];
    } else if (STATUS_VALUES.includes(normalized)) {
      nextEntry = {
        status: normalized,
        by: String(opts.by || getActivePerson()).slice(0, 32),
        updatedAt: opts.updatedAt || new Date().toISOString(),
      };
      nextStatuses[key] = nextEntry;
    } else {
      return getItemStatus(key);
    }

    persistStatuses(nextStatuses);
    dispatchEvent(EVENT_UPDATED, { id: key, entry: nextEntry, statuses: Object.assign({}, nextStatuses) });

    if (!opts.skipRemote) {
      pushStatusRemote(key, nextEntry);
    }
    return nextEntry;
  }

  function shouldHideCard(entry, isSold) {
    if (isSold) return true;
    if (!entry) return false;
    return entry.status === "claimed" || entry.status === "pass";
  }

  function mergeRemoteStatuses(remoteMap) {
    if (!remoteMap || typeof remoteMap !== "object") return false;
    let changed = false;
    const next = Object.assign({}, state.statuses);
    for (const [id, remoteEntry] of Object.entries(remoteMap)) {
      if (!id || !remoteEntry || typeof remoteEntry !== "object") continue;
      const st = String(remoteEntry.status || "").toLowerCase();
      if (!STATUS_VALUES.includes(st)) continue;
      const localEntry = next[id];
      const remoteTs = parseTimestamp(remoteEntry.updatedAt) || 0;
      const localTs = localEntry ? parseTimestamp(localEntry.updatedAt) || 0 : -1;
      if (remoteTs >= localTs) {
        next[id] = {
          status: st,
          by: String(remoteEntry.by || "Shared").slice(0, 32),
          updatedAt: String(remoteEntry.updatedAt || ""),
        };
        changed = true;
      }
    }
    if (changed) {
      persistStatuses(next);
      dispatchEvent(EVENT_UPDATED, { id: null, entry: null, statuses: Object.assign({}, next), source: "remote" });
    }
    return changed;
  }

  async function syncFromRemote() {
    const api = getApiBase();
    if (!api || typeof root.fetch !== "function") return false;
    try {
      const res = await root.fetch(api + "/api/deal-status", {
        method: "GET",
        headers: { Accept: "application/json" },
      });
      if (!res || !res.ok) {
        state.remoteAvailable = false;
        return false;
      }
      state.remoteAvailable = true;
      const payload = await res.json();
      const map = payload && (payload.statuses || payload.items || payload);
      return mergeRemoteStatuses(map);
    } catch (_) {
      state.remoteAvailable = false;
      return false;
    }
  }

  async function pushStatusRemote(id, entry) {
    const api = getApiBase();
    if (!api || typeof root.fetch !== "function" || state.remoteAvailable === false) return false;
    try {
      const res = await root.fetch(api + "/api/deal-status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, entry }),
      });
      if (!res || !res.ok) {
        state.remoteAvailable = false;
        return false;
      }
      state.remoteAvailable = true;
      return true;
    } catch (_) {
      state.remoteAvailable = false;
      return false;
    }
  }

  function injectStyles() {
    const doc = root && root.document;
    if (!doc || doc.getElementById("ar-deal-intel-styles")) return;
    const style = doc.createElement("style");
    style.id = "ar-deal-intel-styles";
    style.textContent = [
      ".ar-deal-intel{margin-top:8px;padding-top:8px;border-top:1px solid rgba(15,23,42,.08);display:flex;flex-direction:column;gap:6px;font-size:12px;}",
      ".ar-deal-intel-row{display:flex;flex-wrap:wrap;align-items:center;gap:6px;}",
      ".ar-deal-badge{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;line-height:1.4;letter-spacing:.01em;}",
      ".ar-deal-badge--offer-target{background:#fef3c7;color:#92400e;border:1px solid #f59e0b55;}",
      ".ar-deal-badge--sitting{background:#e0f2fe;color:#075985;border:1px solid #0284c744;}",
      ".ar-deal-badge--fresh{background:#dcfce7;color:#166534;border:1px solid #16a34a44;}",
      ".ar-deal-badge--recent{background:#f1f5f9;color:#475569;border:1px solid #cbd5e1;}",
      ".ar-deal-comp-link{display:inline-flex;align-items:center;gap:3px;padding:3px 8px;border-radius:6px;border:1px solid #cbd5e1;background:#fff;color:#1e293b;text-decoration:none;font-size:11px;font-weight:600;}",
      ".ar-deal-comp-link:hover{background:#f8fafc;border-color:#94a3b8;}",
      ".ar-deal-comp-note{font-size:10px;color:#64748b;}",
      ".ar-deal-status-btn{padding:2px 8px;border-radius:999px;border:1px solid #cbd5e1;background:#fff;color:#334155;font-size:11px;font-weight:600;cursor:pointer;}",
      ".ar-deal-status-btn:hover{background:#f8fafc;}",
      ".ar-deal-status-btn.is-active[data-deal-status='claimed']{background:#111827;color:#fff;border-color:#111827;}",
      ".ar-deal-status-btn.is-active[data-deal-status='watching']{background:#2563eb;color:#fff;border-color:#2563eb;}",
      ".ar-deal-status-btn.is-active[data-deal-status='pass']{background:#64748b;color:#fff;border-color:#64748b;}",
      ".ar-deal-tagged-by{font-size:11px;color:#475569;margin-left:auto;}",
      ".ar-deal-hidden{display:none!important;}",
      ".ar-deal-filter-bar{display:inline-flex;align-items:center;gap:6px;margin:6px 0;padding:4px 10px;border-radius:999px;border:1px solid #cbd5e1;background:#fff;font-size:12px;font-weight:500;color:#1e293b;cursor:pointer;user-select:none;}",
      ".ar-deal-filter-bar input{margin:0;cursor:pointer;}",
    ].join("");
    doc.head.appendChild(style);
  }

  function indexItem(item) {
    if (!item || typeof item !== "object") return;
    if (item.id !== undefined && item.id !== null && String(item.id).trim()) {
      state.itemIndex.set(String(item.id).trim(), item);
    }
    if (item.url && String(item.url).trim()) {
      state.urlIndex.set(String(item.url).trim(), item);
    }
  }

  async function loadItemIndexes() {
    if (typeof root.fetch !== "function") return;
    const sources = ["./data/listings.json", "./data/bag_intelligence.json"];
    for (const url of sources) {
      try {
        const res = await root.fetch(url, { cache: "no-store" });
        if (!res || !res.ok) continue;
        const data = await res.json();
        if (Array.isArray(data.listings)) data.listings.forEach(indexItem);
        if (Array.isArray(data.tracked_listings)) data.tracked_listings.forEach(indexItem);
        if (Array.isArray(data.daily_picks)) data.daily_picks.forEach(indexItem);
        if (data.featured_today) indexItem(data.featured_today);
      } catch (_) {
        // Non-fatal: DOM fallback metadata is still used.
      }
    }
    scheduleEnhance();
  }

  function extractCardInfo(card) {
    const bagId = card.getAttribute("data-bag-id") || card.getAttribute("data-shoe-id");
    const saveBtn = card.querySelector("[data-save]");
    const likeBtn = card.querySelector("[data-bag-like], [data-shoe-like]");
    const linkEl = card.querySelector(".card-actions a[href], .ar-bag-open[href], h4 a[href], h3 a[href]");
    const href = linkEl ? (linkEl.getAttribute("href") || "").trim() : "";
    const id = (
      bagId ||
      (saveBtn && saveBtn.getAttribute("data-save")) ||
      (likeBtn && (likeBtn.getAttribute("data-bag-like") || likeBtn.getAttribute("data-shoe-like"))) ||
      href ||
      ""
    ).trim();

    const indexed = (id && state.itemIndex.get(id)) || (href && state.urlIndex.get(href)) || null;
    const titleEl = card.querySelector("h3, h4");
    const kickerEl = card.querySelector(".card-kicker, .ar-bag-card-kicker");
    const brandText = kickerEl ? (kickerEl.textContent || "").split("·")[0].trim() : "";
    const isSold =
      (indexed && String(indexed.availability_status || "").toLowerCase() === "sold") ||
      /\bsold\b/i.test((card.querySelector(".tag, .ar-bag-photo-tags") || {}).textContent || "");

    const item = indexed
      ? Object.assign({}, indexed)
      : {
          id,
          title: titleEl ? (titleEl.textContent || "").trim() : "",
          brand: /unidentified/i.test(brandText) ? "" : brandText,
          url: href,
        };

    return { id, item, isSold };
  }

  function ensureFilterToggle() {
    const doc = root && root.document;
    if (!doc) return;
    if (doc.querySelector(".ar-deal-filter-bar")) return;
    const target = doc.querySelector("#grid, .grid, #listings, .ar-bag-grid");
    if (!target || !target.parentNode) return;

    const label = doc.createElement("label");
    label.className = "ar-deal-filter-bar";
    const checkbox = doc.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = Boolean(state.hideClaimed);
    checkbox.setAttribute("aria-label", "Hide claimed or sold listings");
    checkbox.addEventListener("change", () => {
      state.hideClaimed = Boolean(checkbox.checked);
      safeStorageSet(HIDE_CLAIMED_KEY, state.hideClaimed ? "1" : "0");
      applyFilterVisibility();
    });
    const text = doc.createElement("span");
    text.textContent = "Hide claimed/sold";
    label.appendChild(checkbox);
    label.appendChild(text);
    target.parentNode.insertBefore(label, target);
  }

  function applyFilterVisibility() {
    const doc = root && root.document;
    if (!doc) return;
    const cards = doc.querySelectorAll("article.card, article.ar-bag-card");
    for (const card of cards) {
      const id = card.getAttribute("data-deal-intel-key") || "";
      const isSold = card.getAttribute("data-deal-sold") === "1";
      const entry = getItemStatus(id);
      const hidden = state.hideClaimed && shouldHideCard(entry, isSold);
      card.classList.toggle("ar-deal-hidden", hidden);
    }
  }

  function refreshStatusRow(panel, id) {
    const entry = getItemStatus(id);
    const buttons = panel.querySelectorAll(".ar-deal-status-btn");
    for (const btn of buttons) {
      const btnStatus = btn.getAttribute("data-deal-status");
      const active = Boolean(entry && entry.status === btnStatus);
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }
    const byEl = panel.querySelector(".ar-deal-tagged-by");
    if (byEl) {
      byEl.textContent = entry ? STATUS_LABELS[entry.status] + " · " + entry.by : "";
    }
  }

  function enhanceCard(card) {
    const doc = root && root.document;
    if (!doc || !card) return;
    const info = extractCardInfo(card);
    if (!info.id) return;

    card.setAttribute("data-deal-intel-key", info.id);
    card.setAttribute("data-deal-sold", info.isSold ? "1" : "0");

    let panel = card.querySelector(".ar-deal-intel");
    if (!panel) {
      const body = card.querySelector(".card-body, .ar-bag-card-body") || card;
      panel = doc.createElement("div");
      panel.className = "ar-deal-intel";

      const topRow = doc.createElement("div");
      topRow.className = "ar-deal-intel-row";

      const badge = getSittingBadge(info.item);
      if (badge) {
        const badgeEl = doc.createElement("span");
        badgeEl.className = "ar-deal-badge ar-deal-badge--" + badge.level;
        badgeEl.textContent = badge.label;
        topRow.appendChild(badgeEl);
      }

      const ebayUrl = buildEbaySoldUrl(info.item);
      const terapeakUrl = buildTerapeakUrl(info.item);
      if (ebayUrl) {
        const ebayLink = doc.createElement("a");
        ebayLink.className = "ar-deal-comp-link";
        ebayLink.href = ebayUrl;
        ebayLink.target = "_blank";
        ebayLink.rel = "noopener noreferrer";
        ebayLink.textContent = "Sold comps ↗";
        ebayLink.title = "External eBay completed/sold comps check (not asking price)";
        topRow.appendChild(ebayLink);
      }
      if (terapeakUrl) {
        const tpLink = doc.createElement("a");
        tpLink.className = "ar-deal-comp-link";
        tpLink.href = terapeakUrl;
        tpLink.target = "_blank";
        tpLink.rel = "noopener noreferrer";
        tpLink.textContent = "Terapeak ↗";
        tpLink.title = "External eBay Terapeak sold research check (not asking price)";
        topRow.appendChild(tpLink);
      }
      if (ebayUrl || terapeakUrl) {
        const note = doc.createElement("span");
        note.className = "ar-deal-comp-note";
        note.textContent = "External sold check";
        topRow.appendChild(note);
      }
      panel.appendChild(topRow);

      const statusRow = doc.createElement("div");
      statusRow.className = "ar-deal-intel-row";
      for (const st of STATUS_VALUES) {
        const btn = doc.createElement("button");
        btn.type = "button";
        btn.className = "ar-deal-status-btn";
        btn.setAttribute("data-deal-status", st);
        btn.setAttribute("aria-pressed", "false");
        btn.textContent = STATUS_LABELS[st];
        btn.addEventListener("click", (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          const current = getItemStatus(info.id);
          const next = current && current.status === st ? "" : st;
          setItemStatus(info.id, next);
          refreshStatusRow(panel, info.id);
          applyFilterVisibility();
        });
        statusRow.appendChild(btn);
      }
      const byEl = doc.createElement("span");
      byEl.className = "ar-deal-tagged-by";
      statusRow.appendChild(byEl);
      panel.appendChild(statusRow);

      body.appendChild(panel);
    }

    refreshStatusRow(panel, info.id);
  }

  function enhanceAllCards() {
    const doc = root && root.document;
    if (!doc) return;
    ensureFilterToggle();
    const cards = doc.querySelectorAll("article.card, article.ar-bag-card");
    for (const card of cards) {
      enhanceCard(card);
    }
    applyFilterVisibility();
  }

  function scheduleEnhance() {
    if (state.enhanceTimer) return;
    const schedule = (root && typeof root.setTimeout === "function") ? root.setTimeout : null;
    if (!schedule) {
      enhanceAllCards();
      return;
    }
    state.enhanceTimer = schedule(() => {
      state.enhanceTimer = null;
      enhanceAllCards();
    }, 80);
  }

  function init() {
    if (state.initialized) return;
    state.initialized = true;
    state.statuses = loadStatusesFromStorage();
    state.hideClaimed = safeStorageGet(HIDE_CLAIMED_KEY) === "1";

    injectStyles();
    enhanceAllCards();
    loadItemIndexes();
    syncFromRemote();

    if (root && typeof root.addEventListener === "function") {
      root.addEventListener(EVENT_UPDATED, () => {
        enhanceAllCards();
      });
      root.addEventListener(FAVORITES_EVENT, () => {
        scheduleEnhance();
      });
    }

    const doc = root && root.document;
    if (doc && root.MutationObserver && doc.body) {
      state.observer = new root.MutationObserver(() => scheduleEnhance());
      state.observer.observe(doc.body, { childList: true, subtree: true });
    }
  }

  return Object.freeze({
    STORAGE_KEY,
    HIDE_CLAIMED_KEY,
    PROFILE_KEY,
    EVENT_UPDATED,
    FAVORITES_EVENT,
    NEGATIVE_KEYWORDS,
    DATE_FIELDS,
    getActivePerson,
    normalizeCompQuery,
    buildCompQueryWithNegatives,
    buildEbaySoldUrl,
    buildTerapeakUrl,
    resolveListingDate,
    computeDaysSitting,
    getSittingBadge,
    getItemStatus,
    setItemStatus,
    shouldHideCard,
    mergeRemoteStatuses,
    syncFromRemote,
    enhanceAllCards,
    init,
  });
});
