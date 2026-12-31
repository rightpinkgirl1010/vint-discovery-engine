/* Attic Radar vintage handbag discovery panel.
   Listing cards come only from the public shared Saved Finds list.
*/
(function () {
  "use strict";
  var ROOT_ID = "arVintageBagRadar";
  var payload = null;
  var sharedIds = new Set();
  var sharedBackend = null;
  var sharedReady = false;
  var sharedPending = new Set();
  var activeFilter = "all";

  function attachSharedBackend(backend) {
    if (!backend || sharedBackend === backend) return;
    sharedBackend = backend;
    sharedBackend.subscribe(function (ids, error) {
      if (error) {
        sharedReady = false;
        announce("Shared Saved Finds is temporarily unavailable: " + String(error.message || error));
        return;
      }
      if (!Array.isArray(ids)) return;
      sharedIds = new Set(ids.map(String));
      sharedReady = true;
      render();
      announce("Bag likes are shared with everyone visiting Attic Radar.");
    });
  }
  window.addEventListener("attic-radar:favorites-backend-ready", function (event) {
    attachSharedBackend(event.detail && event.detail.backend);
  });
  window.addEventListener("attic-radar:favorites-backend-unavailable", function (event) {
    sharedReady = false;
    announce("Shared Saved Finds is unavailable: " + String(event.detail && event.detail.message || "connection failed"));
  });
  if (window.AtticRadarFavoritesBackend) attachSharedBackend(window.AtticRadarFavoritesBackend);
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
    return sharedIds.has(String(id));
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
  function renderStyleRefs() {
    var refs = payload.pinterest_style_references || [];
    var host = document.getElementById("arBagStyleRefs");
    if (!host) return;
    host.innerHTML = refs.map(function (ref) {
      var local = ref.file ? pinPath(ref.file) : "";
      var image = local || safeImage(ref.image_url);
      var href = /^https?:\/\//i.test(String(ref.url || "")) ? ref.url : (local || image || "#");
      if (!image) return "";
      return '<a class="ar-bag-ref ar-bag-style-ref" href="' + esc(href) + '" target="_blank" rel="noopener noreferrer" title="' + esc(ref.title) + '">' +
        '<img src="' + esc(image) + '" alt="' + esc(ref.title) + '" loading="lazy" decoding="async">' +
        '<span><b>' + esc(ref.category || "Pinterest") + '</b> · ' + esc(ref.title || "Style reference") + '</span></a>';
    }).join("");
  }
  function renderLikes() {
    var host = document.getElementById("arBagLikes");
    var count = document.getElementById("arBagLikesCount");
    if (!host) return;
    var all = payload.tracked_listings || [];
    var liked = all.filter(function (item) { return sharedIds.has(String(item.id)); });
    if (count) count.textContent = liked.length + " shared saves";
    host.innerHTML = liked.length
      ? liked.map(function (item) { return listingCard(item, true); }).join("")
      : '<div class="ar-bag-empty">No shared bag finds saved yet. Hearts here also appear in Saved Finds for everyone.</div>';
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
    renderStyleRefs();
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
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Your wider Pinterest style map</h4><p>Outfits, shoes, tops and other saved boards help shape the bag searches. These are sampled photos from the archived reference collection.</p></div><div class="ar-bag-subhead-tools"><span>' + esc(((payload && payload.pinterest_style_profile) || {}).style_reference_count || 0) + ' style references</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagStyleRefs" data-bag-dir="-1" aria-label="Scroll wider Pinterest style references left">‹</button><button type="button" data-bag-scroll="arBagStyleRefs" data-bag-dir="1" aria-label="Scroll wider Pinterest style references right">›</button></div></div></div><div id="arBagStyleRefs" class="ar-bag-ref-strip"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Featured today</h4><p>One standout from the daily rotation, chosen from the strongest current style and value candidates.</p></div><span>Bag of the day</span></div><div id="arBagFeatured" class="ar-bag-featured"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>More from today’s edit</h4><p>Additional active listings ranked by visual fit and researched buy targets.</p></div><div class="ar-bag-subhead-tools"><span>Daily rotation</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagDaily" data-bag-dir="-1" aria-label="Scroll today’s bag edit left">‹</button><button type="button" data-bag-scroll="arBagDaily" data-bag-dir="1" aria-label="Scroll today’s bag edit right">›</button></div></div></div><div id="arBagDaily" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Shared bag saves</h4><p>Hearts here are part of the public Saved Finds list and appear for everyone visiting Attic Radar.</p></div><div class="ar-bag-subhead-tools"><span id="arBagLikesCount">0 saved</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagLikes" data-bag-dir="-1" aria-label="Scroll bag likes left">‹</button><button type="button" data-bag-scroll="arBagLikes" data-bag-dir="1" aria-label="Scroll bag likes right">›</button></div></div></div><div id="arBagLikes" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Price watch</h4><p>Only confirmed asking-price changes from repeated collector snapshots appear here. Missing listings are not assumed sold.</p></div><div class="ar-bag-subhead-tools"><span>Observed changes</span><div class="ar-bag-nav"><button type="button" data-bag-scroll="arBagDrops" data-bag-dir="-1" aria-label="Scroll price watch left">‹</button><button type="button" data-bag-scroll="arBagDrops" data-bag-dir="1" aria-label="Scroll price watch right">›</button></div></div></div><div id="arBagDrops" class="ar-bag-carousel"></div></section>' +
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Designer discoveries</h4><p>Brands and models worth searching before they become obvious trend purchases. Target bands are shopping guides, not appraisals or authentication checks; verify materials, hardware, stitching, style codes and seller provenance.</p></div><span>Research-backed</span></div><div id="arBagGuides" class="ar-bag-guides"></div></section>' +
      '<section class="ar-bag-subsection"><details class="ar-bag-details"><summary>More under-the-radar labels worth searching</summary><p class="ar-bag-muted">These leads came from specialist vintage stores. Their price bands are estimated from current asking-price examples, not sold comps, so confidence is lower.</p><div id="arBagDiscoveryLabels" class="ar-bag-guides"></div></details></section>' +
      '<details class="ar-bag-details"><summary>Search the visual vocabulary and inspect feed coverage</summary><div class="ar-bag-detail-block"><h4>More search angles</h4><div id="arBagSearchTerms" class="ar-bag-terms"></div></div><div class="ar-bag-detail-block"><h4>Dedicated handbag feed status</h4><div id="arBagCoverage" class="ar-bag-coverage"></div></div><p id="arBagMethod" class="ar-bag-method"></p></details>' +
      '<div id="arBagStatus" class="ar-bag-status" role="status" aria-live="polite">Connecting to the public shared Saved Finds list. Likes are visible to everyone.</div>';
    var tools = panel.querySelector(".market-tools");
    panel.insertBefore(root, tools || panel.firstChild.nextSibling);
    if (window.AtticRadarFavoritesError) announce("Shared Saved Finds is unavailable: " + window.AtticRadarFavoritesError);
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
        if (!sharedBackend || !sharedReady) {
          announce("Shared Saved Finds is still connecting. Try that heart again in a moment.");
          return;
        }
        if (sharedPending.has(id)) return;
        sharedPending.add(id);
        var shouldSave = !isLiked(id);
        announce(shouldSave ? "Saving this bag find for everyone…" : "Removing this bag find for everyone…");
        sharedBackend.setSaved(id, shouldSave).then(function () {
          announce(shouldSave ? "Saved for everyone visiting Attic Radar." : "Removed from the shared list for everyone.");
        }).catch(function (error) {
          announce("The shared save did not complete: " + String(error.message || error));
        }).finally(function () {
          sharedPending.delete(id);
        });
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


/* Shoe Edit: Bags-parity discovery workspace using the same card language and shelves. */
(function () {
  "use strict";
  var ROOT_ID = "arVintageBagRadar";
  var guide = null, items = [], payload = null, box = null;
  var sharedIds = new Set(), sharedBackend = null, sharedReady = false;
  var sharedPending = new Set();
  function announceShared(message) {
    var status = document.getElementById("arBagStatus");
    if (status) status.textContent = message;
  }
  function attachSharedBackend(backend) {
    if (!backend || sharedBackend === backend) return;
    sharedBackend = backend;
    sharedBackend.subscribe(function (ids, error) {
      if (error) {
        sharedReady = false;
        announceShared("Shared Saved Finds is temporarily unavailable: " + String(error.message || error));
        return;
      }
      if (!Array.isArray(ids)) return;
      sharedIds = new Set(ids.map(String));
      sharedReady = true;
      if (guide && payload) render(box);
    });
  }
  window.addEventListener("attic-radar:favorites-backend-ready", function (event) {
    attachSharedBackend(event.detail && event.detail.backend);
  });
  window.addEventListener("attic-radar:favorites-backend-unavailable", function (event) {
    sharedReady = false;
    announceShared("Shared Saved Finds is unavailable: " + String(event.detail && event.detail.message || "connection failed"));
  });
  if (window.AtticRadarFavoritesBackend) attachSharedBackend(window.AtticRadarFavoritesBackend);
  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
  function money(v) { var n = Number(String(v == null ? "" : v).replace(/[^0-9.]/g, "")); return Number.isFinite(n) && n > 0 ? "$" + n.toLocaleString("en-US", {maximumFractionDigits:0}) : "Price not supplied"; }
  function price(v) { return Number(String(v == null ? "" : v).replace(/[^0-9.]/g, "")) || 0; }
  function localPin(file) { return "Pins/" + String(file || "").split("/").map(encodeURIComponent).join("/"); }
  function isLiked(id) { return sharedIds.has(String(id)); }
  function safeImage(url) { return /^https?:\/\//i.test(String(url || "")) ? url : ""; }
  var SHOE = /\b(shoes?|boots?|booties?|heels?|sneakers?|loafers?|sandals?|mules?|pumps?|mary ?janes?|slingbacks?|oxfords?|clogs?|wedges?|creepers?|platforms?)\b/i;
  var SMALL_SIZE = /\b(?:size|sz|us|women'?s?)\s*(?:[5-9]|10)(?:\.5)?\b/i;
  var SIZE_11_12 = /\b(?:size|sz|us|women'?s?)\s*(?:11|12)(?:\.5)?\b|\b(?:11|12)(?:\.5)?\s*(?:w|ww|wide)\b|\bwide\s+(?:width|fit)\b/i;
  function brandFor(item) {
    var text = (item.title + " " + (item.description || "")).toLowerCase();
    var brands = (guide && guide.brands) || [];
    if (item.brand) { for (var j=0;j<brands.length;j++) if (brands[j].name.toLowerCase() === String(item.brand).toLowerCase()) return brands[j]; }
    for (var i=0;i<brands.length;i++) if (text.indexOf(brands[i].name.toLowerCase()) >= 0) return brands[i];
    return null;
  }
  function styleTags(item) {
    var t=(item.title+" "+(item.description||"")).toLowerCase(), out=[];
    [["Y2K",/y2k|2000s|00s/],["Platform",/platform|chunky|stacked/],["Goth / alt",/goth|gothic|punk|grunge|emo|rivet|stud/],["Moto",/moto|biker|harness|motorcycle/],["Western",/cowboy|western|cowgirl/],["Leather",/leather/],["Suede",/suede/],["Mary Jane",/mary jane/],["Designer",/designer|vintage gucci|prada|miu miu|fluevog|stuart weitzman/]].forEach(function (p){if(p[1].test(t))out.push(p[0]);});
    return out.slice(0,4);
  }
  function historyMarkup(item) {
    var pts = Array.isArray(item.price_history) ? item.price_history.slice(-8) : [];
    var vals = pts.map(function(p){return price(p.price);}).filter(function(v){return v>0;});
    if (!vals.length) return '<div class="ar-bag-history"><span>Price watch begins with this collection snapshot</span></div>';
    var low=Math.min.apply(null,vals),high=Math.max.apply(null,vals),spread=high-low||1;
    return '<div class="ar-bag-history"><span>Observed asking-price history · '+vals.length+' snapshots</span><div class="ar-bag-sparkline" role="img" aria-label="Observed asking prices from '+money(vals[0])+' to '+money(vals[vals.length-1])+'">'+vals.map(function(v){return '<i style="height:'+Math.max(12,Math.round(18+(v-low)/spread*82))+'%"></i>';}).join("")+'</div><small>'+money(vals[0])+' → '+money(vals[vals.length-1])+'</small></div>';
  }
  function card(item, compact) {
    var img=safeImage(item.image), brand=brandFor(item), liked=isLiked(item.id), drop=Number(item.price_drop_percent)||0;
    var size=item.size_status==="size_11_12_or_wide"?"Size 11/12 or wide mentioned":"Size not stated — verify before buying";
    var tags=styleTags(item);
    return '<article class="ar-bag-card'+(compact?' ar-bag-card--compact':'')+'" data-shoe-id="'+esc(item.id)+'">'+
      '<a class="ar-bag-photo" href="'+esc(item.url)+'" target="_blank" rel="noopener noreferrer" aria-label="Open '+esc(item.title)+'">'+
      (img?'<img src="'+esc(img)+'" alt="'+esc(item.title)+'" loading="lazy" decoding="async">':'<span class="ar-bag-no-photo">No listing photo</span>')+
      '<span class="ar-bag-photo-tags">'+(brand?'<span class="ar-bag-chip ar-bag-chip--match">'+esc(brand.tier||"Niche label")+'</span>':'')+(drop?'<span class="ar-bag-chip ar-bag-chip--drop">Down '+Number(drop).toFixed(1)+'%</span>':'')+(item.stale?'<span class="ar-bag-chip">Not in latest feed</span>':'')+'</span></a>'+
      '<div class="ar-bag-card-body"><div class="ar-bag-card-kicker">'+esc(brand?brand.name:"Unidentified label")+' · '+esc(item.source||"Marketplace")+'</div>'+
      '<h4><a href="'+esc(item.url)+'" target="_blank" rel="noopener noreferrer">'+esc(item.title)+'</a></h4>'+
      '<div class="ar-bag-price-line"><strong>'+money(item.price)+'</strong><span>'+esc(size)+'</span></div>'+
      (item.price_target_usd?'<div class="ar-bag-target">Good-buy target: '+money(item.price_target_usd[0])+'–'+money(item.price_target_usd[1])+' · '+esc(brand&&brand.price_note||"Directional secondhand target; condition and model matter")+'</div>':(brand?'<div class="ar-bag-target">Good-buy target: '+money(brand.low)+'–'+money(brand.high)+' · '+esc(brand.price_note||"Directional secondhand target; condition and model matter")+'</div>':''))+
      historyMarkup(item)+(tags.length?'<div class="ar-bag-tags">'+tags.map(esc).join(" · ")+'</div>':'')+
      '<div class="ar-bag-card-actions"><a class="ar-bag-open" href="'+esc(item.url)+'" target="_blank" rel="noopener noreferrer">View listing ↗</a><button type="button" class="ar-bag-like'+(liked?' is-liked':'')+'" data-shoe-like="'+esc(item.id)+'" aria-pressed="'+(liked?'true':'false')+'">'+(liked?'♥ Liked':'♡ Like')+'</button></div></div></article>';
  }
  function searchLinks(brand) {
    var q=encodeURIComponent(brand.q||("vintage "+brand.name+" shoes size 11"));
    return [["eBay","https://www.ebay.com/sch/i.html?_nkw="+q],["Poshmark","https://poshmark.com/search?query="+q],["Depop","https://www.depop.com/search/?q="+q],["Mercari","https://www.mercari.com/search/?keyword="+q],["Etsy","https://www.etsy.com/search?q="+q],["The RealReal","https://www.therealreal.com/products?keywords="+q],["Grailed","https://www.grailed.com/shop?query="+q]].map(function(x){return '<a href="'+x[1]+'" target="_blank" rel="noopener noreferrer">'+x[0]+' ↗</a>';}).join("");
  }
  function guideCard(brand) {
    var matches=items.filter(function(x){return (x.title+" "+(x.description||"")).toLowerCase().indexOf(brand.name.toLowerCase())>=0;}).slice(0,2);
    return '<article class="ar-bag-guide"><div class="ar-bag-guide-kicker">'+esc(brand.tier||"Niche label")+' · '+esc(brand.size||"Check individual listing size")+'</div><h4>'+esc(brand.name)+'</h4>'+
      '<div class="ar-bag-guide-price">Good-buy target: '+money(brand.low)+'–'+money(brand.high)+'</div><p>'+esc(brand.why||"Look for older leather, distinctive hardware and well-made construction.")+'</p>'+
      (matches.length?'<div class="ar-bag-guide-live"><b>'+matches.length+' current feed match'+(matches.length===1?'':'es')+'</b>'+matches.map(function(x){return '<div class="ar-bag-guide-live-item">'+(safeImage(x.image)?'<img src="'+esc(x.image)+'" alt="" loading="lazy">':'')+'<a href="'+esc(x.url)+'" target="_blank" rel="noopener noreferrer">'+esc(x.title)+' · '+money(x.price)+'</a><button type="button" class="ar-bag-like'+(isLiked(x.id)?' is-liked':'')+'" data-shoe-like="'+esc(x.id)+'" aria-pressed="'+(isLiked(x.id)?'true':'false')+'">'+(isLiked(x.id)?'♥ Liked':'♡ Like')+'</button></div>';}).join("")+'</div>':'<div class="ar-bag-guide-live ar-bag-muted">No current feed match. Search the marketplaces below.</div>')+
      '<div class="ar-bag-guide-searches">'+searchLinks(brand)+'</div></article>';
  }
  function shelf(title, note, id, html, controls) {
    return '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>'+title+'</h4><p>'+note+'</p></div>'+(controls?'<div class="ar-bag-subhead-tools"><span>Browse</span><div class="ar-bag-nav"><button type="button" data-shoe-scroll="'+id+'" data-shoe-dir="-1" aria-label="Scroll left">‹</button><button type="button" data-shoe-scroll="'+id+'" data-shoe-dir="1" aria-label="Scroll right">›</button></div></div>':'')+'</div><div id="'+id+'" class="'+(id==='arShoeRefs'?'ar-bag-ref-strip':'ar-bag-carousel')+'">'+(html||'<div class="ar-bag-empty">Nothing here yet.</div>')+'</div></section>';
  }
  function render(box) {
    if(!guide||!payload)return;
    var day=new Date().toISOString().slice(0,10);
    function hash(s){var h=7;for(var i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))>>>0;return h;}
    var live=items.filter(function(x){return !x.excluded;}).sort(function(a,b){
      var aa=(SIZE_11_12.test(a.title+" "+(a.description||""))?100:0)+(brandFor(a)?20:0)+(styleTags(a).length*3);
      var bb=(SIZE_11_12.test(b.title+" "+(b.description||""))?100:0)+(brandFor(b)?20:0)+(styleTags(b).length*3);
      return bb-aa || hash(day+a.id)-hash(day+b.id);
    });
    var featured=payload.featured_today||live[0], daily=(payload.daily_picks||live.slice(1,17)).filter(function(x){return !featured||String(x.id)!==String(featured.id);});
    var liked=items.filter(function(item){return sharedIds.has(String(item.id));});
    var drops=payload.price_drops||[];
    var refs=payload.pinterest_references||[];
    var refHtml=refs.map(function(x){return '<a class="ar-bag-ref" href="'+esc(localPin(x.file))+'" target="_blank" rel="noopener noreferrer"><img src="'+esc(localPin(x.file))+'" alt="'+esc(x.filename||x.file)+'" loading="lazy"><span>'+esc((x.filename||x.file).replace(/\.[^.]+$/,"").replace(/[-_]/g," "))+'</span></a>';}).join("");
    var designers=guide.brands.filter(function(b){return /designer|heritage/i.test(b.tier||"");});
    var niche=guide.brands.filter(function(b){return !/designer|heritage/i.test(b.tier||"");});
    box.innerHTML=
      '<div class="ar-bag-header"><div><div class="ar-bag-eyebrow">Pinterest-led shoe intelligence</div><h3>The Shoe Edit</h3><p>Y2K platforms, moto boots, Mary Janes, alternative labels and overlooked designer finds — ranked with size evidence first.</p></div><span class="ar-bag-live-mark">Live feed snapshot · browser price watch</span></div>'+
      '<div class="ar-bag-stats">'+live.length+' active shoe listings screened · '+Number((payload.summary||{}).size_11_12_or_wide_count||0)+' with size 11/12 or wide evidence · '+Math.max(0,live.length-Number((payload.summary||{}).size_11_12_or_wide_count||0))+' with size unverified · '+refs.length+' Twinkle Toes Pinterest references · collection updated '+esc(payload.updated||"") + '</div>'+
      shelf("Your shoe reference DNA","Actual local Pinterest images from Twinkle Toes. Use the arrows to browse your saved visual references.","arShoeRefs",refHtml,true)+
      '<section class="ar-bag-subsection"><div class="ar-bag-subhead"><div><h4>Featured today</h4><p>Best current combination of size evidence, style fit and label interest. A missing size is never treated as a confirmed fit.</p></div><span>Shoe of the day</span></div><div id="arShoeFeatured" class="ar-bag-featured">'+(featured?card(featured,false):'<div class="ar-bag-empty">No current shoe listing matches the radar filters.</div>')+'</div></section>'+
      shelf("More from today’s edit","Daily rotation from active marketplace feeds. Size not stated means verify with the seller.","arShoeDaily",daily.map(function(x){return card(x,false);}).join(""),true)+
      shelf("Observed price drops","Lower asking prices confirmed by the hourly collection history, not a one-time estimate.","arShoeDrops",drops.length?drops.map(function(x){return card(x,true);}).join(""):'<div class="ar-bag-empty">Price tracking is active. No reductions have been confirmed in the saved collection history yet.</div>',true)+
      shelf("Shared shoe saves","Hearts here are part of public Saved Finds and appear for everyone visiting Attic Radar.","arShoeLikes",liked.length?liked.map(function(x){return card(x,true);}).join(""):'<div class="ar-bag-empty">No shared shoe finds saved yet. Hearts here also appear in Saved Finds for everyone.</div>',true)+
      shelf("Designer & heritage finds","Less obvious labels worth searching; target ranges are directional shopping targets, not appraisals.","arShoeDesigners",designers.map(guideCard).join(""),true)+
      shelf("Niche, Y2K & accessible labels","Look beyond the obvious brands for distinctive older styles and better prices.","arShoeNiche",niche.map(guideCard).join(""),true)+
      shelf("Search terms to keep hunting","These searches can surface listings that do not use the obvious designer name.","arShoeTerms",(guide.search_terms||[]).map(function(q){return '<a class="ar-bag-term" href="https://www.ebay.com/sch/i.html?_nkw='+encodeURIComponent(q)+'" target="_blank" rel="noopener noreferrer">'+esc(q)+'</a>';}).join(""),true)+
      '<p class="ar-bag-method">'+esc(guide.method_note||"Good-buy targets are directional estimates; verify exact size, measurements, condition, authenticity and sold comparables before purchase. Price history is browser-local.")+'</p>';

  }
  function mount(root) {
    if(root.dataset.shoeRadarMounted==="1")return;
    root.dataset.shoeRadarMounted="1";
    var tabs=root.querySelector(".ar-tabs");
    if(!tabs){tabs=document.createElement("div");tabs.className="ar-tabs";tabs.innerHTML='<button type="button" data-radar-tab="bags" aria-pressed="true">👜 Bags</button><button type="button" data-radar-tab="shoes" aria-pressed="false">👠 Shoes</button>';root.insertBefore(tabs,root.firstChild);}
    box=root.querySelector("#arShoeRadar");
    if(!box){box=document.createElement("div");box.id="arShoeRadar";box.hidden=true;root.appendChild(box);}
    root.addEventListener("click",function(event){
      var tab=event.target.closest("[data-radar-tab]"),like=event.target.closest("[data-shoe-like]"),scroll=event.target.closest("[data-shoe-scroll]");
      if(tab){var shoes=tab.getAttribute("data-radar-tab")==="shoes";root.classList.toggle("ar-shoes-on",shoes);box.hidden=!shoes;tabs.querySelectorAll("button").forEach(function(b){b.setAttribute("aria-pressed",String(b===tab));});}
      if(like){
        var id=like.getAttribute("data-shoe-like"),item=items.find(function(x){return String(x.id)===id;});
        if(!item)return;
        if(!sharedBackend||!sharedReady){announceShared("Shared Saved Finds is still connecting. Try that heart again in a moment.");return;}
        if(sharedPending.has(id))return;
        sharedPending.add(id);
        var shouldSave=!isLiked(id);
        announceShared(shouldSave?"Saving this shoe find for everyone…":"Removing this shoe find for everyone…");
        sharedBackend.setSaved(id,shouldSave).then(function(){
          announceShared(shouldSave?"Saved for everyone visiting Attic Radar.":"Removed from the shared list for everyone.");
        }).catch(function(error){announceShared("The shared save did not complete: "+String(error.message||error));}).finally(function(){sharedPending.delete(id);});
      }
      if(scroll){var el=document.getElementById(scroll.getAttribute("data-shoe-scroll"));if(el)el.scrollBy({left:Number(scroll.getAttribute("data-shoe-dir"))*Math.max(260,el.clientWidth*.8),behavior:"smooth"});}
    });
    function get(url){return fetch(url,{cache:"no-store"}).then(function(r){if(!r.ok)throw new Error(url);return r.json();});}
    Promise.all([get("data/shoe_guide.json"),get("data/shoe_intelligence.json")]).then(function(data){
      guide=data[0];payload=data[1];items=payload.tracked_listings||[];render(box);
    }).catch(function(){box.innerHTML='<div class="ar-bag-empty">Shoe intelligence could not load. The Bags radar remains available.</div>';});
  }
  var tries=0,timer=setInterval(function(){var root=document.getElementById(ROOT_ID);if(root){mount(root);clearInterval(timer);}else if(++tries>100)clearInterval(timer);},100);
})();


/* Load the optional Daily Hunt Board after the existing Bags/Shoes module. */
(function () {
  if (document.getElementById("ar-daily-hunt-loader")) return;
  var script = document.createElement("script");
  script.id = "ar-daily-hunt-loader";
  script.src = "daily_hunt_board.js";
  script.defer = true;
  document.head.appendChild(script);
})();
