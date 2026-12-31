/* Plan B v2: Streamlined Top-Bar Sniper Cockpit — moves legacy nav to quiet footer strip, zero deletions. */
(function () {
  "use strict";

  var GROUPS = [
    {
      id: "feed",
      label: "Feed",
      items: [
        { view: "overview", label: "Discover" },
        { view: "matches", label: "Board matches" },
        { view: "finds", label: "Shop all" }
      ]
    },
    {
      id: "radar",
      label: "Radar",
      items: [
        { view: "collection", label: "The Bag Edit & Radar" }
      ]
    },
    {
      id: "local",
      label: "Local",
      items: [
        { view: "sales", label: "Local sales & Map" }
      ]
    },
    {
      id: "closet",
      label: "Closet",
      items: [
        { view: "saved", label: "Saved finds" },
        { view: "passport", label: "Fit Passport & Closet", selector: "#arPassportNav" }
      ]
    },
    {
      id: "tools",
      label: "Tools",
      items: [
        { view: "refs", label: "Pinterest refs & Compare" }
      ]
    }
  ];

  function viewToGroup(viewId) {
    for (var i = 0; i < GROUPS.length; i++) {
      for (var j = 0; j < GROUPS[i].items.length; j++) {
        if (GROUPS[i].items[j].view === viewId) return GROUPS[i];
      }
    }
    return GROUPS[0];
  }

  function currentActiveView() {
    var active = document.querySelector("main section.view.active");
    return (active && active.id) || "overview";
  }

  function triggerView(item) {
    var btn = item.selector
      ? document.querySelector(item.selector)
      : document.querySelector('button[data-view="' + item.view + '"]');
    if (btn) btn.click();
  }

  function openNotifications() {
    var toggle = document.querySelector('#arNotificationsBtn, [data-open-notifications], button[aria-controls="arNotificationsPanel"]');
    var panel = document.getElementById("arNotificationsPanel");
    if (toggle) toggle.click();
    else if (panel) panel.hidden = false;
  }

  function countText(el) {
    if (!el) return "—";
    var t = String(el.textContent || "").trim();
    return t || "—";
  }

  function countCards(gridId) {
    var g = document.getElementById(gridId);
    if (!g) return "—";
    var n = g.querySelectorAll(":scope > .card, :scope > .ar-v2-card, :scope > article").length;
    return n > 0 ? String(n) : "—";
  }

  function buildStatsForGroup(groupId) {
    if (groupId === "feed") {
      return [
        ["Total finds", countText(document.getElementById("statTotal"))],
        ["Saved", countText(document.getElementById("statSaved"))],
        ["Discover shown", countCards("recentGrid")],
        ["Board matches", countCards("matchesGrid")]
      ];
    }
    if (groupId === "radar") {
      var mCount = document.getElementById("marketCount");
      return [
        ["Search links", mCount ? countText(mCount) : "—"],
        ["Bag edit", document.getElementById("theBagEdit") || document.querySelector(".ar-bag-carousel") ? "Live" : "Active"],
        ["Auction Radar", "Open"],
        ["Collection", "Active"]
      ];
    }
    if (groupId === "local") {
      return [
        ["Events shown", countCards("salesGrid")],
        ["Area", "Frederick, MD"],
        ["Map view", "map.html"]
      ];
    }
    if (groupId === "closet") {
      return [
        ["Saved items", countCards("savedGrid")],
        ["Saved badge", countText(document.getElementById("statSaved"))],
        ["Fit Passport", document.getElementById("passport") ? "Ready" : "—"]
      ];
    }
    return [
      ["Pinterest refs", document.getElementById("refs") ? "Active" : "—"],
      ["Alerts drawer", document.getElementById("arNotificationsPanel") ? "Ready" : "—"],
      ["Phase 3 slots", "2 wired"]
    ];
  }

  function buildRadarCard(collectionSection) {
    if (!collectionSection || collectionSection.querySelector("#pbRadarStrip")) return;
    var wrap = document.createElement("div");
    wrap.className = "pb-tools-grid";
    wrap.id = "pbRadarStrip";
    wrap.innerHTML =
      '<div class="pb-tool-card">' +
      '<span class="pb-badge">RADAR MODULE</span>' +
      '<h3>Auction Radar</h3>' +
      '<p>Open the dedicated estate, auction, and local intelligence view directly from Radar.</p>' +
      '<a class="pb-link-btn" href="auction-radar/">Open Auction Radar &rarr;</a>' +
      '</div>';
    collectionSection.insertBefore(wrap, collectionSection.firstChild);
  }

  function buildToolsHeader(refsSection) {
    if (!refsSection || refsSection.querySelector(".pb-tools-grid")) return;
    var wrap = document.createElement("div");
    wrap.className = "pb-tools-grid";
    wrap.innerHTML =
      '<div class="pb-tool-card">' +
      '<span class="pb-badge">ACTIVE</span>' +
      '<h3>Pinterest Refs &amp; Comparison</h3>' +
      '<p>Side-by-side RSS and local reference pin matching lives below. Use Compare on any listing card to inspect attributes.</p>' +
      '</div>' +
      '<div class="pb-tool-card">' +
      '<span class="pb-badge">PLANNED · PHASE 3</span>' +
      '<h3>Notion RSS Feed</h3>' +
      '<p>Reserved slot for the upcoming Notion RSS sync feed. Discord remains intentionally unimplemented until last.</p>' +
      '</div>' +
      '<div class="pb-tool-card" id="pbSlotSourceIntel" data-phase3="source-intelligence">' +
      '<span class="pb-badge">PHASE 3</span>' +
      '<h3>Source Intelligence Dashboard</h3>' +
      '<p>Source health, yield, duplicate rates, and dead-feed tracking integration point.</p>' +
      '</div>';
    refsSection.insertBefore(wrap, refsSection.firstChild);
    var notifBtn = wrap.querySelector("#pbOpenNotifs");
    if (notifBtn) notifBtn.addEventListener("click", openNotifications);
  }

  function buildClosetSlot(savedSection) {
    if (!savedSection || savedSection.querySelector("#pbSlotWorkbench")) return;
    var wrap = document.createElement("div");
    wrap.className = "pb-tool-card";
    wrap.id = "pbSlotWorkbench";
    wrap.setAttribute("data-phase3", "collectors-workbench");
    wrap.style.marginTop = "18px";
    wrap.innerHTML =
      '<span class="pb-badge">PHASE 3</span>' +
      '<h3>Collector&#39;s Workbench</h3>' +
      '<p>Unified watchlists, price targets, authenticity notes, side-by-side comparisons, and purchase tracking.</p>';
    savedSection.appendChild(wrap);
  }

  function init() {
    var sidebar = document.querySelector("aside.sidebar");
    var main = document.querySelector("main");
    if (!sidebar || !main || document.getElementById("pbNav")) return;

    /* Move all existing nav elements cleanly into a quiet, unclipped footer strip (preserves all listeners & Playwright selectors) */
    var legacyNavs = [].slice.call(sidebar.querySelectorAll("nav.nav"));
    var footerStrip = document.createElement("div");
    footerStrip.id = "pbFooterStrip";
    footerStrip.className = "pb-footer-strip";
    var label = document.createElement("span");
    label.className = "pb-footer-strip-label";
    label.textContent = "All views:";
    footerStrip.appendChild(label);
    legacyNavs.forEach(function (n) {
      n.classList.remove("pb-legacy-nav-hidden");
      footerStrip.appendChild(n);
    });
    var footer = main.querySelector("footer.footer");
    if (footer) main.insertBefore(footerStrip, footer);
    else main.appendChild(footerStrip);

    /* Populate the sleek sticky dark espresso top bar */
    var brand = document.createElement("div");
    brand.className = "pb-brand";
    brand.innerHTML = '<span class="pb-brand-dot" aria-hidden="true"></span>Attic Radar';

    var pbNav = document.createElement("nav");
    pbNav.id = "pbNav";
    pbNav.className = "pb-nav";
    pbNav.setAttribute("aria-label", "Plan B navigation");
    GROUPS.forEach(function (g) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "pb-tab";
      b.dataset.pbGroup = g.id;
      b.textContent = g.label;
      b.addEventListener("click", function () { triggerView(g.items[0]); });
      pbNav.appendChild(b);
    });

    var actions = document.createElement("div");
    actions.className = "pb-bar-actions";
    var bell = document.createElement("button");
    bell.type = "button";
    bell.className = "pb-bell-btn";
    bell.textContent = "Alerts";
    bell.addEventListener("click", openNotifications);
    actions.appendChild(bell);

    sidebar.insertBefore(actions, sidebar.firstChild);
    sidebar.insertBefore(pbNav, sidebar.firstChild);
    sidebar.insertBefore(brand, sidebar.firstChild);

    /* Stat strip + contextual sub-pill bar inside <main> */
    var statStrip = document.createElement("div");
    statStrip.id = "pbStatStrip";
    statStrip.className = "pb-stat-strip";

    var subnav = document.createElement("div");
    subnav.id = "pbSubnav";
    subnav.className = "pb-subnav";
    subnav.setAttribute("role", "tablist");
    subnav.setAttribute("aria-label", "Section views");

    var firstView = main.querySelector("section.view");
    if (firstView) {
      main.insertBefore(statStrip, firstView);
      main.insertBefore(subnav, firstView);
    }

    buildRadarCard(document.getElementById("collection"));
    buildToolsHeader(document.getElementById("refs"));
    buildClosetSlot(document.getElementById("saved"));

    function syncUI() {
      var activeId = currentActiveView();
      var group = viewToGroup(activeId);

      pbNav.querySelectorAll(".pb-tab").forEach(function (b) {
        b.classList.toggle("active", b.dataset.pbGroup === group.id);
      });

      var stats = buildStatsForGroup(group.id);
      statStrip.innerHTML = stats.map(function (s) {
        return '<div class="pb-stat-tile"><span class="pb-stat-label">' + s[0] + '</span><span class="pb-stat-val">' + s[1] + '</span></div>';
      }).join("");

      if (group.items.length > 1) {
        subnav.hidden = false;
        subnav.innerHTML = "";
        group.items.forEach(function (item) {
          var p = document.createElement("button");
          p.type = "button";
          p.className = "pb-pill" + (item.view === activeId ? " active" : "");
          p.setAttribute("role", "tab");
          p.setAttribute("aria-selected", item.view === activeId ? "true" : "false");
          p.textContent = item.label;
          p.addEventListener("click", function () { triggerView(item); });
          subnav.appendChild(p);
        });
      } else {
        subnav.hidden = true;
      }

      ["recentGrid", "allGrid", "matchesGrid"].forEach(function (gid) {
        var g = document.getElementById(gid);
        if (!g) return;
        var moreBtn = g.querySelector(":scope > button[data-more]");
        if (moreBtn && g.lastElementChild !== moreBtn) g.appendChild(moreBtn);
      });
    }

    document.addEventListener("click", function (e) {
      if (e.target.closest("button[data-view], #arPassportNav")) {
        setTimeout(syncUI, 0);
      }
    });

    new MutationObserver(function () {
      syncUI();
    }).observe(main, { attributes: true, attributeFilter: ["class"], subtree: true });

    syncUI();
    setTimeout(syncUI, 800);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();

/* Plan B pages: visual tiles that show one part of the site at a time. Nothing is removed or moved between views.
   Add ?layout=previous to the address to switch this off (?layout=new turns it back on). */
(function () {
  "use strict";
  try {
    var want = new URLSearchParams(location.search).get("layout");
    if (want) localStorage.setItem("ar-layout", want);
    if (localStorage.getItem("ar-layout") === "previous") return;
  } catch (_) {}
  var PAGES = {
    feed: [["📰", "Discover", "overview"], ["📌", "Board matches", "matches"]],
    radar: [["👜", "Bags & Shoes", "collection", "#arVintageBagRadar"], ["🛍️", "Shop all", "finds"],
      ["🎯", "Hunt Studio", "collection", "#arHuntStudio"],
      ["🔎", "Saved hunts", "collection", ".market-tools,#marketTopics,#marketCount,#marketplaceLinks,#marketQuickResults,#huntPlaces,.search-config-panel"]],
    local: [["📅", "Events", "sales"], ["🗺️", "Map", "sales", "#pbMap"]],
    closet: [["♥", "Saved", "saved"], ["📏", "Fit & Closet", "passport"]],
    tools: [["🖼️", "Pinterest refs", "refs"], ["📡", "Source health", "collection", "#sourceList,#sourceIntelligenceDashboard,#researchList"],
      ["🧰", "Workbench & import", "collection", "#collectorWorkbench,#manualListingForm"]]
  };
  var current = null, photos = [], main, bar;
  function $(s) { return document.querySelector(s); }
  function groupOf(view) {
    for (var g in PAGES) if (PAGES[g].some(function (p) { return p[2] === view; })) return g;
    return view === "finds" ? "radar" : "feed";
  }
  function clear() { document.querySelectorAll(".pb-off").forEach(function (e) { e.classList.remove("pb-off"); }); }
  /* Show only the wanted blocks inside the view: hide everything that neither is nor contains one. */
  function focus(view, selector) {
    clear();
    var root = document.getElementById(view);
    if (!root || !selector) { var map = $("#pbMap"); if (map) map.classList.add("pb-off"); return; }
    var targets = [].slice.call(root.querySelectorAll(selector)).map(function (el) {
      var section = el.closest("section.panel:not(.market-panel), section.capability-panel");
      return section && root.contains(section) ? section : el;
    });
    if (!targets.length) return;
    (function walk(node) {
      [].forEach.call(node.children, function (child) {
        if (targets.indexOf(child) > -1) return;
        if (targets.some(function (t) { return child.contains(t); })) walk(child);
        else child.classList.add("pb-off");
      });
    })(root);
  }
  function open(page) {
    current = page;
    var nav = page[2] === "passport" ? $("#arPassportNav") : $('button[data-view="' + page[2] + '"]');
    if (nav) nav.click();
    if (page[3] === "#pbMap" && !$("#pbMap")) {
      var frame = document.createElement("iframe");
      frame.id = "pbMap"; frame.src = "map.html"; frame.title = "Local sale map";
      frame.addEventListener("load", function () { try { frame.contentDocument.querySelectorAll('a[href*="index.html"],a[href="./"]').forEach(function (a) { a.target = "_top"; }); } catch (_) {} });
      $("#sales").appendChild(frame);
    }
    setTimeout(draw, 0);
  }
  function draw() {
    var active = $("main section.view.active");
    if (!active) return;
    if (current && current[2] !== active.id) current = null; /* reached by an older link: show the whole view */
    var group = current ? Object.keys(PAGES).filter(function (g) { return PAGES[g].indexOf(current) > -1; })[0] : groupOf(active.id);
    document.querySelectorAll("#pbNav .pb-tab").forEach(function (b) { b.classList.toggle("active", b.dataset.pbGroup === group); });
    focus(active.id, current && current[3]);
    if (bar.dataset.group !== group || bar.dataset.count !== String(photos.length)) {
      bar.dataset.group = group; bar.dataset.count = String(photos.length); bar.innerHTML = "";
      PAGES[group].forEach(function (page, i) {
        var tile = document.createElement("button"), strip = "";
        tile.type = "button"; tile.className = "pb-tile";
        for (var n = 0; n < 3 && photos.length; n++) strip += '<img alt="" loading="lazy" src="' + photos[(i * 3 + n + Object.keys(PAGES).indexOf(group) * 11) % photos.length] + '">';
        tile.innerHTML = '<span class="pb-strip">' + strip + '</span><span class="pb-name">' + page[0] + " " + page[1] + "</span>";
        tile.querySelectorAll("img").forEach(function (img) { img.onerror = function () { img.remove(); }; });
        tile.addEventListener("click", function () { open(page); });
        bar.appendChild(tile);
      });
    }
    [].forEach.call(bar.children, function (tile, i) { tile.setAttribute("aria-pressed", String(current ? PAGES[group][i] === current : PAGES[group][i][2] === active.id && !PAGES[group][i][3])); });
  }
  function start() {
    main = $("main"); var subnav = $("#pbSubnav");
    if (!main || !subnav) return;
    document.body.classList.add("pb-pages");
    bar = document.createElement("div"); bar.id = "pbTiles"; subnav.parentNode.insertBefore(bar, subnav);
    /* Top tabs open the first tile of their group. */
    $("#pbNav").addEventListener("click", function (e) {
      var tab = e.target.closest(".pb-tab");
      if (tab) { e.stopImmediatePropagation(); open(PAGES[tab.dataset.pbGroup][0]); }
    }, true);
    var passport = $("#passport"), footer = main.querySelector("footer.footer"), fab = $("#arPmFab"), header = $("header.topbar");
    if (passport && footer) main.insertBefore(passport, $("#pbFooterStrip") || footer);
    if (fab && header) header.appendChild(fab);
    var wait;
    new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(draw, 80); }).observe(main, {childList: true, subtree: true, attributes: true, attributeFilter: ["class"]});
    fetch("data/listings.json").then(function (r) { return r.json(); }).then(function (d) {
      photos = (d.listings || []).map(function (x) { return x.image; }).filter(function (u) { return /^https:\/\/[^"<>\s]+$/.test(u || ""); }).slice(0, 60);
      draw();
    }).catch(function () {});
    draw();
  }
  function ready() { setTimeout(start, 0); }
  if (document.readyState === "complete") ready(); else window.addEventListener("load", ready);
})();
