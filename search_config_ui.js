/**
 * Attic Radar — Standalone Search Config UI Module
 * Repository: rightpinkgirl1010/vint-discovery-engine
 * Storage: browser-local localStorage ('attic-radar-search-config') — zero Cloudflare setup
 * Schema: JSON export/import compatible with search_config.py
 *
 * Drop-in usage inside index.html:
 *   <div id="attic-radar-search-config-root"></div>
 *   <script src="search_config_ui.js" defer></script>
 *
 * Supports ?embed=1 query param for compact iframe/panel embedding and
 * emits postMessage({ type: 'attic-radar:config-updated', config }) to parent windows.
 */
(function (global) {
  'use strict';

  const STORAGE_KEY = 'attic-radar-search-config';
  const SCHEMA_VERSION = '1.0.0';

  const DEFAULT_CATEGORIES = [
    { id: 'dresses', label: 'Dresses' },
    { id: 'tops_tees', label: 'Tops & Graphic Tees' },
    { id: 'denim', label: 'Denim' },
    { id: 'outerwear', label: 'Outerwear & Jackets' },
    { id: 'sweaters', label: 'Sweaters & Knitwear' },
    { id: 'skirts_pants', label: 'Skirts & Pants' },
    { id: 'workwear_sports', label: 'Workwear & Sports' },
    { id: 'bags_accessories', label: 'Bags & Accessories' },
    { id: 'jewelry', label: 'Jewelry' },
    { id: 'shoes', label: 'Shoes & Boots' },
    { id: 'reworked', label: 'Reworked / Upcycled' },
    { id: 'home_decor', label: 'Home & Decor' }
  ];

  const DEFAULT_SOURCES = [
    {
      id: 'the-vintage-point',
      name: 'The Vintage Point',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'shopthevintagepoint.com',
      base_url: 'https://shopthevintagepoint.com',
      collection_url: 'https://shopthevintagepoint.com/collections/shop-all',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'curated', 'reworked'],
      notes: 'Shopify-style /collections/shop-all indexed; confirm live robots.txt.'
    },
    {
      id: 'holy-thrift',
      name: 'Holy Thrift',
      type: 'indie_storefront',
      platform: 'shopify',
      connector: 'shopify',
      domain: 'holythrift.com',
      base_url: 'https://holythrift.com',
      collection_url: 'https://holythrift.com/pages/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'y2k', 'designer', 'j-fashion'],
      notes: 'Confirmed Shopify; indexed /pages/collections instead of /collections/all.'
    },
    {
      id: 'shop-vintage-collection',
      name: 'Shop Vintage Collection',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'shopvintagecollection.com',
      base_url: 'https://shopvintagecollection.com',
      collection_url: 'https://shopvintagecollection.com/collections/available-items',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'tailored', 'curated'],
      notes: 'Shopify-style /collections/available-items indexed.'
    },
    {
      id: 'ragstock-vintage',
      name: 'Ragstock Vintage',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'ragstock.com',
      base_url: 'https://ragstock.com',
      collection_url: 'https://ragstock.com/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      max_pages_per_run: 10,
      preset_tags: ['indie', 'high-volume', '70s-y2k'],
      notes: 'Large mixed catalog; target vintage handles and cap pagination.'
    },
    {
      id: 'good-style-shop-vintage',
      name: 'Good Style Shop Vintage',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'goodstyleshop.com',
      base_url: 'https://goodstyleshop.com',
      collection_url: 'https://goodstyleshop.com/collections/all',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'true-vintage', '40s-90s'],
      notes: 'Compact /collections/all catalog (~116 in-stock items indexed).'
    },
    {
      id: 'flying-apple-vintage',
      name: 'Flying Apple Vintage',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'flyingapplevintage.com',
      base_url: 'https://www.flyingapplevintage.com',
      collection_url: 'https://www.flyingapplevintage.com/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', '60s-y2k', 'plus-size'],
      notes: 'Indexed /collections covers decade dresses, denim, outerwear, plus size.'
    },
    {
      id: 'hella-thrifty',
      name: 'Hella Thrifty',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'hellathrifty.com',
      base_url: 'https://www.hellathrifty.com',
      collection_url: 'https://www.hellathrifty.com/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', '90s', 'streetwear', 'reworked'],
      notes: 'Indexed /collections covers 90s jerseys, graphic tees, jackets.'
    },
    {
      id: 'vangie-vintage',
      name: 'Vangie Vintage',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'vangie.co',
      base_url: 'https://vangie.co',
      collection_url: 'https://vangie.co/collections/all-products-1',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'antique', 'designer', 'y2k'],
      notes: 'Non-default handle /collections/all-products-1.'
    },
    {
      id: 'vintage-rare-usa',
      name: 'Vintage Rare USA',
      type: 'indie_storefront',
      platform: 'shopify',
      connector: 'shopify',
      domain: 'vintagerareusa.com',
      base_url: 'https://www.vintagerareusa.com',
      collection_url: 'https://www.vintagerareusa.com/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'streetwear', 'workwear', 'sports'],
      notes: 'Confirmed Shopify; verify /collections/all handle live.'
    },
    {
      id: 'west-of-vintage',
      name: 'West of Vintage',
      type: 'indie_storefront',
      platform: 'shopify_style',
      connector: 'shopify',
      domain: 'westofvintage.com',
      base_url: 'https://westofvintage.com',
      collection_url: 'https://westofvintage.com/collections',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'secondhand', 'handmade', 'reworked'],
      notes: 'Shopify-style /collections; skip internal filter collections.'
    },
    {
      id: 'agent-thrift',
      name: 'Agent Thrift',
      type: 'indie_storefront',
      platform: 'shopify',
      connector: 'shopify',
      domain: 'agentthrift.com',
      base_url: 'https://agentthrift.com',
      collection_url: null,
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'tees', 'band-tees', '80s-y2k'],
      notes: 'Confirmed Shopify; resolve collection handle live before enabling.'
    },
    {
      id: 'bad-moon-vintage',
      name: 'Bad Moon Vintage',
      type: 'indie_storefront',
      platform: 'etsy_legacy',
      connector: 'shopify',
      domain: null,
      base_url: null,
      collection_url: null,
      discovery_method: 'manual_linkout_only',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'unverified', 'legacy-etsy'],
      notes: 'Historical Etsy ref only; no standalone storefront verified.'
    },
    {
      id: 'the-vintage-twin',
      name: 'The Vintage Twin',
      type: 'indie_storefront',
      platform: 'shopify',
      connector: 'shopify',
      domain: 'thevintagetwin.com',
      base_url: 'https://www.thevintagetwin.com',
      collection_url: 'https://www.thevintagetwin.com/collections/all-clothing',
      discovery_method: 'shopify_collection_or_sitemap',
      enabled: true,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['indie', 'graphic-tees', 'sports', 'denim'],
      notes: 'Confirmed Shopify; /collections/all-clothing & /collections/all.'
    },
    {
      id: 'etsy',
      name: 'Etsy',
      type: 'marketplace',
      platform: 'etsy',
      connector: 'etsy',
      domain: 'etsy.com',
      base_url: 'https://www.etsy.com',
      collection_url: 'https://openapi.etsy.com/v3',
      discovery_method: 'official_free_api',
      enabled: false,
      requires_paid_api: false,
      requires_api_key: true,
      requires_live_verification: false,
      preset_tags: ['marketplace', 'api-free-tier', 'vintage'],
      notes: 'Uses Open API v3 (x-api-key); HTML scraping blocked by DataDome.'
    },
    {
      id: 'poshmark',
      name: 'Poshmark',
      type: 'marketplace',
      platform: 'poshmark',
      connector: 'marketplace_adapter',
      domain: 'poshmark.com',
      base_url: 'https://poshmark.com',
      collection_url: null,
      discovery_method: 'robots_allowed_browse_only',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['marketplace', 'browse-only', 'linkout'],
      notes: 'robots.txt disallows /search & /api; /brand & /category allowed.'
    },
    {
      id: 'depop',
      name: 'Depop',
      type: 'marketplace',
      platform: 'depop',
      connector: 'marketplace_adapter',
      domain: 'depop.com',
      base_url: 'https://www.depop.com',
      collection_url: null,
      discovery_method: 'manual_linkout_only',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: false,
      preset_tags: ['marketplace', 'cloudflare', 'linkout'],
      notes: 'No public API; Cloudflare challenge blocks plain HTTP polling.'
    },
    {
      id: 'mercari',
      name: 'Mercari',
      type: 'marketplace',
      platform: 'mercari',
      connector: 'marketplace_adapter',
      domain: 'mercari.com',
      base_url: 'https://www.mercari.com',
      collection_url: null,
      discovery_method: 'manual_linkout_only',
      enabled: false,
      requires_paid_api: false,
      requires_live_verification: true,
      preset_tags: ['marketplace', 'cloudflare', 'linkout'],
      notes: 'No public read API; plain HTTP returns 403 via Cloudflare.'
    }
  ];

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function createDefaultConfig() {
    const sources = deepClone(DEFAULT_SOURCES);
    return {
      schema_version: SCHEMA_VERSION,
      storage_key: STORAGE_KEY,
      updated_at: new Date().toISOString(),
      location: {
        city: 'Frederick',
        state: 'MD',
        country: 'US',
        zip_codes: ['21701', '21702', '21703', '21704'],
        radius_miles: 50
      },
      keywords: {
        include: ['vintage', '90s', 'deadstock', 'single stitch'],
        exclude: ['reproduction', 'shein', 'damaged']
      },
      categories: ['dresses', 'tops_tees', 'denim', 'outerwear', 'bags_accessories'],
      price_bounds: {
        currency: 'USD',
        min_price: 5,
        max_price: 150,
        include_unpriced: true
      },
      policy: {
        respect_robots_txt: true,
        paid_apis_allowed: false,
        cloudflare_required: false
      },
      sources: sources,
      enabled_source_ids: sources.filter(function (s) { return s.enabled; }).map(function (s) { return s.id; })
    };
  }

  function safeStorageGet(key) {
    try {
      return global.localStorage ? global.localStorage.getItem(key) : null;
    } catch (_err) {
      return null;
    }
  }

  function safeStorageSet(key, val) {
    try {
      if (global.localStorage) {
        global.localStorage.setItem(key, val);
        return true;
      }
    } catch (_err) {
      return false;
    }
    return false;
  }

  function safeStorageRemove(key) {
    try {
      if (global.localStorage) {
        global.localStorage.removeItem(key);
        return true;
      }
    } catch (_err) {
      return false;
    }
    return false;
  }

  function normalizeZipList(raw) {
    var list = Array.isArray(raw) ? raw : String(raw || '').split(/[,\s]+/);
    var cleaned = [];
    for (var i = 0; i < list.length; i++) {
      var z = String(list[i]).trim();
      if (/^\d{5}$/.test(z) && cleaned.indexOf(z) === -1) cleaned.push(z);
    }
    return cleaned.length ? cleaned : ['21701', '21702', '21703', '21704'];
  }

  function normalizeStringList(raw) {
    var list = Array.isArray(raw) ? raw : String(raw || '').split(',');
    var seen = {};
    var out = [];
    for (var i = 0; i < list.length; i++) {
      var item = String(list[i]).trim();
      var k = item.toLowerCase();
      if (item && !seen[k]) {
        seen[k] = true;
        out.push(item);
      }
    }
    return out;
  }

  /**
   * Validates and normalizes an imported or stored config object so it stays
   * strictly compatible with search_config.py.
   */
  function normalizeConfig(candidate) {
    var base = createDefaultConfig();
    if (!candidate || typeof candidate !== 'object' || Array.isArray(candidate)) {
      throw new Error('Config JSON must be an object.');
    }

    var loc = candidate.location || {};
    base.location = {
      city: typeof loc.city === 'string' && loc.city.trim() ? loc.city.trim() : 'Frederick',
      state: typeof loc.state === 'string' && loc.state.trim() ? loc.state.trim().toUpperCase().slice(0, 2) : 'MD',
      country: typeof loc.country === 'string' && loc.country.trim() ? loc.country.trim().toUpperCase() : 'US',
      zip_codes: normalizeZipList(loc.zip_codes || loc.zips || base.location.zip_codes),
      radius_miles: Math.max(1, Math.min(250, Number(loc.radius_miles) || 50))
    };

    var kw = candidate.keywords || {};
    if (Array.isArray(kw)) {
      base.keywords = { include: normalizeStringList(kw), exclude: [] };
    } else {
      base.keywords = {
        include: normalizeStringList(kw.include !== undefined ? kw.include : base.keywords.include),
        exclude: normalizeStringList(kw.exclude !== undefined ? kw.exclude : base.keywords.exclude)
      };
    }

    if (Array.isArray(candidate.categories)) {
      var validCatIds = DEFAULT_CATEGORIES.map(function (c) { return c.id; });
      base.categories = candidate.categories.filter(function (c) {
        return typeof c === 'string' && validCatIds.indexOf(c) !== -1;
      });
    }

    var pb = candidate.price_bounds || {};
    var minP = pb.min_price !== undefined && pb.min_price !== '' && pb.min_price !== null ? Number(pb.min_price) : 0;
    var maxP = pb.max_price !== undefined && pb.max_price !== '' && pb.max_price !== null ? Number(pb.max_price) : 500;
    if (Number.isNaN(minP) || minP < 0) minP = 0;
    if (Number.isNaN(maxP) || maxP < 0) maxP = 0;
    if (maxP > 0 && minP > maxP) {
      var tmp = minP;
      minP = maxP;
      maxP = tmp;
    }
    base.price_bounds = {
      currency: typeof pb.currency === 'string' && pb.currency.trim() ? pb.currency.trim().toUpperCase() : 'USD',
      min_price: Math.round(minP * 100) / 100,
      max_price: Math.round(maxP * 100) / 100,
      include_unpriced: pb.include_unpriced !== undefined ? Boolean(pb.include_unpriced) : true
    };

    var pol = candidate.policy || {};
    base.policy = {
      respect_robots_txt: pol.respect_robots_txt !== undefined ? Boolean(pol.respect_robots_txt) : true,
      paid_apis_allowed: false,
      cloudflare_required: false
    };

    // Merge enabled states from either sources[] or enabled_source_ids[]
    var enabledMap = {};
    var hasSourceArray = Array.isArray(candidate.sources);
    var hasEnabledIds = Array.isArray(candidate.enabled_source_ids);
    if (hasSourceArray) {
      candidate.sources.forEach(function (src) {
        if (src && typeof src.id === 'string') {
          enabledMap[src.id] = Boolean(src.enabled);
        }
      });
    } else if (hasEnabledIds) {
      base.sources.forEach(function (src) { enabledMap[src.id] = false; });
      candidate.enabled_source_ids.forEach(function (id) {
        if (typeof id === 'string') enabledMap[id] = true;
      });
    }

    if (hasSourceArray || hasEnabledIds) {
      base.sources = base.sources.map(function (src) {
        if (Object.prototype.hasOwnProperty.call(enabledMap, src.id)) {
          src.enabled = enabledMap[src.id];
        }
        return src;
      });
    }

    base.enabled_source_ids = base.sources.filter(function (s) { return s.enabled; }).map(function (s) { return s.id; });
    base.updated_at = typeof candidate.updated_at === 'string' ? candidate.updated_at : new Date().toISOString();
    return base;
  }

  function loadConfig() {
    var raw = safeStorageGet(STORAGE_KEY);
    if (!raw) return createDefaultConfig();
    try {
      return normalizeConfig(JSON.parse(raw));
    } catch (_err) {
      return createDefaultConfig();
    }
  }

  function saveConfig(config) {
    var normalized = normalizeConfig(config);
    normalized.updated_at = new Date().toISOString();
    var json = JSON.stringify(normalized, null, 2);
    var persisted = safeStorageSet(STORAGE_KEY, json);
    try {
      if (global.parent && global.parent !== global) {
        global.parent.postMessage({ type: 'attic-radar:config-updated', storageKey: STORAGE_KEY, config: normalized }, '*');
      }
    } catch (_err) {
      // Ignore cross-origin postMessage restrictions
    }
    return { config: normalized, json: json, persisted: persisted, bytes: json.length };
  }

  function isEmbedMode() {
    try {
      var params = new URLSearchParams(global.location.search);
      return params.get('embed') === '1' || params.get('embed') === 'true';
    } catch (_err) {
      return false;
    }
  }

  function exportToFile(config) {
    var json = JSON.stringify(normalizeConfig(config), null, 2);
    var blob = new Blob([json], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'attic-radar-search-config.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    return json;
  }

  function resetConfig() {
    safeStorageRemove(STORAGE_KEY);
    return saveConfig(createDefaultConfig());
  }

  function runSmokeChecks() {
    var results = [];
    function check(name, fn) {
      try {
        var detail = fn();
        results.push({ name: name, pass: true, detail: detail || 'OK' });
      } catch (err) {
        results.push({ name: name, pass: false, detail: err.message || String(err) });
      }
    }

    check('Frederick, MD defaults', function () {
      var def = createDefaultConfig();
      if (def.location.city !== 'Frederick' || def.location.state !== 'MD') throw new Error('City/state mismatch');
      if (def.location.zip_codes.join(',') !== '21701,21702,21703,21704') throw new Error('ZIP defaults mismatch');
      if (def.location.radius_miles !== 50) throw new Error('Radius default != 50');
      return '21701-21704, 50 mi';
    });

    check('All 13 indie + 4 marketplaces', function () {
      var def = createDefaultConfig();
      var indie = def.sources.filter(function (s) { return s.type === 'indie_storefront'; }).length;
      var mkt = def.sources.filter(function (s) { return s.type === 'marketplace'; }).length;
      if (indie !== 13 || mkt !== 4) throw new Error('Got ' + indie + ' indie, ' + mkt + ' marketplaces');
      return '13 indie + 4 marketplaces (17 total)';
    });

    check('localStorage key & round-trip', function () {
      var key = STORAGE_KEY;
      if (key !== 'attic-radar-search-config') throw new Error('Unexpected storage key');
      var sample = createDefaultConfig();
      sample.location.radius_miles = 40;
      var ok = safeStorageSet(key + '__smoke', JSON.stringify(sample));
      var parsed = ok ? normalizeConfig(JSON.parse(safeStorageGet(key + '__smoke'))) : normalizeConfig(sample);
      safeStorageRemove(key + '__smoke');
      if (parsed.location.radius_miles !== 40) throw new Error('Round-trip mismatch');
      return ok ? 'Persisted & verified' : 'In-memory fallback active';
    });

    check('Zero paid APIs / zero Cloudflare', function () {
      var def = createDefaultConfig();
      if (def.policy.paid_apis_allowed !== false || def.policy.cloudflare_required !== false) {
        throw new Error('Policy flags drifted');
      }
      var paid = def.sources.filter(function (s) { return s.requires_paid_api; });
      if (paid.length) throw new Error('Found paid API source');
      return 'All 17 sources free/no-Cloudflare';
    });

    check('Price-bound normalization guard', function () {
      var swapped = normalizeConfig({ price_bounds: { min_price: 200, max_price: 50 } });
      if (swapped.price_bounds.min_price !== 50 || swapped.price_bounds.max_price !== 200) {
        throw new Error('Did not normalize inverted price bounds');
      }
      return 'Inverted bounds auto-swapped ($50–$200)';
    });

    check('Embed query detection (?embed=1)', function () {
      var active = isEmbedMode();
      return active ? 'Active (?embed=1 detected)' : 'Standard mode (append ?embed=1 to test)';
    });

    return results;
  }

  global.AtticRadarSearchConfig = {
    STORAGE_KEY: STORAGE_KEY,
    SCHEMA_VERSION: SCHEMA_VERSION,
    DEFAULT_CATEGORIES: DEFAULT_CATEGORIES,
    DEFAULT_SOURCES: DEFAULT_SOURCES,
    createDefaultConfig: createDefaultConfig,
    normalizeConfig: normalizeConfig,
    loadConfig: loadConfig,
    saveConfig: saveConfig,
    resetConfig: resetConfig,
    exportToFile: exportToFile,
    isEmbedMode: isEmbedMode,
    runSmokeChecks: runSmokeChecks
  };
})(typeof window !== 'undefined' ? window : globalThis);
