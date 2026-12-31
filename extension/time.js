// All auction time logic lives here. Instants are UTC milliseconds.
export const REMINDERS = [1440, 60, 30, 10, 5, 1]; // minutes

export function parseStamp(s) { // only accept stamps that name their offset
  if (typeof s !== 'string') return null;
  const trimmed = s.trim();
  if (!/T\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)$/i.test(trimmed)) return null;
  const t = Date.parse(trimmed);
  return Number.isFinite(t) ? t : null;
}

function makeFormatter(zone, options) {
  try {
    return new Intl.DateTimeFormat(undefined, { timeZone: zone, ...options });
  } catch {
    return new Intl.DateTimeFormat(undefined, options);
  }
}

function offset(t, zone) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone: zone, hourCycle: 'h23',
    year: 'numeric', month: 'numeric', day: 'numeric',
    hour: 'numeric', minute: 'numeric', second: 'numeric'
  }).formatToParts(t).map(x => [x.type, +x.value]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(t / 1000) * 1000;
}

// "2027-01-15T20:00" on the wall clock of an IANA zone -> instant.
// Returns null for invalid input/zones or times skipped by DST; repeated fall-back times take the earlier one (safer).
export function wallToUtc(wall, zone) {
  if (typeof wall !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(wall.trim())) return null;
  const w = Date.parse(wall.trim() + 'Z');
  if (!Number.isFinite(w)) return null;
  try {
    const hits = [-864e5, 864e5]
      .map(d => w - offset(w + d, zone))
      .filter(t => Number.isFinite(t) && t + offset(t, zone) === w);
    return hits.length ? Math.min(...hits) : null;
  } catch {
    return null;
  }
}

export const show = (t, zone) => {
  if (!Number.isFinite(t)) return 'Unknown';
  return makeFormatter(zone, {
    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short'
  }).format(t);
};

export function left(end, now = Date.now()) {
  if (!Number.isFinite(end) || !Number.isFinite(now)) return 'Unknown';
  const s = Math.ceil((end - now) / 1000);
  if (s <= 0) return 'Ended';
  const d = Math.floor(s / 86400), h = Math.floor(s / 3600) % 24, m = Math.floor(s / 60) % 60;
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m ${s % 60}s`;
}

// Which saved items owe an alert now, and when to wake next.
export function due(items, now = Date.now()) {
  const alerts = [];
  let next = Infinity;
  if (!Array.isArray(items) || !Number.isFinite(now)) return { alerts, next };
  for (const a of items) {
    if (!a || typeof a !== 'object' || !Number.isFinite(a.end) || a.end <= now) continue;
    if (!Array.isArray(a.sent)) a.sent = [];
    const owed = REMINDERS.filter(m => a.end - m * 6e4 <= now && !a.sent.includes(m));
    if (owed.length) {
      a.sent.push(...owed);
      alerts.push(a);
    }
    for (const m of REMINDERS) {
      const at = a.end - m * 6e4;
      if (at > now) next = Math.min(next, at);
    }
  }
  return { alerts: alerts.sort((x, y) => x.end - y.end), next };
}
