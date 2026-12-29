/*!
 * Attic Radar — Standalone Zero-Dependency Feedback Modal
 * Target: rightpinkgirl1010/vint-discovery-engine (index.html)
 * Storage key: 'attic-radar-feedback' (strictly isolated from favorites & search config)
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.AtticRadarFeedback = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var STORAGE_KEY = 'attic-radar-feedback';
  var SCHEMA_VERSION = 1;
  var STYLE_ELEMENT_ID = 'attic-radar-feedback-styles';
  var MODAL_OVERLAY_ID = 'attic-radar-feedback-overlay';
  var MAX_NOTE_LENGTH = 500;
  var MAX_FIELD_LENGTH = 300;
  var MAX_IMPORT_ITEMS = 5000;

  var UP_REASONS = [
    { id: 'exact-match', label: 'Exact match' },
    { id: 'right-era', label: 'Right era' },
    { id: 'good-condition', label: 'Good condition' },
    { id: 'great-price', label: 'Great price' },
    { id: 'style-vibe', label: 'Matches vibe' }
  ];

  var DOWN_REASONS = [
    { id: 'wrong-item', label: 'Wrong item' },
    { id: 'wrong-era', label: 'Wrong era' },
    { id: 'modern-repro', label: 'Modern repro' },
    { id: 'wrong-color', label: 'Wrong color/finish' },
    { id: 'broken-link', label: 'Broken link' },
    { id: 'overpriced', label: 'Overpriced' }
  ];

  var VALID_REASON_IDS = Object.create(null);
  UP_REASONS.concat(DOWN_REASONS).forEach(function (r) {
    VALID_REASON_IDS[r.id] = r.label;
  });

  var memoryFallback = Object.create(null);

  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function sanitizeUrl(url) {
    if (typeof url !== 'string') return '';
    var trimmed = url.trim();
    if (!trimmed) return '';
    if (trimmed.charAt(0) === '/' && trimmed.charAt(1) !== '/') {
      return trimmed;
    }
    try {
      var parsed = new URL(trimmed, 'https://example.com');
      var proto = parsed.protocol.toLowerCase();
      if (proto === 'http:' || proto === 'https:') {
        return trimmed;
      }
      return '';
    } catch (_e) {
      return '';
    }
  }

  function clampString(value, maxLen) {
    if (value === null || value === undefined) return '';
    var s = String(value).trim();
    return s.length > maxLen ? s.slice(0, maxLen) : s;
  }

  function isEmbedMode(searchString) {
    var search = searchString;
    if (search === undefined || search === null) {
      if (typeof window !== 'undefined' && window.location) {
        search = window.location.search || '';
      } else {
        search = '';
      }
    }
    if (!search) return false;
    try {
      var params = new URLSearchParams(search);
      return params.get('embed') === '1';
    } catch (_e) {
      return /(?:^\?|&)embed=1(?:&|$)/.test(search);
    }
  }

  function getStorage(customStorage) {
    if (customStorage) return customStorage;
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        var probe = '__ar_fb_probe__';
        window.localStorage.setItem(probe, '1');
        window.localStorage.removeItem(probe);
        return window.localStorage;
      }
    } catch (_e) {
      // Fall through to in-memory storage.
    }
    return {
      getItem: function (k) {
        return Object.prototype.hasOwnProperty.call(memoryFallback, k)
          ? memoryFallback[k]
          : null;
      },
      setItem: function (k, v) {
        memoryFallback[k] = String(v);
      },
      removeItem: function (k) {
        delete memoryFallback[k];
      }
    };
  }

  function createEmptyStore() {
    return {
      version: SCHEMA_VERSION,
      updatedAt: new Date().toISOString(),
      items: Object.create(null)
    };
  }

  function normalizeReasons(reasons, vote) {
    if (!Array.isArray(reasons)) return [];
    var allowedList = vote === 'up' ? UP_REASONS : vote === 'down' ? DOWN_REASONS : null;
    var allowedSet = Object.create(null);
    if (allowedList) {
      allowedList.forEach(function (r) {
        allowedSet[r.id] = true;
      });
    } else {
      Object.keys(VALID_REASON_IDS).forEach(function (id) {
        allowedSet[id] = true;
      });
    }
    var seen = Object.create(null);
    var out = [];
    for (var i = 0; i < reasons.length; i++) {
      var r = String(reasons[i] || '').trim().toLowerCase();
      if (allowedSet[r] && !seen[r]) {
        seen[r] = true;
        out.push(r);
      }
    }
    return out;
  }

  function normalizeEntry(pinId, raw) {
    var id = clampString(pinId, MAX_FIELD_LENGTH);
    if (!id || !raw || typeof raw !== 'object') return null;
    var vote = raw.vote === 'up' || raw.vote === 'down' ? raw.vote : null;
    if (!vote) return null;
    var now = new Date().toISOString();
    return {
      pinId: id,
      vote: vote,
      reasons: normalizeReasons(raw.reasons, vote),
      note: clampString(raw.note, MAX_NOTE_LENGTH),
      title: clampString(raw.title, MAX_FIELD_LENGTH),
      imageUrl: sanitizeUrl(raw.imageUrl || ''),
      pinUrl: sanitizeUrl(raw.pinUrl || ''),
      sourceQuery: clampString(raw.sourceQuery, MAX_FIELD_LENGTH),
      createdAt: typeof raw.createdAt === 'string' && raw.createdAt ? raw.createdAt : now,
      updatedAt: typeof raw.updatedAt === 'string' && raw.updatedAt ? raw.updatedAt : now
    };
  }

  function readStore(storage) {
    var s = getStorage(storage);
    var raw = null;
    try {
      raw = s.getItem(STORAGE_KEY);
    } catch (_e) {
      return createEmptyStore();
    }
    if (!raw) return createEmptyStore();
    try {
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object' || !parsed.items || typeof parsed.items !== 'object') {
        return createEmptyStore();
      }
      var store = createEmptyStore();
      store.version = SCHEMA_VERSION;
      store.updatedAt = typeof parsed.updatedAt === 'string' ? parsed.updatedAt : store.updatedAt;
      var keys = Object.keys(parsed.items);
      for (var i = 0; i < keys.length && i < MAX_IMPORT_ITEMS; i++) {
        var key = keys[i];
        var entry = normalizeEntry(key, parsed.items[key]);
        if (entry) {
          store.items[entry.pinId] = entry;
        }
      }
      return store;
    } catch (_e) {
      return createEmptyStore();
    }
  }

  function writeStore(store, storage) {
    var s = getStorage(storage);
    var plainItems = {};
    var keys = Object.keys(store.items || {});
    for (var i = 0; i < keys.length; i++) {
      plainItems[keys[i]] = store.items[keys[i]];
    }
    var payload = {
      version: SCHEMA_VERSION,
      updatedAt: new Date().toISOString(),
      items: plainItems
    };
    s.setItem(STORAGE_KEY, JSON.stringify(payload));
    return payload;
  }

  function getFeedback(pinId, storage) {
    var id = clampString(pinId, MAX_FIELD_LENGTH);
    if (!id) return null;
    var store = readStore(storage);
    return store.items[id] ? Object.assign({}, store.items[id], { reasons: store.items[id].reasons.slice() }) : null;
  }

  function setFeedback(pinId, data, storage) {
    var id = clampString(pinId, MAX_FIELD_LENGTH);
    if (!id) throw new Error('A valid pinId is required.');
    var store = readStore(storage);
    if (!data || (data.vote !== 'up' && data.vote !== 'down')) {
      delete store.items[id];
      writeStore(store, storage);
      emitChange({ action: 'remove', pinId: id });
      return null;
    }
    var existing = store.items[id];
    var now = new Date().toISOString();
    var entry = normalizeEntry(id, {
      vote: data.vote,
      reasons: data.reasons,
      note: data.note,
      title: data.title !== undefined ? data.title : existing && existing.title,
      imageUrl: data.imageUrl !== undefined ? data.imageUrl : existing && existing.imageUrl,
      pinUrl: data.pinUrl !== undefined ? data.pinUrl : existing && existing.pinUrl,
      sourceQuery: data.sourceQuery !== undefined ? data.sourceQuery : existing && existing.sourceQuery,
      createdAt: existing ? existing.createdAt : now,
      updatedAt: now
    });
    store.items[id] = entry;
    writeStore(store, storage);
    emitChange({ action: 'set', pinId: id, entry: entry });
    return entry;
  }

  function removeFeedback(pinId, storage) {
    var id = clampString(pinId, MAX_FIELD_LENGTH);
    if (!id) return false;
    var store = readStore(storage);
    if (!store.items[id]) return false;
    delete store.items[id];
    writeStore(store, storage);
    emitChange({ action: 'remove', pinId: id });
    return true;
  }

  function getAllFeedback(storage) {
    var store = readStore(storage);
    var out = {};
    Object.keys(store.items).forEach(function (k) {
      out[k] = Object.assign({}, store.items[k], { reasons: store.items[k].reasons.slice() });
    });
    return out;
  }

  function getSummary(storage) {
    var store = readStore(storage);
    var keys = Object.keys(store.items);
    var up = 0;
    var down = 0;
    var reasons = {};
    keys.forEach(function (k) {
      var item = store.items[k];
      if (item.vote === 'up') up += 1;
      if (item.vote === 'down') down += 1;
      item.reasons.forEach(function (r) {
        reasons[r] = (reasons[r] || 0) + 1;
      });
    });
    return { total: keys.length, up: up, down: down, reasons: reasons };
  }

  function exportFeedback(storage) {
    var store = readStore(storage);
    var plainItems = {};
    Object.keys(store.items).sort().forEach(function (k) {
      plainItems[k] = store.items[k];
    });
    return JSON.stringify(
      {
        app: 'attic-radar',
        key: STORAGE_KEY,
        version: SCHEMA_VERSION,
        exportedAt: new Date().toISOString(),
        items: plainItems
      },
      null,
      2
    );
  }

  function importFeedback(jsonInput, options, storage) {
    var opts = options || {};
    var mode = opts.mode === 'replace' ? 'replace' : 'merge';
    var parsed;
    if (typeof jsonInput === 'string') {
      try {
        parsed = JSON.parse(jsonInput);
      } catch (_e) {
        return { ok: false, error: 'Invalid JSON syntax.', imported: 0, skipped: 0 };
      }
    } else if (jsonInput && typeof jsonInput === 'object') {
      parsed = jsonInput;
    } else {
      return { ok: false, error: 'Expected a JSON string or object.', imported: 0, skipped: 0 };
    }

    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return { ok: false, error: 'Import payload must be a JSON object.', imported: 0, skipped: 0 };
    }
    var rawItems = parsed.items;
    if (!rawItems || typeof rawItems !== 'object' || Array.isArray(rawItems)) {
      return { ok: false, error: 'Import payload must contain an "items" object.', imported: 0, skipped: 0 };
    }

    var store = mode === 'replace' ? createEmptyStore() : readStore(storage);
    var keys = Object.keys(rawItems);
    var imported = 0;
    var skipped = 0;
    for (var i = 0; i < keys.length; i++) {
      if (imported >= MAX_IMPORT_ITEMS) {
        skipped += 1;
        continue;
      }
      var k = keys[i];
      var candidate = rawItems[k];
      var pinId = candidate && candidate.pinId ? candidate.pinId : k;
      var normalized = normalizeEntry(pinId, candidate);
      if (normalized) {
        store.items[normalized.pinId] = normalized;
        imported += 1;
      } else {
        skipped += 1;
      }
    }
    writeStore(store, storage);
    emitChange({ action: 'import', mode: mode, imported: imported, skipped: skipped });
    return { ok: true, mode: mode, imported: imported, skipped: skipped, total: Object.keys(store.items).length };
  }

  function getFocusableElements(container) {
    if (!container || typeof container.querySelectorAll !== 'function') return [];
    var selector = [
      'a[href]',
      'button:not([disabled])',
      'input:not([disabled]):not([type="hidden"])',
      'select:not([disabled])',
      'textarea:not([disabled])',
      '[tabindex]:not([tabindex="-1"])'
    ].join(', ');
    var nodes = container.querySelectorAll(selector);
    var out = [];
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var hidden = el.getAttribute && el.getAttribute('aria-hidden') === 'true';
      var displayNone = el.style && el.style.display === 'none';
      if (!hidden && !displayNone) {
        out.push(el);
      }
    }
    return out;
  }

  function trapFocus(event, container) {
    if (!event || event.key !== 'Tab') return false;
    var focusables = getFocusableElements(container);
    if (!focusables.length) return false;
    var first = focusables[0];
    var last = focusables[focusables.length - 1];
    var active = typeof document !== 'undefined' ? document.activeElement : null;

    if (event.shiftKey) {
      if (active === first || (container.contains && !container.contains(active))) {
        if (typeof event.preventDefault === 'function') event.preventDefault();
        if (typeof last.focus === 'function') last.focus();
        return true;
      }
    } else if (active === last || (container.contains && !container.contains(active))) {
      if (typeof event.preventDefault === 'function') event.preventDefault();
      if (typeof first.focus === 'function') first.focus();
      return true;
    }
    return false;
  }

  var listeners = [];
  function onChange(cb) {
    if (typeof cb !== 'function') return function () {};
    listeners.push(cb);
    return function unsubscribe() {
      var idx = listeners.indexOf(cb);
      if (idx >= 0) listeners.splice(idx, 1);
    };
  }

  function emitChange(detail) {
    listeners.slice().forEach(function (fn) {
      try {
        fn(detail);
      } catch (_e) {
        // Isolate subscriber errors.
      }
    });
    if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
      try {
        window.dispatchEvent(new CustomEvent('attic-radar-feedback-change', { detail: detail }));
      } catch (_e) {
        // Ignore event dispatch failures.
      }
    }
  }

  // ---- UI Layer (only used in browser DOM environments) ----
  var state = {
    initialized: false,
    isOpen: false,
    activeItem: null,
    draftVote: null,
    draftReasons: [],
    lastFocused: null,
    overlayEl: null,
    dialogEl: null,
    embedMode: false,
    options: {}
  };

  function injectStyles() {
    if (typeof document === 'undefined') return;
    if (document.getElementById(STYLE_ELEMENT_ID)) return;
    var style = document.createElement('style');
    style.id = STYLE_ELEMENT_ID;
    style.textContent = [
      '.ar-fb-overlay{position:fixed;inset:0;z-index:9999;background:rgba(20,16,24,.56);display:none;align-items:center;justify-content:center;padding:16px;box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;}',
      '.ar-fb-overlay.is-open{display:flex;}',
      '.ar-fb-overlay.ar-fb-embed{padding:8px;}',
      '.ar-fb-dialog{background:#fffdfb;color:#1f1924;border-radius:16px;width:100%;max-width:460px;max-height:92vh;overflow:auto;box-shadow:0 20px 50px rgba(0,0,0,.28);border:1px solid #eadfe9;padding:20px;box-sizing:border-box;}',
      '.ar-fb-overlay.ar-fb-embed .ar-fb-dialog{max-width:100%;max-height:96vh;padding:14px;border-radius:12px;}',
      '.ar-fb-header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px;}',
      '.ar-fb-title{margin:0;font-size:17px;font-weight:700;line-height:1.25;}',
      '.ar-fb-subtitle{margin:4px 0 0;font-size:13px;color:#66586b;word-break:break-word;}',
      '.ar-fb-close{border:0;background:#f3ecf2;color:#3d2f44;width:32px;height:32px;border-radius:999px;font-size:18px;line-height:1;cursor:pointer;flex:0 0 auto;}',
      '.ar-fb-close:focus-visible,.ar-fb-btn:focus-visible,.ar-fb-thumb:focus-visible,.ar-fb-chip:focus-visible,.ar-fb-textarea:focus-visible{outline:2px solid #b83b72;outline-offset:2px;}',
      '.ar-fb-preview{display:flex;gap:10px;align-items:center;padding:8px;border-radius:10px;background:#f8f3f7;margin-bottom:14px;}',
      '.ar-fb-preview img{width:48px;height:48px;object-fit:cover;border-radius:8px;background:#e8dce6;flex:0 0 auto;}',
      '.ar-fb-preview-meta{min-width:0;font-size:12px;color:#514456;}',
      '.ar-fb-preview-title{font-weight:600;color:#1f1924;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.ar-fb-preview-link{color:#a12f62;text-decoration:underline;display:inline-block;margin-top:2px;}',
      '.ar-fb-thumbs{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:14px;}',
      '.ar-fb-thumb{border:1.5px solid #dfd1dd;background:#fff;border-radius:12px;padding:10px 12px;font-size:14px;font-weight:600;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;color:#2b2131;}',
      '.ar-fb-thumb[aria-pressed="true"].is-up{background:#eaf7f0;border-color:#237a51;color:#175638;}',
      '.ar-fb-thumb[aria-pressed="true"].is-down{background:#fdf0f3;border-color:#b83b5e;color:#7f1d3a;}',
      '.ar-fb-section-label{display:block;font-size:12px;font-weight:600;color:#58495d;margin:0 0 8px;text-transform:uppercase;letter-spacing:.04em;}',
      '.ar-fb-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px;}',
      '.ar-fb-chip{border:1px solid #d9c8d7;background:#fff;color:#3c2d42;border-radius:999px;padding:6px 11px;font-size:12px;cursor:pointer;}',
      '.ar-fb-chip[aria-pressed="true"]{background:#b83b72;border-color:#b83b72;color:#fff;}',
      '.ar-fb-textarea{width:100%;min-height:66px;resize:vertical;border:1px solid #d9c8d7;border-radius:10px;padding:8px 10px;font:inherit;font-size:13px;box-sizing:border-box;margin-bottom:14px;color:#1f1924;background:#fff;}',
      '.ar-fb-actions{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:center;margin-bottom:12px;}',
      '.ar-fb-actions-group{display:flex;gap:8px;flex-wrap:wrap;}',
      '.ar-fb-btn{border:1px solid #d9c8d7;background:#fff;color:#2d2233;border-radius:10px;padding:8px 12px;font-size:13px;font-weight:600;cursor:pointer;}',
      '.ar-fb-btn-primary{background:#b83b72;border-color:#b83b72;color:#fff;}',
      '.ar-fb-btn-danger{color:#8c1d40;border-color:#e8c5d0;}',
      '.ar-fb-io{border-top:1px solid #efe6ee;padding-top:10px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;}',
      '.ar-fb-stats{font-size:12px;color:#64556a;}',
      '.ar-fb-status{min-height:18px;font-size:12px;color:#175638;margin-top:8px;}',
      '.ar-fb-status.is-error{color:#8c1d40;}',
      '.ar-fb-trigger{border:1px solid #d9c8d7;background:#fff;color:#3c2d42;border-radius:999px;padding:4px 10px;font-size:12px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:4px;}',
      '.ar-fb-trigger.is-up{background:#eaf7f0;border-color:#237a51;color:#175638;}',
      '.ar-fb-trigger.is-down{background:#fdf0f3;border-color:#b83b5e;color:#7f1d3a;}'
    ].join('\n');
    document.head.appendChild(style);
  }

  function setStatus(message, isError) {
    if (!state.dialogEl) return;
    var statusEl = state.dialogEl.querySelector('.ar-fb-status');
    if (!statusEl) return;
    statusEl.textContent = message || '';
    statusEl.classList.toggle('is-error', Boolean(isError));
  }

  function renderReasons() {
    if (!state.dialogEl) return;
    var wrap = state.dialogEl.querySelector('.ar-fb-chips');
    var labelEl = state.dialogEl.querySelector('.ar-fb-reasons-label');
    if (!wrap) return;
    var reasons = state.draftVote === 'up' ? UP_REASONS : state.draftVote === 'down' ? DOWN_REASONS : [];
    if (labelEl) {
      labelEl.textContent = state.draftVote === 'up'
        ? 'Why is this a good match?'
        : state.draftVote === 'down'
          ? 'Why didn’t this match?'
          : 'Select thumbs up or down to tag reasons';
    }
    wrap.innerHTML = '';
    reasons.forEach(function (r) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ar-fb-chip';
      btn.dataset.reason = r.id;
      var active = state.draftReasons.indexOf(r.id) >= 0;
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      btn.textContent = r.label;
      btn.addEventListener('click', function () {
        var idx = state.draftReasons.indexOf(r.id);
        if (idx >= 0) {
          state.draftReasons.splice(idx, 1);
          btn.setAttribute('aria-pressed', 'false');
        } else {
          state.draftReasons.push(r.id);
          btn.setAttribute('aria-pressed', 'true');
        }
      });
      wrap.appendChild(btn);
    });
  }

  function renderVoteButtons() {
    if (!state.dialogEl) return;
    var upBtn = state.dialogEl.querySelector('[data-vote="up"]');
    var downBtn = state.dialogEl.querySelector('[data-vote="down"]');
    if (upBtn) upBtn.setAttribute('aria-pressed', state.draftVote === 'up' ? 'true' : 'false');
    if (downBtn) downBtn.setAttribute('aria-pressed', state.draftVote === 'down' ? 'true' : 'false');
  }

  function renderStats() {
    if (!state.dialogEl) return;
    var statsEl = state.dialogEl.querySelector('.ar-fb-stats');
    if (!statsEl) return;
    var summary = getSummary(state.options.storage);
    statsEl.textContent = summary.total + ' rated (' + summary.up + ' up, ' + summary.down + ' down)';
  }

  function downloadExport(storage) {
    var json = exportFeedback(storage);
    if (typeof document === 'undefined' || typeof Blob === 'undefined' || typeof URL === 'undefined') {
      return json;
    }
    var blob = new Blob([json], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    var dateStamp = new Date().toISOString().slice(0, 10);
    a.href = url;
    a.download = 'attic-radar-feedback-' + dateStamp + '.json';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
    return json;
  }

  function ensureModal() {
    if (typeof document === 'undefined') return null;
    if (state.overlayEl && document.body.contains(state.overlayEl)) {
      return state.overlayEl;
    }
    injectStyles();
    var overlay = document.createElement('div');
    overlay.id = MODAL_OVERLAY_ID;
    overlay.className = 'ar-fb-overlay' + (state.embedMode ? ' ar-fb-embed' : '');
    overlay.innerHTML = [
      '<div class="ar-fb-dialog" role="dialog" aria-modal="true" aria-labelledby="ar-fb-heading" aria-describedby="ar-fb-sub">',
      '  <div class="ar-fb-header">',
      '    <div>',
      '      <h2 id="ar-fb-heading" class="ar-fb-title">Pinterest Match Feedback</h2>',
      '      <p id="ar-fb-sub" class="ar-fb-subtitle">Saved locally in attic-radar-feedback.</p>',
      '    </div>',
      '    <button type="button" class="ar-fb-close" aria-label="Close feedback modal">&times;</button>',
      '  </div>',
      '  <div class="ar-fb-preview"></div>',
      '  <div class="ar-fb-thumbs" role="group" aria-label="Match rating">',
      '    <button type="button" class="ar-fb-thumb is-up" data-vote="up" aria-pressed="false">&#x1F44D; Good match</button>',
      '    <button type="button" class="ar-fb-thumb is-down" data-vote="down" aria-pressed="false">&#x1F44E; Not a match</button>',
      '  </div>',
      '  <span class="ar-fb-section-label ar-fb-reasons-label">Select thumbs up or down to tag reasons</span>',
      '  <div class="ar-fb-chips" role="group" aria-label="Feedback reason tags"></div>',
      '  <label class="ar-fb-section-label" for="ar-fb-note">Optional note</label>',
      '  <textarea id="ar-fb-note" class="ar-fb-textarea" maxlength="' + MAX_NOTE_LENGTH + '" placeholder="Add quick context about this match..."></textarea>',
      '  <div class="ar-fb-actions">',
      '    <div class="ar-fb-actions-group">',
      '      <button type="button" class="ar-fb-btn ar-fb-btn-primary" data-action="save">Save</button>',
      '      <button type="button" class="ar-fb-btn ar-fb-btn-danger" data-action="clear">Clear</button>',
      '    </div>',
      '    <button type="button" class="ar-fb-btn" data-action="cancel">Cancel</button>',
      '  </div>',
      '  <div class="ar-fb-io">',
      '    <span class="ar-fb-stats">0 rated</span>',
      '    <div class="ar-fb-actions-group">',
      '      <button type="button" class="ar-fb-btn" data-action="export">Export JSON</button>',
      '      <button type="button" class="ar-fb-btn" data-action="import">Import JSON</button>',
      '      <input type="file" class="ar-fb-file-input" accept="application/json,.json" hidden />',
      '    </div>',
      '  </div>',
      '  <div class="ar-fb-status" role="status" aria-live="polite"></div>',
      '</div>'
    ].join('\n');

    var dialog = overlay.querySelector('.ar-fb-dialog');
    var fileInput = overlay.querySelector('.ar-fb-file-input');

    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) closeModal();
    });

    overlay.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeModal();
        return;
      }
      trapFocus(e, dialog);
    });

    overlay.querySelector('.ar-fb-close').addEventListener('click', closeModal);
    overlay.querySelector('[data-action="cancel"]').addEventListener('click', closeModal);

    overlay.querySelector('[data-vote="up"]').addEventListener('click', function () {
      state.draftVote = state.draftVote === 'up' ? null : 'up';
      state.draftReasons = normalizeReasons(state.draftReasons, state.draftVote);
      renderVoteButtons();
      renderReasons();
    });

    overlay.querySelector('[data-vote="down"]').addEventListener('click', function () {
      state.draftVote = state.draftVote === 'down' ? null : 'down';
      state.draftReasons = normalizeReasons(state.draftReasons, state.draftVote);
      renderVoteButtons();
      renderReasons();
    });

    overlay.querySelector('[data-action="save"]').addEventListener('click', function () {
      if (!state.activeItem || !state.activeItem.pinId) return;
      var noteEl = dialog.querySelector('#ar-fb-note');
      if (!state.draftVote) {
        removeFeedback(state.activeItem.pinId, state.options.storage);
        renderStats();
        refreshAllTriggers();
        setStatus('Feedback cleared.');
        return;
      }
      setFeedback(
        state.activeItem.pinId,
        {
          vote: state.draftVote,
          reasons: state.draftReasons,
          note: noteEl ? noteEl.value : '',
          title: state.activeItem.title,
          imageUrl: state.activeItem.imageUrl,
          pinUrl: state.activeItem.pinUrl,
          sourceQuery: state.activeItem.sourceQuery
        },
        state.options.storage
      );
      renderStats();
      refreshAllTriggers();
      setStatus('Feedback saved.');
    });

    overlay.querySelector('[data-action="clear"]').addEventListener('click', function () {
      if (!state.activeItem || !state.activeItem.pinId) return;
      removeFeedback(state.activeItem.pinId, state.options.storage);
      state.draftVote = null;
      state.draftReasons = [];
      var noteEl = dialog.querySelector('#ar-fb-note');
      if (noteEl) noteEl.value = '';
      renderVoteButtons();
      renderReasons();
      renderStats();
      refreshAllTriggers();
      setStatus('Feedback cleared.');
    });

    overlay.querySelector('[data-action="export"]').addEventListener('click', function () {
      downloadExport(state.options.storage);
      setStatus('Exported feedback JSON.');
    });

    overlay.querySelector('[data-action="import"]').addEventListener('click', function () {
      if (fileInput) fileInput.click();
    });

    fileInput.addEventListener('change', function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) return;
      var reader = new FileReader();
      reader.onload = function () {
        var result = importFeedback(String(reader.result || ''), { mode: 'merge' }, state.options.storage);
        if (result.ok) {
          renderStats();
          refreshAllTriggers();
          if (state.activeItem && state.activeItem.pinId) {
            var updated = getFeedback(state.activeItem.pinId, state.options.storage);
            state.draftVote = updated ? updated.vote : null;
            state.draftReasons = updated ? updated.reasons.slice() : [];
            var noteEl = dialog.querySelector('#ar-fb-note');
            if (noteEl) noteEl.value = updated ? updated.note : '';
            renderVoteButtons();
            renderReasons();
          }
          setStatus('Imported ' + result.imported + ' item(s)' + (result.skipped ? ', skipped ' + result.skipped : '') + '.');
        } else {
          setStatus(result.error || 'Import failed.', true);
        }
        fileInput.value = '';
      };
      reader.onerror = function () {
        setStatus('Could not read file.', true);
        fileInput.value = '';
      };
      reader.readAsText(file);
    });

    document.body.appendChild(overlay);
    state.overlayEl = overlay;
    state.dialogEl = dialog;
    return overlay;
  }

  function renderPreview(item) {
    if (!state.dialogEl) return;
    var preview = state.dialogEl.querySelector('.ar-fb-preview');
    if (!preview) return;
    var safeImg = sanitizeUrl(item.imageUrl || '');
    var safeLink = sanitizeUrl(item.pinUrl || '');
    var titleText = clampString(item.title || item.pinId || 'Pinterest match', MAX_FIELD_LENGTH);
    var queryText = clampString(item.sourceQuery || '', MAX_FIELD_LENGTH);
    preview.innerHTML =
      (safeImg ? '<img src="' + escapeHtml(safeImg) + '" alt="" loading="lazy" />' : '') +
      '<div class="ar-fb-preview-meta">' +
      '  <div class="ar-fb-preview-title">' + escapeHtml(titleText) + '</div>' +
      (queryText ? '<div>Query: ' + escapeHtml(queryText) + '</div>' : '') +
      (safeLink ? '<a class="ar-fb-preview-link" href="' + escapeHtml(safeLink) + '" target="_blank" rel="noopener noreferrer">Open on Pinterest</a>' : '') +
      '</div>';
  }

  function openModal(item) {
    if (!item || !item.pinId) return;
    state.embedMode = isEmbedMode(state.options.search);
    var overlay = ensureModal();
    if (!overlay) return;
    overlay.classList.toggle('ar-fb-embed', state.embedMode);
    state.lastFocused = typeof document !== 'undefined' ? document.activeElement : null;
    state.activeItem = {
      pinId: clampString(item.pinId, MAX_FIELD_LENGTH),
      title: clampString(item.title, MAX_FIELD_LENGTH),
      imageUrl: sanitizeUrl(item.imageUrl || ''),
      pinUrl: sanitizeUrl(item.pinUrl || ''),
      sourceQuery: clampString(item.sourceQuery, MAX_FIELD_LENGTH)
    };
    var existing = getFeedback(state.activeItem.pinId, state.options.storage);
    state.draftVote = existing ? existing.vote : null;
    state.draftReasons = existing ? existing.reasons.slice() : [];

    var noteEl = state.dialogEl.querySelector('#ar-fb-note');
    if (noteEl) noteEl.value = existing ? existing.note : '';

    renderPreview(state.activeItem);
    renderVoteButtons();
    renderReasons();
    renderStats();
    setStatus('');

    overlay.classList.add('is-open');
    state.isOpen = true;

    var upBtn = state.dialogEl.querySelector('[data-vote="up"]');
    if (upBtn && typeof upBtn.focus === 'function') {
      upBtn.focus();
    }
  }

  function closeModal() {
    if (!state.overlayEl) return;
    state.overlayEl.classList.remove('is-open');
    state.isOpen = false;
    state.activeItem = null;
    if (state.lastFocused && typeof state.lastFocused.focus === 'function') {
      state.lastFocused.focus();
    }
    state.lastFocused = null;
  }

  function updateTriggerAppearance(btn, pinId) {
    var existing = getFeedback(pinId, state.options.storage);
    btn.classList.remove('is-up', 'is-down');
    if (existing && existing.vote === 'up') {
      btn.classList.add('is-up');
      btn.textContent = '👍 Rated';
      btn.setAttribute('aria-label', 'Edit positive feedback for this match');
    } else if (existing && existing.vote === 'down') {
      btn.classList.add('is-down');
      btn.textContent = '👎 Rated';
      btn.setAttribute('aria-label', 'Edit negative feedback for this match');
    } else {
      btn.textContent = 'Rate match';
      btn.setAttribute('aria-label', 'Give feedback on this match');
    }
  }

  function refreshAllTriggers(rootEl) {
    if (typeof document === 'undefined') return;
    var scope = rootEl || document;
    var btns = scope.querySelectorAll('.ar-fb-trigger[data-pin-id]');
    for (var i = 0; i < btns.length; i++) {
      updateTriggerAppearance(btns[i], btns[i].dataset.pinId);
    }
  }

  function createTriggerButton(item) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ar-fb-trigger';
    btn.dataset.pinId = clampString(item.pinId, MAX_FIELD_LENGTH);
    updateTriggerAppearance(btn, btn.dataset.pinId);
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      openModal(item);
    });
    return btn;
  }

  function attachToCard(cardEl, item) {
    if (!cardEl || !item || !item.pinId) return null;
    var existingBtn = cardEl.querySelector('.ar-fb-trigger[data-pin-id="' + String(item.pinId).replace(/"/g, '\\"') + '"]');
    if (existingBtn) {
      updateTriggerAppearance(existingBtn, item.pinId);
      return existingBtn;
    }
    var btn = createTriggerButton(item);
    cardEl.appendChild(btn);
    return btn;
  }

  function attachTriggerButtons(rootEl, selector) {
    if (typeof document === 'undefined') return [];
    var scope = rootEl || document;
    var cards = scope.querySelectorAll(selector || '[data-pin-id]');
    var created = [];
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      if (card.classList && card.classList.contains('ar-fb-trigger')) continue;
      var pinId = card.dataset.pinId;
      if (!pinId) continue;
      created.push(
        attachToCard(card, {
          pinId: pinId,
          title: card.dataset.pinTitle || '',
          imageUrl: card.dataset.pinImage || '',
          pinUrl: card.dataset.pinUrl || '',
          sourceQuery: card.dataset.sourceQuery || ''
        })
      );
    }
    return created;
  }

  function init(options) {
    state.options = options || {};
    state.embedMode = isEmbedMode(state.options.search);
    if (typeof document !== 'undefined') {
      ensureModal();
      if (state.options.autoAttach !== false) {
        attachTriggerButtons(state.options.root || document, state.options.cardSelector);
      }
    }
    state.initialized = true;
    return api;
  }

  var api = {
    STORAGE_KEY: STORAGE_KEY,
    SCHEMA_VERSION: SCHEMA_VERSION,
    UP_REASONS: UP_REASONS,
    DOWN_REASONS: DOWN_REASONS,
    escapeHtml: escapeHtml,
    sanitizeUrl: sanitizeUrl,
    isEmbedMode: isEmbedMode,
    getFeedback: getFeedback,
    setFeedback: setFeedback,
    removeFeedback: removeFeedback,
    getAllFeedback: getAllFeedback,
    getSummary: getSummary,
    exportFeedback: exportFeedback,
    downloadExport: downloadExport,
    importFeedback: importFeedback,
    getFocusableElements: getFocusableElements,
    trapFocus: trapFocus,
    onChange: onChange,
    openModal: openModal,
    closeModal: closeModal,
    createTriggerButton: createTriggerButton,
    attachToCard: attachToCard,
    attachTriggerButtons: attachTriggerButtons,
    refreshAllTriggers: refreshAllTriggers,
    init: init
  };

  return api;
});
