import fs from 'node:fs';
import path from 'node:path';

const ROOT = process.cwd();
const OUT_PATH = path.join(ROOT, 'data', 'property_context.json');
const CENTER = { latitude: 39.4143, longitude: -77.4105 };
const RADIUS_MILES = 75;
const BASE = 'https://P3ePLMYs2RVChkJx.svcs.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services';

const INCOME_LAYER = `${BASE}/ACS_Median_Household_Income_View_Boundaries/FeatureServer/2/query`;
const VALUE_LAYER = `${BASE}/ACS_Housing_Units_Occupancy_View_Boundaries/FeatureServer/2/query`;
const BUILT_LAYER = `${BASE}/ACS_Housing_Units_by_Year_Built_View_Boundaries/FeatureServer/2/query`;

const BUILD_BANDS = [
  ['2020 or later', 'B25034_002E', 2022],
  ['2010–2019', 'B25034_003E', 2015],
  ['2000–2009', 'B25034_004E', 2005],
  ['1990–1999', 'B25034_005E', 1995],
  ['1980–1989', 'B25034_006E', 1985],
  ['1970–1979', 'B25034_007E', 1975],
  ['1960–1969', 'B25034_008E', 1965],
  ['1950–1959', 'B25034_009E', 1955],
  ['1940–1949', 'B25034_010E', 1945],
  ['1939 or earlier', 'B25034_011E', 1930],
];

function milesBetween(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180;
  const a =
    Math.sin(((lat2 - lat1) * rad) / 2) ** 2 +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(((lon2 - lon1) * rad) / 2) ** 2;
  return 3958.7613 * 2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}

function roundCoords(coords) {
  if (!Array.isArray(coords)) return coords;
  if (typeof coords[0] === 'number' && typeof coords[1] === 'number') {
    return [Number(coords[0].toFixed(4)), Number(coords[1].toFixed(4))];
  }
  return coords.map(roundCoords);
}

function centroidOfGeometry(geometry) {
  if (!geometry || !geometry.coordinates) return null;
  let sumLat = 0;
  let sumLon = 0;
  let count = 0;
  const walk = (node) => {
    if (!Array.isArray(node)) return;
    if (typeof node[0] === 'number' && typeof node[1] === 'number') {
      sumLon += node[0];
      sumLat += node[1];
      count++;
      return;
    }
    for (const child of node) walk(child);
  };
  walk(geometry.coordinates);
  return count ? { latitude: sumLat / count, longitude: sumLon / count } : null;
}

function envelopeForRadius(center, radiusMiles) {
  const latDelta = radiusMiles / 69.0;
  const lonDelta = radiusMiles / (69.0 * Math.cos((center.latitude * Math.PI) / 180));
  return [
    (center.longitude - lonDelta).toFixed(4),
    (center.latitude - latDelta).toFixed(4),
    (center.longitude + lonDelta).toFixed(4),
    (center.latitude + latDelta).toFixed(4),
  ].join(',');
}

async function fetchJson(url, params) {
  const qs = new URLSearchParams(params).toString();
  const full = `${url}?${qs}`;
  let lastErr = null;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const res = await fetch(full, {
        headers: { 'User-Agent': 'AtticRadar/1.0' },
        signal: AbortSignal.timeout(25000),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.error) throw new Error(`ArcGIS error ${data.error.code}: ${data.error.message}`);
      return data;
    } catch (err) {
      lastErr = err;
      await new Promise((r) => setTimeout(r, 800 * (attempt + 1)));
    }
  }
  throw lastErr;
}

async function fetchAllFeatures(layerUrl, envelope, { outFields, returnGeometry = false, geoJson = false }) {
  const features = [];
  let offset = 0;
  const pageSize = 1000;
  while (true) {
    const params = {
      where: '1=1',
      geometry: envelope,
      geometryType: 'esriGeometryEnvelope',
      inSR: '4326',
      spatialRel: 'esriSpatialRelIntersects',
      outFields,
      returnGeometry: returnGeometry ? 'true' : 'false',
      outSR: '4326',
      resultOffset: String(offset),
      resultRecordCount: String(pageSize),
      orderByFields: 'GEOID ASC',
      f: geoJson ? 'geojson' : 'json',
    };
    if (returnGeometry) {
      params.maxAllowableOffset = '0.002';
      params.geometryPrecision = '4';
    }
    const page = await fetchJson(layerUrl, params);
    const rows = Array.isArray(page.features) ? page.features : [];
    features.push(...rows);
    const exceeded = Boolean(page.exceededTransferLimit) || Boolean(page.properties?.exceededTransferLimit);
    if (!rows.length || rows.length < pageSize || !exceeded) {
      // ArcGIS GeoJSON sometimes omits exceededTransferLimit; continue only if full page returned
      if (!rows.length || rows.length < pageSize) break;
    }
    offset += rows.length;
    if (offset > 10000) break;
  }
  return features;
}

function safePositive(v) {
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Math.round(n) : null;
}

async function fetchVintageLabel() {
  try {
    const info = await fetchJson('https://www.arcgis.com/sharing/rest/search', {
      q: 'title:"ACS Median Household Income (Latest)" owner:esri_demographics',
      f: 'json',
      num: '3',
    });
    const hit = (info.results || []).find((r) => /Income/i.test(r.title || ''));
    const text = `${hit?.snippet || ''} ${hit?.description || ''}`;
    const match = text.match(/\b(20\d{2})\s*[-–]\s*(20\d{2})\b/);
    if (match) return `${match[1]}–${match[2]} ACS 5-year`;
  } catch {
    // fallback label
  }
  return 'ACS 5-year (Latest Living Atlas)';
}

