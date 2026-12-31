/* Public classified search and latest-snapshot refresh for the Frederick sale map. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
  const publishers = [
    "fredericknewspost.com",
    "classifieds.gannettclassifieds.com/marketplace/hag",
    "carrollcountytimes.com",
    "hocomo.com",
    "thecatoctinbanner.com"
  ];

  function render(data) {
    const sources = Array.isArray(data.classified_publishers) ? data.classified_publishers : [];
    const leads = Array.isArray(data.classified_leads) ? data.classified_leads : [];
    const sourceHost = (url) => {
      try { return new URL(url).hostname; } catch (_) { return ""; }
    };
    $("classifiedSearchSources").innerHTML = sources.length ? sources.map((source) => {
      const rounds = Array.isArray(source.search_rounds) ? source.search_rounds : [];
      const pollState = source.poll_status === "ok" ? "Public page checked" :
        source.poll_status === "ok_no_matching_ads" ? "Page checked · no matching ads" :
        source.poll_status === "blocked_or_unavailable" ? "Automated page check unavailable" : "Search links ready";
      return '<article class="source"><strong>' + esc(source.name) + '</strong>' +
        '<p>' + esc(source.coverage || "") + '</p><p class="status">' + esc(pollState) +
        (source.lead_count ? " · " + Number(source.lead_count) + " leads" : "") + '</p>' +
        '<a href="' + esc(source.url) + '" target="_blank" rel="noopener noreferrer">Open publisher ↗</a>' +
        (source.archive_url ? '<p><a href="' + esc(source.archive_url) + '" target="_blank" rel="noopener noreferrer">' + esc(source.archive_label || "Open newspaper archives") + ' ↗</a></p>' : '') +
        '<div style="margin-top:8px">' + rounds.map((round) =>
          '<div style="margin:5px 0"><a href="' + esc(round.url) +
          '" target="_blank" rel="noopener noreferrer">' + esc(round.label) + ' ↗</a></div>'
        ).join("") + '</div></article>';
    }).join("") : '<article class="source"><strong>No publisher search links</strong><p>The next collector run will populate them.</p></article>';

    $("classifiedLeadCount").textContent = leads.length + (leads.length === 1 ? " lead" : " leads");
    $("classifiedLeadResults").innerHTML = leads.length ? leads.slice(0, 250).map((lead) =>
      '<article class="source"><strong>' + esc(lead.title || "Classified lead") + '</strong>' +
      '<p>' + esc(lead.description || "") + '</p><p class="status">' +
      esc(lead.category || "Classified") + ' · ' + esc(lead.source || "Local publisher") +
      ' · Checked ' + esc((lead.observed_at || "").slice(0, 10) || "date unavailable") +
      '</p><a href="' + esc(lead.url || lead.source_url || "#") +
      '" target="_blank" rel="noopener noreferrer">Open original classified page ↗</a></article>'
    ).join("") : '<article class="source"><strong>No automatically collected classified ads yet</strong>' +
      '<p>Publisher search links above are still available. Some sites restrict automated access or do not expose stable public feeds.</p></article>';

    const status = data.classified_status || {};
    const checked = status.checked || data.updated || "";
    const time = checked ? new Date(checked).toLocaleString() : "not supplied";
    $("classifiedPollStatus").textContent =
      "Latest source snapshot: " + time + ". " + (status.message || "Search links and public leads loaded.") +
      (status.errors && status.errors.length ? " Some publisher checks were unavailable." : "");
  }

  async function refresh() {
    const button = $("classifiedRefresh");
    if (!button) return;
    button.disabled = true;
    button.textContent = "Refreshing…";
    $("classifiedPollStatus").textContent = "Reloading the latest saved collector snapshot…";
    try {
      const response = await fetch("./data/public_sources.json?t=" + Date.now(), { cache: "no-store" });
      if (!response.ok) throw new Error("Public source snapshot returned HTTP " + response.status);
      render(await response.json());
    } catch (error) {
      $("classifiedPollStatus").textContent =
        "Could not refresh the saved poll: " + String(error.message || error) +
        ". The publisher links remain usable.";
    } finally {
      button.disabled = false;
      button.textContent = "Refresh latest poll";
    }
  }

  function manualSearch() {
    const query = ($("classifiedQuery").value || "").trim() ||
      "estate sale OR yard sale OR garage sale OR auction OR vintage";
    const period = $("classifiedPeriod").value;
    const today = new Date();
    const iso = (d) => d.toISOString().slice(0, 10);
    let dateFilter = "";
    if (period === "upcoming") {
      const end = new Date(today);
      end.setDate(end.getDate() + 90);
      const monthTerms = [0, 1, 2].map((offset) => {
        const month = new Date(today.getFullYear(), today.getMonth() + offset, 1);
        return '"' + month.toLocaleString("en-US", { month: "long" }) + " " + month.getFullYear() + '"';
      }).join(" OR ");
      dateFilter = " (" + monthTerms + ") after:" + iso(today) + " before:" + iso(end);
    } else if (period === "past_year") {
      const start = new Date(today);
      start.setDate(start.getDate() - 365);
      const tomorrow = new Date(today);
      tomorrow.setDate(tomorrow.getDate() + 1);
      dateFilter = " after:" + iso(start) + " before:" + iso(tomorrow);
    }
    const domains = publishers.map((host) => "site:" + host).join(" OR ");
    const fullQuery = "(" + domains + ") (" + query + ") (Frederick OR Maryland)" + dateFilter;
    window.open("https://www.google.com/search?q=" + encodeURIComponent(fullQuery), "_blank", "noopener");
  }

  $("classifiedRefresh")?.addEventListener("click", refresh);
  $("classifiedRunCollector")?.addEventListener("click", () => {
    window.open("https://github.com/rightpinkgirl1010/vint-discovery-engine/actions/workflows/collect.yml", "_blank", "noopener");
  });
  $("classifiedManualSearch")?.addEventListener("click", manualSearch);
  $("classifiedQuery")?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") manualSearch();
  });
  refresh();
})();
