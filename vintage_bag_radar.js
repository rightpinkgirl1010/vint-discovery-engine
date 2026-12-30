/* Attic Radar vintage handbag discovery panel.
   Listing cards come only from data/bag_intelligence.json. Likes are private to this browser.
*/
(function () {
  "use strict";
  var ROOT_ID = "arVintageBagRadar";
  var LIKES_KEY = "attic-radar-bag-likes-v1";
  var payload = null;
  var likes = readLikes();
  var activeFilter = "all";

  function readLikes() {
    try {
      var value = JSON.parse(localStorage.getItem(LIKES_KEY) || "[]");
      return Array.isArray(value) ? value.map(function (item) {
        return typeof item === "string" ? {id:item} : item;
      }).filter(function (item) { return item && item.id != null; }) : [];
    } catch (_) { return []; }
  }
  function writeLikes() {
    try {
      localStorage.setItem(LIKES_KEY, JSON.stringify(likes.slice(0, 500)));
      return true;
    } catch (_) {
      announce("Browser storage is unavailable. Your like was not saved.");
      return false;
    }
  }
  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  function money(value) {
    var n = Number(value);
    return Number.isFinite(n) ? "$" + n.toLocaleString("en-US", {maximumFractionDigits: 0}) : "Price not supplied";
  }
  function announce(message) {
    var el = document.getElementById("arBagStatus");
    if (el) el.textContent = message;
  }
  function safeImage(url) {
    return /^https?:\/\//i.test(String(url || "")) ? url : "";
  }
  function pinPath(file) {
    return "Pins/" + String(file || "").split("/").map(encodeURIComponent).join("/");
  }
  function isLiked(id) {
    return likes.some(function (item) { return String(item.id) === String(id); });
  }
  function tagLine(tags) {
    return (tags || []).slice(0, 4).map(esc).join(" · ");
  }
  function priceNote(item) {
    if (item.price_position === "within_researched_buy_band") return "Within researched buy target";
    if (item.price_position === "below_researched_buy_band") return "Below researched buy band";
    if (item.price_position === "above_researched_buy_band") return "Above researched buy target";
    return "";
  }
  function historyMarkup(item) {
    var points = (item.price_history || []).slice(-8);
    if (points.length < 2) return "";
    var values = points.map(function (point) { return Number(point.price); }).filter(Number.isFinite);
    if (values.length < 2) return "";
    var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
    var spread = high - low || 1;
    var bars = values.map(function (value) {
      var height = Math.max(12, Math.round(18 + ((value - low) / spread) * 82));
      return '<i style="height:' + height + '%"></i>';
    }).join("");
    return '<div class="ar-bag-history"><span>Observed asking-price history · ' + points.length + ' snapshots</span><div class="ar-bag-sparkline" role="img" aria-label="Observed prices from ' + money(values[0]) + ' to ' + money(values[values.length - 1]) + '">' + bars + '</div><small>' + money(values[0]) + ' → ' + money(values[values.length - 1]) + '</small></div>';
  }
  function listingCard(item, compact) {
    var liked = isLiked(item.id);
    var img = safeImage(item.image);
    var match = item.pinterest_fit_score != null
      ? '<span class="ar-bag-chip ar-bag-chip--match">Bags Baby visual match</span>' : "";
    var priorityLabel = Number(item.brand_priority) === 2 ? "Designer / heritage" :
      Number(item.brand_priority) === 1 ? "Accessible label" :
      item.price_guide_label ? "Style-based value guide" : "Unbranded style match";
    var priceRange = item.price_target_usd && item.price_target_usd.length === 2
      ? '<div class="ar-bag-target">Good buy target: ' + money(item.price_target_usd[0]) + '–' + money(item.price_target_usd[1]) +
        (item.price_guide_label ? ' · ' + esc(item.price_guide_label) : '') +
        (item.price_guide_confidence ? ' · ' + esc(item.price_guide_confidence) + ' confidence' : '') +
        (item.price_guide_evidence_type ? ' · ' + esc(item.price_guide_evidence_type) : '') + '</div>' : "";
    var priceStatus = priceNote(item);
    var drop = item.price_drop_percent != null
      ? '<span class="ar-bag-chip ar-bag-chip--drop">Down ' + esc(item.price_drop_percent) + '%</span>' : "";
    var stale = item.stale ? '<span class="ar-bag-chip">Not in latest feed</span>' : "";
    return '<article class="ar-bag-card' + (compact ? ' ar-bag-card--compact' : '') + '" data-bag-id="' + esc(item.id) + '">' +
      '<a class="ar-bag-photo" href="' + esc(item.url) + '" target="_blank" rel="noopener noreferrer" aria-label="Open ' + esc(item.title) + '">' +
        (img ? '<img src="' + esc(img) + '" alt="' + esc(item.title) + '" loading="lazy" decoding="async">' : '<span class="ar-bag-no-photo">No listing photo</span>') +
        '<span class="ar-bag-photo-tags">' + match + drop + stale + '</span>' +
      '</a>' +
      '<div class="ar-bag-card-body">' +
        '<div class="ar-bag-card-kicker">' + esc(item.brand || "Unidentified label") + (item.brand_tier ? ' · ' + esc(item.brand_tier) : '') + '</div>' +
        '<h4><a href="' + esc(item.url) + '" target="_blank" rel="noopener noreferrer">' + esc(item.title) + '</a></h4>' +
        '<div class="ar-bag-price-line"><strong>' + money(item.price) + '</strong><span>' + esc(item.source || "") + '</span></div>' +
        (priceStatus ? '<div class="ar-bag-price-status">' + esc(priceStatus) + '</div>' : '') +
        priceRange +
        historyMarkup(item) +
        (item.style_tags && item.style_tags.length ? '<div class="ar-bag-tags">' + tagLine(item.style_tags) + '</div>' : '') +
        '<div class="ar-bag-card-actions">' +
          '<a class="ar-bag-open" href="' + esc(item.url) + '" target="_blank" rel="noopener noreferrer">View listing ↗</a>' +
          '<button type="button" class="ar-bag-like' + (liked ? ' is-liked' : '') + '" data-bag-like="' + esc(item.id) + '" aria-pressed="' + (liked ? 'true' : 'false') + '">' + (liked ? '♥ Liked' : '♡ Like') + '</button>' +
        '</div>' +
      '</div></article>';
  }
  function guideCard(guide) {
    var range = guide.target_buy_usd || [];
    var reference = guide.typical_reference_usd || [];
    var evidenceType = guide.evidence_type || "research references";
    var priorityLabel = guide.priority_class === "designer" ? "Designer / heritage" : "Accessible label";
    var sources = (guide.sources || []).slice(0, 2).map(function (s) {
      return '<a href="' + esc(s.url) + '" target="_blank" rel="noopener noreferrer">' + esc(s.label) + '</a>';
    }).join("");
    var live = guide.current_listings || [];
    var liveHtml = live.length
      ? '<div class="ar-bag-guide-live"><b>' + Number(guide.active_listing_count || live.length) + ' current listing' + (Number(guide.active_listing_count || live.length) === 1 ? '' : 's') + ' in the feed</b>' +
        live.slice(0, 2).map(function (x) {
          var liked = isLiked(x.id);
          var image = safeImage(x.image);
          return '<div class="ar-bag-guide-live-item">' +
            (image ? '<img src="' + esc(image) + '" alt="' + esc(x.title) + '" loading="lazy">' : '') +
            '<a href="' + esc(x.url) + '" target="_blank" rel="noopener noreferrer">' + esc(x.title) + ' · ' + money(x.price) + '</a>' +
            '<button type="button" class="ar-bag-like' + (liked ? ' is-liked' : '') + '" data-bag-like="' + esc(x.id) + '" aria-pressed="' + (liked ? 'true' : 'false') + '">' + (liked ? '♥ Liked' : '♡ Like') + '</button>' +
          '</div>';
        }).join("") + '</div>'
      : '<div class="ar-bag-guide-live ar-bag-muted">No matching active listing in the current feed snapshot.</div>';
    var query = guide.queries && guide.queries[0] ? guide.queries[0] : "vintage " + guide.brand + " handbag";
    var q = encodeURIComponent(query);
    var destinations = [
      ["eBay", "https://www.ebay.com/sch/i.html?_nkw=" + q],
      ["Poshmark", "https://poshmark.com/search?query=" + q],
      ["Depop", "https://www.depop.com/search/?q=" + q],
      ["Mercari", "https://www.mercari.com/search/?keyword=" + q],
      ["Etsy", "https://www.etsy.com/search?q=" + q],
      ["The RealReal", "https://www.therealreal.com/products?keywords=" + q],
      ["Vestiaire", "https://us.vestiairecollective.com/search/?q=" + q],
      ["Grailed", "https://www.grailed.com/shop?query=" + q],
      ["ShopGoodwill", "https://shopgoodwill.com/search?st=" + q],
      ["GoodwillFinds", "https://www.goodwillfinds.com/search/?q=" + q],
      ["OfferUp", "https://offerup.com/search?q=" + q],
      ["Facebook Marketplace", "https://www.facebook.com/marketplace/search/?query=" + q],
      ["Craigslist DC/MD", "https://washingtondc.craigslist.org/search/sss?query=" + q]
    ];
    var searchLinks = destinations.map(function (destination) {
      return '<a href="' + esc(destination[1]) + '" target="_blank" rel="noopener noreferrer">' + esc(destination[0]) + ' ↗</a>';
    }).join("");
    return '<article class="ar-bag-guide">' +
      '<div class="ar-bag-guide-kicker">' + esc(guide.tier || "Designer discovery") + ' · ' + esc(guide.confidence || "directional") + ' confidence</div>' +
      '<h4>' + esc(guide.brand) + '</h4>' +
      '<div class="ar-bag-guide-price">Good buy target: ' + money(range[0]) + '–' + money(range[1]) + '</div>' +
      (reference.length === 2 ? '<div class="ar-bag-guide-reference">Observed reference: ' + money(reference[0]) + '–' + money(reference[1]) + ' · ' + esc(evidenceType) + '</div>' : '') +
      '<p>' + esc(guide.evidence_summary || "") + '</p>' +
      liveHtml +
      '<div class="ar-bag-guide-sources">' + sources + '</div>' +
      '<div class="ar-bag-guide-searches">' + searchLinks + '</div>' +
    '</article>';
  }
  function renderRefs() {
    var refs = payload.pinterest_references || [];
    var host = document.getElementById("arBagRefs");
    if (!host) return;
    host.innerHTML = refs.map(function (ref) {
      return '<a class="ar-bag-ref" href="' + esc(pinPath(ref.file)) + '" target="_blank" rel="noopener noreferrer" title="' + esc(ref.title) + '">' +
        '<img src="' + esc(pinPath(ref.file)) + '" alt="' + esc(ref.title) + '" loading="lazy">' +
        '<span>' + esc(ref.title) + '</span></a>';
    }).join("");
  }
  function renderLikes() {
    var host = document.getElementById("arBagLikes");
    var count = document.getElementById("arBagLikesCount");
    if (!host) return;
    var all = payload.tracked_listings || [];
    var liked = likes.map(function (saved) {
      var latest = all.find(function (item) { return String(item.id) === String(saved.id); });
      return latest ? Object.assign({}, saved, latest, {stale:false}) : Object.assign({}, saved, {stale:true});
    });
    if (count) count.textContent = liked.length + " saved on this browser";
    host.innerHTML = liked.length
      ? liked.map(function (item) { return listingCard(item, true); }).join("")
      : '<div class="ar-bag-empty">Your bag likes will collect here. Like any listing in today’s edit or the price watch to build a personal shortlist.</div>';
  }
  function render() {
    var root = document.getElementById(ROOT_ID);
    if (!root || !payload) return;
    var summary = payload.summary || {};
    var update = payload.updated ? new Date(payload.updated).toLocaleString() : "Not yet updated";
    var stats = document.getElementById("arBagStats");
    if (stats) stats.textContent = (summary.active_bag_listings || 0) + " active bag listings · " +
      (summary.pinterest_bag_references || 0) + " Bags Baby references · checked " + update;
    var featured = document.getElementById("arBagFeatured");
    if (featured) featured.innerHTML = payload.featured_today
      ? listingCard(payload.featured_today, false)
      : '<div class="ar-bag-empty">No featured handbag is available in the current snapshot.</div>';
    var daily = document.getElementById("arBagDaily");
    var dailyItems = (payload.daily_picks || []).slice(payload.featured_today ? 1 : 0);
    if (daily) daily.innerHTML = dailyItems.length
      ? dailyItems.map(function (item) { return listingCard(item, false); }).join("")
      : '<div class="ar-bag-empty">No additional active handbag listings are available in today’s edit.</div>';
    var drops = document.getElementById("arBagDrops");
    if (drops) drops.innerHTML = (payload.price_drops || []).length
      ? payload.price_drops.map(function (item) { return listingCard(item, true); }).join("")
      : '<div class="ar-bag-empty">Price tracking is active, but no price reductions have been observed yet. The first baseline is being recorded; a drop will appear after a later collection run confirms a lower price.</div>';
    var guides = document.getElementById("arBagGuides");
    if (guides) guides.innerHTML = (payload.price_guides || []).map(guideCard).join("");
    var discoveryLabels = document.getElementById("arBagDiscoveryLabels");
    if (discoveryLabels) discoveryLabels.innerHTML = (payload.discovery_labels || []).map(guideCard).join("");
    var search = document.getElementById("arBagSearchTerms");
    if (search) search.innerHTML = (payload.search_terms || []).slice(0, 24).map(function (term) {
      return '<button type="button" class="ar-bag-term" data-bag-term="' + esc(term) + '">' + esc(term) + '</button>';
    }).join("");
    var coverage = document.getElementById("arBagCoverage");
    if (coverage) coverage.innerHTML = (payload.source_coverage || []).map(function (source) {
      var cls = source.status === "ok" ? "is-ok" : source.status === "blocked" ? "is-blocked" : source.status === "trial" ? "is-trial" : "is-unavailable";
      return '<div class="ar-bag-source"><span class="' + cls + '"></span><b>' + esc(source.name) + '</b><small>' +
        esc(source.status || "unknown") + ' · ' + esc(source.active_count || 0) + ' active · ' + esc(source.message || "") + '</small></div>';
    }).join("") || '<p class="ar-bag-muted">No dedicated bag-feed status was reported in this snapshot.</p>';
    var note = document.getElementById("arBagMethod");
    if (note) note.textContent = payload.price_method_note || "";
    renderRefs();
    renderLikes();
  }
  function mount() {
    var panel = document.querySelector("#collection .market-panel");
    if (!panel || document.getElementById(ROOT_ID)) return;
    var root = document.createElement("section");
    root.id = ROOT_ID;
    root.className = "ar-bag-radar";
    root.innerHTML =
      '<div class="ar-bag-header"><div><div class="ar-bag-eyebrow">Pinterest-led handbag intelligence</div><h3>The Bag Edit</h3><p>Designer finds, overlooked leather labels and bags that echo your Bags Baby references — with actual listing photos and observed asking prices.</p></div><span class="ar-bag-live-mark">Hourly collection · price watch</span></div>' +
      '<div id="arBagStats" class="ar-bag-stats">Loading bag listings and Pinterest references…</div>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Your reference DNA</h4><p>Actual local Pinterest images from Bags Baby, not generated style guesses.</p></div><div class="ar-bag-subhead-tools"><span>Bags Baby</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagRefs" data-bag-dir="-1" aria-label="Scroll Pinterest references left">‹</button><button type="button" data-bag-scroll="arBagRefs" data-bag-dir="1" aria-label="Scroll Pinterest references right">›</button></div></div></div><div id="arBagRefs" class="ar-bag-ref-strip"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Featured today</h4><p>One standout from the daily rotation, chosen from the strongest current style and value candidates.</p></div><span>Bag of the day</span></div><div id="arBagFeatured" class="ar-bag-featured"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>More from today’s edit</h4><p>Additional active listings ranked by visual fit and researched buy targets.</p></div><div class="ar-bag-subhead-tools"><span>Daily rotation</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagDaily" data-bag-dir="-1" aria-label="Scroll today’s bag edit left">‹</button><button type="button" data-bag-scroll="arBagDaily" data-bag-dir="1" aria-label="Scroll today’s bag edit right">›</button></div></div></div><div id="arBagDaily" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Your bag likes</h4><p>A separate personal shortlist, saved only in this browser — not mixed with shared Saved Finds.</p></div><div class="ar-bag-subhead-tools"><span id="arBagLikesCount">0 saved</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagLikes" data-bag-dir="-1" aria-label="Scroll bag likes left">‹</button><button type="button" data-bag-scroll="arBagLikes" data-bag-dir="1" aria-label="Scroll bag likes right">›</button></div></div></div><div id="arBagLikes" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Price watch</h4><p>Only confirmed asking-price changes from repeated collector snapshots appear here. Missing listings are not assumed sold.</p></div><div class="ar-bag-subhead-tools"><span>Observed changes</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagDrops" data-bag-dir="-1" aria-label="Scroll price watch left">‹</button><button type="button" data-bag-scroll="arBagDrops" data-bag-dir="1" aria-label="Scroll price watch right">›</button></div></div></div><div id="arBagDrops" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Designer discoveries</h4><p>Brands and models worth searching before they become obvious trend purchases. Target bands are shopping guides, not appraisals or authentication checks; verify materials, hardware, stitching, style codes and seller provenance.</p></div><span>Research-backed</span></div><div id="arBagGuides" class="ar-bag-guides"></div></section>' +
      '<section class="ar-bag-subsection"><details class="ar-bag-details"><summary>More under-the-radar labels worth searching</summary><p class="ar-bag-muted">These leads came from specialist vintage stores. Their price bands are estimated from current asking-price examples, not sold comps, so confidence is lower.</p><div id="arBagDiscoveryLabels" class="ar-bag-guides"></div></details></section>' +
      '<details class="ar-bag-details"><summary>Search the visual vocabulary and inspect feed coverage</summary><div class="ar-bag-detail-block"><h4>More search angles</h4><div id="arBagSearchTerms" class="ar-bag-terms"></div></div><div class="ar-bag-detail-block"><h4>Dedicated handbag feed status</h4><div id="arBagCoverage" class="ar-bag-coverage"></div></div><p id="arBagMethod" class="ar-bag-method"></p></details>' +
      '<div id="arBagStatus" class="ar-bag-status" role="status" aria-live="polite">Likes are stored locally in this browser. Listing prices refresh with the scheduled collection.</div>';
    var tools = panel.querySelector(".market-tools");
    panel.insertBefore(root, tools || panel.firstChild.nextSibling);
    root.addEventListener("click", function (event) {
      var scrollButton = event.target.closest("[data-bag-scroll]");
      if (scrollButton) {
        var scroller = document.getElementById(scrollButton.getAttribute("data-bag-scroll"));
        if (scroller) scroller.scrollBy({left:Number(scrollButton.getAttribute("data-bag-dir") || 1) * Math.max(220, scroller.clientWidth * 0.8), behavior:"smooth"});
        return;
      }
      var like = event.target.closest("[data-bag-like]");
      if (like) {
        var id = String(like.getAttribute("data-bag-like"));
        if (isLiked(id)) {
          likes = likes.filter(function (value) { return String(value.id) !== id; });
        } else {
          var current = (payload.tracked_listings || []).find(function (item) { return String(item.id) === id; });
          if (current) likes.unshift(Object.assign({}, current, {liked_at:new Date().toISOString()}));
        }
        if (!writeLikes()) return;
        render();
        announce(isLiked(id) ? "Added to your bag likes on this browser." : "Removed from your bag likes.");
        return;
      }
      var term = event.target.closest("[data-bag-term]");
      if (term) {
        var input = document.getElementById("marketQuickQuery");
        if (input) {
          input.value = term.getAttribute("data-bag-term");
          var button = document.getElementById("runMarketSearch");
          if (button) button.click();
          else announce("Search phrase copied into the marketplace search field.");
        }
      }
    });
    fetch("data/bag_intelligence.json", {cache: "no-store"})
      .then(function (response) {
        if (!response.ok) throw new Error("Bag intelligence data is not published yet.");
        return response.json();
      })
      .then(function (data) {
        payload = data || {};
        render();
      })
      .catch(function (error) {
        announce(error.message || "Bag discovery data could not be loaded.");
        var daily = document.getElementById("arBagDaily");
        if (daily) daily.innerHTML = '<div class="ar-bag-empty">Bag intelligence is waiting for the next successful marketplace collection.</div>';
      });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, {once:true});
  else mount();
})();

