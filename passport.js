/* Fit Passport, pass feedback and one closet. Synced through the Worker with a family code. */
(function () {
  "use strict";
  var KEY = "ar-passport-v1", CODE = "ar-family-code", ME = "ar-profile";
  var API = (window.ATTIC_RADAR_API_URL || "") + "/api/closet";
  var doc = read(), listings = {}, brands = [], timer, syncPoll;
  var FIELDS = [["name","Name"],["quickSize","Usual clothing size"],["topSize","Top size (optional override)"],["bottomSize","Bottoms size (optional override)"],["dressSize","Dress size (optional override)"],["fitPref","Preferred fit"],["shoe","US shoe size"],["width","Shoe width (M, W, WW)"],["foot","Foot length (in)"],["footw","Foot width (in)"],["calf","Calf (in)"],["bust","Bust/chest (in)"],["waist","Waist (in)"],["hips","Hips (in)"],["inseam","Inseam (in)"]];
  var REASONS = ["color","price","won’t fit","not my style"];
  var COLORS = /\b(black|brown|tan|red|burgundy|pink|blue|green|white|cream|purple|silver|gold|gray|yellow|orange)\b/g;
  var SHOE = /\b(shoes?|boots?(?![ -]cut)|heels?|sneakers?|loafers?|sandals?|mules?|pumps?|mary janes?)\b/i;
  function read() { var d; try { d = JSON.parse(localStorage.getItem(KEY)); } catch (_) {} return Object.assign({profiles:{}, passes:{}, bought:{}, likes:{}}, d); }
  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
  function num(v) { return Number(String(v == null ? "" : v).replace(/[^0-9.]/g, "")) || 0; }
  function live(map) { return Object.keys(map).filter(function (k) { return !map[k].deleted; }).map(function (k) { return Object.assign({id:k}, map[k]); }); }
  function me() { var all = live(doc.profiles); return all.filter(function (p) { return p.id === localStorage.getItem(ME); })[0] || all[0]; }
  function who() { return (me() || {}).id || ""; }
  function passes() { return live(doc.passes).filter(function (p) { return p.who === who(); }); }
  function put(map, id, value) { doc[map][id] = Object.assign({}, value, {t: Date.now()}); persist(); }
  function persist() { try { localStorage.setItem(KEY, JSON.stringify(doc)); } catch (_) {} clearTimeout(timer); timer = setTimeout(sync, 800); decorate(true); }
  function status(text) { var el = document.getElementById("arSync"); if (el) el.textContent = text; }
  function sync() {
    var code = localStorage.getItem(CODE);
    if (!code) return status("Saved on this device only. Add a family code to sync.");
    fetch(API, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({code:code, doc:doc})})
      .then(function (r) { if (!r.ok) throw Error(); return r.json(); })
      .then(function (r) {
        Object.keys(doc).forEach(function (m) { Object.keys(r.doc[m] || {}).forEach(function (k) { if (!doc[m][k] || r.doc[m][k].t > doc[m][k].t) doc[m][k] = r.doc[m][k]; }); });
        localStorage.setItem(KEY, JSON.stringify(doc)); status("Synced " + new Date().toLocaleTimeString()); draw(); decorate(true);
      }).catch(function () { status("Sync unavailable (is the updated Worker deployed?). Saved on this device."); });
  }
  /* Feedback loop: what you pass on lowers the rank of similar things. */
  function words(x) { return (x.title || "").toLowerCase().match(/[a-z]{4,}/g) || []; }
  function penalty(x) {
    if (!x) return 0;
    var total = 0;
    passes().forEach(function (p) {
      if (p.item === String(x.id)) { total += 1000; return; }
      var shared = words(x).filter(function (w) { return (p.words || []).indexOf(w) > -1; }).length;
      if (p.reason === "color") total += ((x.title || "").toLowerCase().match(COLORS) || []).some(function (c) { return (p.colors || []).indexOf(c) > -1; }) ? 3 : 0;
      else if (p.reason === "price") total += shared && num(x.price) >= p.price ? 3 : 0;
      else if (p.reason === "won’t fit") total += p.brand && (x.title || "").toLowerCase().indexOf(p.brand) > -1 ? 4 : 0;
      else total += shared >= 2 ? shared : 0;
    });
    return total;
  }
  function brandOf(x) { var t = ((x.title || "") + " " + (x.brand || "")).toLowerCase(); return String(x.brand || brands.filter(function (b) { return t.indexOf(b) > -1; })[0] || "").toLowerCase(); }
  /* Size labels are approximate cross-brand evidence, never a promise that a garment fits. */
  function sizeRank(value) {
    var s = String(value || "").toUpperCase().replace(/\s+/g, "").replace(/W$/, "");
    if (!s) return null;
    var ranks = {"XXS":2,"XS":3,"S":4,"SMALL":4,"M":6,"MEDIUM":6,"L":8,"LARGE":8,"XL":9,"X-LARGE":9,"1X":9,"XXL":10,"2XL":10,"2X":10,"XXXL":11,"3XL":11,"3X":11,"XXXXL":12,"4XL":12,"4X":12,"5XL":13,"5X":13};
    if (Object.prototype.hasOwnProperty.call(ranks,s)) return ranks[s];
    var n = Number(s);
    return Number.isFinite(n) && n >= 0 && n <= 30 ? 1 + n / 2 : null;
  }
  function extractSize(text) {
    var m = String(text || "").match(/\b(?:size|sz)\s*[:#.-]?\s*(XXXXL|XXXL|XXL|XXS|5XL|4XL|3XL|2XL|1XL|5X|4X|3X|2X|1X|XS|XL|S|M|L|(?:0|[1-9]|[12][0-9]|30)W?)\b/i);
    return m ? m[1].toUpperCase().replace(/W$/,"") : "";
  }
  function sizeComparison(listed, usual) {
    var a = sizeRank(listed), b = sizeRank(usual);
    if (a === null || b === null) return "";
    var delta = a - b;
    if (Math.abs(delta) < 0.01) return "Listed size is in your usual size range";
    var steps = Math.max(1, Math.round(Math.abs(delta)));
    return "Listed size is about " + steps + " size step" + (steps === 1 ? "" : "s") + (delta < 0 ? " smaller" : " larger") + " than your usual size";
  }
  function apparelField(text) {
    if (/\b(dress|gown|romper|jumpsuit)\b/i.test(text)) return "dressSize";
    if (/\b(jeans?|pants?|trousers?|shorts?|skirts?)\b/i.test(text)) return "bottomSize";
    return "topSize";
  }
  function fit(x) {
    var p = me(), t = (x.title || "") + " " + (x.description || "");
    if (!p) return "";
    var ran = live(doc.bought).filter(function (b) { return b.profile === p.id && b.fit === "small" && b.brand && b.brand === brandOf(x); }).length;
    var note = ran ? " · brand ran small for you" : "";
    if (SHOE.test(x.title || "")) {
      var insole = t.match(/insole[^0-9]{0,15}(\d{1,2}(\.\d+)?)/i), size = t.match(/\b(?:size|sz)\.?\s*(\d{1,2}(\.5)?)(?!\d)/i);
      if (insole && num(p.foot)) return (num(insole[1]) - num(p.foot) >= 0.2 ? "Likely fits" : num(insole[1]) >= num(p.foot) ? "Tight" : "Too small") + note;
      if (size && num(p.shoe) && num(size[1]) < 20) {
        var diff = num(size[1]) - num(p.shoe);
        if (Math.abs(diff) > 0.5) return "Wrong size";
        return (diff < 0 || (/w/i.test(p.width || "") && !/\bwide\b|\d\s*ww?\b/i.test(t)) ? "May be tight" : "Likely fits") + note;
      }
    } else {
      var group = apparelField(t), usual = p[group] || p.quickSize, listed = extractSize(t);
      if (listed && usual) {
        var comparison = sizeComparison(listed, usual);
        var pref = String(p.fitPref || "").toLowerCase(), cut = "";
        if (pref === "relaxed" && /\b(slim|skinny|fitted|bodycon)\b/i.test(t)) cut = " · cut may be slimmer than you prefer";
        if (pref === "fitted" && /\b(oversized|oversize|relaxed|boxy)\b/i.test(t)) cut = " · cut may be looser than you prefer";
        if (comparison) return comparison + cut + note + " · check the seller’s measurements";
      }
      var waist = t.match(/waist[^0-9]{0,15}(\d{2}(\.\d+)?)/i);
      if (waist && num(p.waist)) { var room = num(waist[1]) * (num(waist[1]) < 25 ? 2 : 1) - num(p.waist); return room < -0.5 ? "Measured waist appears smaller than yours" : room < 1 ? "Waist may feel snug" : room > 5 ? "Waist may feel roomy" : "Waist measurement is close" + note; }
    }
    return "Fit: can’t tell" + note;
  }
  function question(x) { return "Hi! Could you measure " + (SHOE.test(x.title || "") ? "the insole length and the widest part of the sole" : "the waist, chest and length laid flat") + " for “" + x.title + "”? Thank you!"; }
  function decorate(refresh) {
    document.querySelectorAll("[data-save],[data-bag-like],[data-shoe-like]").forEach(function (b) {
      var card = b.closest("article"), id = b.getAttribute("data-save") || b.getAttribute("data-bag-like") || b.getAttribute("data-shoe-like"), x = listings[id];
      if (!card || !x || (card.arDone && !refresh) || card.closest("#passport")) return;
      card.arDone = true;
      var old = card.querySelector(".ar-pp"); if (old) old.remove();
      var row = document.createElement("div"); row.className = "ar-pp"; row.dataset.id = id;
      var verdict = fit(x);
      row.innerHTML = (verdict ? "<b>" + esc(verdict) + "</b> " : "") + (/can’t tell/.test(verdict) ? '<button data-ask>Ask seller</button>' : "") +
        '<button data-bought>Bought it</button><select data-pass aria-label="Not for me"><option value="">✕ Not for me…</option>' + REASONS.map(function (r) { return "<option>" + r + "</option>"; }).join("") + "</select>";
      card.appendChild(row);
      var passed = doc.passes[who() + "|" + id];
      card.style.opacity = passed && !passed.deleted ? ".35" : "";
    });
  }
  function item(x) { return {title:x.title, url:x.url, price:num(x.price), brand:brandOf(x), words:words(x), colors:(x.title || "").toLowerCase().match(COLORS) || []}; }
  function draw() {
    var box = document.getElementById("passport"); if (!box || box.contains(document.activeElement) && document.activeElement.tagName === "INPUT") return;
    var p = me() || {}, seen = {};
    var want = live(doc.likes).filter(function (x) { if (doc.bought[x.id] && !doc.bought[x.id].deleted) return false; return !seen[x.id] && (seen[x.id] = 1); });
    var got = live(doc.bought);
    function sum(a) { return a.reduce(function (s, x) { return s + num(x.price); }, 0); }
    function line(x, extra) { return '<li data-id="' + esc(x.id) + '"><a href="' + esc(/^https?:/.test(x.url) ? x.url : "#") + '" target="_blank" rel="noopener">' + esc(x.title) + "</a> $" + num(x.price).toFixed(0) + " " + extra + "</li>"; }
    function fieldHtml(f) {
      if (f[0] === "fitPref") return "<label>" + f[1] + '<select data-f="fitPref"><option value="">No preference</option>' + ["relaxed","regular","fitted"].map(function (v) { return '<option value="' + v + '"' + (p.fitPref === v ? " selected" : "") + '>' + v.charAt(0).toUpperCase() + v.slice(1) + '</option>'; }).join("") + "</select></label>";
      var placeholder = f[0] === "quickSize" ? "e.g. 18W or 2X" : (/Size/.test(f[1]) ? "e.g. 2X, 18W, XL" : "");
      return "<label>" + f[1] + '<input data-f="' + f[0] + '" list="arSizeOptions" value="' + esc(p[f[0]] || "") + '" placeholder="' + placeholder + '"></label>';
    }
    var primaryFields = FIELDS.filter(function(f){return ["name","quickSize","shoe","fitPref"].indexOf(f[0]) >= 0;});
    var advancedFields = FIELDS.filter(function(f){return ["name","quickSize","shoe","fitPref"].indexOf(f[0]) < 0;});
    box.innerHTML = '<div class="ar-box"><h3>Fit Passport</h3><select id="arWho">' + live(doc.profiles).map(function (q) { return '<option value="' + q.id + '"' + (q.id === p.id ? " selected" : "") + ">" + esc(q.name || "Unnamed") + "</option>"; }).join("") + '</select> <button id="arNew">+ Add person</button><p class="ar-size-help">Start with one usual clothing size. Attic Radar uses it as a fallback for tops, bottoms and dresses. Add separate sizes only when they differ. Shoe size is separate.</p><div class="ar-fields">' +
      primaryFields.map(fieldHtml).join("") + '</div><details class="ar-size-details"><summary>Optional: separate clothing sizes and body measurements</summary><div class="ar-fields">' + advancedFields.map(fieldHtml).join("") + '</div></details><datalist id="arSizeOptions">' + ["00","0","2","4","6","8","10","12","14","16","18","20","22","24","26","28","30","XS","S","M","L","XL","1X","2X","3X","4X","5X","10W","12W","14W","16W","18W","20W","22W","24W","26W","28W","30W"].map(function (v) { return '<option value="' + v + '">'; }).join("") + '</datalist><button id="arSave">Save passport</button></div>' +
      '<div class="ar-box"><h3>Sync across devices</h3><p>Use the same long family code on each device. Anyone with the code can read these measurements.</p><input id="arCode" type="password" placeholder="At least 12 characters" value="' + esc(localStorage.getItem(CODE) || "") + '"> <button id="arLink">Sync</button><p id="arSync"></p></div>' +
      '<div class="ar-box"><h3>One closet</h3><p>Wanted: <b>$' + sum(want).toFixed(0) + "</b> · Bought: <b>$" + sum(got).toFixed(0) + "</b></p><h4>Wanted</h4><ul>" + want.map(function (x) { return line(x, "<button data-buy>Bought it</button>"); }).join("") + "</ul><h4>Bought</h4><ul>" +
      got.map(function (x) { return line(x, '<select data-how><option value="">How did it fit?</option><option value="great"' + (x.fit === "great" ? " selected" : "") + '>Fit great</option><option value="small"' + (x.fit === "small" ? " selected" : "") + ">Ran small</option></select> <button data-unbuy>Undo</button>"); }).join("") + "</ul><h4>Passed on: " + passes().length + '</h4><button id="arUndo">Undo last pass</button></div>';
  }
  function collectLikes() {
    var found = [], favs = [];
    // Bag and shoe hearts come from the public shared favorites API below, never browser-local caches.
    document.querySelectorAll('[data-save][aria-pressed="true"],#savedGrid [data-save]').forEach(function (b) { favs.push(b.getAttribute("data-save")); });
    fetch((window.ATTIC_RADAR_API_URL || "") + "/api/favorites").then(function (r) { return r.json(); }).then(function (r) { return r.ids || []; }).catch(function () { return []; }).then(function (ids) {
      ids.concat(favs).forEach(function (i) { if (listings[i]) found.push(listings[i]); });
      var changed = false;
      found.forEach(function (x) { if (!doc.likes[x.id]) { doc.likes[x.id] = Object.assign(item(x), {t:Date.now()}); changed = true; } });
      if (changed) persist(); draw();
    });
  }
  function buy(id) { var x = listings[id] || doc.likes[id]; if (x) put("bought", id, Object.assign(item(x), {profile:(me() || {}).id})); draw(); }
  document.addEventListener("click", function (e) {
    var t = e.target, row = t.closest("[data-id]"), id = row && row.dataset.id;
    if (t.matches("[data-bought],[data-buy]")) buy(id);
    if (t.matches("[data-unbuy]")) { put("bought", id, {deleted:true}); draw(); }
    if (t.matches("[data-ask]")) { var q = question(listings[id]); (navigator.clipboard ? navigator.clipboard.writeText(q) : Promise.reject()).then(function () { t.textContent = "Question copied"; }, function () { t.textContent = q; }); }
    if (t.id === "arNew") { var n = "p" + Date.now(); put("profiles", n, {name:"New person"}); localStorage.setItem(ME, n); draw(); }
    if (t.id === "arSave") { var p = {}; document.querySelectorAll("#passport [data-f]").forEach(function (i) { p[i.dataset.f] = i.value.trim().slice(0, 40); }); var k = (me() || {}).id || "p" + Date.now(); localStorage.setItem(ME, k); t.blur(); put("profiles", k, p); draw(); }
    if (t.id === "arLink") { var c = document.getElementById("arCode").value.trim(); if (c && c.length < 12) return status("Use at least 12 characters."); localStorage.setItem(CODE, c); sync(); }
    if (t.id === "arUndo") { var last = passes().sort(function (a, b) { return b.t - a.t; })[0]; if (last) put("passes", last.id, {deleted:true}); draw(); }
    if (t.closest("[data-like],[data-save],[data-bag-like],[data-shoe-like]")) setTimeout(collectLikes, 600);
  });
  document.addEventListener("change", function (e) {
    var t = e.target, row = t.closest("[data-id]"), id = row && row.dataset.id;
    if (t.matches("[data-pass]") && t.value && listings[id]) put("passes", who() + "|" + id, Object.assign(item(listings[id]), {reason:t.value, item:id, who:who()}));
    if (t.matches("[data-how]")) put("bought", id, Object.assign({}, doc.bought[id], {fit:t.value}));
    if (t.id === "arWho") { localStorage.setItem(ME, t.value); var selected=me(); if(window.AtticRadarTrunk&&selected)window.AtticRadarTrunk.setWho(selected.name==="Sister"?"Sister":"Me"); draw(); decorate(true); }
  });
  /* Re-order grids so passed and similar items sink, keeping Show more at the end. */
  function sink() {
    if (!passes().length) return;
    document.querySelectorAll("#recentGrid,#allGrid,#matchesGrid,.ar-bag-carousel").forEach(function (g) {
      var cards = [].slice.call(g.children).filter(function (c) { return !c.matches("button[data-more]"); });
      var scored = cards.map(function (c, i) { var r = c.querySelector(".ar-pp"); return [r ? penalty(listings[r.dataset.id]) : 0, i, c]; });
      var sorted = scored.slice().sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
      if (sorted.some(function (s, i) { return s[2] !== cards[i]; })) sorted.forEach(function (s) { g.appendChild(s[2]); });
      var moreBtn = g.querySelector(":scope > button[data-more]");
      if (moreBtn) g.appendChild(moreBtn);
    });
  }
  function start() {
    var nav = document.querySelector("aside nav"), main = document.querySelector("main");
    if (!nav || !main) return;
    var initialProfile=me(); if(window.AtticRadarTrunk&&initialProfile)window.AtticRadarTrunk.setWho(initialProfile.name==="Sister"?"Sister":"Me");
    var style = document.createElement("style");
    style.textContent = ".ar-pp{display:flex;flex-wrap:wrap;gap:6px;padding:8px;font-size:12px}.ar-pp button,.ar-pp select{font-size:12px}.ar-box{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:14px}.ar-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0}.ar-fields input{display:block;width:100%;box-sizing:border-box;padding:8px}.ar-size-help{font-size:12px;color:var(--muted);margin:10px 0}.ar-size-details{margin:10px 0;padding:10px 12px;border:1px solid var(--line);border-radius:9px}.ar-size-details summary{cursor:pointer;font-weight:600;font-size:12px}.ar-box li{margin:6px 0}";
    document.head.appendChild(style);
    var button = nav.querySelector("button").cloneNode(false); button.removeAttribute("data-view"); button.classList.remove("active"); button.id = "arPassportNav"; button.textContent = "📏 Fit Passport & Closet"; nav.appendChild(button);
    var view = document.createElement("section"); view.className = "view"; view.id = "passport"; main.appendChild(view);
    button.addEventListener("click", function () {
      document.querySelectorAll(".view,aside nav button").forEach(function (el) { el.classList.remove("active"); });
      view.classList.add("active"); button.classList.add("active"); collectLikes(); draw(); sync();
    });
    var topActions = document.querySelector(".top-actions");
    if (topActions && !document.getElementById("arQuickSize")) {
      var quickSize = document.createElement("button");
      quickSize.type = "button";
      quickSize.id = "arQuickSize";
      quickSize.className = "pill-btn";
      quickSize.textContent = "Set my sizes";
      quickSize.addEventListener("click", function () {
        button.click();
        view.scrollIntoView({behavior:"smooth", block:"start"});
      });
      topActions.insertBefore(quickSize, topActions.firstChild);
    }
    nav.addEventListener("click", function (e) { if (!button.contains(e.target)) button.classList.remove("active"); });
    /* Refresh the shared closet while this page is open; reconcile again when returning to the tab. */
    if (!syncPoll) syncPoll = setInterval(function () {
      if (document.visibilityState !== "hidden" && localStorage.getItem(CODE)) sync();
    }, 60000);
    window.addEventListener("focus", function () { if (localStorage.getItem(CODE)) sync(); });
    window.addEventListener("storage", function (e) {
      if (e.key === KEY) { doc = read(); draw(); decorate(true); }
    });
    window.addEventListener("attic-radar:favorites-updated", function () { collectLikes(); });
    function get(u) { return fetch(u).then(function (r) { return r.json(); }).catch(function () { return {}; }); }
    Promise.all([get("data/listings.json"), get("data/bag_intelligence.json"), get("data/shoe_guide.json")]).then(function (d) {
      (d[0].listings || []).concat(d[1].tracked_listings || []).forEach(function (x) { listings[x.id] = x; });
      brands = (d[2].brands || []).concat(d[1].price_guides || []).map(function (b) { return String(b.name || b.brand || "").toLowerCase(); }).filter(Boolean);
      decorate(); sink(); sync();
      var wait; new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(function () { decorate(); sink(); }, 150); }).observe(main, {childList:true, subtree:true});
    });
  }
  function syncForDiscovery() {
    var code = localStorage.getItem(CODE);
    if (!code || !API) return Promise.resolve(false);
    return fetch(API, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({code:code, doc:doc})})
      .then(function (r) { if (!r.ok) throw Error(); return r.json(); })
      .then(function (r) {
        Object.keys(doc).forEach(function (m) { Object.keys((r.doc || {})[m] || {}).forEach(function (k) { if (!doc[m][k] || r.doc[m][k].t > doc[m][k].t) doc[m][k] = r.doc[m][k]; }); });
        localStorage.setItem(KEY, JSON.stringify(doc));
        return true;
      }).catch(function () { return false; });
  }
  function selectProfile(name){doc=read();var p=live(doc.profiles).filter(function(x){return String(x.name||"").toLowerCase()===String(name||"").toLowerCase();})[0];if(!p)return false;localStorage.setItem(ME,p.id);if(window.AtticRadarTrunk)window.AtticRadarTrunk.setWho(p.name==="Sister"?"Sister":"Me");return true;}
  window.ArPassport = {penalty:penalty, fit:fit, profile:function(){doc=read();var p=me();return p?Object.assign({},p):null;}, selectProfile:selectProfile, refresh:function(){doc=read();return true;}, syncForDiscovery:syncForDiscovery, sizeRank:sizeRank, extractSize:extractSize, sizeComparison:sizeComparison, apparelField:apparelField};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
