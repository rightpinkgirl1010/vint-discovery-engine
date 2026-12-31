/* Unified Vision Navigation: 5 primary top-bar destinations + 3 collapsible secondary groups. Zero deletions. */
(function () {
  "use strict";

  var GROUPS = [
    {
      id: "discover",
      label: "Discover",
      items: [{ view: "overview", label: "Discover" }]
    },
    {
      id: "shop",
      label: "Shop",
      items: [{ view: "finds", label: "All finds" }]
    },
    {
      id: "matches",
      label: "Pinterest Matches",
      items: [
        { view: "matches", label: "Board matches" },
        { view: "refs", label: "Pinterest photos & Compare" }
      ]
    },
    {
      id: "saved",
      label: "Saved",
      items: [
        { view: "saved", label: "Saved finds" },
        { view: "passport", label: "Fit Passport & Closet", selector: "#arPassportNav" }
      ]
    },
    {
      id: "local",
      label: "Local",
      items: [{ view: "sales", label: "Local sales & Map" }]
    }
  ];

  var BOARDS = [
    ["outfits", "Outfits"],
    ["bags", "Bags Baby"],
    ["shoes", "Twinkle Toes"],
    ["tops", "On Top"],
    ["bottoms", "Bottom Bitches"],
    ["wrightcountryque", "WrightCountryQue"]
  ];

  function viewToGroup(viewId) {
    if (viewId === "collection") return null;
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

  function triggerView(view) {
    var btn = document.querySelector('button[data-view="' + view + '"]');
    if (btn) btn.click();
  }

  function triggerSelector(sel) {
    var el = document.querySelector(sel);
    if (el) el.click();
  }

  function triggerBoard(board) {
    var btn = document.querySelector('button[data-board="' + board + '"]');
    if (btn) btn.click();
    else triggerView("matches");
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

  function buildStatsForView(viewId) {
    if (viewId === "overview") {
      return [
        ["Total finds", countText(document.getElementById("statTotal"))],
        ["Saved", countText(document.getElementById("statSaved"))],
        ["Fresh shown", countCards("recentGrid")],
        ["Local sales", countCards("salesGrid")]
      ];
    }
    if (viewId === "finds") {
      return [
        ["All finds", countText(document.getElementById("statTotal"))],
        ["Shown", countCards("allGrid")],
        ["Saved", countText(document.getElementById("statSaved"))]
      ];
    }
    if (viewId === "matches" || viewId === "refs") {
      return [
        ["Board matches", countCards("matchesGrid")],
        ["Pinterest refs", document.getElementById("refs") ? "Active" : "—"],
        ["Workflow", "Ready"]
      ];
    }
    if (viewId === "saved" || viewId === "passport") {
      return [
        ["Saved items", countCards("savedGrid")],
        ["Saved badge", countText(document.getElementById("statSaved"))],
        ["Fit Passport", document.getElementById("passport") ? "Ready" : "—"]
      ];
    }
    if (viewId === "sales") {
      return [
        ["Events shown", countCards("salesGrid")],
        ["Area", "Frederick, MD"],
        ["Map view", "map.html"]
      ];
    }
    return [
      ["Marketplace", countText(document.getElementById("marketCount"))],
      ["Source Intel", document.getElementById("sourceIntelligenceDashboard") ? "Live" : "Slot"],
      ["Auction Radar", "Open"]
    ];
  }

  /* Carry PR #261's best pattern: move Pinterest matching progress out of #overview into #matches. */
  function relocatePinterestProgress() {
    var panel = document.querySelector("#overview .pinterest-progress-panel");
    var matches = document.getElementById("matches");
    if (!panel || !matches) return;
    var boardTabs = matches.querySelector("#boardTabs");
    var notice = matches.querySelector(".notice");
    if (notice && /Actual image-to-image Pinterest matching will be shown separately/i.test(notice.textContent || "")) {
      notice.textContent = "Confirmed photo matches are shown here when available.";
    }
    if (boardTabs && boardTabs.parentNode === matches) matches.insertBefore(panel, boardTabs);
    else if (notice && notice.nextSibling) matches.insertBefore(panel, notice.nextSibling);
    else matches.insertBefore(panel, matches.firstChild);
  }

  function buildSecondaryBar() {
    var bar = document.createElement("div");
    bar.id = "uvSecondaryBar";
    bar.className = "uv-secondary-bar";
    bar.setAttribute("aria-label", "Secondary workspace tools");

    /* Group 1: Style Library */
    var styleG = document.createElement("details");
    styleG.className = "uv-group";
    styleG.innerHTML =
      '<summary>Style Library <span class="uv-count">6 boards</span></summary>' +
      '<div class="uv-menu">' +
      '<button type="button" class="uv-item" data-uv-view="refs">Pinterest reference photos</button>' +
      '<div class="uv-sep">Your boards</div>' +
      BOARDS.map(function (b) {
        return '<button type="button" class="uv-item" data-uv-board="' + b[0] + '">' + b[1] + '</button>';
      }).join("") +
      '<div class="uv-sep">Research</div>' +
      '<button type="button" class="uv-item" data-uv-jump="collection:#researchList">Research &amp; inspiration articles</button>' +
      '</div>';

    /* Group 2: Hunting */
    var huntG = document.createElement("details");
    huntG.className = "uv-group";
    huntG.innerHTML =
      '<summary>Hunting</summary>' +
      '<div class="uv-menu">' +
      '<button type="button" class="uv-item" data-uv-view="collection">Marketplace Radar</button>' +
      '<a class="uv-item" href="auction-radar/">Auction Radar &rarr;</a>' +
      '<button type="button" class="uv-item" data-uv-jump="collection:#marketQuickQuery">Search shortcuts</button>' +
      '<button type="button" class="uv-item" data-uv-jump="finds:#manualListingForm">Manual listing import</button>' +
      '</div>';

    /* Group 3: Operations */
    var opsG = document.createElement("details");
    opsG.className = "uv-group";
    opsG.innerHTML =
      '<summary>Operations</summary>' +
      '<div class="uv-menu">' +
      '<button type="button" class="uv-item" data-uv-jump="collection:#sourceIntelligenceDashboard">Source Intelligence Dashboard</button>' +
      '<button type="button" class="uv-item" data-uv-jump="collection:#collectorWorkbench">Collector&#39;s Workbench</button>' +
      '<button type="button" class="uv-item" data-uv-jump="matches:.pinterest-progress-panel">Matching workflow status</button>' +
      '<button type="button" class="uv-item" data-uv-click="#refreshBtn">Refresh live inventory</button>' +
      '</div>';

    bar.appendChild(styleG);
    bar.appendChild(huntG);
    bar.appendChild(opsG);

    function closeAll(except) {
      bar.querySelectorAll("details.uv-group[open]").forEach(function (d) {
        if (d !== except) d.removeAttribute("open");
      });
    }

    bar.addEventListener("click", function (e) {
      var item = e.target.closest(".uv-item");
      if (!item) {
        var sum = e.target.closest("summary");
        if (sum) closeAll(sum.parentElement);
        return;
      }
      var v = item.getAttribute("data-uv-view");
      var b = item.getAttribute("data-uv-board");
      var jump = item.getAttribute("data-uv-jump");
      var clickSel = item.getAttribute("data-uv-click");
      closeAll(null);
      if (v) triggerView(v);
      if (b) triggerBoard(b);
      if (clickSel) triggerSelector(clickSel);
      if (jump) {
        var parts = jump.split(":");
        triggerView(parts[0]);
        setTimeout(function () {
          var target = document.querySelector(parts[1]);
          if (!target && parts[1] === "#collectorWorkbench") {
            triggerView("saved");
            target = document.getElementById("saved");
          }
          if (target && target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 60);
      }
    });

    document.addEventListener("click", function (e) {
      if (!bar.contains(e.target)) closeAll(null);
    });

    return bar;
  }

  function buildRadarCard(collectionSection) {
    if (!collectionSection || collectionSection.querySelector("#pbRadarStrip")) return;
    var wrap = document.createElement("div");
    wrap.className = "pb-tools-grid";
    wrap.id = "pbRadarStrip";
    wrap.innerHTML =
      '<div class="pb-tool-card">' +
      '<span class="pb-badge">HUNTING</span>' +
      '<h3>Auction Radar</h3>' +
      '<p>Open the dedicated estate, auction, and local intelligence view.</p>' +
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
      '<span class="pb-badge">OPERATIONS</span>' +
      '<h3>Source Intelligence Dashboard</h3>' +
      '<p>Open the live source health, yield, duplicate-rate, and dead-feed dashboard.</p>' +
      '<button type="button" class="pb-link-btn" data-pb-jump="collection:#sourceIntelligenceDashboard">Open Source Intelligence &rarr;</button>' +
      '</div>';
    var srcBtn = wrap.querySelector('[data-pb-jump="collection:#sourceIntelligenceDashboard"]');
    if (srcBtn) {
      srcBtn.addEventListener("click", function () {
        triggerView("collection");
        setTimeout(function () {
          var target = document.getElementById("sourceIntelligenceDashboard");
          if (target && target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 60);
      });
    }
    refsSection.insertBefore(wrap, refsSection.firstChild);
  }

  function buildClosetSlot(savedSection) {
    if (!savedSection || savedSection.querySelector("#pbSlotWorkbench")) return;
    var wrap = document.createElement("div");
    wrap.className = "pb-tool-card";
    wrap.id = "pbSlotWorkbench";
    wrap.setAttribute("data-phase3", "collectors-workbench");
    wrap.style.marginTop = "18px";
    wrap.innerHTML =
      '<span class="pb-badge">SAVED HUB</span>' +
      '<h3>Collector&#39;s Workbench</h3>' +
      '<p>Open the live watchlists, price targets, authenticity notes, and purchase tracker.</p>' +
      '<button type="button" class="pb-link-btn" data-pb-jump="collection:#collectorWorkbench">Open Collector&#39;s Workbench &rarr;</button>';
    var wbBtn = wrap.querySelector('[data-pb-jump="collection:#collectorWorkbench"]');
    if (wbBtn) {
      wbBtn.addEventListener("click", function () {
        if (document.getElementById("collectorWorkbench")) {
          triggerView("collection");
          setTimeout(function () {
            var target = document.getElementById("collectorWorkbench");
            if (target && target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
          }, 60);
        } else {
          var fallback = document.getElementById("saved");
          if (fallback && fallback.scrollIntoView) fallback.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    }
    savedSection.appendChild(wrap);
  }

  function init() {
    var sidebar = document.querySelector("aside.sidebar");
    var main = document.querySelector("main");
    if (!sidebar || !main || document.getElementById("pbNav")) return;

    var legacyMoved = false;
    function relocateLegacyNavs() {
      if (legacyMoved) return;
      var legacyNavs = [].slice.call(sidebar.querySelectorAll("nav.nav"));
      if (!legacyNavs.length) {
        legacyMoved = true;
        return;
      }
      var footerStrip = document.getElementById("pbFooterStrip");
      if (!footerStrip) {
        footerStrip = document.createElement("div");
        footerStrip.id = "pbFooterStrip";
        footerStrip.className = "pb-footer-strip";
        var label = document.createElement("span");
        label.className = "pb-footer-strip-label";
        label.textContent = "All views:";
        footerStrip.appendChild(label);
        var footer = main.querySelector("footer.footer");
        if (footer) main.insertBefore(footerStrip, footer);
        else main.appendChild(footerStrip);
      }
      legacyNavs.forEach(function (n) {
        n.classList.remove("pb-legacy-nav-hidden");
        footerStrip.appendChild(n);
      });
      legacyMoved = true;
    }

    function waitForPassportAndRelocate() {
      if (document.getElementById("arPassportNav") && document.getElementById("passport")) {
        relocateLegacyNavs();
        return;
      }
      var elapsed = 0;
      var pollTimer = setInterval(function () {
        elapsed += 50;
        if ((document.getElementById("arPassportNav") && document.getElementById("passport")) || elapsed >= 1500) {
          clearInterval(pollTimer);
          relocateLegacyNavs();
        }
      }, 50);
    }

    /* Sleek sticky dark espresso top bar with 5 primary destinations */
    var brand = document.createElement("div");
    brand.className = "pb-brand";
    brand.innerHTML = '<span class="pb-brand-dot" aria-hidden="true"></span>Attic Radar';

    var pbNav = document.createElement("nav");
    pbNav.id = "pbNav";
    pbNav.className = "pb-nav";
    pbNav.setAttribute("aria-label", "Primary navigation");
    GROUPS.forEach(function (g) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "pb-tab";
      b.dataset.pbGroup = g.id;
      b.textContent = g.label;
      b.addEventListener("click", function () { triggerView(g.items[0].view); });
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

    /* Wait for passport.js before relocating nav.nav out of <aside> while #pbNav stays inside <aside> */
    waitForPassportAndRelocate();

    /* Secondary 3-group collapsible bar + live stat strip + contextual sub-pills */
    var secondaryBar = buildSecondaryBar();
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
      main.insertBefore(secondaryBar, firstView);
      main.insertBefore(statStrip, firstView);
      main.insertBefore(subnav, firstView);
    }

    relocatePinterestProgress();
    buildRadarCard(document.getElementById("collection"));
    buildToolsHeader(document.getElementById("refs"));
    buildClosetSlot(document.getElementById("saved"));

    var lastStatHtml = "";
    var pinRaf = 0;

    function pinMoreButtons() {
      pinRaf = 0;
      ["recentGrid", "allGrid", "matchesGrid"].forEach(function (gid) {
        var g = document.getElementById(gid);
        if (!g) return;
        var moreBtn = g.querySelector(":scope > button[data-more]");
        if (moreBtn && g.lastElementChild !== moreBtn) g.appendChild(moreBtn);
      });
    }

    function schedulePinMoreButtons() {
      if (pinRaf) return;
      pinRaf = window.requestAnimationFrame(pinMoreButtons);
    }

    function syncUI() {
      var activeId = currentActiveView();
      var group = viewToGroup(activeId);

      pbNav.querySelectorAll(".pb-tab").forEach(function (b) {
        b.classList.toggle("active", Boolean(group && b.dataset.pbGroup === group.id));
      });

      var stats = buildStatsForView(activeId);
      var statHtml = stats.map(function (s) {
        return '<div class="pb-stat-tile"><span class="pb-stat-label">' + s[0] + '</span><span class="pb-stat-val">' + s[1] + '</span></div>';
      }).join("");
      if (statHtml !== lastStatHtml) {
        statStrip.innerHTML = statHtml;
        lastStatHtml = statHtml;
      }

      if (group && group.items.length > 1) {
        subnav.hidden = false;
        subnav.innerHTML = "";
        group.items.forEach(function (item) {
          var p = document.createElement("button");
          p.type = "button";
          p.className = "pb-pill" + (item.view === activeId ? " active" : "");
          p.setAttribute("role", "tab");
          p.setAttribute("aria-selected", item.view === activeId ? "true" : "false");
          p.textContent = item.label;
          p.addEventListener("click", function () {
            if (item.selector) triggerSelector(item.selector);
            else triggerView(item.view);
          });
          subnav.appendChild(p);
        });
      } else {
        subnav.hidden = true;
      }

      schedulePinMoreButtons();
    }

    document.addEventListener("click", function (e) {
      if (e.target.closest("button[data-view], button[data-board], #arPassportNav")) {
        setTimeout(syncUI, 0);
      }
    });

    new MutationObserver(function (mutations) {
      if (mutations.some(function (m) { return m.target && m.target.matches && m.target.matches("section.view"); })) {
        syncUI();
      }
    }).observe(main, { attributes: true, attributeFilter: ["class"], subtree: true });

    syncUI();
    setTimeout(syncUI, 800);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
