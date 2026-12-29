import express from "express";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = "0.0.0.0";

const IMAGE_EXT_RE = /\.(jpe?g|png|webp|gif)$/i;
const EXCLUDED_REF_RE = /\bsean\b|\bakademiks\b|baby\s*me/i;
const RSS_CACHE_PATH = path.join(__dirname, "data", "pinterest_rss_cache.json");
const PINTEREST_RSS_FEEDS = [
  {
    id: "rss-outfits",
    label: "Pinterest Outfits RSS",
    url: "https://www.pinterest.com/rightpinkgirl10/outfits.rss",
    order: 4,
  },
  {
    id: "rss-account",
    label: "Pinterest Account RSS",
    url: "https://www.pinterest.com/rightpinkgirl10/feed.rss",
    order: 5,
  },
];
const CATEGORY_META = {
  "bags-baby": { id: "bags-baby", label: "Bags Baby", order: 1 },
  "Twinkle Toes": { id: "Twinkle Toes", label: "Twinkle Toes", order: 2 },
  "On-Top": { id: "On-Top", label: "On Top", order: 3 },
  "rss-outfits": { id: "rss-outfits", label: "Pinterest Outfits RSS", order: 4 },
  "rss-account": { id: "rss-account", label: "Pinterest Account RSS", order: 5 },
  "Pinterest feed": { id: "Pinterest feed", label: "Pinterest Outfits RSS", order: 4 },
};

