/* Attic Radar — Visual Discovery Lab
 * Adds image-derived attributes and preliminary visual exploration without
 * changing qualified Pinterest match scores or publishing private reference assets.
 */
(function () {
  'use strict';

  const safeUrl = (value) => {
    try {
      const url = new URL(value, window.location.href);
      return /^https?:$/.test(url.protocol) ? url.href : '';
    } catch (_) {
      return '';
    }
  };
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = String(text);
    return node;
  };
  const makePanel = (eyebrow, title, description, summaryText) => {
    const panel = el('section', 'estate-intelligence');
    const head = el('div', 'ei-head');
    const left = document.createElement('div');
    left.append(el('div', '', eyebrow), el('h2', '', title), el('p', 'ei-sub', description));
    const summary = el('div', 'ei-meta', summaryText);
    head.append(left, summary);
    const results = el('div', 'ei-grid');
    const note = el('p', 'ei-note');
    panel.append(head, results, note);
    return { panel, summary, results, note };
  };
  const scanner = document.querySelector('main .estate-intelligence');
  const layout = document.querySelector('main .layout');
  const parent = scanner || layout || document.querySelector('main');
  if (!parent) return;
  const insertAfter = (anchor, node) => anchor.insertAdjacentElement('afterend', node);

  const visual = makePanel(
    'Attic Radar · Image research',
    'Visual Discovery Lab',
    'Compares source-provided public estate-sale gallery photos with Pinterest reference embeddings. Results are relative resemblance signals, not proof of the same item, brand, or authenticity.',
    'Waiting for visual analysis…'
  );
  visual.panel.classList.add('ei-visual-lab');
  visual.results.append(el('div', 'ei-empty', 'Visual comparisons appear after the CLIP image-analysis pass completes.'));
  visual.note.textContent = 'The model compares whole images. A sale photo may show several objects, and a high score does not establish exact-item identity. Private Pinterest reference images and paths are omitted from public results; source sale photos link back to their public listing.';
  insertAfter(parent, visual.panel);

  function renderVisual(data) {
    const rows = Array.isArray(data.matches) ? data.matches.slice().sort((a, b) => {
      const left = Number(a.matches && a.matches[0] && a.matches[0].similarity) || 0;
      const right = Number(b.matches && b.matches[0] && b.matches[0].similarity) || 0;
      return right - left;
    }) : [];
    visual.summary.textContent = data.status === 'waiting_for_reference_cache'
      ? 'Waiting for Pinterest reference cache · ' + (data.photo_count || 0) + ' sale photo(s) queued'
      : (data.matched_photo_count || rows.length) + ' sale photo(s) compared · ' + (data.reference_count || 0) + ' Pinterest references';
    visual.results.replaceChildren();
    if (!rows.length) {
      visual.results.append(el('div', 'ei-empty', data.status === 'waiting_for_reference_cache'
        ? 'Pinterest image references are not ready in this collection run. The scanner still shows text-ranked sale opportunities above.'
        : 'No source gallery photos could be compared in this run. The text-based Estate Intelligence Scanner remains available above.'));
      return;
    }
    rows.slice(0, 24).forEach(row => {
      const card = el('article', 'ei-card');
      card.append(el('h3', '', row.sale_title || 'Public sale'));
      card.append(el('div', 'ei-meta', 'Top visual reference comparisons · relative CLIP similarity'));
      const pair = el('div', '');
      pair.style.display = 'grid';
      pair.style.gridTemplateColumns = 'repeat(2,minmax(0,1fr))';
      pair.style.gap = '8px';
      const source = safeUrl(row.photo_url);
      if (source) {
        const sourceWrap = el('div', '');
        const image = el('img', '');
        image.src = source;
        image.alt = 'Public estate sale gallery photo';
        image.loading = 'lazy';
        image.style.cssText = 'width:100%;height:126px;object-fit:cover;border-radius:8px;border:1px solid #e6dfd2';
        sourceWrap.append(image, el('div', 'ei-meta', 'Sale photo'));
        pair.append(sourceWrap);
      }
      const matches = Array.isArray(row.matches) ? row.matches : [];
      const first = matches[0] || {};
      const refWrap = el('div', '');
      const placeholder = el('div', '');
      placeholder.style.cssText = 'height:126px;display:flex;align-items:center;justify-content:center;text-align:center;padding:10px;border-radius:8px;border:1px dashed #cfc7b8;background:#f8f5ee;color:#625d52;font-size:11px';
      placeholder.textContent = 'Pinterest reference · ' + (first.reference_section || 'style board');
      refWrap.append(placeholder, el('div', 'ei-meta', 'Relative CLIP score ' + (Number(first.similarity) || 0).toFixed(3) + ' · reference #' + (first.reference_id || 'private')));
      pair.append(refWrap);
      card.append(pair);
      if (Array.isArray(row.visual_tags) && row.visual_tags.length) {
        const tags = el('div', 'ei-tags');
        row.visual_tags.forEach(tag => tags.append(el('span', 'ei-tag', tag)));
        card.append(tags);
      }
      const list = el('ul', 'ei-evidence');
      matches.slice(0, 3).forEach(match => {
        list.append(el('li', '', 'Pinterest reference #' + (match.reference_id || 'private') + ' — ' + (match.reference_section || '') + ' · ' + (Number(match.similarity) || 0).toFixed(3)));
      });
      card.append(list);
      const href = safeUrl(row.sale_url);
      if (href) {
        const link = el('a', 'ei-open', 'Open original sale listing ↗');
        link.href = href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        card.append(link);
      }
      visual.results.append(card);
    });
  }

  fetch('./data/estate_visual_discovery.json?t=' + Date.now(), { cache: 'no-store' })
    .then(response => response.ok ? response.json() : Promise.reject(new Error('No visual snapshot')))
    .then(renderVisual)
    .catch(() => {
      visual.summary.textContent = 'No visual snapshot yet';
      visual.results.replaceChildren(el('div', 'ei-empty', 'Visual analysis will appear after the next successful collection and image-matching pass.'));
    });

  const marketplace = makePanel(
    'Attic Radar · Marketplace images',
    'Marketplace Visual Explorer',
    'Explore collected listing photos by CLIP-inferred color, material, silhouette and style cues. Pinterest archetype affinity is preliminary; it does not count as a qualified match.',
    'Loading listing photos…'
  );
  marketplace.panel.classList.add('ei-market-lab');
  const controls = el('div', 'ei-controls');
  const search = el('input', '');
  search.type = 'search';
  search.placeholder = 'Search color, material, silhouette, style or listing…';
  search.setAttribute('aria-label', 'Search visual attributes');
  search.style.cssText = 'min-width:min(100%,340px);padding:8px 11px;border:1px solid #d7d0c3;border-radius:18px;background:#fffdf8;color:#302c25;font:12px DM Sans,sans-serif';
  controls.append(search);
  marketplace.panel.insertBefore(controls, marketplace.results);
  marketplace.note.textContent = 'Visual tags are model suggestions from listing photos, not verified material or brand facts. Preliminary archetype affinity is kept separate from qualified Pinterest matches. Listing availability is not guaranteed; private reference images and paths are not displayed.';
  insertAfter(visual.panel, marketplace.panel);

  let marketRows = [];
  function renderMarketplace() {
    const query = String(search.value || '').trim().toLowerCase();
    const filtered = marketRows.filter(row => {
      if (row.is_active === false || row.active === false || String(row.status || '').toLowerCase() === 'inactive') return false;
      const tags = Array.isArray(row.pinVisualTags) ? row.pinVisualTags : [];
      const archetypes = Array.isArray(row.pinArchetypeMatches) ? row.pinArchetypeMatches : [];
      if (!row.image && !tags.length && !archetypes.length) return false;
      const searchable = [row.title, row.description, row.source, row.brand, ...tags,
        ...archetypes.map(item => [item.label, item.section, item.descriptor].filter(Boolean).join(' '))]
        .join(' ').toLowerCase();
      return !query || searchable.includes(query);
    }).sort((a, b) => {
      const left = Number(a.pinArchetypeMatches && a.pinArchetypeMatches[0] && a.pinArchetypeMatches[0].affinity) || 0;
      const right = Number(b.pinArchetypeMatches && b.pinArchetypeMatches[0] && b.pinArchetypeMatches[0].affinity) || 0;
      return right - left;
    });
    marketplace.summary.textContent = filtered.length + ' visual listing(s) · ' +
      marketRows.filter(row => Array.isArray(row.pinVisualTags) && row.pinVisualTags.length).length + ' with image tags';
    marketplace.results.replaceChildren();
    if (!filtered.length) {
      marketplace.results.append(el('div', 'ei-empty', 'No listings match this visual search. Clear the search or wait for the next Pinterest image-analysis pass.'));
      return;
    }
    filtered.slice(0, 30).forEach(row => {
      const card = el('article', 'ei-card');
      const imageUrl = safeUrl(row.image);
      if (imageUrl) {
        const image = el('img', '');
        image.src = imageUrl;
        image.alt = 'Public marketplace listing photo';
        image.loading = 'lazy';
        image.style.cssText = 'width:100%;height:180px;object-fit:cover;border-radius:8px;margin-bottom:8px';
        card.append(image);
      }
      card.append(el('h3', '', row.title || 'Vintage listing'));
      card.append(el('div', 'ei-meta', [row.price ? ('$' + String(row.price) + ' ' + (row.price_currency || 'USD')) : '', row.source].filter(Boolean).join(' · ')));
      const tags = Array.isArray(row.pinVisualTags) ? row.pinVisualTags : [];
      if (tags.length) {
        const chips = el('div', 'ei-tags');
        tags.forEach(tag => chips.append(el('span', 'ei-tag', tag)));
        card.append(chips);
      }
      const archetypes = Array.isArray(row.pinArchetypeMatches) ? row.pinArchetypeMatches : [];
      if (archetypes.length) {
        const list = el('ul', 'ei-evidence');
        archetypes.slice(0, 2).forEach(item => {
          list.append(el('li', '', 'Preliminary ' + (item.section || 'Pinterest') + ' affinity: ' +
            (item.label || 'style resemblance') + ' · ' + (Number(item.affinity) || 0).toFixed(3)));
        });
        card.append(list);
      }
      const qualified = Array.isArray(row.pinMatches) ? row.pinMatches.length : 0;
      card.append(el('div', 'ei-meta', qualified + ' qualified Pinterest match(es) recorded separately'));
      const href = safeUrl(row.url);
      if (href) {
        const link = el('a', 'ei-open', 'Open original listing ↗');
        link.href = href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        card.append(link);
      }
      marketplace.results.append(card);
    });
  }
  search.addEventListener('input', renderMarketplace);
  fetch('./data/listings.json?t=' + Date.now(), { cache: 'no-store' })
    .then(response => response.ok ? response.json() : Promise.reject(new Error('No listing snapshot')))
    .then(data => {
      marketRows = Array.isArray(data.listings) ? data.listings : [];
      renderMarketplace();
    })
    .catch(() => {
      marketplace.summary.textContent = 'No listing snapshot';
      marketplace.results.replaceChildren(el('div', 'ei-empty', 'Marketplace visual exploration will appear when the public listing snapshot is available.'));
    });
})();