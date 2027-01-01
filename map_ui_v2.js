/* Attic Radar — Local Sale Map Editorial Refresh (v2) */
(function () {
  'use strict';

  const params = new URLSearchParams(window.location.search);
  const isEmbed = params.get('embed') === '1';
  if (isEmbed) {
    document.body.classList.add('embed-mode');
  }

  const FREDERICK_ZIPS = ['21701', '21702', '21703', '21704'];
  let activeZip = 'all';
  let hideWithheld = false;
  let only25Mi = false;

  function ready(fn) {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', fn);
    } else {
      fn();
    }
  }

  function injectContextStrip() {
    const layout = document.querySelector('.layout');
    if (!layout || document.querySelector('.v2-context-strip')) return;

    const strip = document.createElement('div');
    strip.className = 'v2-context-strip';
    strip.setAttribute('role', 'region');
    strip.setAttribute('aria-label', 'Public-data context');
    strip.innerHTML =
      '<strong>Public-Data Context</strong>' +
      '<span>Independent U.S. Census ACS housing estimates &amp; public parcel records</span>' +
      '<span class="v2-pill-tag">Frederick MD 21701–21704</span>' +
      '<span class="v2-pill-tag">Exact pins vs. neighborhood bullseyes</span>';
    layout.parentNode.insertBefore(strip, layout);
  }

  function injectPillBar() {
    const layout = document.querySelector('.layout');
    if (!layout || document.querySelector('.v2-pill-bar')) return;

    const bar = document.createElement('div');
    bar.className = 'v2-pill-bar';
    bar.setAttribute('role', 'toolbar');
    bar.setAttribute('aria-label', 'Quick area and visibility filters');

    const label = document.createElement('span');
    label.className = 'v2-pill-label';
    label.textContent = 'Frederick MD';
    bar.appendChild(label);

    const allBtn = makePill('All ZIPs', 'all', true);
    bar.appendChild(allBtn);

    FREDERICK_ZIPS.forEach((zip) => {
      bar.appendChild(makePill(zip, zip, false));
    });

    const radiusPill = document.createElement('button');
    radiusPill.type = 'button';
    radiusPill.className = 'v2-pill';
    radiusPill.id = 'v2Radius25Btn';
    radiusPill.textContent = '25 mi';
    radiusPill.setAttribute('aria-pressed', 'false');
    radiusPill.addEventListener('click', () => {
      only25Mi = !only25Mi;
      radiusPill.setAttribute('aria-pressed', String(only25Mi));
      radiusPill.classList.toggle('is-active', only25Mi);
      const radiusSelect = document.getElementById('radius');
      if (radiusSelect) {
        radiusSelect.value = only25Mi ? '25' : '50';
        radiusSelect.dispatchEvent(new Event('change', { bubbles: true }));
      }
      applyCardFilters();
    });
    bar.appendChild(radiusPill);

    const spacer = document.createElement('span');
    spacer.className = 'v2-pill-spacer';
    bar.appendChild(spacer);

    const sortBtn = document.getElementById('sortDistanceBtn');
    if (sortBtn) {
      bar.appendChild(sortBtn);
    }

    const hideBtn = document.createElement('button');
    hideBtn.type = 'button';
    hideBtn.className = 'v2-pill';
    hideBtn.id = 'v2HideWithheldBtn';
    hideBtn.textContent = 'Hide address withheld';
    hideBtn.setAttribute('aria-pressed', 'false');
    hideBtn.addEventListener('click', () => {
      hideWithheld = !hideWithheld;
      hideBtn.setAttribute('aria-pressed', String(hideWithheld));
      hideBtn.classList.toggle('is-active', hideWithheld);
      applyCardFilters();
    });
    bar.appendChild(hideBtn);

    layout.parentNode.insertBefore(bar, layout);

    function makePill(text, zipValue, pressed) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'v2-pill' + (pressed ? ' is-active' : '');
      btn.dataset.zip = zipValue;
      btn.textContent = text;
      btn.setAttribute('aria-pressed', String(pressed));
      btn.addEventListener('click', () => {
        activeZip = zipValue;
        bar.querySelectorAll('[data-zip]').forEach((el) => {
          const isMatch = el.dataset.zip === activeZip;
          el.setAttribute('aria-pressed', String(isMatch));
          el.classList.toggle('is-active', isMatch);
        });
        applyCardFilters();
      });
      return btn;
    }
  }

  function decorateEventCards() {
    const list = document.getElementById('eventList');
    if (!list) return;

    list.querySelectorAll('.event').forEach((card) => {
      const text = (card.textContent || '').toLowerCase();
      const isWithheld =
        card.dataset.addressWithheld === 'true' ||
        /address\s*withheld|withheld|approximate neighborhood|bullseye/.test(text);
      const statusAttr = (card.dataset.status || '').toLowerCase();
      const isLive = statusAttr ? statusAttr === 'ongoing' : /happening now|live now|ongoing|today/.test(text);
      const isUpcoming = statusAttr ? statusAttr === 'upcoming' : (!isLive && /upcoming|starts in|tomorrow|sat|sun|fri/.test(text));

      card.classList.toggle('is-withheld', isWithheld);
      card.classList.toggle('is-live', isLive);
      card.classList.toggle('is-upcoming', isUpcoming);
      if (isWithheld) card.dataset.addressWithheld = 'true';

      if (!card.querySelector('.v2-badge-row') && card.querySelector('h3')) {
        const row = document.createElement('div');
        row.className = 'v2-badge-row';
        if (isLive) {
          row.innerHTML += '<span class="v2-badge live">Happening Now</span>';
        } else if (isUpcoming) {
          row.innerHTML += '<span class="v2-badge upcoming">Upcoming</span>';
        }
        if (isWithheld) {
          row.innerHTML += '<span class="v2-badge withheld">Address pending</span>';
        }
        if (row.children.length > 0) {
          card.insertBefore(row, card.firstChild);
        }
      }
    });

    applyCardFilters();
    updateRoutePlanner();
  }

  function applyCardFilters() {
    const list = document.getElementById('eventList');
    if (!list) return;

    list.querySelectorAll('.event').forEach((card) => {
      const text = card.textContent || '';
      const isWithheld = card.classList.contains('is-withheld');
      const matchesZip = activeZip === 'all' || text.includes(activeZip);
      const hideByToggle = hideWithheld && isWithheld;
      card.classList.toggle('v2-hidden-withheld', hideByToggle || !matchesZip);
    });
  }

  function injectRoutePlanner() {
    const list = document.getElementById('eventList');
    if (!list || document.querySelector('.v2-planner')) return;

    const details = document.createElement('details');
    details.className = 'v2-planner';
    details.innerHTML =
      '<summary><span>Weekend Route Planner</span><span aria-hidden="true">▾</span></summary>' +
      '<div class="v2-planner-body">' +
      '<p>Build a keyless Google Maps multi-stop route from currently visible listings with published addresses.</p>' +
      '<ol class="v2-route-list" id="v2RouteStops"></ol>' +
      '<a class="v2-route-btn" id="v2RouteLink" href="https://www.google.com/maps/search/?api=1&query=Frederick%2C+MD" target="_blank" rel="noopener noreferrer">Open route in Google Maps</a>' +
      '</div>';
    list.parentNode.insertBefore(details, list.nextSibling);
  }

  function updateRoutePlanner() {
    const stopsEl = document.getElementById('v2RouteStops');
    const linkEl = document.getElementById('v2RouteLink');
    const list = document.getElementById('eventList');
    if (!stopsEl || !linkEl || !list) return;

    const visibleCards = Array.from(list.querySelectorAll('.event'))
      .filter((c) => !c.classList.contains('v2-hidden-withheld') && !c.classList.contains('is-withheld'))
      .slice(0, 6);

    stopsEl.innerHTML = '';
    const stops = visibleCards.map((c) => {
      const title = c.querySelector('h3')?.textContent?.trim() || 'Sale stop';
      // Map cards render event date first, location second, and source third.
      // Never turn the date/source paragraph into a Google Maps waypoint.
      const paragraphs = Array.from(c.querySelectorAll('p'));
      const addr = String(c.dataset.routeAddress || paragraphs[1]?.textContent || '').trim();
      if (!addr || /^(address not published|not provided|unknown|area not listed)$/i.test(addr)) return null;
      const li = document.createElement('li');
      li.textContent = title + ' · ' + addr;
      stopsEl.appendChild(li);
      return encodeURIComponent(addr);
    }).filter(Boolean);

    if (stops.length >= 2) {
      const origin = stops[0];
      const destination = stops[stops.length - 1];
      const waypoints = stops.slice(1, -1).join('%7C');
      linkEl.href =
        'https://www.google.com/maps/dir/?api=1&origin=' + origin +
        '&destination=' + destination +
        (waypoints ? '&waypoints=' + waypoints : '');
      linkEl.textContent = 'Open ' + stops.length + '-stop route in Google Maps';
    } else if (stops.length === 1) {
      linkEl.href = 'https://www.google.com/maps/search/?api=1&query=' + stops[0];
      linkEl.textContent = 'Open stop in Google Maps';
    } else {
      linkEl.href = 'https://www.google.com/maps/search/?api=1&query=Frederick%2C+MD';
      linkEl.textContent = 'Browse Frederick, MD in Google Maps';
    }
  }

  function injectSourceDrawer() {
    if (document.querySelector('.v2-drawer')) return;
    // The public-data boxes below fill in later, so their placeholders are not search sources.
    const sources = Array.from(document.querySelectorAll('article.source'))
      .filter((el) => !el.closest('#publicContext, #locDiscoveries'));
    if (!sources.length) return;

    const drawer = document.createElement('section');
    drawer.className = 'v2-drawer';
    drawer.setAttribute('aria-label', 'Live sale sources');

    const groups = {
      estate: { label: 'Estate Sales', items: [] },
      yard: { label: 'Yard & Garage', items: [] },
      classifieds: { label: 'Classifieds & Other', items: [] },
    };

    sources.forEach((el) => {
      const t = (el.textContent || '').toLowerCase();
      const target = /estate|liquidat/.test(t)
        ? groups.estate
        : /yard|garage/.test(t)
          ? groups.yard
          : groups.classifieds;
      target.items.push({
        title: el.querySelector('strong')?.textContent?.trim() || 'Source',
        desc: el.querySelector('p')?.textContent?.trim() || '',
        href: el.querySelector('a')?.getAttribute('href') || '#',
      });
    });

    const head = document.createElement('div');
    head.className = 'v2-drawer-head';
    const h2 = document.createElement('h2');
    h2.textContent = 'Live-Source Drawer';
    head.appendChild(h2);

    const tabs = document.createElement('div');
    tabs.className = 'v2-tabs';
    tabs.setAttribute('role', 'tablist');
    head.appendChild(tabs);
    drawer.appendChild(head);

    const keys = Object.keys(groups);
    keys.forEach((key, idx) => {
      const g = groups[key];
      const tab = document.createElement('button');
      tab.type = 'button';
      tab.className = 'v2-tab';
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-selected', String(idx === 0));
      tab.textContent = g.label + ' (' + g.items.length + ')';
      tab.dataset.tab = key;
      tabs.appendChild(tab);

      const panel = document.createElement('div');
      panel.className = 'v2-tabpanel';
      panel.setAttribute('role', 'tabpanel');
      panel.dataset.panel = key;
      if (idx !== 0) panel.hidden = true;

      if (!g.items.length) {
        const empty = document.createElement('p');
        empty.textContent = 'No sources in this category yet.';
        panel.appendChild(empty);
      } else {
        g.items.forEach((item) => {
          const card = document.createElement('div');
          card.className = 'v2-source-card';
          const st = document.createElement('strong');
          st.textContent = item.title;
          const p = document.createElement('p');
          p.textContent = item.desc;
          const a = document.createElement('a');
          a.href = item.href;
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          a.textContent = 'Open live source →';
          card.append(st, p, a);
          panel.appendChild(card);
        });
      }
      drawer.appendChild(panel);

      tab.addEventListener('click', () => {
        tabs.querySelectorAll('.v2-tab').forEach((t) => {
          t.setAttribute('aria-selected', String(t === tab));
        });
        drawer.querySelectorAll('.v2-tabpanel').forEach((p) => {
          p.hidden = p.dataset.panel !== key;
        });
      });
    });

    const main = document.querySelector('main');
    if (main) main.appendChild(drawer);
  }

  ready(() => {
    injectContextStrip();
    injectPillBar();
    injectRoutePlanner();
    injectSourceDrawer();
    decorateEventCards();

    const list = document.getElementById('eventList');
    if (list && typeof MutationObserver !== 'undefined') {
      const obs = new MutationObserver(() => decorateEventCards());
      obs.observe(list, { childList: true });
    }
  });
})();
