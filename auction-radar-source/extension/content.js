// Demure, unobtrusive 1-click floating Save pill injected only on supported listing pages.
// Uses a closed Shadow DOM so host site CSS never leaks in or out.
(function () {
  'use strict';

  const HOST_ID = 'ar-save-pill-host';
  if (document.getElementById(HOST_ID)) return;

  const ex = globalThis.AuctionRadarExtractors;
  if (!ex || typeof ex.extractListing !== 'function') return;

  const host = document.createElement('div');
  host.id = HOST_ID;
  host.style.cssText = 'all:initial;position:fixed;bottom:18px;right:18px;z-index:2147483640;';
  const shadow = host.attachShadow({ mode: 'closed' });

  const style = document.createElement('style');
  style.textContent = `
    :host { all: initial; }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 8px 5px 9px;
      border-radius: 999px;
      background: rgba(20, 20, 23, 0.72);
      border: 1px solid rgba(217, 201, 163, 0.28);
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      color: #eeebe4;
      font: 500 11.5px/1 system-ui, -apple-system, sans-serif;
      letter-spacing: 0.01em;
      opacity: 0.65;
      transition: opacity 160ms ease, border-color 160ms ease, background 160ms ease;
      user-select: none;
    }
    .pill:hover, .pill.saved {
      opacity: 1;
      border-color: rgba(217, 201, 163, 0.55);
      background: rgba(20, 20, 23, 0.88);
    }
    .pill.saved {
      border-color: rgba(145, 201, 155, 0.6);
    }
    .save {
      all: unset;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
      color: inherit;
      font: inherit;
    }
    .save:focus-visible, .close:focus-visible {
      outline: 1px solid rgba(217, 201, 163, 0.8);
      outline-offset: 2px;
      border-radius: 4px;
    }
    .dot {
      width: 11px;
      height: 11px;
      flex: 0 0 11px;
      display: block;
    }
    .close {
      all: unset;
      cursor: pointer;
      font-size: 12px;
      line-height: 1;
      color: rgba(238, 235, 228, 0.55);
      padding: 1px 2px;
      margin-left: 1px;
    }
    .close:hover { color: #eeebe4; }
  `;

  const pill = document.createElement('div');
  pill.className = 'pill';
  pill.title = 'Save to Auction Radar';

  const saveBtn = document.createElement('button');
  saveBtn.type = 'button';
  saveBtn.className = 'save';
  saveBtn.setAttribute('aria-label', 'Save listing to Auction Radar');

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', '0 0 16 16');
  svg.setAttribute('class', 'dot');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(SVG_NS, 'path');
  path.setAttribute('d', 'M4 2.5A1.5 1.5 0 0 1 5.5 1h5A1.5 1.5 0 0 1 12 2.5v12l-4-2.5-4 2.5z');
  path.setAttribute('fill', 'rgba(217, 201, 163, 0.85)');
  svg.appendChild(path);

  const label = document.createElement('span');
  label.textContent = 'Save';
  saveBtn.append(svg, label);

  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'close';
  closeBtn.setAttribute('aria-label', 'Dismiss save button for this tab');
  closeBtn.textContent = '×';

  pill.append(saveBtn, closeBtn);
  shadow.append(style, pill);

  let resetTimer = null;
  saveBtn.addEventListener('click', async () => {
    try {
      const data = ex.extractListing(document, location.href, Date.now());
      if (!data.url || !ex.isSafeHttpUrl(data.url)) return;

      const stored = await chrome.storage.local.get(['items', 'ownerColor']);
      const palette = ['coral', 'amber', 'mint', 'sky', 'lavender'];
      let ownerColor = typeof stored?.ownerColor === 'string' && (palette.includes(stored.ownerColor) || /^#[0-9a-f]{6}$/i.test(stored.ownerColor)) ? stored.ownerColor.toLowerCase() : '';
      if (!ownerColor) {
        const b = new Uint8Array(1);
        (globalThis.crypto || {}).getRandomValues?.(b);
        ownerColor = palette[b[0] % palette.length];
        await chrome.storage.local.set({ ownerColor });
      }
      const items = stored?.items && typeof stored.items === 'object' && !Array.isArray(stored.items)
        ? stored.items
        : {};
      const prev = items[data.url] && typeof items[data.url] === 'object' ? items[data.url] : null;
      const now = Date.now();
      const end = prev?.manual ? prev.end : (data.end ?? prev?.end ?? null);
      const sent = prev && prev.end === end && Array.isArray(prev.sent) ? prev.sent : [];
      const history = prev && Array.isArray(prev.history) ? [...prev.history] : [];
      if (data.price && data.price !== history.at(-1)?.price) {
        history.push({ price: data.price, at: now });
      }

      const safeImg = ex.normalizeImageUrl(data.image) || ex.normalizeImageUrl(prev?.image || '');
      items[data.url] = {
        ...(prev || {}),
        url: data.url,
        title: data.title || prev?.title || data.url,
        price: data.price || prev?.price || '',
        shipping: data.shipping || prev?.shipping || '',
        handling: data.handling || prev?.handling || '',
        shippingEstimate: data.shippingEstimate || prev?.shippingEstimate || '',
        category: prev?.category || (typeof ex.categorizeItem === 'function' ? ex.categorizeItem(data) : 'Other'),
        ...(ownerColor ? { ownerColor } : (prev?.ownerColor ? { ownerColor: prev.ownerColor } : {})),
        image: safeImg || undefined,
        end,
        manual: Boolean(prev?.manual),
        sent,
        history,
        moved: prev?.end && end !== prev.end ? now : prev?.moved,
        updated: now,
        deleted: false
      };

      await chrome.storage.local.set({ items });
      try { chrome.runtime.sendMessage('tick'); } catch {}

      const parts = [];
      if (data.total) parts.push(`Total ${data.total}`);
      else if (data.price) parts.push(data.price);
      if (data.shippingEstimate && data.handling) parts.push(`ship ${data.shippingEstimate} + hand ${data.handling}`);
      if (end) parts.push(ex.formatLeft(end, now));
      pill.title = parts.length ? `Saved · ${parts.join(' · ')}` : 'Saved to Auction Radar';
      label.textContent = 'Saved ✓';
      pill.classList.add('saved');
      clearTimeout(resetTimer);
      resetTimer = setTimeout(() => {
        label.textContent = 'Save';
        pill.classList.remove('saved');
      }, 2800);
    } catch {
      label.textContent = 'Retry';
    }
  });

  closeBtn.addEventListener('click', () => {
    clearTimeout(resetTimer);
    host.remove();
  });

  (document.body || document.documentElement).appendChild(host);
})();
