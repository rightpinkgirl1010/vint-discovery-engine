/* Attic Radar — curated model recognition library.
 * Uses explicit listing text aliases only; no image-based brand/model claims.
 */
(function () {
  'use strict';
  const market = document.querySelector('main .ei-market-lab');
  if (!market) return;
  const panel = document.createElement('section');
  panel.className = 'estate-intelligence ei-model-library';
  const head = document.createElement('div');
  head.className = 'ei-head';
  const intro = document.createElement('div');
  const eyebrow = document.createElement('div');
  eyebrow.textContent = 'Attic Radar · Reference catalog';
  const title = document.createElement('h2');
  title.textContent = 'Model Recognition Library';
  const sub = document.createElement('p');
  sub.className = 'ei-sub';
  sub.textContent = 'A searchable reference of vintage and heritage bag/shoe model families, with collected listings surfaced only when the seller explicitly names a model or alias.';
  intro.append(eyebrow, title, sub);
  const summary = document.createElement('div');
  summary.className = 'ei-meta';
  summary.textContent = 'Loading model catalog…';
  head.append(intro, summary);
  const controls = document.createElement('div');
  controls.className = 'ei-controls';
  const search = document.createElement('input');
  search.type = 'search';
  search.placeholder = 'Search brand, model, era or known alias…';
  search.setAttribute('aria-label', 'Search model recognition library');
  search.style.cssText = 'min-width:min(100%,340px);padding:8px 11px;border:1px solid #d7d0c3;border-radius:18px;background:#fffdf8;color:#302c25;font:12px DM Sans,sans-serif';
  const category = document.createElement('select');
  category.setAttribute('aria-label', 'Filter model category');
  category.style.cssText = 'padding:8px 11px;border:1px solid #d7d0c3;border-radius:18px;background:#fffdf8;color:#302c25;font:12px DM Sans,sans-serif';
  [['all','Bags + shoes'],['bag','Bags'],['shoe','Shoes']].forEach(([value,label]) => {
    const option = document.createElement('option'); option.value = value; option.textContent = label; category.append(option);
  });
  controls.append(search, category);
  const results = document.createElement('div');
  results.className = 'ei-grid';
  const note = document.createElement('p');
  note.className = 'ei-note';
  note.textContent = 'Important: this is text-evidence recognition, not image recognition. A match means the listing title/description contains a curated alias. It does not prove the item is authentic, correctly described, or the exact model. Visual similarity and qualified Pinterest scores are not changed.';
  panel.append(head, controls, results, note);
  market.insertAdjacentElement('afterend', panel);

  let catalog = [];
  let recognized = [];
  const make = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = String(text);
    return node;
  };
  function render() {
    const q = search.value.trim().toLowerCase();
    const kind = category.value;
    const rows = catalog.filter(item => {
      if (kind !== 'all' && item.category !== kind) return false;
      const text = [item.brand,item.model,item.era,...(item.aliases||[]),...(item.features||[])].join(' ').toLowerCase();
      return !q || text.includes(q);
    });
    summary.textContent = rows.length + ' reference model(s) · ' + recognized.length + ' listing(s) with explicit name evidence';
    results.replaceChildren();
    if (!rows.length) {
      results.append(make('div','ei-empty','No model references match this search. Try a brand, model family or alias.'));
      return;
    }
    rows.slice(0,60).forEach(item => {
      const matches = recognized.filter(row => (row.matches||[]).some(match => match.model_id === item.id));
      const card = make('article','ei-card');
      card.append(make('div','ei-meta',item.category === 'bag' ? 'HANDBAG MODEL' : 'FOOTWEAR MODEL'));
      card.append(make('h3','',item.brand + ' · ' + item.model));
      card.append(make('div','ei-meta','Era: ' + (item.era || 'not specified') + ' · ' + matches.length + ' explicit listing match(es)'));
      if (Array.isArray(item.features) && item.features.length) {
        const list = make('ul','ei-evidence');
        item.features.forEach(feature => list.append(make('li','',feature)));
        card.append(list);
      }
      const aliases = make('div','ei-tags');
      (item.aliases||[]).forEach(alias => aliases.append(make('span','ei-tag',alias)));
      card.append(aliases);
      if (matches.length) {
        const found = make('ul','ei-evidence');
        matches.slice(0,3).forEach(row => {
          const li = make('li','');
          li.append(document.createTextNode(row.title + ' · ' + row.matches.find(match => match.model_id === item.id).evidence_field + ' evidence'));
          if (row.url) {
            const link = make('a','',' Open listing ↗');
            link.href = row.url; link.target = '_blank'; link.rel = 'noopener noreferrer';
            li.append(link);
          }
          found.append(li);
        });
        card.append(found);
      }
      results.append(card);
    });
  }
  search.addEventListener('input',render);
  category.addEventListener('change',render);
  Promise.all([
    fetch('./data/model_recognition_library.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject(new Error('catalog unavailable'))),
    fetch('./data/model_recognition.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{matches:[]}).catch(()=>({matches:[]}))
  ]).then(([library,snapshot]) => {
    catalog = Array.isArray(library.models) ? library.models : [];
    recognized = Array.isArray(snapshot.matches) ? snapshot.matches : [];
    render();
  }).catch(() => {
    summary.textContent = 'Model catalog unavailable';
    results.replaceChildren(make('div','ei-empty','The model reference catalog could not be loaded.'));
  });
})();
