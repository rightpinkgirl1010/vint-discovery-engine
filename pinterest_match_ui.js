/* Zero-key per-listing Pinterest match UI for Attic Radar (vint-discovery-engine). Zero Depop scraping. */
(function (root) {
  "use strict";
  function getEndpoint() {
    var base = (typeof window !== "undefined" && window.ATTIC_RADAR_API_URL ? String(window.ATTIC_RADAR_API_URL) : "").trim().replace(/\/+$/, "");
    return base + "/api/pinterest-match";
  }
  var STYLE_ID = "ar-pm-styles", FAB_ID = "arPmFab", MODAL_ID = "arPmModal", ENDPOINT = (typeof window !== "undefined" && window.ATTIC_RADAR_API_URL ? String(window.ATTIC_RADAR_API_URL).trim().replace(/\/+$/, "") : "") + "/api/pinterest-match", BTN_ATTR = "data-ar-pm-btn";
  var state = { init: false, obs: null, queued: false, ctrl: null, listing: null, dataUrl: "" };
  function safeUrl(v) {
    if (!v || typeof v !== "string") return "";
    try { var u = new URL(v.trim(), typeof location !== "undefined" ? location.href : "https://example.com"); return /^https?:$/.test(u.protocol) ? u.href : ""; } catch (_) { return ""; }
  }
  function safeImg(v) {
    if (!v || typeof v !== "string") return "";
    var s = v.trim();
    return /^data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$/i.test(s) ? s : safeUrl(s);
  }
  function injectCss(d) {
    if (!d.head || d.getElementById(STYLE_ID)) return;
    var s = d.createElement("style"); s.id = STYLE_ID;
    s.textContent =
      ".ar-pm-btn{appearance:none;border:1px solid rgba(190,18,60,.3);background:#fff5f6;color:#9f1239;border-radius:999px;padding:6px 11px;font:600 12px/1.2 system-ui,sans-serif;cursor:pointer}" +
      ".ar-pm-btn:hover{background:#ffe4e6}" +
      ".ar-pm-fab{position:fixed;right:16px;bottom:16px;z-index:900;border:0;border-radius:999px;padding:9px 14px;background:#be123c;color:#fff;font:600 12px/1.2 system-ui,sans-serif;box-shadow:0 6px 18px rgba(190,18,60,.28);opacity:.94;cursor:pointer}" +
      ".ar-pm-fab:hover{background:#9f1239;opacity:1}" +
      ".ar-pm-bd{position:fixed;inset:0;z-index:10020;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(15,23,42,.52)}" +
      ".ar-pm-bd[hidden]{display:none!important}" +
      ".ar-pm-dlg{width:min(660px,100%);max-height:88vh;display:flex;flex-direction:column;background:#fff;color:#18181b;border-radius:16px;box-shadow:0 24px 60px rgba(15,23,42,.28);overflow:hidden;font:400 14px/1.45 system-ui,sans-serif}" +
      ".ar-pm-hd{display:flex;justify-content:space-between;align-items:center;padding:14px 18px;border-bottom:1px solid #e4e4e7}" +
      ".ar-pm-hd h2{margin:0;font-size:16px;font-weight:700}.ar-pm-sub{margin:2px 0 0;font-size:12px;color:#52525b}" +
      ".ar-pm-x{border:1px solid #e4e4e7;background:#fff;color:#18181b;border-radius:999px;width:32px;height:32px;font-size:18px;cursor:pointer}" +
      ".ar-pm-body{padding:16px 18px;overflow-y:auto;display:grid;gap:12px}" +
      ".ar-pm-form{display:grid;gap:9px}.ar-pm-lbl{display:grid;gap:4px;font-size:12px;font-weight:600;color:#3f3f46}" +
      ".ar-pm-in{width:100%;box-sizing:border-box;border:1px solid #d4d4d8;border-radius:10px;padding:8px 11px;font:400 13px system-ui,sans-serif}" +
      ".ar-pm-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}" +
      ".ar-pm-go{border:0;border-radius:999px;padding:9px 16px;background:#be123c;color:#fff;font:600 13px system-ui,sans-serif;cursor:pointer}" +
      ".ar-pm-go:disabled{opacity:.6}.ar-pm-alt{border:1px solid #d4d4d8;border-radius:999px;padding:8px 13px;background:#fff;color:#18181b;font:500 12px system-ui,sans-serif;text-decoration:none}" +
      ".ar-pm-st{padding:9px 12px;border-radius:10px;font-size:13px;background:#f4f4f5;color:#27272a}.ar-pm-st[hidden]{display:none!important}" +
      ".ar-pm-st.err{background:#fef2f2;color:#991b1b;border:1px solid #fecaca}" +
      ".ar-pm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px}" +
      ".ar-pm-res{border:1px solid #e4e4e7;border-radius:12px;overflow:hidden;display:flex;flex-direction:column;background:#fff}" +
      ".ar-pm-res img{width:100%;aspect-ratio:4/3;object-fit:cover;background:#f4f4f5}" +
      ".ar-pm-rb{padding:8px 10px;display:grid;gap:4px;font-size:12px}.ar-pm-rt{font-weight:600}.ar-pm-rm{color:#52525b}" +
      ".ar-pm-rl{color:#be123c;font-weight:600;text-decoration:none}.ar-pm-note{font-size:11px;color:#71717a;margin:0}";
    d.head.appendChild(s);
  }
  function cardData(card) {
    var img = card.querySelector(".photo img"), a = card.querySelector("a.sale-link, a[href]");
    var txt = function (sel) { var e = card.querySelector(sel); return e ? e.textContent.trim() : ""; };
    return {
      title: txt("h3"), brand: txt(".card-kicker"), description: txt(".description"),
      price: txt(".price"), source: txt(".source"),
      imageUrl: safeImg(img ? (img.currentSrc || img.getAttribute("src") || "") : ""),
      url: safeUrl(a ? (a.getAttribute("href") || a.href || "") : ""), mode: "listing"
    };
  }
  function searchUrl(q) { return "https://www.pinterest.com/search/pins/?q=" + encodeURIComponent((q || "vintage handbag").trim()); }
  function normalize(data) {
    var arr = Array.isArray(data) ? data : (data && (data.matches || data.pins || data.results || data.items));
    return Array.isArray(arr) ? arr.filter(Boolean) : [];
  }
  function el(d, tag, cls, text) { var n = d.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function setStatus(d, msg, err) {
    var st = d.getElementById("arPmStatus"); if (!st) return;
    st.hidden = !msg; st.textContent = msg || ""; st.className = err ? "ar-pm-st err" : "ar-pm-st";
  }
  function render(d, items) {
    var g = d.getElementById("arPmResults"); if (!g) return; g.innerHTML = "";
    items.forEach(function (it) {
      var c = el(d, "article", "ar-pm-res"), im = safeImg(it.imageUrl || it.image || it.thumbnail || it.photoUrl || "");
      if (im) { var i = el(d, "img"); i.src = im; i.loading = "lazy"; i.alt = String(it.title || it.name || "Pin"); c.appendChild(i); }
      var b = el(d, "div", "ar-pm-rb");
      b.appendChild(el(d, "div", "ar-pm-rt", String(it.title || it.name || it.board || "Matched pin")));
      var raw = it.score != null ? it.score : (it.similarity != null ? it.similarity : it.confidence);
      var m = [];
      if (typeof raw === "number" && isFinite(raw)) m.push((raw > 0 && raw <= 1 ? Math.round(raw * 100) : Math.round(raw)) + "% match");
      if (it.board && it.board !== it.title) m.push(String(it.board));
      if (it.reason) m.push(String(it.reason));
      if (m.length) b.appendChild(el(d, "div", "ar-pm-rm", m.join(" · ")));
      var href = safeUrl(it.url || it.pinUrl || it.link || "");
      if (href) { var lk = el(d, "a", "ar-pm-rl", "Open pin"); lk.href = href; lk.target = "_blank"; lk.rel = "noopener noreferrer"; b.appendChild(lk); }
      c.appendChild(b); g.appendChild(c);
    });
  }
  function runMatch(inp) {
    var d = document, p = { zeroKey: true, mode: inp.mode || "url" };
    ["title", "brand", "description", "price", "source"].forEach(function (k) { if (inp[k]) p[k] = inp[k]; });
    if (inp.url) { p.url = inp.url; p.listingUrl = inp.url; }
    if (inp.imageUrl) { p.imageUrl = inp.imageUrl; p.photoUrl = inp.imageUrl; }
    if (inp.imageDataUrl) p.imageDataUrl = inp.imageDataUrl;
    var fb = d.getElementById("arPmFb"); if (fb) fb.href = searchUrl(p.title || p.brand || "");
    if (!p.url && !p.imageUrl && !p.imageDataUrl && !p.title) { setStatus(d, "Paste a URL, add a title hint, or upload a photo.", true); return; }
    var apiBase = (typeof window !== "undefined" && window.ATTIC_RADAR_API_URL ? String(window.ATTIC_RADAR_API_URL) : "").trim().replace(/\/+$/, "");
    if (!apiBase) { setStatus(d, "Pinterest matching API URL isn't configured (set window.ATTIC_RADAR_API_URL). You can still search Pinterest directly.", true); return; }
    var endpoint = apiBase + "/api/pinterest-match";
    if (state.ctrl) state.ctrl.abort();
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null; state.ctrl = ctrl;
    var go = d.getElementById("arPmGo"); if (go) go.disabled = true;
    render(d, []); setStatus(d, "Finding Pinterest matches...", false);
    fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p), signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { return r.text().then(function (t) { var j = null; try { j = t ? JSON.parse(t) : null; } catch (_) {} if (!r.ok) throw new Error((j && (j.error || j.message)) || ("Pinterest matching service returned HTTP " + r.status)); return j; }); })
      .then(function (j) {
        var list = normalize(j);
        if (!list.length) { setStatus(d, "No matches returned yet. Try Search Pinterest directly.", false); return; }
        setStatus(d, "Found " + list.length + " Pinterest match" + (list.length === 1 ? "" : "es") + ".", false);
        render(d, list);
      })
      .catch(function (e) { if (e && e.name === "AbortError") return; setStatus(d, ((e && e.message) || "Request failed") + " — you can still search Pinterest directly.", true); })
      .finally(function () { if (go) go.disabled = false; if (state.ctrl === ctrl) state.ctrl = null; });
  }
  function closeModal() {
    if (state.ctrl) { state.ctrl.abort(); state.ctrl = null; }
    var m = document.getElementById(MODAL_ID); if (m) { m.hidden = true; m.classList.remove("is-open"); }
  }
  function ensureModal(d) {
    var ex = d.getElementById(MODAL_ID); if (ex) return ex;
    var bd = el(d, "div", "ar-pm-bd modal-backdrop"); bd.id = MODAL_ID; bd.hidden = true; bd.setAttribute("role", "dialog"); bd.setAttribute("aria-modal", "true");
    var dlg = el(d, "div", "ar-pm-dlg"), hd = el(d, "div", "ar-pm-hd"), ht = el(d, "div");
    ht.appendChild(el(d, "h2", "", "Match Pinterest"));
    ht.appendChild(el(d, "p", "ar-pm-sub", "Zero-key matcher using card metadata, URL, or photo (zero Depop scraping)"));
    var x = el(d, "button", "ar-pm-x detail-close", "×"); x.type = "button"; x.setAttribute("aria-label", "Close"); x.onclick = closeModal;
    hd.appendChild(ht); hd.appendChild(x);
    var body = el(d, "div", "ar-pm-body"), form = el(d, "form", "ar-pm-form");
    var uL = el(d, "label", "ar-pm-lbl", "Listing or Image URL"), uI = el(d, "input", "ar-pm-in"); uI.id = "arPmUrl"; uI.type = "url"; uI.placeholder = "https://..."; uL.appendChild(uI);
    var tL = el(d, "label", "ar-pm-lbl", "Title / Style Hint (optional)"), tI = el(d, "input", "ar-pm-in"); tI.id = "arPmTitle"; tI.type = "text"; tI.placeholder = "vintage leather shoulder bag"; tL.appendChild(tI);
    var fL = el(d, "label", "ar-pm-lbl", "Or Upload a Photo"), fI = el(d, "input", "ar-pm-in"); fI.id = "arPmFile"; fI.type = "file"; fI.accept = "image/*";
    fI.onchange = function () {
      var f = fI.files && fI.files[0]; if (!f) { state.dataUrl = ""; return; }
      var r = new FileReader(); r.onload = function () { state.dataUrl = safeImg(typeof r.result === "string" ? r.result : ""); }; r.readAsDataURL(f);
    };
    fL.appendChild(fI);
    var row = el(d, "div", "ar-pm-row"), go = el(d, "button", "ar-pm-go", "Find Pinterest Matches"); go.id = "arPmGo"; go.type = "submit";
    var fb = el(d, "a", "ar-pm-alt", "Search Pinterest directly"); fb.id = "arPmFb"; fb.target = "_blank"; fb.rel = "noopener noreferrer"; fb.href = searchUrl("");
    row.appendChild(go); row.appendChild(fb);
    form.appendChild(uL); form.appendChild(tL); form.appendChild(fL); form.appendChild(row);
    form.onsubmit = function (ev) {
      ev.preventDefault();
      var uv = safeUrl(uI.value), isImg = /\.(?:png|jpe?g|webp|gif)(?:\?|$)/i.test(uv), l = state.listing || {};
      runMatch({ title: tI.value.trim(), url: isImg ? "" : uv, imageUrl: isImg ? uv : (l.imageUrl || ""), imageDataUrl: state.dataUrl, brand: l.brand, description: l.description, price: l.price, source: l.source, mode: state.dataUrl ? "photo" : (state.listing ? "listing" : "url") });
    };
    var st = el(d, "div", "ar-pm-st"); st.id = "arPmStatus"; st.hidden = true; st.setAttribute("role", "status"); st.setAttribute("aria-live", "polite");
    var res = el(d, "div", "ar-pm-grid"); res.id = "arPmResults";
    body.appendChild(form); body.appendChild(st); body.appendChild(res);
    body.appendChild(el(d, "p", "ar-pm-note", "Calls POST " + getEndpoint() + " directly — zero API keys, zero Depop scraping."));
    dlg.appendChild(hd); dlg.appendChild(body); bd.appendChild(dlg);
    bd.onclick = function (ev) { if (ev.target === bd) closeModal(); };
    d.body.appendChild(bd); return bd;
  }
  function openModal(listing) {
    var d = document; injectCss(d); var m = ensureModal(d);
    state.listing = listing || null; state.dataUrl = "";
    d.getElementById("arPmFile").value = ""; render(d, []); setStatus(d, "", false);
    d.getElementById("arPmUrl").value = listing ? (listing.url || listing.imageUrl || "") : "";
    d.getElementById("arPmTitle").value = listing ? (listing.title || "") : "";
    d.getElementById("arPmFb").href = searchUrl(listing ? (listing.title || listing.brand || "") : "");
    m.hidden = false; m.classList.add("is-open");
    if (listing && (listing.imageUrl || listing.url || listing.title)) runMatch(listing);
    else d.getElementById("arPmUrl").focus();
  }
  function enhanceCard(card) {
    if (!card || card.querySelector("[" + BTN_ATTR + "]")) return;
    var b = el(card.ownerDocument || document, "button", "ar-pm-btn", "Match Pinterest");
    b.type = "button"; b.setAttribute(BTN_ATTR, "1");
    b.onclick = function (ev) { ev.preventDefault(); ev.stopPropagation(); openModal(cardData(card)); };
    (card.querySelector(".card-actions") || card.querySelector(".card-body") || card).appendChild(b);
  }
  function scan() { document.querySelectorAll("article.card").forEach(enhanceCard); }
  function init() {
    if (typeof document === "undefined" || !document.body || state.init) return;
    state.init = true; document.documentElement.dataset.arPinterestMatchUiLoaded = "ready";
    injectCss(document);
    if (!document.getElementById(FAB_ID)) {
      var fab = el(document, "button", "ar-pm-fab", "Match URL / Photo");
      fab.id = FAB_ID; fab.type = "button"; fab.setAttribute("aria-label", "Match URL or photo to Pinterest");
      fab.onclick = function () { openModal(null); }; document.body.appendChild(fab);
    }
    scan();
    if (typeof MutationObserver === "function") {
      state.obs = new MutationObserver(function () {
        if (state.queued) return; state.queued = true;
        setTimeout(function () { state.queued = false; scan(); }, 16);
      });
      state.obs.observe(document.body, { childList: true, subtree: true });
    }
  }
  root.AtticRadarPinterestMatchUI = { ENDPOINT: ENDPOINT, init: init, openModal: openModal, closeModal: closeModal, scan: scan };
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true }); else init();
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