/* Shoe Edit: a second tab inside the radar. Data: data/shoe_guide.json and data/listings.json. */
(function () {
  "use strict";
  var LIKES = "attic-radar-shoe-likes-v1", SEEN = "attic-radar-shoe-prices-v1";
  function load(k) { try { return JSON.parse(localStorage.getItem(k)) || {}; } catch (_) { return {}; } }
  function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} }
  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
  function num(v) { return Number(String(v == null ? "" : v).replace(/[^0-9.]/g, "")) || 0; }
  function link(u, label) { return '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + label + ' ↗</a>'; }
  var SHOE = /\b(shoes?|boots?(?![ -]?cut)|booties?|heels?(?! tab)|sneakers?|loafers?|sandals?|mules?|pumps?|mary ?janes?|slingbacks?|oxfords?|clogs?|wedges?)\b/i;
  var SIZE = /\b(size|sz|us)\s*(11|12)(\.5)?(?!\d|\s*(oz|inch|"))|\b(11|12)(\.5)?\s*(w|ww|wide)\b|\bwide (width|fit|calf)\b/i;
  var guide = null, items = [], likes = load(LIKES), seen = load(SEEN);
  function card(x) {
    var liked = !!likes[x.id], was = seen[x.id] || 0, drop = was > num(x.price) ? was - num(x.price) : 0;
    return '<article class="ar-bag-card"><a class="ar-bag-photo" href="' + esc(x.url) + '" target="_blank" rel="noopener noreferrer">' +
      (/^https?:/i.test(x.image || "") ? '<img src="' + esc(x.image) + '" alt="' + esc(x.title) + '" loading="lazy">' : '<span class="ar-bag-no-photo">No listing photo</span>') +
      '<span class="ar-bag-photo-tags">' + (x.fits ? '<span class="ar-bag-chip">Mentions 11/12 or wide</span>' : "") + (drop ? '<span class="ar-bag-chip ar-bag-chip--drop">$' + drop.toFixed(0) + ' lower</span>' : "") + (x.gone ? '<span class="ar-bag-chip">Not in latest feed</span>' : "") + '</span></a>' +
      '<div class="ar-bag-card-body"><h4>' + esc(x.title) + '</h4><div class="ar-bag-price-line"><strong>$' + num(x.price).toFixed(0) + '</strong><span>' + esc(x.source) + '</span></div>' +
      '<div class="ar-bag-card-actions">' + link(x.url, "View listing") + '<button type="button" class="ar-bag-like' + (liked ? " is-liked" : "") + '" data-shoe-like="' + esc(x.id) + '" aria-pressed="' + liked + '">' + (liked ? "♥ Liked" : "♡ Like") + '</button></div></div></article>';
  }
  function brand(b) {
    var q = encodeURIComponent(b.q || b.name + " vintage shoes 11");
    var found = items.filter(function (x) { return x.title.toLowerCase().indexOf(b.name.toLowerCase()) > -1; });
    return '<article class="ar-bag-guide"><div class="ar-bag-guide-kicker">' + esc(b.size) + '</div><h4>' + esc(b.name) + '</h4>' +
      '<div class="ar-bag-guide-price">Estimated used price: $' + b.low + '–$' + b.high + '</div><p>' + esc(b.why) + '</p>' +
      (found.length ? '<p><b>' + found.length + ' in your feeds now</b> · ' + link(found[0].url, "see one") + '</p>' : "") +
      '<div class="ar-bag-guide-searches">' + link("https://www.ebay.com/sch/i.html?_nkw=" + q, "eBay") + link("https://poshmark.com/search?query=" + q, "Poshmark") + link("https://www.depop.com/search/?q=" + q, "Depop") + link("https://www.mercari.com/search/?keyword=" + q, "Mercari") + link("https://www.etsy.com/search?q=" + q, "Etsy") + '</div></article>';
  }
  function shelf(title, note, html, cls) { return '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>' + title + '</h4><p>' + note + '</p></div></div><div class="' + (cls || "ar-bag-carousel") + '">' + (html || '<div class="ar-bag-empty">Nothing here yet.</div>') + '</div></section>'; }
  function render(box) {
    if (!guide) return;
    var day = new Date().toDateString();
    function roll(x) { return (day + x.id).split("").reduce(function (h, c) { return (h * 31 + c.charCodeAt(0)) >>> 0; }, 7) % 997; }
    var live = items.filter(function (x) { return !x.gone; }).sort(function (a, b) { return (b.fits - a.fits) || (roll(a) - roll(b)); });
    var liked = Object.keys(likes).map(function (id) { var now = items.filter(function (x) { return x.id === id; })[0]; return now || Object.assign({}, likes[id], {gone: true}); });
    box.innerHTML = shelf("Today’s shoes", "From your feeds, changes daily. Listings mentioning 11, 12 or wide come first. Always check the seller’s size.", live.slice(0, 16).map(card).join("")) +
      shelf("Your shoe likes", "Saved only in this browser.", liked.map(card).join("")) +
      shelf("Price drops", "Cheaper than when this browser first saw them.", live.filter(function (x) { return seen[x.id] > num(x.price); }).map(card).join("")) +
      shelf("Brands for 11–12 and wide", "Size notes describe the brand’s range, not a given pair. Prices are rough estimates.", guide.brands.map(brand).join(""), "ar-bag-guides");
  }
  function mount(root) {
    var tabs = document.createElement("div"), box = document.createElement("div");
    tabs.className = "ar-tabs"; box.id = "arShoeRadar"; box.hidden = true;
    tabs.innerHTML = '<button type="button" data-radar-tab="bags" aria-pressed="true">👜 Bags</button><button type="button" data-radar-tab="shoes" aria-pressed="false">👠 Shoes</button>';
    root.insertBefore(tabs, root.firstChild); root.appendChild(box);
    root.addEventListener("click", function (event) {
      var tab = event.target.closest("[data-radar-tab]"), like = event.target.closest("[data-shoe-like]");
      if (tab) {
        var shoes = tab.getAttribute("data-radar-tab") === "shoes";
        root.classList.toggle("ar-shoes-on", shoes); box.hidden = !shoes;
        tabs.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b === tab)); });
      }
      if (like) {
        var id = like.getAttribute("data-shoe-like");
        if (likes[id]) delete likes[id]; else likes[id] = items.filter(function (x) { return x.id === id; })[0];
        save(LIKES, likes); render(box);
      }
    });
    function get(u) { return fetch(u, {cache: "no-store"}).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); }); }
    Promise.all([get("data/shoe_guide.json"), get("data/listings.json")]).then(function (data) {
      guide = data[0];
      items = (data[1].listings || []).filter(function (x) {
        return x.active !== false && ["sold", "removed", "unavailable", "ended"].indexOf(x.availability_status) < 0 && num(x.price) > 0 && SHOE.test(x.title || "");
      }).map(function (x) { return {id: String(x.id), title: x.title, url: x.url, image: x.image, price: x.price, source: x.source, fits: SIZE.test(x.title + " " + (x.description || "")) ? 1 : 0}; });
      render(box);
      items.forEach(function (x) { if (!seen[x.id]) seen[x.id] = num(x.price); });
      save(SEEN, seen);
    }).catch(function () { box.innerHTML = '<div class="ar-bag-empty">Shoe data could not be loaded. Try again after the next deploy.</div>'; });
  }
  var tries = 0, timer = setInterval(function () {
    var root = document.getElementById("arVintageBagRadar");
    if (root) mount(root);
    if (root || ++tries > 100) clearInterval(timer);
  }, 100);
})();
