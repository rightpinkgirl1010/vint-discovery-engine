/*!
 * Attic Radar — Saved Finds Sync Module (favorites_sync.js)
 * Repository: rightpinkgirl1010/vint-discovery-engine
 *
 * Dual-mode, zero-cost, zero-dependency sync for saved finds:
 *   1. Zero-Cloudflare cross-device JSON export / import / deterministic merge
 *      - Preserves localStorage['attic-radar-favorites'] verbatim
 *      - Strictly isolates localStorage['attic-radar-feedback'] (never read/written/exported)
 *   2. Opt-in free-tier Cloudflare Worker + D1 sync (compatible with worker/favorites.mjs)
 *      - Automatically activates when an endpoint URL (+ optional secret) is configured
 *      - Falls back cleanly to local-json mode when unset, offline, or returning errors
 *
 * Works in browsers (window.AtticRadarFavoritesSync) and CommonJS/Node (module.exports).
 */
(function (root, factory) {
  'use strict';
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.AtticRadarFavoritesSync = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const SCHEMA_ID = 'attic-radar-favorites-export/v1';
  const SCHEMA_VERSION = 1;

  // Canonical storage keys
  const FAVORITES_KEY = 'attic-radar-favorites';
  const FEEDBACK_KEY = 'attic-radar-feedback';
  const CONFIG_KEY = 'attic-radar-favorites-sync-config';
  const META_KEY = 'attic-radar-favorites-sync-meta';

  // Keys that this module is strictly forbidden from reading, writing, merging, or deleting
  const FORBIDDEN_KEYS = Object.freeze([FEEDBACK_KEY]);

  const DEFAULT_TIMEOUT_MS = 8000;
  const EVENT_SYNCED = 'attic-radar:favorites-synced';
  const EVENT_STATUS = 'attic-radar:favorites-sync-status';

  // ---------------------------------------------------------------------------
  // Safe Storage & Guard Helpers
  // ---------------------------------------------------------------------------

  function isForbiddenKey(key) {
    return typeof key === 'string' && FORBIDDEN_KEYS.indexOf(key) !== -1;
  }

  function assertAllowedKey(key) {
    if (isForbiddenKey(key)) {
      throw new Error(
        `favorites_sync: refusing to access isolated key "${key}"`
      );
    }
  }

  function resolveStorage(customStorage) {
    if (customStorage) return customStorage;
    try {
      if (typeof window !== 'undefined' && window.localStorage) {
        return window.localStorage;
      }
      if (typeof globalThis !== 'undefined' && globalThis.localStorage) {
        return globalThis.localStorage;
      }
    } catch (_) {
      // Sandboxed iframe or private mode may throw SecurityError
    }
    return null;
  }

  function safeGetItem(storage, key) {
    assertAllowedKey(key);
    if (!storage) return null;
    try {
      return storage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  function safeSetItem(storage, key, value) {
    assertAllowedKey(key);
    if (!storage) return false;
    try {
      storage.setItem(key, value);
      return true;
    } catch (_) {
      return false;
    }
  }

  function safeRemoveItem(storage, key) {
    assertAllowedKey(key);
    if (!storage) return false;
    try {
      storage.removeItem(key);
      return true;
    } catch (_) {
      return false;
    }
  }

  function safeJsonParse(raw, fallback) {
    if (typeof raw !== 'string' || !raw.trim()) return fallback;
    try {
      return JSON.parse(raw);
    } catch (_) {
      return fallback;
    }
  }

  function nowIso() {
    return new Date().toISOString();
  }

  function toEpochMs(value) {
    if (typeof value === 'number' && Number.isFinite(value)) return value;
    if (typeof value === 'string' && value.trim()) {
      const parsed = Date.parse(value);
      if (!Number.isNaN(parsed)) return parsed;
    }
    return 0;
  }

  function normalizeUrlForEndpoint(rawUrl) {
    if (typeof rawUrl !== 'string') return '';
    const trimmed = rawUrl.trim().replace(/\/+$/, '');
    if (!trimmed) return '';
    try {
      const parsed = new URL(trimmed);
      const isHttps = parsed.protocol === 'https:';
      const isLoopbackHttp =
        parsed.protocol === 'http:' &&
        (parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1');
      if (!isHttps && !isLoopbackHttp) return '';
      return parsed.toString().replace(/\/+$/, '');
    } catch (_) {
      return '';
    }
  }

  function buildFavoritesEndpointUrl(baseEndpoint) {
    const clean = normalizeUrlForEndpoint(baseEndpoint);
    if (!clean) return '';
    if (/\/favorites$/i.test(clean)) return clean;
    return `${clean}/favorites`;
  }

  // ---------------------------------------------------------------------------
  // Item Normalization & Format Detection
  // ---------------------------------------------------------------------------

  function isPlainObject(val) {
    return val !== null && typeof val === 'object' && !Array.isArray(val);
  }

  function normalizeItemId(item, fallbackKey) {
    if (typeof item === 'string' || typeof item === 'number') {
      return String(item).trim();
    }
    if (isPlainObject(item)) {
      const candidates = [
        item.id,
        item.item_id,
        item.listing_id,
        item.canonical_id,
        item.url,
        fallbackKey,
      ];
      for (let i = 0; i < candidates.length; i += 1) {
        const c = candidates[i];
        if (typeof c === 'string' && c.trim()) return c.trim();
        if (typeof c === 'number' && Number.isFinite(c)) return String(c);
      }
    }
    return '';
  }

  function normalizeItemTimestamp(item) {
    if (!isPlainObject(item)) return '';
    const candidates = [
      item.updatedAt,
      item.updated_at,
      item.savedAt,
      item.saved_at,
      item.createdAt,
      item.created_at,
      item.timestamp,
    ];
    for (let i = 0; i < candidates.length; i += 1) {
      const ms = toEpochMs(candidates[i]);
      if (ms > 0) return new Date(ms).toISOString();
    }
    return '';
  }

  function normalizeRecord(rawItem, fallbackKey) {
    const id = normalizeItemId(rawItem, fallbackKey);
    if (!id) return null;

    if (typeof rawItem === 'string' || typeof rawItem === 'number') {
      return { id, _primitive: true, updatedAt: '' };
    }
    if (typeof rawItem === 'boolean') {
      if (!rawItem) return null;
      return { id, _primitive: true, updatedAt: '' };
    }
    if (isPlainObject(rawItem)) {
      const copy = Object.assign({}, rawItem);
      copy.id = id;
      const ts = normalizeItemTimestamp(copy);
      if (ts) copy.updatedAt = ts;
      return copy;
    }
    return null;
  }

  /**
   * Detects the user's existing localStorage['attic-radar-favorites'] shape so
   * merges preserve backwards compatibility with index.html readers.
   * Returns one of: 'object-array' | 'string-array' | 'map'
   */
  function detectStorageFormat(rawValue) {
    if (Array.isArray(rawValue)) {
      if (rawValue.length === 0) return 'object-array';
      const allStrings = rawValue.every((el) => typeof el === 'string');
      return allStrings ? 'string-array' : 'object-array';
    }
    if (isPlainObject(rawValue)) {
      return 'map';
    }
    return 'object-array';
  }

  function toRecordMap(rawCollection) {
    const map = {};
    if (!rawCollection) return map;

    if (Array.isArray(rawCollection)) {
      for (let i = 0; i < rawCollection.length; i += 1) {
        const rec = normalizeRecord(rawCollection[i], '');
        if (rec && rec.id) {
          map[rec.id] = rec;
        }
      }
      return map;
    }

    if (isPlainObject(rawCollection)) {
      const keys = Object.keys(rawCollection);
      for (let i = 0; i < keys.length; i += 1) {
        const k = keys[i];
        if (k === FEEDBACK_KEY) continue;
        const val = rawCollection[k];
        if (val === false || val === null || val === undefined) continue;
        const rec = normalizeRecord(val, k);
        if (rec && rec.id) {
          map[rec.id] = rec;
        }
      }
    }
    return map;
  }

  function materializeCollection(recordMap, format) {
    const ids = Object.keys(recordMap);
    // Stable sort: newest updatedAt first, then id ascending
    ids.sort((a, b) => {
      const tsDiff =
        toEpochMs(recordMap[b].updatedAt) - toEpochMs(recordMap[a].updatedAt);
      if (tsDiff !== 0) return tsDiff;
      return a < b ? -1 : a > b ? 1 : 0;
    });

    if (format === 'string-array') {
      return ids;
    }

    if (format === 'map') {
      const out = {};
      for (let i = 0; i < ids.length; i += 1) {
        const rec = Object.assign({}, recordMap[ids[i]]);
        if (rec._primitive) {
          out[ids[i]] = true;
        } else {
          delete rec._primitive;
          out[ids[i]] = rec;
        }
      }
      return out;
    }

    // Default: object-array
    return ids.map((id) => {
      const rec = Object.assign({}, recordMap[id]);
      delete rec._primitive;
      return rec;
    });
  }

  function mergeSingleRecord(localRec, remoteRec) {
    const localMs = toEpochMs(localRec.updatedAt);
    const remoteMs = toEpochMs(remoteRec.updatedAt);

    // Determine winner (LWW); on tie prefer richer object
    const localKeys = Object.keys(localRec).filter((k) => k !== '_primitive');
    const remoteKeys = Object.keys(remoteRec).filter((k) => k !== '_primitive');

    let winner = localRec;
    let loser = remoteRec;
    let winnerSide = 'local';

    if (remoteMs > localMs) {
      winner = remoteRec;
      loser = localRec;
      winnerSide = 'remote';
    } else if (remoteMs === localMs && remoteKeys.length > localKeys.length) {
      winner = remoteRec;
      loser = localRec;
      winnerSide = 'remote';
    }

    const merged = Object.assign({}, loser, winner);
    // Fill missing/empty string fields from loser so sparse updates don't wipe metadata
    const allKeys = Object.keys(merged);
    for (let i = 0; i < allKeys.length; i += 1) {
      const key = allKeys[i];
      if (key === '_primitive') continue;
      if (
        (winner[key] === undefined || winner[key] === null || winner[key] === '') &&
        loser[key] !== undefined &&
        loser[key] !== null &&
        loser[key] !== ''
      ) {
        merged[key] = loser[key];
      }
    }

    // Clear _primitive flag if either record carried real metadata
    if (localRec._primitive && remoteRec._primitive) {
      merged._primitive = true;
    } else {
      delete merged._primitive;
    }

    const localCleanKeys = Object.keys(localRec).filter((k) => k !== '_primitive');
    const mergedCleanKeys = Object.keys(merged).filter((k) => k !== '_primitive');
    const changed =
      localCleanKeys.length !== mergedCleanKeys.length ||
      mergedCleanKeys.some((k) => JSON.stringify(merged[k]) !== JSON.stringify(localRec[k]));
    return { record: merged, changed, winnerSide };
  }

  function mergeTombstones(localTombs, remoteTombs) {
    const out = {};
    const apply = (src) => {
      if (!isPlainObject(src)) return;
      const ids = Object.keys(src);
      for (let i = 0; i < ids.length; i += 1) {
        const id = ids[i];
        const ts = toEpochMs(src[id]);
        if (ts > toEpochMs(out[id])) {
          out[id] = new Date(ts).toISOString();
        }
      }
    };
    apply(localTombs);
    apply(remoteTombs);
    return out;
  }

  /**
   * Pure deterministic merge between local and remote favorite collections.
   * Never mutates its inputs and never touches attic-radar-feedback.
   */
  function mergeFavorites(localRaw, remoteRaw, options) {
    const opts = options || {};
    const useTombstones = opts.useTombstones !== false;
    const format = opts.format || detectStorageFormat(localRaw);

    const localMap = toRecordMap(localRaw);
    const remoteMap = toRecordMap(remoteRaw);
    const mergedMap = {};
    const tombstones = useTombstones
      ? mergeTombstones(opts.localTombstones, opts.remoteTombstones)
      : {};

    let added = 0;
    let updated = 0;
    let unchanged = 0;
    let removed = 0;

    const allIds = new Set([...Object.keys(localMap), ...Object.keys(remoteMap)]);
    allIds.forEach((id) => {
      const localRec = localMap[id];
      const remoteRec = remoteMap[id];
      const tombMs = useTombstones ? toEpochMs(tombstones[id]) : 0;

      if (localRec && remoteRec) {
        const result = mergeSingleRecord(localRec, remoteRec);
        const recMs = toEpochMs(result.record.updatedAt);
        if (tombMs > 0 && tombMs > recMs) {
          removed += 1;
          return;
        }
        mergedMap[id] = result.record;
        if (result.changed) {
          updated += 1;
        } else {
          unchanged += 1;
        }
      } else if (remoteRec) {
        const remoteMs = toEpochMs(remoteRec.updatedAt);
        if (tombMs > 0 && tombMs > remoteMs) {
          removed += 1;
          return;
        }
        mergedMap[id] = remoteRec;
        added += 1;
      } else if (localRec) {
        const localMs = toEpochMs(localRec.updatedAt);
        if (tombMs > 0 && tombMs > localMs) {
          removed += 1;
          return;
        }
        mergedMap[id] = localRec;
        unchanged += 1;
      }
    });

    const merged = materializeCollection(mergedMap, format);
    return {
      merged,
      format,
      tombstones,
      stats: {
        localCount: Object.keys(localMap).length,
        remoteCount: Object.keys(remoteMap).length,
        mergedCount: Object.keys(mergedMap).length,
        added,
        updated,
        unchanged,
        removed,
      },
    };
  }

  // ---------------------------------------------------------------------------
  // Import Payload Parser
  // ---------------------------------------------------------------------------

  function parseImportPayload(input) {
    const parsed = typeof input === 'string' ? safeJsonParse(input, null) : input;
    if (parsed === null || parsed === undefined) {
      throw new Error('Invalid JSON payload for favorites import.');
    }

    // Envelope format: attic-radar-favorites-export/v1
    if (isPlainObject(parsed)) {
      if (parsed.storageKey && isForbiddenKey(parsed.storageKey)) {
        throw new Error(
          `Refusing to import payload scoped to "${parsed.storageKey}".`
        );
      }

      if (parsed.schema === SCHEMA_ID || Array.isArray(parsed.items)) {
        return {
          items: Array.isArray(parsed.items) ? parsed.items : [],
          tombstones: isPlainObject(parsed.tombstones) ? parsed.tombstones : {},
          exportedAt: parsed.exportedAt || '',
        };
      }

      if (Array.isArray(parsed.favorites)) {
        return {
          items: parsed.favorites,
          tombstones: isPlainObject(parsed.tombstones) ? parsed.tombstones : {},
          exportedAt: parsed.updatedAt || parsed.exportedAt || '',
        };
      }

      if (Array.isArray(parsed.data)) {
        return {
          items: parsed.data,
          tombstones: isPlainObject(parsed.tombstones) ? parsed.tombstones : {},
          exportedAt: parsed.updatedAt || '',
        };
      }

      // Support raw object map { [id]: item }
      const mapCopy = Object.assign({}, parsed);
      delete mapCopy[FEEDBACK_KEY];
      return {
        items: mapCopy,
        tombstones: {},
        exportedAt: '',
      };
    }

    if (Array.isArray(parsed)) {
      return { items: parsed, tombstones: {}, exportedAt: '' };
    }

    throw new Error('Unsupported favorites JSON format.');
  }

  // ---------------------------------------------------------------------------
  // Sync Client Factory
  // ---------------------------------------------------------------------------

  function createFavoritesSync(initOptions) {
    const options = initOptions || {};
    const storage = resolveStorage(options.storage);
    const fetchImpl =
      options.fetch || (typeof fetch === 'function' ? fetch.bind(globalThis) : null);

    let runtimeConfig = {};
    let listeners = [];

    function readMetaConfig() {
      const out = {};
      if (typeof document === 'undefined' || !document.querySelector) return out;
      const endpointEl = document.querySelector(
        'meta[name="attic-radar-favorites-endpoint"]'
      );
      const secretEl = document.querySelector(
        'meta[name="attic-radar-favorites-secret"]'
      );
      const workspaceEl = document.querySelector(
        'meta[name="attic-radar-favorites-workspace"]'
      );
      if (endpointEl && endpointEl.getAttribute('content')) {
        out.endpoint = endpointEl.getAttribute('content').trim();
      }
      if (secretEl && secretEl.getAttribute('content')) {
        out.secret = secretEl.getAttribute('content').trim();
      }
      if (workspaceEl && workspaceEl.getAttribute('content')) {
        out.workspaceId = workspaceEl.getAttribute('content').trim();
      }
      return out;
    }

    function readWindowConfig() {
      if (typeof window === 'undefined') return {};
      const w =
        window.ATTIC_RADAR_FAVORITES_SYNC_CONFIG ||
        window.__ATTIC_RADAR_FAVORITES_CONFIG__;
      return isPlainObject(w) ? w : {};
    }

    function readStoredConfig() {
      const raw = safeGetItem(storage, CONFIG_KEY);
      const parsed = safeJsonParse(raw, {});
      return isPlainObject(parsed) ? parsed : {};
    }

    function getConfig() {
      const merged = Object.assign(
        {
          endpoint: '',
          secret: '',
          workspaceId: 'default',
          requireSecret: true,
          timeoutMs: DEFAULT_TIMEOUT_MS,
          pushMethod: 'POST',
          autoSync: false,
        },
        readMetaConfig(),
        readWindowConfig(),
        readStoredConfig(),
        options,
        runtimeConfig
      );
      merged.endpoint = normalizeUrlForEndpoint(merged.endpoint);
      merged.secret = typeof merged.secret === 'string' ? merged.secret.trim() : '';
      merged.workspaceId =
        typeof merged.workspaceId === 'string' && merged.workspaceId.trim()
          ? merged.workspaceId.trim()
          : 'default';
      merged.timeoutMs =
        typeof merged.timeoutMs === 'number' && merged.timeoutMs > 0
          ? merged.timeoutMs
          : DEFAULT_TIMEOUT_MS;
      return merged;
    }

    function configure(partial) {
      if (!isPlainObject(partial)) return getConfig();
      const allowed = {};
      if ('endpoint' in partial) allowed.endpoint = normalizeUrlForEndpoint(partial.endpoint);
      if ('secret' in partial) allowed.secret = String(partial.secret || '').trim();
      if ('workspaceId' in partial) allowed.workspaceId = String(partial.workspaceId || 'default').trim();
      if ('requireSecret' in partial) allowed.requireSecret = Boolean(partial.requireSecret);
      if ('timeoutMs' in partial) allowed.timeoutMs = Number(partial.timeoutMs) || DEFAULT_TIMEOUT_MS;
      if ('pushMethod' in partial) {
        const m = String(partial.pushMethod || 'POST').toUpperCase();
        allowed.pushMethod = m === 'PUT' ? 'PUT' : 'POST';
      }
      if ('autoSync' in partial) allowed.autoSync = Boolean(partial.autoSync);

      runtimeConfig = Object.assign({}, runtimeConfig, allowed);
      if (partial.persist !== false) {
        const nextStored = Object.assign({}, readStoredConfig(), allowed);
        safeSetItem(storage, CONFIG_KEY, JSON.stringify(nextStored));
      }
      emitStatus({ mode: getMode(), configured: isCloudConfigured() });
      return getConfig();
    }

    function clearCloudConfig() {
      runtimeConfig = { endpoint: '', secret: '' };
      safeRemoveItem(storage, CONFIG_KEY);
      emitStatus({ mode: getMode(), configured: false });
    }

    function isCloudConfigured() {
      const cfg = getConfig();
      if (!cfg.endpoint) return false;
      if (cfg.requireSecret && !cfg.secret) return false;
      return true;
    }

    function getMode() {
      return isCloudConfigured() ? 'cloudflare-d1' : 'local-json';
    }

    function readMeta() {
      const parsed = safeJsonParse(safeGetItem(storage, META_KEY), {});
      return isPlainObject(parsed) ? parsed : {};
    }

    function writeMeta(meta) {
      const next = Object.assign({}, readMeta(), meta);
      safeSetItem(storage, META_KEY, JSON.stringify(next));
      return next;
    }

    function readLocalFavorites() {
      const raw = safeGetItem(storage, FAVORITES_KEY);
      if (raw === null) return [];
      const parsed = safeJsonParse(raw, []);
      if (Array.isArray(parsed) || isPlainObject(parsed)) return parsed;
      return [];
    }

    function writeLocalFavorites(value) {
      const ok = safeSetItem(storage, FAVORITES_KEY, JSON.stringify(value));
      if (ok && typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
        try {
          window.dispatchEvent(
            new CustomEvent(EVENT_SYNCED, {
              detail: {
                storageKey: FAVORITES_KEY,
                count: Array.isArray(value) ? value.length : Object.keys(value || {}).length,
                mode: getMode(),
                updatedAt: nowIso(),
              },
            })
          );
        } catch (_) {
          // Ignore CustomEvent issues in restricted environments
        }
      }
      return ok;
    }

    function emitStatus(detail) {
      const payload = Object.assign({ timestamp: nowIso(), mode: getMode() }, detail);
      for (let i = 0; i < listeners.length; i += 1) {
        try {
          listeners[i](payload);
        } catch (_) {
          // Listener errors must not break sync flow
        }
      }
      if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
        try {
          window.dispatchEvent(new CustomEvent(EVENT_STATUS, { detail: payload }));
        } catch (_) {
          // Ignore
        }
      }
    }

    function onStatus(cb) {
      if (typeof cb === 'function') listeners.push(cb);
      return function unsubscribe() {
        listeners = listeners.filter((fn) => fn !== cb);
      };
    }

    function recordDeletion(id, timestamp) {
      if (!id) return;
      const meta = readMeta();
      const tombs = isPlainObject(meta.tombstones) ? Object.assign({}, meta.tombstones) : {};
      tombs[String(id)] = timestamp || nowIso();
      writeMeta({ tombstones: tombs });
    }

    // -------------------------------------------------------------------------
    // Mode 1: Zero-Cloudflare JSON Export / Import / Merge
    // -------------------------------------------------------------------------

    function exportPayload(opts) {
      const o = opts || {};
      const localRaw = readLocalFavorites();
      const map = toRecordMap(localRaw);
      const items = materializeCollection(map, 'object-array');
      const meta = readMeta();

      const payload = {
        schema: SCHEMA_ID,
        version: SCHEMA_VERSION,
        exportedAt: nowIso(),
        storageKey: FAVORITES_KEY,
        count: items.length,
        items,
        tombstones: isPlainObject(meta.tombstones) ? meta.tombstones : {},
      };
      if (o.includeMeta) {
        payload.meta = {
          mode: getMode(),
          lastSyncAt: meta.lastSyncAt || null,
          lastExportAt: nowIso(),
        };
      }
      return payload;
    }

    function exportToJsonString(opts) {
      const o = opts || {};
      const payload = exportPayload(o);
      return JSON.stringify(payload, null, o.pretty === false ? 0 : 2);
    }

    function downloadExport(filename) {
      if (typeof document === 'undefined' || typeof Blob === 'undefined') {
        return { ok: false, reason: 'browser-required', json: exportToJsonString() };
      }
      const dateStamp = nowIso().slice(0, 10);
      const targetName = filename || `attic-radar-favorites-${dateStamp}.json`;
      const json = exportToJsonString({ pretty: true, includeMeta: true });
      const blob = new Blob([json], { type: 'application/json;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = targetName;
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      writeMeta({ lastExportAt: nowIso() });
      emitStatus({ action: 'export', ok: true, filename: targetName });
      return { ok: true, filename: targetName, count: exportPayload().count };
    }

    function importFromJson(rawJsonOrObj, opts) {
      const o = opts || {};
      const strategy = o.strategy === 'replace' ? 'replace' : 'merge';
      const parsed = parseImportPayload(rawJsonOrObj);
      const localRaw = readLocalFavorites();
      const format = o.format || detectStorageFormat(localRaw);
      const meta = readMeta();

      let result;
      if (strategy === 'replace') {
        const remoteMap = toRecordMap(parsed.items);
        const replaced = materializeCollection(remoteMap, format);
        result = {
          merged: replaced,
          format,
          tombstones: mergeTombstones({}, parsed.tombstones),
          stats: {
            localCount: Object.keys(toRecordMap(localRaw)).length,
            remoteCount: Object.keys(remoteMap).length,
            mergedCount: Object.keys(remoteMap).length,
            added: Object.keys(remoteMap).length,
            updated: 0,
            unchanged: 0,
            removed: 0,
          },
        };
      } else {
        result = mergeFavorites(localRaw, parsed.items, {
          format,
          useTombstones: o.useTombstones !== false,
          localTombstones: meta.tombstones,
          remoteTombstones: parsed.tombstones,
        });
      }

      writeLocalFavorites(result.merged);
      writeMeta({
        tombstones: result.tombstones,
        lastImportAt: nowIso(),
        lastMode: getMode(),
      });
      emitStatus({ action: 'import', ok: true, strategy, stats: result.stats });
      return { ok: true, strategy, merged: result.merged, stats: result.stats };
    }

    // -------------------------------------------------------------------------
    // Mode 2: Opt-in Cloudflare Worker + D1 Sync (worker/favorites.mjs)
    // -------------------------------------------------------------------------

    function buildHeaders(cfg) {
      const headers = {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      };
      if (cfg.secret) {
        headers.Authorization = `Bearer ${cfg.secret}`;
        headers['X-Favorites-Secret'] = cfg.secret;
      }
      if (cfg.workspaceId) {
        headers['X-Attic-Workspace'] = cfg.workspaceId;
      }
      return headers;
    }

    async function fetchWithTimeout(url, fetchOpts, timeoutMs) {
      if (!fetchImpl) {
        throw new Error('fetch API is unavailable in this environment');
      }
      const controller =
        typeof AbortController === 'function' ? new AbortController() : null;
      const timer = controller
        ? setTimeout(() => controller.abort(), timeoutMs)
        : null;
      try {
        const res = await fetchImpl(
          url,
          controller ? Object.assign({}, fetchOpts, { signal: controller.signal }) : fetchOpts
        );
        return res;
      } finally {
        if (timer) clearTimeout(timer);
      }
    }

    async function sync() {
      const cfg = getConfig();
      if (!isCloudConfigured()) {
        const localRaw = readLocalFavorites();
        const count = Object.keys(toRecordMap(localRaw)).length;
        const result = {
          ok: false,
          fallback: true,
          mode: 'local-json',
          reason: cfg.endpoint ? 'missing-secret' : 'unconfigured',
          count,
        };
        emitStatus(Object.assign({ action: 'sync' }, result));
        return result;
      }

      const url = buildFavoritesEndpointUrl(cfg.endpoint);
      const headers = buildHeaders(cfg);
      const localRaw = readLocalFavorites();
      const format = detectStorageFormat(localRaw);
      const meta = readMeta();

      // Step 1: Pull remote state from worker/favorites.mjs
      let remotePayload = { items: [], tombstones: {} };
      try {
        const getRes = await fetchWithTimeout(
          url,
          { method: 'GET', headers },
          cfg.timeoutMs
        );
        if (!getRes.ok) {
          const errResult = {
            ok: false,
            fallback: true,
            mode: 'local-json',
            reason: 'http-error',
            status: getRes.status,
            stage: 'pull',
          };
          emitStatus(Object.assign({ action: 'sync' }, errResult));
          return errResult;
        }
        const rawJson = await getRes.json();
        remotePayload = parseImportPayload(rawJson);
      } catch (err) {
        const errResult = {
          ok: false,
          fallback: true,
          mode: 'local-json',
          reason: 'network-error',
          stage: 'pull',
          error: err && err.message ? err.message : String(err),
        };
        emitStatus(Object.assign({ action: 'sync' }, errResult));
        return errResult;
      }

      // Step 2: Deterministic merge (local + remote + tombstones)
      const mergedResult = mergeFavorites(localRaw, remotePayload.items, {
        format,
        useTombstones: true,
        localTombstones: meta.tombstones,
        remoteTombstones: remotePayload.tombstones,
      });

      writeLocalFavorites(mergedResult.merged);
      writeMeta({
        tombstones: mergedResult.tombstones,
        lastMode: 'cloudflare-d1',
      });

      // Step 3: Push merged canonical snapshot back to Worker + D1
      const canonicalItems = materializeCollection(
        toRecordMap(mergedResult.merged),
        'object-array'
      );
      const pushBody = JSON.stringify({
        schema: SCHEMA_ID,
        version: SCHEMA_VERSION,
        workspaceId: cfg.workspaceId,
        updatedAt: nowIso(),
        items: canonicalItems,
        tombstones: mergedResult.tombstones,
      });

      try {
        const pushRes = await fetchWithTimeout(
          url,
          { method: cfg.pushMethod, headers, body: pushBody },
          cfg.timeoutMs
        );
        if (!pushRes.ok) {
          const errResult = {
            ok: false,
            fallback: true,
            mode: 'local-json',
            reason: 'http-error',
            status: pushRes.status,
            stage: 'push',
            stats: mergedResult.stats,
          };
          emitStatus(Object.assign({ action: 'sync' }, errResult));
          return errResult;
        }
      } catch (err) {
        const errResult = {
          ok: false,
          fallback: true,
          mode: 'local-json',
          reason: 'network-error',
          stage: 'push',
          error: err && err.message ? err.message : String(err),
          stats: mergedResult.stats,
        };
        emitStatus(Object.assign({ action: 'sync' }, errResult));
        return errResult;
      }

      const syncedAt = nowIso();
      writeMeta({ lastSyncAt: syncedAt, lastMode: 'cloudflare-d1' });
      const okResult = {
        ok: true,
        fallback: false,
        mode: 'cloudflare-d1',
        syncedAt,
        stats: mergedResult.stats,
      };
      emitStatus(Object.assign({ action: 'sync' }, okResult));
      return okResult;
    }

    // -------------------------------------------------------------------------
    // Optional Drop-in Accessible Toolbar UI
    // -------------------------------------------------------------------------

    function mountUI(containerOrSelector) {
      if (typeof document === 'undefined') return null;
      const el =
        typeof containerOrSelector === 'string'
          ? document.querySelector(containerOrSelector)
          : containerOrSelector;
      if (!el) return null;

      el.textContent = '';
      el.classList.add('attic-fav-sync');

      const bar = document.createElement('div');
      bar.style.cssText =
        'display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px 12px;' +
        'border:1px solid #d6d3d1;border-radius:10px;background:#fafaf9;font-size:13px;';

      const badge = document.createElement('span');
      badge.setAttribute('role', 'status');
      badge.setAttribute('aria-live', 'polite');
      badge.style.cssText =
        'font-weight:600;padding:2px 8px;border-radius:999px;background:#e7e5e4;color:#1c1917;';

      const statusText = document.createElement('span');
      statusText.style.cssText = 'color:#57534e;flex:1 1 160px;';

      const exportBtn = document.createElement('button');
      exportBtn.type = 'button';
      exportBtn.textContent = 'Export JSON';
      exportBtn.setAttribute('aria-label', 'Export saved finds as JSON');

      const importBtn = document.createElement('button');
      importBtn.type = 'button';
      importBtn.textContent = 'Import & Merge';
      importBtn.setAttribute('aria-label', 'Import and merge saved finds JSON');

      const fileInput = document.createElement('input');
      fileInput.type = 'file';
      fileInput.accept = 'application/json,.json';
      fileInput.style.display = 'none';
      fileInput.setAttribute('aria-hidden', 'true');

      const syncBtn = document.createElement('button');
      syncBtn.type = 'button';
      syncBtn.textContent = 'Sync Cloud';
      syncBtn.setAttribute('aria-label', 'Sync saved finds with Cloudflare Worker');

      function refreshUI(msg) {
        const mode = getMode();
        const cloud = mode === 'cloudflare-d1';
        badge.textContent = cloud ? 'Cloud Sync (D1)' : 'Local JSON';
        badge.style.background = cloud ? '#dcfce7' : '#e7e5e4';
        badge.style.color = cloud ? '#166534' : '#1c1917';
        syncBtn.disabled = !cloud;
        syncBtn.title = cloud
          ? 'Pull, merge, and push saved finds via Cloudflare Worker + D1'
          : 'Configure a Cloudflare Worker endpoint and secret to enable cloud sync';
        if (msg) {
          statusText.textContent = msg;
        } else {
          const meta = readMeta();
          const count = Object.keys(toRecordMap(readLocalFavorites())).length;
          statusText.textContent = meta.lastSyncAt
            ? `${count} saved · synced ${meta.lastSyncAt.slice(0, 16).replace('T', ' ')}Z`
            : `${count} saved · browser-local`;
        }
      }

      exportBtn.addEventListener('click', () => {
        const res = downloadExport();
        refreshUI(res.ok ? `Exported ${res.count} saved finds.` : 'Export failed.');
      });

      importBtn.addEventListener('click', () => {
        fileInput.value = '';
        fileInput.click();
      });

      fileInput.addEventListener('change', () => {
        const file = fileInput.files && fileInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
          try {
            const res = importFromJson(String(reader.result || ''), { strategy: 'merge' });
            refreshUI(
              `Merged: +${res.stats.added} added, ${res.stats.updated} updated (${res.stats.mergedCount} total).`
            );
          } catch (err) {
            refreshUI(`Import error: ${err.message}`);
          }
        };
        reader.readAsText(file);
      });

      syncBtn.addEventListener('click', async () => {
        syncBtn.disabled = true;
        refreshUI('Syncing…');
        const res = await sync();
        if (res.ok) {
          refreshUI(
            `Cloud synced: +${res.stats.added} added, ${res.stats.updated} updated.`
          );
        } else {
          refreshUI(`Fallback to local (${res.reason}).`);
        }
      });

      bar.appendChild(badge);
      bar.appendChild(statusText);
      bar.appendChild(exportBtn);
      bar.appendChild(importBtn);
      bar.appendChild(syncBtn);
      bar.appendChild(fileInput);
      el.appendChild(bar);
      refreshUI();

      const unsub = onStatus(() => refreshUI());
      return { refresh: refreshUI, destroy: unsub };
    }

    return {
      SCHEMA_ID,
      SCHEMA_VERSION,
      FAVORITES_KEY,
      FEEDBACK_KEY,
      CONFIG_KEY,
      META_KEY,
      FORBIDDEN_KEYS,
      EVENT_SYNCED,
      EVENT_STATUS,
      configure,
      clearCloudConfig,
      getConfig,
      getMode,
      isCloudConfigured,
      readLocalFavorites,
      writeLocalFavorites,
      recordDeletion,
      exportPayload,
      exportToJsonString,
      downloadExport,
      parseImportPayload,
      importFromJson,
      mergeFavorites,
      sync,
      onStatus,
      mountUI,
    };
  }

  // Export default singleton API + factory + pure helpers
  const defaultInstance = createFavoritesSync();
  return Object.assign(defaultInstance, {
    createFavoritesSync,
    detectStorageFormat,
    mergeFavorites,
    parseImportPayload,
    normalizeUrlForEndpoint,
    buildFavoritesEndpointUrl,
  });
});
