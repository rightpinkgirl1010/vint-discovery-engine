/**
 * Attic Radar — Zero-Dependency Route & Local Sales Map Upgrade Module
 * Target: rightpinkgirl1010/vint-discovery-engine (map.html)
 *
 * Consumes GeoJSON / JSON outputs from:
 *   - route_planner.py  (ordered stops, legs, origin, distance metadata, FeatureCollection)
 *   - local_sales_helper.py (GeoJSON FeatureCollection or { sales: [] } around Frederick, MD)
 *
 * Features:
 *   - Default Frederick, MD anchor (39.4143, -77.4105), ZIPs 21701-21704, 25 mi radius
 *   - #sortDistanceBtn DOM wiring (toggle distance asc / default order, aria-pressed state)
 *   - Strict address_withheld privacy redaction (UI, data attrs, and route URLs)
 *   - ?embed=1 Notion mode preservation (compact class, safe external links, no popups)
 *   - Rolling 5-year date filter compatibility (flexible date aliases, leap-year safe)
 *   - Keyless Google Maps multi-stop Directions URL builder (with automatic leg chunking)
 *   - XSS-safe HTML escaping & URL sanitization
 *
 * Zero dependencies. Safe in both browser (<script src="route_map_patch.js">) and Node.js.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.AtticRadarRouteMap = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const FREDERICK_DEFAULTS = Object.freeze({
    name: "Frederick, MD",
    lat: 39.4143,
    lon: -77.4105,
    zips: Object.freeze(["21701", "21702", "21703", "21704"]),
    radiusMiles: 25,
    rollingYears: 5,
    maxWaypointsPerLeg: 9,
    travelMode: "driving",
  });

  const EARTH_RADIUS_MILES = 3958.7613;
  const ALLOWED_TRAVEL_MODES = Object.freeze(["driving", "walking", "bicycling", "transit"]);

  /**
   * Escape untrusted strings for safe HTML insertion.
   */
  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /**
   * Allow only http:, https:, and safe relative URLs.
   */
  function sanitizeUrl(raw) {
    if (raw === null || raw === undefined) return "";
    const trimmed = String(raw).trim();
    if (!trimmed) return "";
    // Block control chars and obfuscated schemes
    const compact = trimmed.replace(/[\u0000-\u0020]+/g, "").toLowerCase();
    if (
      compact.startsWith("javascript:") ||
      compact.startsWith("data:") ||
      compact.startsWith("vbscript:") ||
      compact.startsWith("file:")
    ) {
      return "";
    }
    if (/^https?:\/\//i.test(trimmed)) return trimmed;
    if (trimmed.startsWith("/") && !trimmed.startsWith("//")) return trimmed;
    if (trimmed.startsWith("./") || trimmed.startsWith("../") || trimmed.startsWith("#")) {
      return trimmed;
    }
    return "";
  }

  /**
   * Parse finite number or return null.
   */
  function toFiniteNumber(value) {
    if (value === null || value === undefined || value === "") return null;
    const num = Number(value);
    return Number.isFinite(num) ? num : null;
  }

  /**
   * Compute Haversine great-circle distance in miles.
   */
  function haversineMiles(lat1, lon1, lat2, lon2) {
    const aLat = toFiniteNumber(lat1);
    const aLon = toFiniteNumber(lon1);
    const bLat = toFiniteNumber(lat2);
    const bLon = toFiniteNumber(lon2);
    if (aLat === null || aLon === null || bLat === null || bLon === null) {
      return null;
    }
    const toRad = (deg) => (deg * Math.PI) / 180;
    const dLat = toRad(bLat - aLat);
    const dLon = toRad(bLon - aLon);
    const sinLat = Math.sin(dLat / 2);
    const sinLon = Math.sin(dLon / 2);
    const h =
      sinLat * sinLat +
      Math.cos(toRad(aLat)) * Math.cos(toRad(bLat)) * sinLon * sinLon;
    const c = 2 * Math.atan2(Math.sqrt(Math.min(1, h)), Math.sqrt(Math.max(0, 1 - h)));
    return Math.round(EARTH_RADIUS_MILES * c * 100) / 100;
  }

  /**
   * Detect whether ?embed=1 (or embed=true) Notion mode is active.
   */
  function isEmbedMode(searchString) {
    const raw =
      typeof searchString === "string"
        ? searchString
        : typeof window !== "undefined" && window.location
        ? window.location.search
        : "";
    if (!raw) return false;
    const params = new URLSearchParams(raw.startsWith("?") ? raw : "?" + raw);
    const flag = (params.get("embed") || "").trim().toLowerCase();
    return flag === "1" || flag === "true" || flag === "yes";
  }

  /**
   * Extract a 5-digit ZIP code string if present.
   */
  function normalizeZip(value) {
    if (value === null || value === undefined) return "";
    const match = String(value).match(/\b(\d{5})(?:-\d{4})?\b/);
    return match ? match[1] : "";
  }

  /**
   * Determine if a feature or sale object marks its address as withheld/private.
   */
  function isAddressWithheld(record) {
    if (!record || typeof record !== "object") return false;
    const props = record.properties && typeof record.properties === "object" ? record.properties : record;
    const privacy = props.privacy && typeof props.privacy === "object" ? props.privacy : {};
    const flag =
      props.address_withheld ??
      props.addressWithheld ??
      props.address_hidden ??
      props.withhold_address ??
      privacy.address_withheld ??
      record.address_withheld;
    if (flag === true || flag === 1) return true;
    if (typeof flag === "string") {
      const normalized = flag.trim().toLowerCase();
      return normalized === "true" || normalized === "1" || normalized === "yes";
    }
    return false;
  }

  /**
   * Parse a flexible date string/value into a UTC Date (or null).
   */
  function parseDate(value) {
    if (!value) return null;
    if (value instanceof Date) {
      return Number.isNaN(value.getTime()) ? null : value;
    }
    const str = String(value).trim();
    if (!str) return null;
    // Date-only ISO string YYYY-MM-DD -> parse as UTC midnight to avoid TZ drift
    const isoDate = str.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (isoDate) {
      const d = new Date(Date.UTC(Number(isoDate[1]), Number(isoDate[2]) - 1, Number(isoDate[3])));
      return Number.isNaN(d.getTime()) ? null : d;
    }
    const parsed = new Date(str);
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }

  /**
   * Compute rolling N-year cutoff date relative to referenceDate (leap-year safe).
   */
  function getRollingCutoffDate(years, referenceDate) {
    const n = Number.isFinite(Number(years)) && Number(years) > 0 ? Number(years) : FREDERICK_DEFAULTS.rollingYears;
    const ref = parseDate(referenceDate) || new Date();
    const targetYear = ref.getUTCFullYear() - n;
    const month = ref.getUTCMonth();
    const day = ref.getUTCDate();
    // Clamp Feb 29 -> Feb 28 on non-leap target years
    const maxDay = new Date(Date.UTC(targetYear, month + 1, 0)).getUTCDate();
    return new Date(Date.UTC(targetYear, month, Math.min(day, maxDay)));
  }

  /**
   * Extract the most relevant event/listing date from a normalized or raw record.
   */
  function extractRecordDate(record) {
    const props = record && record.properties ? record.properties : record || {};
    const candidates = [
      props.end_date,
      props.start_date,
      props.sale_date,
      props.event_date,
      props.date,
      props.updated_at,
      props.listed_at,
      props.created_at,
    ];
    for (const candidate of candidates) {
      const dt = parseDate(candidate);
      if (dt) return dt;
    }
    return null;
  }

  /**
   * Filter items to a rolling 5-year date window.
   */
  function filterByRollingWindow(items, options) {
    const opts = options || {};
    const years = opts.years ?? FREDERICK_DEFAULTS.rollingYears;
    const includeUndated = opts.includeUndated !== false;
    const cutoff = getRollingCutoffDate(years, opts.referenceDate);
    return (Array.isArray(items) ? items : []).filter((item) => {
      const dt = item && item.dateObj ? item.dateObj : extractRecordDate(item);
      if (!dt) return includeUndated;
      return dt.getTime() >= cutoff.getTime();
    });
  }

  /**
   * Round a coordinate to 2 decimal places (~0.7 mi) for approximate display when withheld.
   */
  function approxCoord(value) {
    const num = toFiniteNumber(value);
    if (num === null) return null;
    return Math.round(num * 100) / 100;
  }

  /**
   * Build a privacy-safe location label. Never reveals street address when address_withheld is true.
   */
  function formatSafeLocationLabel(props, withheld) {
    const city = (props.city || "").trim();
    const state = (props.state || "").trim();
    const zip = normalizeZip(props.zip || props.postal_code || props.zipcode);
    const neighborhood = (props.neighborhood || props.area || "").trim();
    const cityStateZip = [city && state ? `${city}, ${state}` : city || state, zip]
      .filter(Boolean)
      .join(" ");

    if (withheld) {
      if (neighborhood && cityStateZip) {
        return `${neighborhood} · ${cityStateZip} (address withheld)`;
      }
      if (cityStateZip) {
        return `${cityStateZip} (address withheld)`;
      }
      return "Approximate area (address withheld)";
    }

    const street = (props.address || props.street_address || props.full_address || "").trim();
    if (street) {
      if (city && street.toLowerCase().includes(city.toLowerCase())) return street;
      return [street, cityStateZip].filter(Boolean).join(", ");
    }
    return cityStateZip || FREDERICK_DEFAULTS.name;
  }

  /**
   * Normalize coordinates from a GeoJSON feature or flat sale/stop object.
   */
  function extractCoords(raw) {
    if (!raw || typeof raw !== "object") return { lat: null, lon: null };
    if (raw.geometry && raw.geometry.type === "Point" && Array.isArray(raw.geometry.coordinates)) {
      const [lon, lat] = raw.geometry.coordinates;
      return { lat: toFiniteNumber(lat), lon: toFiniteNumber(lon) };
    }
    const props = raw.properties && typeof raw.properties === "object" ? raw.properties : raw;
    const lat = toFiniteNumber(props.lat ?? props.latitude ?? raw.lat ?? raw.latitude);
    const lon = toFiniteNumber(props.lon ?? props.lng ?? props.longitude ?? raw.lon ?? raw.lng ?? raw.longitude);
    return { lat, lon };
  }

  /**
   * Normalize a single GeoJSON feature, local_sales_helper sale, or route_planner stop.
   */
  function normalizeEntry(raw, index, origin) {
    const anchor = origin || FREDERICK_DEFAULTS;
    const isFeature = raw && raw.type === "Feature" && raw.properties;
    const props = isFeature ? raw.properties : raw || {};
    const withheld = isAddressWithheld(raw);
    const coords = extractCoords(raw);

    const rawDistance = toFiniteNumber(
      props.distance_miles ??
        props.distance_mi ??
        props.distance_from_origin_mi ??
        props.distanceFromOriginMi
    );
    const computedDistance =
      coords.lat !== null && coords.lon !== null
        ? haversineMiles(anchor.lat, anchor.lon, coords.lat, coords.lon)
        : null;
    const distanceMiles = rawDistance !== null ? Math.round(rawDistance * 100) / 100 : computedDistance;

    const dateObj = extractRecordDate(raw);
    const zip = normalizeZip(props.zip || props.postal_code || props.zipcode || props.address);
    const id = String(props.id || raw.id || props.slug || `stop-${index + 1}`);
    const title = String(props.title || props.name || props.label || `Stop ${index + 1}`).trim();
    const category = String(props.category || props.sale_type || props.type || "local_sale").trim();
    const sourceUrl = sanitizeUrl(props.url || props.source_url || props.link || "");
    const stopOrder = toFiniteNumber(props.stop_order ?? props.stopOrder ?? props.order);

    const safeLat = withheld ? approxCoord(coords.lat) : coords.lat;
    const safeLon = withheld ? approxCoord(coords.lon) : coords.lon;
    const displayAddress = formatSafeLocationLabel(props, withheld);

    return {
      id,
      title,
      category,
      lat: safeLat,
      lon: safeLon,
      // Keep internal exact flag strictly private for withholding verification (never emit address string)
      address_withheld: withheld,
      displayAddress,
      city: String(props.city || "").trim(),
      state: String(props.state || "").trim(),
      zip,
      inDefaultZip: zip ? FREDERICK_DEFAULTS.zips.includes(zip) : false,
      distanceMiles,
      distanceFromPrevMiles: toFiniteNumber(props.distance_from_prev_mi ?? props.leg_miles),
      stopOrder: stopOrder !== null ? stopOrder : index + 1,
      originalIndex: index,
      date: props.start_date || props.date || props.sale_date || (dateObj ? dateObj.toISOString().slice(0, 10) : ""),
      endDate: props.end_date || "",
      dateObj,
      source: String(props.source || props.provenance || "").trim(),
      sourceUrl,
      // Raw street address is deliberately stripped when withheld
      streetAddress: withheld ? "" : String(props.address || props.street_address || props.full_address || "").trim(),
    };
  }

  /**
   * Consume GeoJSON FeatureCollection or JSON output from route_planner.py / local_sales_helper.py.
   */
  function normalizeDataset(payload, options) {
    const opts = options || {};
    const rawOrigin = (payload && typeof payload === "object" && payload.origin) || {};
    const origin = {
      name: String(opts.originName || rawOrigin.name || FREDERICK_DEFAULTS.name),
      lat: toFiniteNumber(opts.originLat ?? rawOrigin.lat ?? rawOrigin.latitude) ?? FREDERICK_DEFAULTS.lat,
      lon: toFiniteNumber(opts.originLon ?? rawOrigin.lon ?? rawOrigin.lng ?? rawOrigin.longitude) ?? FREDERICK_DEFAULTS.lon,
      zips: Array.isArray(opts.zips) ? opts.zips.map(String) : [...FREDERICK_DEFAULTS.zips],
    };

    const radiusMiles =
      toFiniteNumber(opts.radiusMiles ?? (payload && payload.radius_miles)) ??
      FREDERICK_DEFAULTS.radiusMiles;

    let rawItems = [];
    if (Array.isArray(payload)) {
      rawItems = payload;
    } else if (payload && typeof payload === "object") {
      if (payload.type === "FeatureCollection" && Array.isArray(payload.features)) {
        rawItems = payload.features;
      } else if (payload.geojson && Array.isArray(payload.geojson.features)) {
        rawItems = payload.geojson.features;
      } else if (Array.isArray(payload.stops)) {
        rawItems = payload.stops;
      } else if (Array.isArray(payload.sales)) {
        rawItems = payload.sales;
      } else if (Array.isArray(payload.features)) {
        rawItems = payload.features;
      }
    }

    const seen = new Set();
    const entries = [];
    rawItems.forEach((raw, idx) => {
      const entry = normalizeEntry(raw, idx, origin);
      const dedupeKey = `${entry.id}|${entry.title.toLowerCase()}|${entry.zip}`;
      if (seen.has(dedupeKey)) return;
      seen.add(dedupeKey);
      entries.push(entry);
    });

    const dateFiltered = filterByRollingWindow(entries, {
      years: opts.rollingYears ?? FREDERICK_DEFAULTS.rollingYears,
      referenceDate: opts.referenceDate,
      includeUndated: opts.includeUndated,
    });

    const filterByRadius = opts.applyRadiusFilter !== false;
    const finalEntries = filterByRadius
      ? dateFiltered.filter((entry) => entry.distanceMiles === null || entry.distanceMiles <= radiusMiles)
      : dateFiltered;

    return {
      origin,
      radiusMiles,
      totalInput: rawItems.length,
      entries: finalEntries,
    };
  }

  /**
   * Convert normalized entries back into a privacy-safe GeoJSON FeatureCollection.
   */
  function toSafeGeoJSON(entries) {
    const features = (Array.isArray(entries) ? entries : [])
      .filter((e) => e.lat !== null && e.lon !== null)
      .map((e) => ({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [e.lon, e.lat],
        },
        properties: {
          id: e.id,
          title: e.title,
          category: e.category,
          address: e.address_withheld ? null : e.streetAddress || e.displayAddress,
          display_address: e.displayAddress,
          address_withheld: e.address_withheld,
          city: e.city,
          state: e.state,
          zip: e.zip,
          distance_miles: e.distanceMiles,
          stop_order: e.stopOrder,
          start_date: e.date,
          end_date: e.endDate,
          source: e.source,
          url: e.sourceUrl,
        },
      }));
    return { type: "FeatureCollection", features };
  }

  /**
   * Sort entries by distance ascending (nulls last) or restore original route/input order.
   */
  function sortEntries(entries, mode) {
    const list = Array.isArray(entries) ? entries.slice() : [];
    if (mode === "distance") {
      list.sort((a, b) => {
        const da = a.distanceMiles === null ? Number.POSITIVE_INFINITY : a.distanceMiles;
        const db = b.distanceMiles === null ? Number.POSITIVE_INFINITY : b.distanceMiles;
        if (da !== db) return da - db;
        return a.originalIndex - b.originalIndex;
      });
      return list;
    }
    list.sort((a, b) => {
      if (a.stopOrder !== b.stopOrder) return a.stopOrder - b.stopOrder;
      return a.originalIndex - b.originalIndex;
    });
    return list;
  }

  /**
   * Format a stop into a keyless Google Maps waypoint token.
   * Returns null if withheld privacy prevents routing to it.
   */
  function formatWaypointToken(stop, options) {
    const opts = options || {};
    if (!stop || typeof stop !== "object") return null;
    if (stop.address_withheld) {
      if (!opts.includeWithheldAreaFallback) return null;
      const area = [stop.city && stop.state ? `${stop.city}, ${stop.state}` : stop.city || stop.state, stop.zip]
        .filter(Boolean)
        .join(" ");
      return area || null;
    }
    if (stop.lat !== null && stop.lon !== null) {
      return `${Number(stop.lat).toFixed(5)},${Number(stop.lon).toFixed(5)}`;
    }
    if (stop.streetAddress) return stop.streetAddress;
    if (stop.displayAddress && !stop.displayAddress.includes("withheld")) return stop.displayAddress;
    return null;
  }

  /**
   * Build keyless Google Maps Directions URL(s), chunking automatically if stops exceed maxWaypoints.
   */
  function buildGoogleMapsRouteLegs(stops, options) {
    const opts = options || {};
    const originObj = opts.origin || FREDERICK_DEFAULTS;
    const originToken =
      toFiniteNumber(originObj.lat) !== null && toFiniteNumber(originObj.lon) !== null
        ? `${Number(originObj.lat).toFixed(5)},${Number(originObj.lon).toFixed(5)}`
        : FREDERICK_DEFAULTS.name;

    const travelMode = ALLOWED_TRAVEL_MODES.includes(String(opts.travelMode || "").toLowerCase())
      ? String(opts.travelMode).toLowerCase()
      : FREDERICK_DEFAULTS.travelMode;

    const maxWaypoints = Math.max(
      1,
      Math.min(20, Math.floor(toFiniteNumber(opts.maxWaypoints) ?? FREDERICK_DEFAULTS.maxWaypointsPerLeg))
    );

    const routable = [];
    const skippedWithheld = [];
    for (const stop of Array.isArray(stops) ? stops : []) {
      const token = formatWaypointToken(stop, opts);
      if (token) {
        routable.push({ stop, token });
      } else if (stop && stop.address_withheld) {
        skippedWithheld.push(stop.id || stop.title || "withheld-stop");
      }
    }

    if (routable.length === 0) {
      return { legs: [], skippedWithheld };
    }

    const chunkSize = maxWaypoints + 1; // intermediate waypoints + destination
    const legs = [];
    let legOrigin = originToken;

    for (let i = 0; i < routable.length; i += chunkSize) {
      const slice = routable.slice(i, i + chunkSize);
      const destination = slice[slice.length - 1];
      const intermediates = slice.slice(0, -1);

      const params = [
        "api=1",
        `origin=${encodeURIComponent(legOrigin)}`,
        `destination=${encodeURIComponent(destination.token)}`,
        `travelmode=${encodeURIComponent(travelMode)}`,
      ];
      if (intermediates.length > 0) {
        params.push(`waypoints=${intermediates.map((item) => encodeURIComponent(item.token)).join("%7C")}`);
      }

      legs.push({
        legIndex: legs.length + 1,
        url: `https://www.google.com/maps/dir/?${params.join("&")}`,
        stopIds: slice.map((item) => item.stop.id),
        stopCount: slice.length,
      });

      if (opts.roundTrip && i + chunkSize >= routable.length) {
        // Optional return leg not forced unless explicitly requested
      }
      legOrigin = destination.token;
    }

    return { legs, skippedWithheld };
  }

  /**
   * Convenience wrapper returning the primary keyless Google Maps URL string (or "").
   */
  function buildGoogleMapsRouteUrl(stops, options) {
    const result = buildGoogleMapsRouteLegs(stops, options);
    return result.legs.length > 0 ? result.legs[0].url : "";
  }

  /**
   * Render XSS-safe HTML list markup for the stops / sales panel.
   */
  function renderStopListHtml(entries, options) {
    const opts = options || {};
    const list = Array.isArray(entries) ? entries : [];
    if (list.length === 0) {
      return '<p class="ar-route-empty">No local sales or stops match the current radius and 5-year date filter.</p>';
    }
    return list
      .map((entry, idx) => {
        const distLabel = entry.distanceMiles !== null ? `${entry.distanceMiles.toFixed(1)} mi` : "—";
        const privacyBadge = entry.address_withheld
          ? '<span class="ar-badge ar-badge-privacy">Address withheld</span>'
          : "";
        const dateBadge = entry.date ? `<span class="ar-badge ar-badge-date">${escapeHtml(entry.date)}</span>` : "";
        const linkHtml = entry.sourceUrl
          ? `<a class="ar-stop-link" href="${escapeHtml(entry.sourceUrl)}" target="_blank" rel="noopener noreferrer">View listing</a>`
          : "";
        return (
          `<article class="ar-route-stop" data-stop-id="${escapeHtml(entry.id)}" ` +
          `data-address-withheld="${entry.address_withheld ? "true" : "false"}" ` +
          `data-distance-mi="${entry.distanceMiles !== null ? escapeHtml(entry.distanceMiles) : ""}">` +
          `<div class="ar-stop-header">` +
          `<span class="ar-stop-index">${idx + 1}</span>` +
          `<strong class="ar-stop-title">${escapeHtml(entry.title)}</strong>` +
          `<span class="ar-stop-distance">${escapeHtml(distLabel)}</span>` +
          `</div>` +
          `<div class="ar-stop-meta">${escapeHtml(entry.displayAddress)}</div>` +
          `<div class="ar-stop-tags">${privacyBadge}${dateBadge}${linkHtml}</div>` +
          `</article>`
        );
      })
      .join("");
  }

  /**
   * Wire #sortDistanceBtn and initialize embed mode / optional route rendering in the browser.
   */
  function init(config) {
    const opts = config || {};
    const doc = opts.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return { initialized: false, reason: "no-dom" };

    const embedded = isEmbedMode(opts.searchString);
    if (embedded && doc.body && doc.body.classList) {
      doc.body.classList.add("embed-mode", "ar-notion-embed");
    }

    let state = {
      sortMode: opts.initialSortMode === "distance" ? "distance" : "route",
      dataset: normalizeDataset(opts.data || [], opts),
      embedded,
    };

    const btn = doc.getElementById(opts.sortButtonId || "sortDistanceBtn");
    const listContainer = opts.listContainerId ? doc.getElementById(opts.listContainerId) : null;
    const routeLinkContainer = opts.routeLinkContainerId ? doc.getElementById(opts.routeLinkContainerId) : null;

    function sync() {
      const sorted = sortEntries(state.dataset.entries, state.sortMode);
      if (btn) {
        const isDist = state.sortMode === "distance";
        btn.setAttribute("aria-pressed", isDist ? "true" : "false");
        if (btn.classList) {
          btn.classList.toggle("is-active", isDist);
        }
        btn.textContent = isDist ? "Sorted by Distance" : "Sort by Distance";
      }
      if (listContainer) {
        listContainer.innerHTML = renderStopListHtml(sorted, { embedded: state.embedded });
      }
      const routeBundle = buildGoogleMapsRouteLegs(sorted, {
        origin: state.dataset.origin,
        travelMode: opts.travelMode,
        maxWaypoints: opts.maxWaypoints,
      });
      if (routeLinkContainer) {
        if (routeBundle.legs.length === 0) {
          routeLinkContainer.innerHTML = "";
        } else {
          routeLinkContainer.innerHTML = routeBundle.legs
            .map((leg) => {
              const label =
                routeBundle.legs.length === 1
                  ? `Open Route in Google Maps (${leg.stopCount} stops)`
                  : `Open Leg ${leg.legIndex} (${leg.stopCount} stops)`;
              return `<a class="ar-gmaps-link" href="${escapeHtml(leg.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`;
            })
            .join(" ");
        }
      }
      if (typeof opts.onUpdate === "function") {
        opts.onUpdate({
          sortMode: state.sortMode,
          entries: sorted,
          geojson: toSafeGeoJSON(sorted),
          routeLegs: routeBundle.legs,
          skippedWithheld: routeBundle.skippedWithheld,
          embedded: state.embedded,
        });
      }
    }

    if (btn && !btn.dataset.arSortWired) {
      btn.dataset.arSortWired = "1";
      btn.addEventListener("click", function () {
        state.sortMode = state.sortMode === "distance" ? "route" : "distance";
        sync();
      });
    }

    sync();

    return {
      initialized: true,
      embedded,
      getState: () => ({ ...state, entries: sortEntries(state.dataset.entries, state.sortMode) }),
      setData: (nextData) => {
        state.dataset = normalizeDataset(nextData, opts);
        sync();
      },
      toggleSort: () => {
        state.sortMode = state.sortMode === "distance" ? "route" : "distance";
        sync();
      },
    };
  }

  return Object.freeze({
    FREDERICK_DEFAULTS,
    escapeHtml,
    sanitizeUrl,
    haversineMiles,
    isEmbedMode,
    isAddressWithheld,
    parseDate,
    getRollingCutoffDate,
    filterByRollingWindow,
    normalizeEntry,
    normalizeDataset,
    toSafeGeoJSON,
    sortEntries,
    buildGoogleMapsRouteLegs,
    buildGoogleMapsRouteUrl,
    renderStopListHtml,
    init,
  });
});