function prettifyRefTitle(filename) {
  return filename
    .replace(IMAGE_EXT_RE, "")
    .replace(/[-_]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function encodePinSrc(folder, filename) {
  return `Pins/${encodeURIComponent(folder)}/${encodeURIComponent(filename)}`;
}

function decodeSafe(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

function decodeXmlEntities(text) {
  return String(text || "")
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .trim();
}

function parseRssItems(xml, feed) {
  const out = [];
  for (const match of String(xml || "").matchAll(/<item\b[^>]*>([\s\S]*?)<\/item>/gi)) {
    const block = match[1];
    const title = decodeXmlEntities(block.match(/<title\b[^>]*>([\s\S]*?)<\/title>/i)?.[1] || "");
    const link = decodeXmlEntities(block.match(/<link\b[^>]*>([\s\S]*?)<\/link>/i)?.[1] || "");
    const pubDate = decodeXmlEntities(block.match(/<pubDate\b[^>]*>([\s\S]*?)<\/pubDate>/i)?.[1] || "");
    const desc = decodeXmlEntities(block.match(/<description\b[^>]*>([\s\S]*?)<\/description>/i)?.[1] || "");
    const src = (desc.match(/src=["'](https:\/\/i\.pinimg\.com\/[^"']+)["']/i)?.[1] || "").trim();
    if (!src) continue;
    if (EXCLUDED_REF_RE.test(`${title} ${link} ${desc} ${src}`)) continue;
    const pinUrl = /^https:\/\/(?:www\.)?pinterest\.com\//i.test(link) ? link : "";
    out.push({
      src,
      pinUrl,
      title,
      pubDate,
      category: feed.id,
      feedUrl: feed.url,
    });
  }
  return out;
}

async function readRssCache() {
  try {
    const raw = await fs.readFile(RSS_CACHE_PATH, "utf8");
    const parsed = JSON.parse(raw);
    return {
      updated: parsed?.updated || null,
      feeds: Array.isArray(parsed?.feeds) ? parsed.feeds : [],
      items: Array.isArray(parsed?.items) ? parsed.items : [],
    };
  } catch {
    return { updated: null, feeds: [], items: [] };
  }
}

async function writeRssCache(cache) {
  await fs.writeFile(RSS_CACHE_PATH, JSON.stringify(cache, null, 2) + "\n", "utf8");
}

let rssSyncInFlight = null;
async function syncPinterestRssFeeds() {
  if (rssSyncInFlight) return rssSyncInFlight;
  rssSyncInFlight = (async () => {
    const existing = await readRssCache();
    const bySrc = new Map();
    for (const item of existing.items) {
      if (item?.src && /^https:\/\/i\.pinimg\.com\//i.test(item.src) && !EXCLUDED_REF_RE.test(`${item.title || ""} ${item.pinUrl || ""} ${item.src}`)) {
        bySrc.set(item.src, item);
      }
    }
    const beforeCount = bySrc.size;
    const feedReports = [];
    const nowIso = new Date().toISOString();

    await Promise.all(
      PINTEREST_RSS_FEEDS.map(async (feed) => {
        try {
          const response = await fetch(feed.url, {
            headers: { "User-Agent": "AtticRadar/1.0 (+RSS sync)" },
            signal: AbortSignal.timeout(15000),
          });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const xml = await response.text();
          const parsed = parseRssItems(xml, feed);
          let feedAdded = 0;
          const seenInFeed = new Set();
          for (const item of parsed) {
            if (seenInFeed.has(item.src)) continue;
            seenInFeed.add(item.src);
            const prev = bySrc.get(item.src);
            if (!prev) {
              bySrc.set(item.src, { ...item, firstSeen: nowIso, lastSeen: nowIso });
              feedAdded += 1;
            } else {
              // Keep curated outfits category if the same pin appears in both feeds.
              const preferredCategory = prev.category === "rss-outfits" || item.category === "rss-outfits"
                ? "rss-outfits"
                : (prev.category || item.category);
              bySrc.set(item.src, {
                ...prev,
                category: preferredCategory,
                pinUrl: prev.pinUrl || item.pinUrl,
                title: prev.title || item.title,
                pubDate: prev.pubDate || item.pubDate,
                lastSeen: nowIso,
              });
            }
          }
          feedReports.push({
            id: feed.id,
            label: feed.label,
            status: "ok",
            fetched: seenInFeed.size,
            added: feedAdded,
          });
        } catch (err) {
          feedReports.push({
            id: feed.id,
            label: feed.label,
            status: "error",
            fetched: 0,
            added: 0,
            error: err?.message || "Fetch failed",
          });
        }
      }),
    );

    const items = [...bySrc.values()].sort((a, b) => {
      const ta = Date.parse(b.pubDate || b.lastSeen || "") || 0;
      const tb = Date.parse(a.pubDate || a.lastSeen || "") || 0;
      return ta - tb;
    });
    const cache = {
      updated: nowIso,
      feeds: feedReports.sort((a, b) => (CATEGORY_META[a.id]?.order || 99) - (CATEGORY_META[b.id]?.order || 99)),
      items,
    };
    await writeRssCache(cache);
    return {
      cache,
      added: Math.max(0, items.length - beforeCount),
      total: items.length,
    };
  })().finally(() => {
    rssSyncInFlight = null;
  });
  return rssSyncInFlight;
}

app.disable("x-powered-by");

app.get("/api/health", (_req, res) => {
  res.json({ status: "ok" });
});

app.post("/api/pinterest-refs/sync-rss", async (_req, res) => {
  try {
    const result = await syncPinterestRssFeeds();
    res.json({
      ok: true,
      added: result.added,
      total: result.total,
      updated: result.cache.updated,
      feeds: result.cache.feeds,
    });
  } catch (err) {
    console.error("RSS sync failed:", err);
    res.status(500).json({ ok: false, error: "Could not sync Pinterest RSS feeds" });
  }
});

app.get("/api/pinterest-refs", async (_req, res) => {
  try {
    const pinsRoot = path.join(__dirname, "Pins");
    const listingsPath = path.join(__dirname, "data", "listings.json");
    const rawListings = await fs.readFile(listingsPath, "utf8");
    const listingsData = JSON.parse(rawListings);
    const listings = Array.isArray(listingsData.listings) ? listingsData.listings : [];
    const shopAll = listingsData.shop_all && typeof listingsData.shop_all === "object" ? listingsData.shop_all : {};
    const connection = shopAll.pinterest_connection && typeof shopAll.pinterest_connection === "object"
      ? shopAll.pinterest_connection
      : null;

    let rssCache = await readRssCache();
    if (!rssCache.updated) {
      try {
        const synced = await syncPinterestRssFeeds();
        rssCache = synced.cache;
      } catch (err) {
        console.warn("Initial RSS sync skipped:", err?.message || err);
      }
    }

    const matchStats = new Map();
    const rssBySrc = new Map();

    for (const item of rssCache.items) {
      if (!item?.src || EXCLUDED_REF_RE.test(`${item.title || ""} ${item.pinUrl || ""} ${item.src}`)) continue;
      const catId = item.category === "rss-account" ? "rss-account" : "rss-outfits";
      rssBySrc.set(item.src, {
        src: item.src,
        title: String(item.title || "").trim(),
        pinUrl: String(item.pinUrl || "").trim(),
        pubDate: String(item.pubDate || "").trim(),
        category: catId,
        source: "rss",
      });
    }

    for (const listing of listings) {
      const pinMatches = Array.isArray(listing?.pinMatches) ? listing.pinMatches : [];
      for (const m of pinMatches) {
        const rawSrc = String(m?.src || "").trim();
        if (!rawSrc) continue;
        const normKey = /^Pins\//i.test(rawSrc) ? decodeSafe(rawSrc) : rawSrc;
        const entry = matchStats.get(normKey) || {
          matchCount: 0,
          qualifiedCount: 0,
          bestSim: 0,
          listingKeys: new Set(),
        };
        entry.matchCount += 1;
        if (m?.qualified_visual_match && !m?.image_reuse_warning) {
          entry.qualifiedCount += 1;
        }
        entry.bestSim = Math.max(entry.bestSim, Number(m?.sim || 0));
        const lid = String(listing?.id || listing?.url || listing?.title || "");
        if (lid) entry.listingKeys.add(lid);
        matchStats.set(normKey, entry);

        if (/^https:\/\//i.test(rawSrc) && !EXCLUDED_REF_RE.test(`${m?.title || ""} ${m?.url || ""} ${rawSrc}`)) {
          const existingRss = rssBySrc.get(rawSrc);
          if (!existingRss) {
            rssBySrc.set(rawSrc, {
              src: rawSrc,
              title: String(m?.title || "").trim(),
              pinUrl: /^https?:\/\//i.test(String(m?.url || m?.pin_url || ""))
                ? String(m?.url || m?.pin_url)
                : "",
              pubDate: "",
              category: "rss-outfits",
              source: "rss",
            });
          } else if (!existingRss.pinUrl && /^https?:\/\//i.test(String(m?.url || m?.pin_url || ""))) {
            existingRss.pinUrl = String(m?.url || m?.pin_url);
          }
        }
      }
    }

    const categoriesMap = new Map();
    const ensureCategory = (key) => {
      if (!categoriesMap.has(key)) {
        const meta = CATEGORY_META[key] || { id: key, label: key, order: 99 };
        categoriesMap.set(key, { ...meta, items: [] });
      }
      return categoriesMap.get(key);
    };

    const dirEntries = await fs.readdir(pinsRoot, { withFileTypes: true });
    for (const entry of dirEntries) {
      if (!entry.isDirectory()) continue;
      const folder = entry.name;
      const folderPath = path.join(pinsRoot, folder);
      const files = (await fs.readdir(folderPath, { withFileTypes: true }))
        .filter((f) => f.isFile() && IMAGE_EXT_RE.test(f.name))
        .map((f) => f.name)
        .sort((a, b) => a.localeCompare(b));

      const cat = ensureCategory(folder);
      for (const filename of files) {
        const decodedKey = `Pins/${folder}/${filename}`;
        const stats = matchStats.get(decodedKey);
        cat.items.push({
          id: decodedKey,
          src: encodePinSrc(folder, filename),
          matchKey: decodedKey,
          title: prettifyRefTitle(filename),
          category: folder,
          categoryLabel: cat.label,
          source: "local",
          pinUrl: "",
          matchCount: stats ? stats.listingKeys.size : 0,
          qualifiedCount: stats ? stats.qualifiedCount : 0,
          bestSim: stats ? Number(stats.bestSim.toFixed(4)) : 0,
        });
      }
    }

    const rssCounters = new Map();
    for (const info of rssBySrc.values()) {
      const cat = ensureCategory(info.category);
      const nextNum = (rssCounters.get(info.category) || 0) + 1;
      rssCounters.set(info.category, nextNum);
      const stats = matchStats.get(info.src);
      const defaultTitle = info.category === "rss-account"
        ? `Account RSS pin #${nextNum}`
        : `Outfits RSS pin #${nextNum}`;
      cat.items.push({
        id: info.src,
        src: info.src,
        matchKey: info.src,
        title: info.title || defaultTitle,
        category: info.category,
        categoryLabel: cat.label,
        source: "rss",
        pinUrl: info.pinUrl,
        pubDate: info.pubDate,
        matchCount: stats ? stats.listingKeys.size : 0,
        qualifiedCount: stats ? stats.qualifiedCount : 0,
        bestSim: stats ? Number(stats.bestSim.toFixed(4)) : 0,
      });
    }

    const categories = [...categoriesMap.values()]
      .sort((a, b) => a.order - b.order || a.label.localeCompare(b.label))
      .map((cat) => ({
        id: cat.id,
        label: cat.label,
        count: cat.items.length,
        matchedCount: cat.items.filter((i) => i.matchCount > 0).length,
        items: cat.items,
      }));

    const localTotal = categories.filter((c) => !c.id.startsWith("rss-")).reduce((s, c) => s + c.count, 0);
    const rssOutfitsCount = categories.find((c) => c.id === "rss-outfits")?.count || 0;
    const rssAccountCount = categories.find((c) => c.id === "rss-account")?.count || 0;
    const rssShown = rssOutfitsCount + rssAccountCount;

    res.json({
      categories,
      totals: {
        local: localTotal,
        rssShown,
        rssOutfits: rssOutfitsCount,
        rssAccount: rssAccountCount,
        rssTotal: Number(connection?.unique_reference_sources?.rss ?? 0),
        apiTotal: Number(connection?.unique_reference_sources?.api ?? 0),
        uniqueTotal: Number(connection?.unique_reference_count ?? 0),
      },
      rssSync: {
        updated: rssCache.updated,
        feeds: rssCache.feeds,
        totalCached: rssCache.items.length,
      },
      connection,
    });
  } catch (err) {
    console.error("Failed to build Pinterest references:", err);
    res.status(500).json({ error: "Could not load Pinterest reference images" });
  }
});

app.use(
  "/data",
  express.static(path.join(__dirname, "data"), {
    dotfiles: "ignore",
    fallthrough: false,
    maxAge: 0,
  }),
);

const pinsDir = path.join(__dirname, "Pins");
const pinsStatic = express.static(pinsDir, {
  dotfiles: "ignore",
  fallthrough: false,
  maxAge: "1h",
});
app.use("/Pins", pinsStatic);
app.use("/pins", pinsStatic);

const htmlPages = new Map([
  ["/", "index.html"],
  ["/index.html", "index.html"],
  ["/map", "map.html"],
  ["/map.html", "map.html"],
  ["/privacy", "privacy.html"],
  ["/privacy.html", "privacy.html"],
]);

for (const [route, filename] of htmlPages.entries()) {
  app.get(route, (_req, res) => {
    res.sendFile(path.join(__dirname, filename));
  });
}

const staticAssets = new Map([
  ["/attic_radar_ui_v2.css", "attic_radar_ui_v2.css"],
  ["/attic_radar_ui_v2.js", "attic_radar_ui_v2.js"],
  ["/map_ui_v2.css", "map_ui_v2.css"],
  ["/map_ui_v2.js", "map_ui_v2.js"],
]);

for (const [route, filename] of staticAssets.entries()) {
  app.get(route, (_req, res) => { if (filename.endsWith(".css")) res.setHeader("Content-Type", "text/css; charset=utf-8"); else if (filename.endsWith(".js")) res.setHeader("Content-Type", "application/javascript; charset=utf-8");
    res.sendFile(path.join(__dirname, filename));
  });
}

app.use((req, res) => {
  if (req.method === "GET" && !path.extname(req.path) && !req.path.startsWith("/api/")) {
    return res.sendFile(path.join(__dirname, "index.html"));
  }
  return res.status(404).json({ error: "Not found" });
});

app.use((err, _req, res, _next) => {
  if (err && (err.status === 404 || err.statusCode === 404 || err.code === "ENOENT")) {
    return res.status(404).json({ error: "Not found" });
  }
  console.error(err);
  return res.status(500).json({ error: "Internal server error" });
});

app.listen(PORT, HOST, () => {
  console.log(`Attic Radar running at http://${HOST}:${PORT}`);
});
