/* Collector's Workbench — operational controls for the static GitHub Pages app. */
(function(){
  "use strict";
  var REPO="rightpinkgirl1010/vint-discovery-engine",ROOT="collectorWorkbench";
  function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
  function date(v){if(!v)return "No published run yet";var d=new Date(v);return Number.isNaN(d.getTime())?"No published run yet":d.toLocaleString();}
  function init(){
    var panel=document.querySelector("#collection .market-panel");if(!panel||document.getElementById(ROOT))return;
    var root=document.createElement("section");root.id=ROOT;root.className="cw-workbench";root.setAttribute("aria-labelledby","cwTitle");
    root.innerHTML='<div class="cw-head"><div><div class="cw-eyebrow">Phase 3 · Collector operations</div><h3 id="cwTitle">Collector’s Workbench</h3><p>Run the permitted collection and matching workflows, inspect the latest published snapshot, and keep manual searches separate from automated inventory.</p></div><span class="cw-cadence">Scheduled collection · hourly</span></div>'+
      '<div class="cw-actions"><a class="cw-primary" href="https://github.com/'+REPO+'/actions/workflows/collect.yml" target="_blank" rel="noopener">Open collector workflow ↗</a><a href="https://github.com/'+REPO+'/actions/workflows/match-pinterest.yml" target="_blank" rel="noopener">Open Pinterest matching ↗</a><a href="https://github.com/'+REPO+'/actions" target="_blank" rel="noopener">View run history ↗</a><a href="sources.json" target="_blank" rel="noopener">Inspect source configuration ↗</a></div>'+
      '<div class="cw-run-guide"><strong>How to start a manual run</strong><ol><li>Open the collector workflow.</li><li>Choose <b>Run workflow</b> in GitHub Actions.</li><li>Wait for the run to finish; the site updates when Pages deploys.</li></ol><span>This static site cannot dispatch authenticated GitHub Actions jobs itself. These controls open the official workflow page; they do not claim a run has started.</span></div>'+
      '<div class="cw-snapshot" aria-live="polite"><div><span>Published inventory</span><strong id="cwListings">Loading…</strong></div><div><span>Source records</span><strong id="cwSources">—</strong></div><div><span>Snapshot timestamp</span><strong id="cwUpdated">—</strong></div><div><span>Qualified Pinterest matches</span><strong id="cwMatches">—</strong></div></div>'+
      '<div class="cw-links"><a href="data/listings.json" target="_blank" rel="noopener">Open published inventory JSON ↗</a><a href="data/model_recognition.json" target="_blank" rel="noopener">Open model recognition output ↗</a><a href="data/estate_intelligence.json" target="_blank" rel="noopener">Open estate intelligence output ↗</a></div>'+
      '<p class="cw-note">Collection policy: official APIs and permitted RSS/Atom feeds only. Blocked or unauthorized sources remain visible as blocked/manual; no access challenges are bypassed. Search links and browser-local saved hunts do not increase collected listing counts.</p>';
    var tools=panel.querySelector(".market-tools");panel.insertBefore(root,tools||null);
    fetch("data/listings.json?t="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw new Error("snapshot unavailable");return r.json();}).then(function(data){
      var rows=Array.isArray(data.listings)?data.listings:[],sources=Array.isArray(data.sources)?data.sources:[];
      var matches=rows.reduce(function(n,x){return n+(Array.isArray(x.pinMatches)?x.pinMatches.filter(function(m){return m&&m.qualified_visual_match===true&&!m.image_reuse_warning;}).length:0);},0);
      root.querySelector("#cwListings").textContent=rows.length.toLocaleString();
      root.querySelector("#cwSources").textContent=sources.length.toLocaleString();
      root.querySelector("#cwUpdated").textContent=date(data.updated);
      root.querySelector("#cwMatches").textContent=matches.toLocaleString();
    }).catch(function(){root.querySelector("#cwListings").textContent="Unavailable";root.querySelector("#cwUpdated").textContent="Snapshot could not load";});
    if(!document.getElementById("ar-marketplace-hunt-loader")){
      var script=document.createElement("script");script.id="ar-marketplace-hunt-loader";script.src="marketplace_hunt_studio.js";script.defer=true;document.head.appendChild(script);
    }
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();