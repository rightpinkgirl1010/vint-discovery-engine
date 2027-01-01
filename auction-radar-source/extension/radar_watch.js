const EXCLUDED = /\b(?:sean(?:\s+john)?|akademiks|mystery\s*(?:box|bag|bundle|lot|pack|parcel|crate)?|surprise\s*(?:box|bag|bundle|lot|pack|parcel|crate)?|grab[\s-]?bag|blind\s*(?:box|bag|bundle|lot|pack)|unknown\s*(?:bundle|lot|bag|box)|unopened\s*(?:mystery|surprise|grab))\b/i;

export function isExcludedWatchTerm(value) {
  return EXCLUDED.test(String(value || ""));
}

export function normalizeWatchTerm(value) {
  const term = String(value || "").trim().replace(/\s+/g, " ").slice(0, 80);
  return term && !isExcludedWatchTerm(term) ? term : "";
}

function isExcludedListing(item) {
  const text = [item?.title, item?.brand, item?.description, item?.category]
    .filter(Boolean).join(" ");
  return EXCLUDED.test(text);
}

export function scanWatch(listings, rawTerm, seenIds = [], initialized = false) {
  const term = normalizeWatchTerm(rawTerm);
  if (!term) return { initialized: Boolean(initialized), seen: Array.isArray(seenIds) ? seenIds.slice(-1200) : [], fresh: [] };
  const words = term.toLowerCase().split(/\s+/).filter(Boolean);
  const matches = (Array.isArray(listings) ? listings : []).filter(item => {
    if (!item || typeof item !== "object" || item.active === false || item.id === undefined || item.id === null) return false;
    if (isExcludedListing(item)) return false;
    const text = [item.title, item.brand, item.description, item.category].filter(Boolean).join(" ").toLowerCase();
    return words.every(word => text.includes(word));
  });
  const ids = new Set(Array.isArray(seenIds) ? seenIds.map(String) : []);
  if (!initialized) {
    matches.forEach(item => ids.add(String(item.id)));
    return { initialized: true, seen: [...ids].slice(-1200), fresh: [] };
  }
  const fresh = [];
  for (const item of matches) {
    const id = String(item.id);
    if (ids.has(id)) continue;
    ids.add(id);
    fresh.push(item);
  }
  return { initialized: true, seen: [...ids].slice(-1200), fresh };
}

export function scanPriceDrops(drops, rawTerm, seenKeys = [], initialized = false) {
  const term = normalizeWatchTerm(rawTerm);
  if (!term) return { initialized: Boolean(initialized), seen: Array.isArray(seenKeys) ? seenKeys.slice(-1200) : [], fresh: [] };
  const words = term.toLowerCase().split(/\s+/).filter(Boolean);
  const matches = (Array.isArray(drops) ? drops : []).filter(item => {
    if (!item || typeof item !== "object" || !item.id || !(Number(item.drop_percent) > 0)) return false;
    if (String(item.currency || "USD").toUpperCase() !== "USD" || isExcludedListing(item)) return false;
    const text = [item.title, item.brand, item.description, item.category, item.source].filter(Boolean).join(" ").toLowerCase();
    return words.every(word => text.includes(word));
  });
  const keys = new Set(Array.isArray(seenKeys) ? seenKeys.map(String) : []);
  if (!initialized) {
    matches.forEach(item => keys.add([item.id, item.old_price, item.new_price, item.detected_at].join("|")));
    return { initialized: true, seen: [...keys].slice(-1200), fresh: [] };
  }
  const fresh = [];
  for (const item of matches) {
    const key = [item.id, item.old_price, item.new_price, item.detected_at].join("|");
    if (keys.has(key)) continue;
    keys.add(key);
    fresh.push(item);
  }
  return { initialized: true, seen: [...keys].slice(-1200), fresh };
}
