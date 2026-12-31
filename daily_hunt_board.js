/* Daily Hunt Board: a curated layer over the existing hourly bag intelligence feed.
   It never scrapes marketplaces. Search links are manual destinations; live cards come
   only from the permitted collector snapshot in data/bag_intelligence.json.
*/
(function () {
  "use strict";
  var ROOT_ID = "arVintageBagRadar";
  var BOARD_ID = "arDailyHuntBoard";
  var HUNTS_KEY = "attic-radar-daily-hunts-v1";
  var REVIEW_KEY = "attic-radar-investigation-queue-v1";
  var payload = null;
  var pinterestManifest = {items:[]};
  var pinterestManifestLoaded = false;
  var savedHunts = readStore(HUNTS_KEY, []);
  var reviewQueue = readStore(REVIEW_KEY, []);
  var activeLane = "all";

  function readStore(key, fallback) {
    try {
      var value = JSON.parse(localStorage.getItem(key) || "null");
      return Array.isArray(value) ? value : fallback;
    } catch (_) { return fallback; }
  }
  function writeStore(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; }
    catch (_) { status("Browser storage is unavailable; this change was not saved."); return false; }
  }
  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  function safeUrl(value) {
    return /^https?:\/\//i.test(String(value || "")) ? String(value) : "";
  }
  function money(value) {
    var n = Number(value);
    return Number.isFinite(n) ? "$" + n.toLocaleString("en-US", {maximumFractionDigits:0}) : "Not supplied";
  }
  function status(message) {
    var el = document.getElementById("arDailyHuntStatus");
    if (el) el.textContent = message;
  }
  function hash(value) {
    var h = 2166136261, s = String(value || "");
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function dailyOrder(rows, key) {
    var day = new Date().toISOString().slice(0, 10);
    return rows.slice().sort(function (a, b) {
      return hash(day + key + (a.id || a.brand || a.title)) - hash(day + key + (b.id || b.brand || b.title));
    });
  }
  function searchDestinations(query) {
    var q = encodeURIComponent(query);
    return [
      ["eBay","https://www.ebay.com/sch/i.html?_nkw=" + q],
      ["Mercari","https://www.mercari.com/search/?keyword=" + q],
      ["Depop","https://www.depop.com/search/?q=" + q],
      ["Poshmark","https://poshmark.com/search?query=" + q],
      ["Grailed","https://www.grailed.com/shop?query=" + q],
      ["Etsy","https://www.etsy.com/search?q=" + q],
      ["The RealReal","https://www.therealreal.com/products?keywords=" + q],
      ["ShopGoodwill","https://shopgoodwill.com/search?st=" + q],
      ["GoodwillFinds","https://www.goodwillfinds.com/search/?q=" + q],
      ["OfferUp","https://offerup.com/search?q=" + q],
      ["Facebook Marketplace","https://www.facebook.com/marketplace/search/?query=" + q],
      ["Craigslist DC/MD","https://washingtondc.craigslist.org/search/sss?query=" + q]
    ];
  }
  function searchLinks(query, compact) {
    return searchDestinations(query).map(function (row) {
      return '<a class="ar-hunt-market-link" href="' + esc(row[1]) + '" target="_blank" rel="noopener noreferrer">' + esc(row[0]) + ' ↗</a>';
    }).join("");
  }
  function runSearch(query) {
    var input = document.getElementById("marketQuickQuery");
    var button = document.getElementById("runMarketSearch");
    if (input) {
      input.value = query;
      if (button) button.click();
      else {
        input.dispatchEvent(new Event("input", {bubbles:true}));
        status("Search phrase filled in. Use the existing marketplace search control to run it.");
      }
    } else {
      status("The marketplace search box is not available in this view. Use the direct marketplace links below.");
    }
  }
  function isSellerLead(item) {
    var text = [item.title, item.description, item.source, item.brand].join(" ").toLowerCase();
    return /\b(?:estate|attic|closet|clean.?out|moving|downsizing|inherited|grandma|grandmother|mom'?s|mother'?s|old purse|purse lot|handbag lot|assorted bags|bundle|collection)\b/.test(text);
  }
  function isLiked(item) {
    var backend = window.AtticRadarFavoritesBackend;
    return !!backend && backend.getIds().indexOf(String(item.id)) >= 0;
  }
  var sharedFavoritesSubscribed = false;
  var pendingSharedLikes = new Set();
  function attachSharedFavorites(backend) {
    if (!backend || sharedFavoritesSubscribed) return;
    sharedFavoritesSubscribed = true;
    backend.subscribe(function (_ids, error) {
      if (!error) render();
    });
  }
  window.addEventListener("attic-radar:favorites-backend-ready", function (event) {
    attachSharedFavorites(event.detail && event.detail.backend);
  });
  if (window.AtticRadarFavoritesBackend) attachSharedFavorites(window.AtticRadarFavoritesBackend);
  function listingCard(item, label) {
    var image = safeUrl(item.image);
    var range = Array.isArray(item.price_target_usd) && item.price_target_usd.length === 2
      ? '<p class="ar-hunt-target">Researched good-buy target: ' + money(item.price_target_usd[0]) + '–' + money(item.price_target_usd[1]) + '</p>' : "";
    var match = item.pinterest_fit_score != null ? '<span class="ar-hunt-pill">Pinterest fit signal</span>' : "";
    var brandEvidence = item.brand_evidence === "description" ? '<span class="ar-hunt-pill">Brand mentioned in description · verify</span>' : "";
    var statusText = item.price_position === "below_researched_buy_band" ? "Below researched buy target" :
      item.price_position === "within_researched_buy_band" ? "Within researched buy target" : "";
    return '<article class="ar-hunt-card">' +
      '<a class="ar-hunt-photo" href="' + esc(safeUrl(item.url) || "#") + '" target="_blank" rel="noopener noreferrer">' +
      (image ? '<img src="' + esc(image) + '" alt="' + esc(item.title) + '" loading="lazy">' : '<span>Listing photo unavailable</span>') +
      '<span class="ar-hunt-photo-label">' + esc(label || "Live listing") + '</span></a>' +
      '<div class="ar-hunt-card-body"><div class="ar-hunt-kicker">' + esc(item.brand || "Brand not identified") + ' · ' + esc(item.source || "Collected listing") + '</div>' +
      '<h5>' + esc(item.title) + '</h5><div class="ar-hunt-price">' + money(item.price) + '</div>' + range +
      (statusText ? '<span class="ar-hunt-pill ar-hunt-pill--value">' + statusText + '</span>' : "") + brandEvidence + match +
      '<div class="ar-hunt-actions"><a href="' + esc(safeUrl(item.url) || "#") + '" target="_blank" rel="noopener noreferrer">Open listing ↗</a>' +
      '<button type="button" data-hunt-like="' + esc(item.id) + '" aria-pressed="' + (isLiked(item) ? "true" : "false") + '">' + (isLiked(item) ? "♥ Liked" : "♡ Like") + '</button>' +
      '<button type="button" data-hunt-review="' + esc(item.id) + '">Investigate</button></div></div></article>';
  }
  function laneCard(lane) {
    var terms = lane.terms || [];
    return '<article class="ar-hunt-lane"><div class="ar-hunt-lane-icon">' + esc(lane.icon) + '</div>' +
      '<div class="ar-hunt-lane-body"><h5>' + esc(lane.title) + '</h5><p>' + esc(lane.description) + '</p>' +
      '<div class="ar-hunt-query-list">' + terms.map(function (term) {
        return '<button type="button" data-hunt-query="' + esc(term) + '">' + esc(term) + '</button>';
      }).join("") + '</div><details><summary>Search across marketplaces</summary><div class="ar-hunt-links">' + searchLinks(terms[0] || lane.title) + '</div></details></div></article>';
  }
  function guideCard(guide, imageRef, label) {
    var range = guide.target_buy_usd || [];
    var query = (guide.queries || [])[0] || ("vintage " + guide.brand + " handbag");
    var img = imageRef && (imageRef.file ? "Pins/" + imageRef.file.split("/").map(encodeURIComponent).join("/") : safeUrl(imageRef.image_url));
    return '<article class="ar-hunt-grail">' +
      (img ? '<div class="ar-hunt-grail-image"><img src="' + esc(img) + '" alt="Pinterest style reference for ' + esc(guide.brand) + '" loading="lazy"><small>Style reference — not a verified photo of this model</small></div>' : '<div class="ar-hunt-grail-image ar-hunt-no-image">Research lead</div>') +
      '<div class="ar-hunt-grail-body"><span class="ar-hunt-kicker">' + esc(label || guide.tier || "Designer discovery") + ' · ' + esc(guide.confidence || "directional") + ' confidence</span>' +
      '<h5>' + esc(guide.brand) + '</h5><p>' + esc((guide.models || []).slice(0,2).join(" · ") || guide.evidence_summary || "Specific model and silhouette search.") + '</p>' +
      (range.length === 2 ? '<strong>Good-buy target: ' + money(range[0]) + '–' + money(range[1]) + '</strong>' : '<strong>Price target not yet established</strong>') +
      '<small>' + esc(guide.evidence_type || "Research lead") + ': ' + esc(guide.evidence_summary || "Check model, condition and sold comparables.") + '</small>' +
      '<div class="ar-hunt-links">' + searchLinks(query) + '</div><button type="button" data-hunt-save="' + esc(query) + '">Save this hunt</button></div></article>';
  }
  function renderSavedHunts() {
    var host = document.getElementById("arDailySavedHunts");
    if (!host) return;
    host.innerHTML = savedHunts.length ? savedHunts.map(function (hunt, index) {
      return '<div class="ar-hunt-saved-row"><span>' + esc(hunt.query) + '</span><div><button type="button" data-hunt-rerun="' + index + '">Run hunt</button><button type="button" data-hunt-remove="' + index + '" aria-label="Remove saved hunt">Remove</button></div></div>';
    }).join("") : '<p class="ar-hunt-empty">Save a search from any lane or grail card and it will stay here in this browser.</p>';
  }
  function renderReviewQueue() {
    var host = document.getElementById("arDailyReviewQueue");
    if (!host) return;
    host.innerHTML = reviewQueue.length ? reviewQueue.slice(0, 12).map(function (row, index) {
      return '<div class="ar-hunt-review-row"><b>' + esc(row.title || row.id) + '</b><small>' + esc(row.note || "Requested a closer identification review") + '</small><button type="button" data-review-remove="' + index + '">Clear</button></div>';
    }).join("") : '<p class="ar-hunt-empty">No listings queued. Use Investigate on a listing to keep a closer look list.</p>';
  }
  function unlistedModels(guide, listings, manifest) {
    var rows = listings.filter(function (item) {
      return String(item.brand || "").toLowerCase() === String(guide.brand || "").toLowerCase();
    });
    var models = guide.models || [];
    var evidence = rows.map(function (item) {
      return [item.title, item.description].join(" ").toLowerCase();
    });
    (manifest.items || []).forEach(function (item) {
      evidence.push([item.title, item.filename, item.file].join(" ").toLowerCase());
    });
    var generic = {vintage:1, leather:1, shoulder:1, bag:1, bags:1, purse:1, purses:1,
      handbag:1, handbags:1, hobo:1, hobos:1, satchel:1, satchels:1, crossbody:1,
      crossbodies:1, tote:1, totes:1, made:1, in:1, italy:1, and:1, the:1,
      early:1, late:1, style:1, styles:1, ordinary:1};
    return models.filter(function (model) {
      var tokens = String(model).toLowerCase().split(/[^a-z0-9]+/)
        .filter(function (token) { return token.length > 2 && !generic[token] && !/^[0-9]/.test(token); });
      if (!tokens.length) return false;
      return !evidence.some(function (text) {
        return tokens.every(function (token) { return text.indexOf(token) >= 0; });
      });
    });
  }
  function render() {
    var root = document.getElementById(BOARD_ID);
    if (!root || !payload) return;
    var listings = (payload.tracked_listings || []).filter(function (x) { return x.active !== false && safeUrl(x.url); });
    var lanes = [
      {icon:"⌂",title:"Grandma's attic & mom's cleanout",description:"Search seller language, not just designer names. These are manual marketplace searches, not collected listings.",terms:["grandma purse lot vintage","mom's old handbags closet cleanout","attic cleanout vintage purses","estate sale assorted leather handbags","moving sale old pocketbooks","inherited vintage handbag collection","old brown purse no brand","closet cleanout designer bags","vintage purse lot leather assorted","storage unit handbags vintage"]},
      {icon:"✳",title:"Poorly described treasures",description:"Catch vague titles, misspellings and material-first descriptions that can hide a recognizable model.",terms:["old brown leather pocketbook","black leather purse vintage no brand","old suede shoulder bag","Italian leather purse vintage","brown bag gold buckle old","vintage purse with front pockets","croc embossed handbag no brand","Y2K shoulder bag rhinestone logo"]},
      {icon:"▧",title:"Bundles worth inspecting",description:"Prefer clearly pictured, itemized lots. Mystery and random-content bundles are not promoted as bargains.",terms:["vintage handbags lot pictured","estate lot leather purses identified","three vintage leather handbags bundle","vintage Coach Dooney purse lot","designer handbag collection estate sale"]},
      {icon:"◈",title:"Overlooked designer labels",description:"Accessible Italian, British and diffusion labels where model and material matter more than logo hype.",terms:["Coccinelle vintage leather hobo","Francesco Biasia slouchy leather shoulder bag","Etienne Aigner oxblood vintage purse","Bally 1990s leather shoulder bag","Furla vintage chocolate leather bag","Kooba Y2K leather hobo","Hayden Harnett vintage shoulder bag","Elliott Lucca vintage leather bag","Foley Corinna vintage city bag","L.A.M.B. Y2K leather shoulder bag"]},
      {icon:"⌕",title:"Unbranded but your aesthetic",description:"Search the actual visual language in your Pinterest archive: color, texture, shape and hardware.",terms:["chocolate brown slouchy leather hobo brass hardware","oxblood suede east west shoulder bag","black pebbled leather multi pocket purse","brown croc embossed shoulder bag gold hardware","pierced leather Y2K shoulder bag","dark espresso leather bowling bag","vintage leather bag contrast stitching","brown suede front pocket shoulder purse"]},
      {icon:"↗",title:"Local and estate-sale hunting",description:"Use local classified and estate-sale searches for pickup-friendly finds. Verify location and sale dates with the seller.",terms:["Frederick MD estate sale handbags","Maryland yard sale vintage purses","Frederick County moving sale handbags","Maryland estate sale vintage Coach","DC Maryland vintage purse lot"]}
    ];
    var liveCleanout = listings.filter(isSellerLead);
    var underTarget = listings.filter(function (x) { return x.price_position === "below_researched_buy_band"; });
    var designerLive = listings.filter(function (x) { return Number(x.brand_priority) === 2 && x.brand; });
    var guides = (payload.price_guides || []).concat(payload.discovery_labels || []);
    var liveBrands = {};
    listings.forEach(function (x) { if (x.brand) liveBrands[String(x.brand).toLowerCase()] = true; });
    var grails = guides.map(function (g) { var missing = unlistedModels(g, listings, pinterestManifest); return missing.length ? Object.assign({}, g, {models:missing}) : null; }).filter(Boolean);
    var refs = payload.pinterest_references || [];
    var imageRefs = refs.filter(function (r) { return r && (r.file || safeUrl(r.image_url)); });
    var featuredRefs = dailyOrder(imageRefs, "grail-ref");
    var featuredGrails = dailyOrder(grails, "grail-model").slice(0, 8);
    var topUnderTarget = dailyOrder(underTarget, "under-target").slice(0, 12);
    var topDesigner = dailyOrder(designerLive, "designer-live").slice(0, 10);
    var featuredCleanout = dailyOrder(liveCleanout, "cleanout-live").slice(0, 8);
    var lanesHtml = lanes.map(laneCard).join("");
    var grailHtml = featuredGrails.length ? featuredGrails.map(function (g, i) {
      return guideCard(g, featuredRefs[i % Math.max(1, featuredRefs.length)], (pinterestManifestLoaded ? "Grail model · not found in feed or Pinterest metadata" : "Grail model · not found in current feed"));
    }).join("") : '<p class="ar-hunt-empty">No unrepresented designer guides in this snapshot. The existing designer guide shelves remain available below.</p>';
    root.innerHTML =
      '<header class="ar-hunt-header"><div><span>THE DAILY HUNT BOARD</span><h3>Find the things other buyers scroll past.</h3><p>Six connected hunting lanes, current feed finds, under-the-radar designers and saved investigations — built from the latest bag intelligence snapshot.</p></div><div class="ar-hunt-update">Research snapshot<br><b>' + esc(payload.updated || "not supplied") + '</b></div></header>' +
      '<div class="ar-hunt-stats"><span><b>' + listings.length + '</b> active photo listings</span><span><b>' + underTarget.length + '</b> below researched buy target</span><span><b>' + designerLive.length + '</b> designer-labelled live finds</span><span><b>' + grails.length + '</b> designer guides without a feed match</span></div>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>01 · SEARCH LIKE A THRIFTER</span><h4>Attic Cleanout Hunter</h4><p>Seller-language searches for inherited closets, moving sales, unlabeled purses and itemized lots.</p></div></div><div class="ar-hunt-lanes">' + lanesHtml + '</div>' +
      '<div class="ar-hunt-live-shelf"><h5>Possible cleanout / lot listings already in the feed</h5>' + (featuredCleanout.length ? '<div class="ar-hunt-carousel">' + featuredCleanout.map(function (x) { return listingCard(x, "Seller-language lead"); }).join("") + '</div>' : '<p class="ar-hunt-empty">No current bag-feed titles clearly signal an attic, estate or cleanout listing. The searches above remain available across marketplaces.</p>') + '</div></section>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>02 · DISCOVER THE LABEL</span><h4>Hidden Designer Detector</h4><p>Designer and heritage names found in listing titles or descriptions. Description-only brand mentions are explicitly marked for verification.</p></div></div>' +
      (topDesigner.length ? '<div class="ar-hunt-carousel">' + topDesigner.map(function (x) { return listingCard(x, "Designer / heritage"); }).join("") + '</div>' : '<p class="ar-hunt-empty">No current designer-labelled bag listings in this snapshot.</p>') + '</section>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>03 · MODEL DISCOVERY</span><h4>Pinterest Grails Worth Knowing</h4><p>Specific designer/model research screened against current bag listings and the indexed Pinterest archive. Photos below are bag-board style references, not falsely labeled model photographs.</p></div></div><div class="ar-hunt-grail-grid">' + grailHtml + '</div></section>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>04 · PRICE INTELLIGENCE</span><h4>Below the researched buy target</h4><p>Asking prices below a directional shopping target. This is not a verified below-market claim unless comparable sold evidence is available.</p></div></div>' +
      (topUnderTarget.length ? '<div class="ar-hunt-carousel">' + topUnderTarget.map(function (x) { return listingCard(x, "Below buy target"); }).join("") + '</div>' : '<p class="ar-hunt-empty">No active listing is currently below its researched buy target. The collector will refresh this shelf with later snapshots.</p>') + '</section>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>05 · INVESTIGATE</span><h4>Listing Investigation Desk</h4><p>Queue listings that need closer model, material or brand identification. Notes are saved locally in this browser.</p></div></div>' +
      '<div class="ar-hunt-review-layout"><div><label for="arDailyReviewId">Listing ID or URL</label><input id="arDailyReviewId" placeholder="Paste a listing URL or choose Investigate on a card"><label for="arDailyReviewBrand">Possible brand correction (optional)</label><input id="arDailyReviewBrand" placeholder="Brand you suspect"><label for="arDailyReviewNote">What should be checked?</label><input id="arDailyReviewNote" placeholder="Model, hardware, material, authenticity clues…"><button type="button" data-hunt-add-review>Queue investigation</button></div><div id="arDailyReviewQueue"></div></div></section>' +
      '<section class="ar-hunt-section"><div class="ar-hunt-section-head"><div><span>06 · KEEP YOUR TRAIL</span><h4>Saved hunts</h4><p>Save a search phrase, then rerun it whenever you revisit the board. Search destinations open manually; no unsupported scraping is implied.</p></div></div><div id="arDailySavedHunts"></div></section>' +
      '<p class="ar-hunt-footnote">Updated from the scheduled collector snapshot. Public marketplace search links are manual; live listing cards come only from configured permitted feeds and official APIs. Asking-price history records observed listings, not confirmed sales. Brand identification and price targets are research leads, not authentication or appraisals.</p>';
    renderSavedHunts();
    renderReviewQueue();
  }
  function injectStyles() {
    if (document.getElementById("ar-daily-hunt-styles")) return;
    var style = document.createElement("style");
    style.id = "ar-daily-hunt-styles";
    style.textContent = [
      "#arDailyHuntBoard{margin:30px 0 10px;padding:clamp(16px,2.5vw,28px);background:#f7f4ec;border:1px solid #e2dacb;color:#302c25}",
      "#arDailyHuntBoard .ar-hunt-header{display:flex;justify-content:space-between;gap:20px;align-items:flex-end;padding-bottom:20px;border-bottom:1px solid #ded5c5}",
      "#arDailyHuntBoard .ar-hunt-header>div:first-child>span,#arDailyHuntBoard .ar-hunt-section-head>div>span{font-size:9px;letter-spacing:.16em;font-weight:800;color:#74785a}",
      "#arDailyHuntBoard .ar-hunt-header h3{font:600 clamp(25px,3vw,38px)/1.1 'Playfair Display',Georgia,serif;margin:7px 0}",
      "#arDailyHuntBoard .ar-hunt-header p,#arDailyHuntBoard .ar-hunt-section-head p{font-size:11px;line-height:1.65;color:#777267;max-width:760px;margin:0}",
      "#arDailyHuntBoard .ar-hunt-update{font-size:9px;color:#777267;text-align:right;overflow-wrap:anywhere}#arDailyHuntBoard .ar-hunt-update b{font-size:10px;color:#50563d}",
      "#arDailyHuntBoard .ar-hunt-stats{display:flex;gap:8px;flex-wrap:wrap;padding:14px 0 4px}#arDailyHuntBoard .ar-hunt-stats span{padding:8px 11px;border:1px solid #e2dacb;background:#fffefa;font-size:10px;color:#777267}#arDailyHuntBoard .ar-hunt-stats b{font:600 17px Georgia;color:#50563d;margin-right:4px}",
      "#arDailyHuntBoard .ar-hunt-section{padding:22px 0;border-bottom:1px solid #e2dacb}#arDailyHuntBoard .ar-hunt-section-head{margin-bottom:13px}#arDailyHuntBoard .ar-hunt-section-head h4{font:600 22px 'Playfair Display',Georgia,serif;margin:4px 0}",
      "#arDailyHuntBoard .ar-hunt-lanes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#arDailyHuntBoard .ar-hunt-lane{display:flex;gap:12px;padding:14px;background:#fffefa;border:1px solid #e7dfd2;min-width:0}",
      "#arDailyHuntBoard .ar-hunt-lane-icon{width:31px;height:31px;flex:0 0 31px;border-radius:50%;display:grid;place-items:center;background:#e8e8dc;color:#555941;font:17px Georgia}#arDailyHuntBoard .ar-hunt-lane-body{min-width:0;flex:1}#arDailyHuntBoard .ar-hunt-lane h5{font:600 15px 'Playfair Display',Georgia,serif;margin:0 0 4px}#arDailyHuntBoard .ar-hunt-lane p{font-size:10px;line-height:1.5;color:#777267;margin:0 0 9px}",
      "#arDailyHuntBoard .ar-hunt-query-list{display:flex;flex-wrap:wrap;gap:5px}#arDailyHuntBoard button{cursor:pointer;font:600 9px 'DM Sans',Arial;border:1px solid #ded5c5;background:#f5f0e7;color:#4e543c;padding:7px 9px}#arDailyHuntBoard button:hover{background:#e5e3d5}#arDailyHuntBoard details{margin-top:9px}#arDailyHuntBoard summary{font-size:10px;color:#50563d;cursor:pointer;font-weight:700}",
      "#arDailyHuntBoard .ar-hunt-links{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}#arDailyHuntBoard .ar-hunt-market-link{display:inline-block;padding:6px 8px;background:#f0ece3;border:1px solid #e3dbce;color:#555941;text-decoration:none;font-size:9px}#arDailyHuntBoard .ar-hunt-market-link:hover{text-decoration:underline}",
      "#arDailyHuntBoard .ar-hunt-live-shelf{margin-top:18px}#arDailyHuntBoard .ar-hunt-live-shelf>h5{font:600 15px 'Playfair Display',Georgia,serif;margin:0 0 10px}#arDailyHuntBoard .ar-hunt-carousel{display:flex;gap:12px;overflow-x:auto;padding:2px 2px 12px;scroll-snap-type:x mandatory;scrollbar-width:thin}",
      "#arDailyHuntBoard .ar-hunt-card{flex:0 0 235px;min-width:0;background:#fffefa;border:1px solid #e5ddcf;scroll-snap-align:start}#arDailyHuntBoard .ar-hunt-photo{height:190px;position:relative;display:grid;place-items:center;background:#eee9df;color:#777267;text-decoration:none}#arDailyHuntBoard .ar-hunt-photo img{width:100%;height:100%;object-fit:cover}#arDailyHuntBoard .ar-hunt-photo-label{position:absolute;left:7px;top:7px;padding:4px 7px;background:#fffdf0eF;color:#50563d;font-size:8px;font-weight:800}",
      "#arDailyHuntBoard .ar-hunt-card-body{padding:11px}#arDailyHuntBoard .ar-hunt-kicker{display:block;font-size:8px;letter-spacing:.07em;text-transform:uppercase;color:#77785e}#arDailyHuntBoard .ar-hunt-card h5{font:600 14px/1.3 'Playfair Display',Georgia,serif;margin:6px 0;min-height:36px}#arDailyHuntBoard .ar-hunt-price{font:600 17px Georgia;margin:7px 0}#arDailyHuntBoard .ar-hunt-target{font-size:9px;color:#777267;margin:4px 0}",
      "#arDailyHuntBoard .ar-hunt-pill{display:inline-block;margin:3px 4px 3px 0;padding:4px 6px;background:#eeeade;color:#62674d;font-size:8px}#arDailyHuntBoard .ar-hunt-pill--value{background:#e5eadb;color:#46553a}#arDailyHuntBoard .ar-hunt-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:10px;padding-top:8px;border-top:1px solid #eee7db}#arDailyHuntBoard .ar-hunt-actions a{font-size:9px;font-weight:700;color:#50563d;text-decoration:none}#arDailyHuntBoard .ar-hunt-actions button{padding:6px 7px}#arDailyHuntBoard .ar-hunt-liked{font-size:8px;color:#8b5c55}",
      "#arDailyHuntBoard .ar-hunt-grail-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}#arDailyHuntBoard .ar-hunt-grail{display:grid;grid-template-columns:135px minmax(0,1fr);gap:12px;padding:11px;background:#fffefa;border:1px solid #e5ddcf;min-width:0}",
      "#arDailyHuntBoard .ar-hunt-grail-image{display:flex;flex-direction:column;gap:5px;min-width:0}#arDailyHuntBoard .ar-hunt-grail-image img{width:100%;height:145px;object-fit:cover;background:#eee9df}#arDailyHuntBoard .ar-hunt-grail-image small{font-size:8px;line-height:1.35;color:#8a8376}#arDailyHuntBoard .ar-hunt-no-image{height:145px;align-items:center;justify-content:center;background:#eee9df;color:#777267;font:italic 13px Georgia}",
      "#arDailyHuntBoard .ar-hunt-grail-body{min-width:0}#arDailyHuntBoard .ar-hunt-grail h5{font:600 17px 'Playfair Display',Georgia,serif;margin:5px 0}#arDailyHuntBoard .ar-hunt-grail p,#arDailyHuntBoard .ar-hunt-grail-body>small{display:block;font-size:9px;line-height:1.5;color:#777267;margin:4px 0}#arDailyHuntBoard .ar-hunt-grail-body>strong{display:block;font-size:10px;color:#50563d;margin:8px 0}",
      "#arDailyHuntBoard .ar-hunt-grail-body>button{margin-top:8px}#arDailyHuntBoard .ar-hunt-empty{font-size:10px;line-height:1.6;color:#777267;padding:12px;background:#fffefa;border:1px dashed #ddd4c5}",
      "#arDailyHuntBoard .ar-hunt-review-layout{display:grid;grid-template-columns:1fr 1.2fr;gap:12px}#arDailyHuntBoard .ar-hunt-review-layout>div:first-child{display:grid;gap:7px;align-content:start}#arDailyHuntBoard label{font-size:9px;font-weight:700;color:#696456}#arDailyHuntBoard input{min-width:0;padding:10px;border:1px solid #ded5c5;background:#fffefa;font:11px 'DM Sans',Arial}#arDailyHuntBoard .ar-hunt-review-row,#arDailyHuntBoard .ar-hunt-saved-row{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:9px 10px;background:#fffefa;border:1px solid #e5ddcf;margin-bottom:6px;min-width:0}#arDailyHuntBoard .ar-hunt-review-row b,#arDailyHuntBoard .ar-hunt-saved-row span{font-size:10px;overflow-wrap:anywhere}#arDailyHuntBoard .ar-hunt-review-row small{font-size:8px;color:#777267;display:block}#arDailyHuntBoard .ar-hunt-saved-row>div{display:flex;gap:5px;flex-shrink:0}",
      "#arDailyHuntBoard .ar-hunt-footnote{font-size:9px;line-height:1.6;color:#827b6e;margin:15px 0 0}",
      ".ar-shoes-on #arDailyHuntBoard{display:none!important}",
      "@media(max-width:850px){#arDailyHuntBoard .ar-hunt-lanes,#arDailyHuntBoard .ar-hunt-grail-grid{grid-template-columns:1fr}#arDailyHuntBoard .ar-hunt-review-layout{grid-template-columns:1fr}}",
      "@media(max-width:540px){#arDailyHuntBoard .ar-hunt-header{display:block}#arDailyHuntBoard .ar-hunt-update{text-align:left;margin-top:9px}#arDailyHuntBoard .ar-hunt-grail{grid-template-columns:105px minmax(0,1fr)}#arDailyHuntBoard .ar-hunt-grail-image img{height:125px}#arDailyHuntBoard .ar-hunt-card{flex-basis:210px}}",
      "@media(prefers-reduced-motion:reduce){#arDailyHuntBoard *{scroll-behavior:auto!important;transition:none!important}}"
    ].join("\n");
    document.head.appendChild(style);
  }
  function mount(root) {
    if (!root || document.getElementById(BOARD_ID)) return;
    var board = document.createElement("section");
    board.id = BOARD_ID;
    board.setAttribute("aria-label", "Daily Hunt Board");
    var shoeBox = root.querySelector("#arShoeRadar");
    if (shoeBox) root.insertBefore(board, shoeBox); else root.appendChild(board);
    injectStyles();
    root.addEventListener("click", function (event) {
      var query = event.target.closest("[data-hunt-query]");
      if (query) { runSearch(query.getAttribute("data-hunt-query")); return; }
      var save = event.target.closest("[data-hunt-save]");
      if (save) {
        var q = save.getAttribute("data-hunt-save");
        if (!savedHunts.some(function (x) { return x.query === q; })) savedHunts.unshift({query:q,saved_at:new Date().toISOString()});
        savedHunts = savedHunts.slice(0, 40);
        if (writeStore(HUNTS_KEY, savedHunts)) { renderSavedHunts(); status("Saved hunt: " + q); }
        return;
      }
      var rerun = event.target.closest("[data-hunt-rerun]");
      if (rerun) { var hunt = savedHunts[Number(rerun.getAttribute("data-hunt-rerun"))]; if (hunt) runSearch(hunt.query); return; }
      var remove = event.target.closest("[data-hunt-remove]");
      if (remove) { savedHunts.splice(Number(remove.getAttribute("data-hunt-remove")),1); if (writeStore(HUNTS_KEY,savedHunts)) renderSavedHunts(); return; }
      var huntLike = event.target.closest("[data-hunt-like]");
      if (huntLike) {
        var likeId = String(huntLike.getAttribute("data-hunt-like") || "");
        var backend = window.AtticRadarFavoritesBackend;
        if (!backend) { status("Shared Saved Finds is not connected. This heart was not saved."); return; }
        if (pendingSharedLikes.has(likeId)) return;
        pendingSharedLikes.add(likeId);
        var shouldSave = !isLiked({id:likeId});
        status(shouldSave ? "Saving this find for everyone…" : "Removing this find for everyone…");
        backend.setSaved(likeId, shouldSave).then(function () {
          render();
          status(shouldSave ? "Saved for everyone visiting Attic Radar." : "Removed from shared Saved Finds.");
        }).catch(function (error) {
          status("The shared save did not complete: " + String(error.message || error));
        }).finally(function () { pendingSharedLikes.delete(likeId); });
        return;
      }
      var review = event.target.closest("[data-hunt-review]");
      if (review) {
        var item = (payload.tracked_listings || []).find(function (x) { return String(x.id) === review.getAttribute("data-hunt-review"); });
        if (item && !reviewQueue.some(function (x) { return String(x.id) === String(item.id); })) reviewQueue.unshift({id:item.id,title:item.title,url:item.url,note:"Requested a closer model / material / brand identification",queued_at:new Date().toISOString()});
        if (writeStore(REVIEW_KEY,reviewQueue)) { renderReviewQueue(); status("Added listing to the investigation desk."); }
        return;
      }
      var addReview = event.target.closest("[data-hunt-add-review]");
      if (addReview) {
        var value = (document.getElementById("arDailyReviewId") || {}).value || "";
        var note = (document.getElementById("arDailyReviewNote") || {}).value || "";
        var brand = (document.getElementById("arDailyReviewBrand") || {}).value || "";
        if (!value.trim()) { status("Add a listing ID or URL first."); return; }
        reviewQueue.unshift({id:"manual-" + hash(value),title:value.trim(),url:safeUrl(value.trim()),brand_correction:brand.trim(),note:(brand.trim() ? "Possible brand correction: " + brand.trim() + ". " : "") + (note.trim() || "Manual identification request"),queued_at:new Date().toISOString()});
        reviewQueue = reviewQueue.slice(0, 100);
        if (writeStore(REVIEW_KEY,reviewQueue)) { renderReviewQueue(); status("Investigation saved in this browser."); }
        return;
      }
      var clear = event.target.closest("[data-review-remove]");
      if (clear) { reviewQueue.splice(Number(clear.getAttribute("data-review-remove")),1); if (writeStore(REVIEW_KEY,reviewQueue)) renderReviewQueue(); }
    });
    Promise.all([
      fetch("data/bag_intelligence.json", {cache:"no-store"}).then(function (response) {
        if (!response.ok) throw new Error("Bag intelligence request failed");
        return response.json();
      }),
      fetch("data/pinterest_manifest.json", {cache:"no-store"}).then(function (response) {
        if (!response.ok) throw new Error("Pinterest manifest request failed");
        return response.json();
      }).catch(function () { return {items:[]}; })
    ]).then(function (data) {
      payload = data[0];
      pinterestManifest = data[1] || {items:[]};
      pinterestManifestLoaded = Array.isArray(pinterestManifest.items) && pinterestManifest.items.length > 0;
      render();
    }).catch(function () {
      board.innerHTML = '<p class="ar-hunt-empty">Daily Hunt Board could not load the latest bag intelligence snapshot. The existing Bags and Shoes radar remains available.</p>';
    });
  }
  var tries = 0;
  var timer = setInterval(function () {
    var root = document.getElementById(ROOT_ID);
    if (root) { mount(root); clearInterval(timer); }
    else if (++tries > 100) clearInterval(timer);
  }, 100);
})();
/* Load the broader Marketplace Hunt Studio after the daily bag board. */
(function(){
  if(document.getElementById("ar-marketplace-hunt-loader"))return;
  var script=document.createElement("script");
  script.id="ar-marketplace-hunt-loader";
  script.src="marketplace_hunt_studio.js";
  script.defer=true;
  document.head.appendChild(script);
})();