async function main() {
  const envelope = envelopeForRadius(CENTER, RADIUS_MILES);
  console.log(`Fetching ACS tracts within ${RADIUS_MILES} mi of Frederick (env=${envelope})…`);
  const vintage = await fetchVintageLabel();
  console.log('Detected vintage:', vintage);

  const [incomeFeatures, valueRows, builtRows] = await Promise.all([
    fetchAllFeatures(INCOME_LAYER, envelope, {
      outFields: 'GEOID,NAME,State,County,B19049_001E,B19049_001M',
      returnGeometry: true,
      geoJson: true,
    }),
    fetchAllFeatures(VALUE_LAYER, envelope, {
      outFields: 'GEOID,B25077_001E,B25077_001M',
      returnGeometry: false,
      geoJson: false,
    }),
    fetchAllFeatures(BUILT_LAYER, envelope, {
      outFields: ['GEOID', 'B25035_001E', ...BUILD_BANDS.map((b) => b[1])].join(','),
      returnGeometry: false,
      geoJson: false,
    }),
  ]);

  console.log(`Fetched income=${incomeFeatures.length}, value=${valueRows.length}, built=${builtRows.length}`);

  const valueMap = new Map();
  for (const row of valueRows) {
    const a = row.attributes || {};
    if (a.GEOID) valueMap.set(String(a.GEOID), a);
  }
  const builtMap = new Map();
  for (const row of builtRows) {
    const a = row.attributes || {};
    if (a.GEOID) builtMap.set(String(a.GEOID), a);
  }

  const output = [];
  const seen = new Set();
  for (const f of incomeFeatures) {
    const p = f.properties || {};
    const geoid = String(p.GEOID || '');
    if (!geoid || seen.has(geoid) || !f.geometry || !f.geometry.coordinates) continue;
    const centroid = centroidOfGeometry(f.geometry);
    if (!centroid) continue;
    const dist = milesBetween(CENTER.latitude, CENTER.longitude, centroid.latitude, centroid.longitude);
    if (dist > RADIUS_MILES) continue;
    seen.add(geoid);

    const v = valueMap.get(geoid) || {};
    const b = builtMap.get(geoid) || {};

    let weightedSum = 0;
    let totalUnits = 0;
    let domLabel = null;
    let domCount = -1;
    for (const [label, key, midYear] of BUILD_BANDS) {
      const c = Number(b[key]);
      if (Number.isFinite(c) && c >= 0) {
        weightedSum += midYear * c;
        totalUnits += c;
        if (c > domCount) {
          domCount = c;
          domLabel = label;
        }
      }
    }
    const medianYear = safePositive(b.B25035_001E);
    const meanYear = totalUnits > 0 ? Math.round(weightedSum / totalUnits) : medianYear;
    const displayName = [p.NAME, p.County, p.State].filter(Boolean).join(', ') || 'Census tract';

    output.push({
      type: 'Feature',
      geometry: {
        type: f.geometry.type,
        coordinates: roundCoords(f.geometry.coordinates),
      },
      properties: {
        geoid,
        name: displayName,
        distance_miles: Number(dist.toFixed(1)),
        median_household_income: safePositive(p.B19049_001E),
        median_owner_home_value_estimate: safePositive(v.B25077_001E),
        estimated_mean_year_built: medianYear || meanYear,
        dominant_structure_year_built_band: domLabel,
        dominant_structure_year_built_band_units: domCount >= 0 ? domCount : null,
        source: `U.S. Census Bureau ${vintage} tract estimates via Esri Living Atlas (B19049, B25077, B25034/B25035)`,
      },
    });
  }

  output.sort((a, b) => a.properties.distance_miles - b.properties.distance_miles);

  const result = {
    type: 'FeatureCollection',
    updated: new Date().toISOString(),
    center: CENTER,
    coverage_radius_miles: RADIUS_MILES,
    source: `U.S. Census Bureau ${vintage} tract boundaries and housing estimates (keyless Esri Living Atlas view)`,
    feature_count: output.length,
    interpretation:
      'Aggregate Census tract context only. Median household income, median owner-occupied home value, and housing age describe area-level estimates, not individuals, households, or specific properties.',
    features: output,
  };

  const tmp = `${OUT_PATH}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(result));
  fs.renameSync(tmp, OUT_PATH);

  const sizeMb = (fs.statSync(OUT_PATH).size / (1024 * 1024)).toFixed(2);
  const withIncome = output.filter((x) => x.properties.median_household_income).length;
  const withValue = output.filter((x) => x.properties.median_owner_home_value_estimate).length;
  const withYear = output.filter((x) => x.properties.estimated_mean_year_built).length;
  console.log(`✓ Wrote ${output.length} Census tracts (${sizeMb} MB) to data/property_context.json`);
  console.log(`  withIncome=${withIncome}, withHomeValue=${withValue}, withYearBuilt=${withYear}`);
}

main().catch((err) => {
  console.error('Failed:', err);
  process.exit(1);
});
