/* Attic Radar — Estate Intelligence Scanner
 * Ranks public sale events from their own descriptions and photo metadata.
 * No household profiling, invented inventory, or automated image-authenticity claims.
 */
(function () {
  'use strict';
  const esc = (value) => String(value == null ? '' : value);
  const safeUrl = (value) => {
    try { const u = new URL(value, window.location.href); return /^https?:$/.test(u.protocol) ? u.href : ''; }
    catch (_) { return ''; }
  };
  const root = document.createElement('section');
  root.className = 'estate-intelligence';
  root.setAttribute('aria-labelledby', 'estate-intel-title');
  root.innerHTML = `
    <style>
      .estate-intelligence{margin:16px 0;background:#fffdf8;border:1px solid #e6dfd2;border-radius:14px;padding:18px;color:#302c25}
      .estate-intelligence .ei-head{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap}
      .estate-intelligence h2{font:600 23px 'Playfair Display',Georgia,serif;margin:0}
      .estate-intelligence .ei-sub{color:#777064;font-size:12px;max-width:760px;margin:6px 0 12px}
      .estate-intelligence .ei-controls{display:flex;gap:7px;flex-wrap:wrap;margin:10px 0 14px}
      .estate-intelligence button{border:1px solid #555941;border-radius:20px;background:#fff;color:#555941;padding:7px 12px;font:600 11px 'DM Sans',sans-serif;cursor:pointer}
      .estate-intelligence button[aria-pressed="true"]{background:#555941;color:white}
      .estate-intelligence .ei-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:10px}
      .estate-intelligence .ei-card{border:1px solid #e6dfd2;border-radius:11px;padding:12px;min-width:0;background:#fff}
      .estate-intelligence .ei-card h3{font:600 16px 'Playfair Display',Georgia,serif;margin:0 0 5px}
      .estate-intelligence .ei-meta{font-size:10px;color:#777064;margin-bottom:7px}
      .estate-intelligence .ei-score{font-size:22px;font-weight:700;line-height:1}
      .estate-intelligence .ei-tier{font-size:9px;text-transform:uppercase;letter-spacing:.08em;color:#555941;font-weight:700}
      .estate-intelligence .ei-bar{height:6px;background:#eee9df;border-radius:5px;overflow:hidden;margin:7px 0}
      .estate-intelligence .ei-bar span{display:block;height:100%;background:#69714b}
      .estate-intelligence .ei-tags{display:flex;gap:5px;flex-wrap:wrap;margin:8px 0}
      .estate-intelligence .ei-tag{font-size:9px;border:1px solid #e6dfd2;border-radius:12px;padding:3px 7px;color:#625d52}
      .estate-intelligence .ei-evidence{font-size:10px;color:#575247;margin:7px 0;padding-left:15px}
      .estate-intelligence .ei-evidence li{margin:3px 0}
      .estate-intelligence .ei-photos{display:flex;gap:5px;overflow:auto;margin:8px 0}
      .estate-intelligence .ei-photos img{width:66px;height:58px;object-fit:cover;border-radius:6px;border:1px solid #e6dfd2}
      .estate-intelligence .ei-open{display:inline-block;margin-top:6px;color:#555941;font-size:11px;font-weight:700}
      .estate-intelligence .ei-note{font-size:9px;color:#898274;margin-top:12px}
      .estate-intelligence .ei-empty{padding:14px;border:1px dashed #cfc7b8;border-radius:9px;color:#777064;font-size:12px}
    </style>
    <div class="ei-head"><div><div style="font-size:9px;letter-spacing:.15em;text-transform:uppercase;color:#69714b;font-weight:700">Attic Radar · Sale research</div><h2 id="estate-intel-title">Estate Intelligence Scanner</h2><p class="ei-sub">Ranks the whole public sale by evidence of vintage fashion, bags, shoes, jewelry and overlooked mixed lots. Each score shows what triggered it; it is a discovery lead, not a claim that an item is present or authentic.</p></div><div id="ei-summary" class="ei-meta">Loading public sale intelligence…</div></div>
    <div class="ei-controls" role="group" aria-label="Filter estate intelligence">
      <button type="button" data-filter="all" aria-pressed="true">All promising sales</button>
      <button type="button" data-filter="priority" aria-pressed="false">Priority</button>
      <button type="button" data-filter="handbags" aria-pressed="false">Bags</button>
      <button type="button" data-filter="shoes" aria-pressed="false">Shoes</button>
      <button type="button" data-filter="jewelry" aria-pressed="false">Jewelry</button>
      <button type="button" data-filter="clothing" aria-pressed="false">Clothing</button>
    </div>
    <div id="ei-results" class="ei-grid"><div class="ei-empty">Preparing ranked sale opportunities…</div></div>
    <p class="ei-note">Ranking uses only public listing text, dates, location fields and photo metadata supplied by the source. A photo count does not mean the images were visually inspected. No individual household or resident is profiled.</p>`;
  const layout = document.querySelector('main .layout');
  if (layout) layout.insertAdjacentElement('afterend', root);
  else document.querySelector('main')?.appendChild(root);
  const lab = document.createElement('section');
  lab.className = 'estate-intelligence ei-visual-lab';
  lab.setAttribute('aria-labelledby', 'ei-visual-title');
  lab.innerHTML = `
    <div class="ei-head"><div><div style="font-size:9px;letter-spacing:.15em;text-transform:uppercase;color:#69714b;font-weight:700">Attic Radar · Image research</div><h2 id="ei-visual-title">Visual Discovery Lab</h2><p class="ei-sub">Compares public estate-sale gallery photos with your Pinterest reference images. Results are ranked visual resemblance signals, not proof of the same item, brand, or authenticity.</p></div><div id="ei-visual-summary" class="ei-meta">Waiting for visual analysis…</div></div>
    <div id="ei-visual-results" class="ei-grid"><div class="ei-empty">Visual comparisons appear after the CLIP image-analysis pass completes.</div></div>
    <p class="ei-note">The model compares whole images. A sale photo may show several objects, and a high score does not establish exact-item identity. Private Pinterest reference images and paths stay out of the published results; source sale photos link back to their public listing.</p>`;
  root.insertAdjacentElement('afterend', lab);
  const visualResults = lab.querySelector('#ei-visual-results');
  function renderVisual(data) {
    const rows = Array.isArray(data.matches) ? data.matches.slice().sort((a,b) => {
      const av = Number(a.matches && a.matches[0] && a.matches[0].similarity) || 0;
      const bv = Number(b.matches && b.matches[0] && b.matches[0].similarity) || 0;
      return bv-av;
    }) : [];
    lab.querySelector('#ei-visual-summary').textContent = data.status === 'waiting_for_reference_cache'
      ? 'Waiting for Pinterest reference cache · ' + (data.photo_count || 0) + ' sale photo(s) queued'
      : (data.matched_photo_count || rows.length) + ' sale photo(s) compared · ' + (data.reference_count || 0) + ' Pinterest references';
    if (!rows.length) {
      visualResults.innerHTML = data.status === 'waiting_for_reference_cache'
        ? '<div class="ei-empty">Pinterest image references are not ready in this collection run. The scanner will still show text-ranked sale opportunities above.</div>'
        : '<div class="ei-empty">No source gallery photos could be compared in this run. The text-based Estate Intelligence Scanner remains available above.</div>';
      return;
    }
    visualResults.replaceChildren();
    rows.slice(0,24).forEach(row => {
      const card=document.createElement('article');card.className='ei-card';
      const title=document.createElement('h3');title.textContent=esc(row.sale_title||'Public sale');card.appendChild(title);
      const meta=document.createElement('div');meta.className='ei-meta';meta.textContent='Top visual reference comparisons · relative CLIP similarity';card.appendChild(meta);
      const source=safeUrl(row.photo_url);
      const matches=Array.isArray(row.matches)?row.matches:[];
      if(source){
        const pair=document.createElement('div');pair.style.display='grid';pair.style.gridTemplateColumns='repeat(2,minmax(0,1fr))';pair.style.gap='8px';
        const sourceWrap=document.createElement('div');
        const sourceImg=document.createElement('img');sourceImg.src=source;sourceImg.alt='Public estate sale gallery photo';sourceImg.loading='lazy';sourceImg.style.cssText='width:100%;height:126px;object-fit:cover;border-radius:8px;border:1px solid #e6dfd2';
        const sourceLabel=document.createElement('div');sourceLabel.className='ei-meta';sourceLabel.textContent='Sale photo';
        sourceWrap.append(sourceImg,sourceLabel);pair.appendChild(sourceWrap);
        const refWrap=document.createElement('div');
        const first=matches[0]||{};
        const refPlaceholder=document.createElement('div');
        refPlaceholder.style.cssText='height:126px;display:flex;align-items:center;justify-content:center;text-align:center;padding:10px;border-radius:8px;border:1px dashed #cfc7b8;background:#f8f5ee;color:#625d52;font-size:11px';
        refPlaceholder.textContent='Private Pinterest reference · '+(first.reference_section||'style board');
        refWrap.appendChild(refPlaceholder);
        const refLabel=document.createElement('div');refLabel.className='ei-meta';refLabel.textContent='Relative CLIP score '+(Number(first.similarity)||0).toFixed(3)+' · reference #'+esc(first.reference_id||'private');refWrap.appendChild(refLabel);pair.appendChild(refWrap);card.appendChild(pair);
      }
      const list=document.createElement('ul');list.className='ei-evidence';
      matches.slice(0,3).forEach(match=>{
        const li=document.createElement('li');
        li.textContent=(match.reference_title||match.reference_section||'Pinterest reference')+' — '+(match.reference_section||'')+' · '+(Number(match.similarity)||0).toFixed(3);
        list.appendChild(li);
      });
      card.appendChild(list);
      const href=safeUrl(row.sale_url);if(href){const link=document.createElement('a');link.className='ei-open';link.href=href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Open original sale listing ↗';card.appendChild(link);}
      visualResults.appendChild(card);
    });
  }
  fetch('./data/estate_visual_discovery.json?t='+Date.now(),{cache:'no-store'})
    .then(r=>r.ok?r.json():Promise.reject(new Error('Visual analysis is not available yet')))
    .then(renderVisual)
    .catch(()=>{lab.querySelector('#ei-visual-summary').textContent='No visual snapshot yet';visualResults.innerHTML='<div class="ei-empty">Visual analysis will appear after the next successful collection and image-matching pass.</div>';});
  let events = [];
  let active = 'all';
  const results = root.querySelector('#ei-results');
  function render() {
    const rows = events.filter(x => {
      if (active === 'all') return x.score >= 20;
      if (active === 'priority') return x.tier === 'priority';
      return (x.categories || []).includes(active);
    });
    root.querySelector('#ei-summary').textContent = events.length + ' sale(s) scored · ' + events.filter(x => x.tier === 'priority').length + ' priority leads';
    if (!rows.length) {
      results.innerHTML = '<div class="ei-empty">No sales match this filter in the current public snapshot. The scanner will refresh when the collection workflow runs.</div>';
      return;
    }
    results.replaceChildren();
    rows.slice(0, 36).forEach(item => {
      const card = document.createElement('article'); card.className = 'ei-card';
      const head = document.createElement('div'); head.style.display = 'flex'; head.style.justifyContent = 'space-between'; head.style.gap = '10px';
      const titleWrap = document.createElement('div');
      const title = document.createElement('h3'); title.textContent = esc(item.title); titleWrap.appendChild(title);
      const meta = document.createElement('div'); meta.className = 'ei-meta';
      meta.textContent = [item.event_date, [item.city,item.state].filter(Boolean).join(', '), item.source].filter(Boolean).join(' · ');
      titleWrap.appendChild(meta);
      const score = document.createElement('div'); score.style.textAlign = 'right';
      const scoreNum = document.createElement('div'); scoreNum.className = 'ei-score'; scoreNum.textContent = item.score + '/100';
      const tier = document.createElement('div'); tier.className = 'ei-tier'; tier.textContent = item.tier + ' · ' + item.confidence + ' confidence';
      score.append(scoreNum,tier); head.append(titleWrap,score); card.appendChild(head);
      const bar = document.createElement('div'); bar.className = 'ei-bar'; const fill = document.createElement('span'); fill.style.width = Math.max(0,Math.min(100,item.score))+'%'; bar.appendChild(fill); card.appendChild(bar);
      const tags = document.createElement('div'); tags.className = 'ei-tags';
      (item.categories || []).forEach(c => {const tag=document.createElement('span');tag.className='ei-tag';tag.textContent=c;tags.appendChild(tag);});
      if (item.photo_count) {const tag=document.createElement('span');tag.className='ei-tag';tag.textContent=item.photo_count+' source photo(s)';tags.appendChild(tag);}
      card.appendChild(tags);
      if (Array.isArray(item.photos) && item.photos.length) {
        const gallery=document.createElement('div');gallery.className='ei-photos';
        item.photos.slice(0,5).forEach(photo=>{const raw=typeof photo==='string'?photo:(photo&& (photo.url||photo.src||photo.image_url));const url=safeUrl(raw);if(url){const img=document.createElement('img');img.loading='lazy';img.src=url;img.alt='Photo supplied by sale source';gallery.appendChild(img);}});
        if(gallery.childNodes.length)card.appendChild(gallery);
      }
      const evidence=document.createElement('ul'); evidence.className='ei-evidence';
      (item.evidence||[]).slice(0,5).forEach(e=>{const li=document.createElement('li');li.textContent=e.label+': '+e.detail+' ('+(e.points>0?'+':'')+e.points+')';evidence.appendChild(li);});
      card.appendChild(evidence);
      if(item.description){const desc=document.createElement('p');desc.className='ei-meta';desc.textContent=String(item.description).slice(0,260);card.appendChild(desc);}
      const href=safeUrl(item.url); if(href){const link=document.createElement('a');link.className='ei-open';link.href=href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Verify original sale listing ↗';card.appendChild(link);}
      results.appendChild(card);
    });
  }
  root.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{
    active=button.dataset.filter;
    root.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
    render();
  }));
  fetch('./data/estate_intelligence.json?t='+Date.now(),{cache:'no-store'})
    .then(r=>r.ok?r.json():Promise.reject(new Error('Estate intelligence snapshot is not available yet')))
    .then(data=>{events=Array.isArray(data.events)?data.events:[];render();})
    .catch(()=>{root.querySelector('#ei-summary').textContent='No scanner snapshot yet';results.innerHTML='<div class="ei-empty">The scanner will populate after the next successful collection workflow. Existing sale map and source links continue to work.</div>';});
})();