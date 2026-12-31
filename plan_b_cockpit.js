/* Plan B: Minimal Sniper Cockpit — non-destructive 5-tab organizer preserving all IDs, hooks & listeners. */
(function () {
  "use strict";

  var GROUPS = [
    {
      id: "feed",
      label: "Feed",
      meta: "Discover · Matches · All",
      items: [
        { view: "overview", label: "Discover" },
        { view: "matches", label: "Board matches" },
        { view: "finds", label: "Shop all" }
      ]
    },
    {
      id: "radar",
      label: "Radar",
      meta: "Bags · Shoes · Hunt",
      items: [
        { view: "collection", label: "The Bag Edit & Radar" }
      ]
    },
    {
      id: "local",
      label: "Local",
      meta: "Sales & Map",
      items: [
        { view: "sales", label: "Local sales & Map" }
      ]
    },
    {
      id: "closet",
      label: "Closet",
      meta: "Saved · Passport",
      items: [
        { view: "saved", label: "Saved finds" },
        { view: "passport", label: "Fit Passport & Closet", selector: "#arPassportNav" }
      ]
    },
    {
      id: "tools",
      label: "Tools",
      meta: "Refs · Status · RSS",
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
      : document.querySelector('aside nav button[data-view="' + item.view + '"]');
    if (btn) btn.click();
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
      '<span class="pb-badge">NOTIFICATIONS</span>' +
      '<h3>Alerts &amp; Collector Status</h3>' +
      '<p>Review new 80%+ matches, local sales, and collector health with wrapped, non-clipped drawer tabs.</p>' +
      '<button type="button" class="details-btn" id="pbOpenNotifs">Open notifications</button>' +
      '</div>' +
      '<div class="pb-tool-card">' +
      '<span class="pb-badge">PLANNED · PHASE 3</span>' +
      '<h3>Notion RSS Feed</h3>' +
      '<p>Reserved slot for the upcoming Notion RSS sync feed. Discord notifications remain intentionally unimplemented until last.</p>' +
      '</div>' +
'<div class="pb-tool-card" id="pbSlotSourceIntel" data-phase3="source-intelligence">' +
'<span class="pb-badge">PLANNED · PHASE 3</span>' +
'<h3>Source Intelligence Dashboard</h3>' +
'<p>Reserved integration slot for source health, yield, duplicate rates, and dead-feed tracking.</p>' +
'</div>';
    refsSection.insertBefore(wrap, refsSection.firstChild);
    var notifBtn = wrap.querySelector("#pbOpenNotifs");
    if (notifBtn) {
      notifBtn.addEventListener("click", function () {
        var toggle = document.querySelector('#arNotificationsBtn, [data-open-notifications], button[aria-controls="arNotificationsPanel"]');
        var panel = document.getElementById("arNotificationsPanel");
        if (toggle) toggle.click();
        else if (panel) panel.hidden = false;
      });
    }
  }

function buildClosetSlot(savedSection) {
if (!savedSection || savedSection.querySelector("#pbSlotWorkbench")) return;
var wrap = document.createElement("div");
wrap.className = "pb-tool-card";
wrap.id = "pbSlotWorkbench";
wrap.setAttribute("data-phase3", "collectors-workbench");
wrap.style.marginTop = "18px";
wrap.innerHTML =
'<span class="pb-badge">PLANNED · PHASE 3</span>' +
'<h3>Collector&#39;s Workbench</h3>' +
'<p>Reserved integration slot for unified watchlists, price targets, authenticity notes, side-by-side comparisons, and purchase tracking.</p>';
savedSection.appendChild(wrap);
}

  function init() {
    var sidebar = document.querySelector("aside.sidebar");
    var legacyNav = sidebar && sidebar.querySelector("nav.nav");
    var main = document.querySelector("main");
    if (!sidebar || !legacyNav || !main || document.getElementById("pbNav")) return;

    /* Preserve original nav buttons in DOM for automated tests & existing listeners */
    legacyNav.classList.add("pb-legacy-nav-hidden");

    var pbNav = document.createElement("nav");
    pbNav.id = "pbNav";
    pbNav.className = "pb-nav";
    pbNav.setAttribute("aria-label", "Plan B navigation");

    GROUPS.forEach(function (g) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "pb-tab";
      b.dataset.pbGroup = g.id;
      b.innerHTML = '<span>' + g.label + '</span><span class="pb-tab-meta">' + g.meta + '</span>';
      b.addEventListener("click", function () {
        triggerView(g.items[0]);
      });
      pbNav.appendChild(b);
    });
    sidebar.insertBefore(pbNav, legacyNav);

    var subnav = document.createElement("div");
    subnav.id = "pbSubnav";
    subnav.className = "pb-subnav";
    subnav.setAttribute("role", "tablist");
    subnav.setAttribute("aria-label", "Section views");
    var topTarget = main.querySelector("section.view");
    if (topTarget) main.insertBefore(subnav, topTarget);

    buildToolsHeader(document.getElementById("refs"));
  buildClosetSlot(document.getElementById("saved"));

    function syncUI() {
      var activeId = currentActiveView();
      var group = viewToGroup(activeId);

      pbNav.querySelectorAll(".pb-tab").forEach(function (b) {
        b.classList.toggle("active", b.dataset.pbGroup === group.id);
      });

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
          p.addEventListener("click", function () {
            triggerView(item);
          });
          subnav.appendChild(p);
        });
      } else {
        subnav.hidden = true;
      }

      /* Ensure Show more remains pinned at the end of sorted grids */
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
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
