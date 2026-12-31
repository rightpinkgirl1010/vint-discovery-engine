/* Source Intelligence Dashboard — reports only collector-published facts. */
(function(){
  "use strict";
  var ROOT="sourceIntelligenceDashboard",DATA="data/listings.json";
  var state={rows:[],query:"",status:"all",category:"all",sort:"active"};
  function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
  function num(v){var n=Number(v);return Number.isFinite(n)?n:0;}
  function date(v){if(!v)return "Not reported";var d=new Date(v);return Number.isNaN(d.getTime())?"Not reported":d.toLocaleString();}
  function norm(v){return String(v||"unknown").toLowerCase().replace(/[^a-z0-9_-]/g,"");}
  function category(s){return String(s.category||"Marketplace & connected feeds");}
  function metrics(rows){
    var active=rows.reduce(function(n,s){return n+num(s.count);},0);
    var discovered=rows.reduce(function(n,s){return n+num(s.discovered_count==null?s.count:s.discovered_count);},0);
    var retained=rows.reduce(function(n,s){return n+num(s.retained_unverified_count);},0);
    var excluded=rows.reduce(function(n,s){return n+num(s.excluded_count);},0);
    var ok=rows.filter(function(s){return ["ok","snapshot"].indexOf(norm(s.status))>=0;}).length;
    var issue=rows.filter(function(s){return ["error","unavailable","blocked","not_configured","off","degraded","stale","partial"].indexOf(norm(s.status))>=0;}).length;
    return {active:active,discovered:discovered,retained:retained,excluded:excluded,ok:ok,issue:issue};
  }
  function filtered(){
    return state.rows.filter(function(s){
      var hay=[s.name,s.message,category(s),s.status].join(" ").toLowerCase();
      return (!state.query||hay.indexOf(state.query)>=0)&&
        (state.status==="all"||norm(s.status)===state.status)&&
        (state.category==="all"||category(s)===state.category);
    }).sort(function(a,b){
      if(state.sort==="name")return String(a.name||"").localeCompare(String(b.name||""));
      if(state.sort==="status")return norm(a.status).localeCompare(norm(b.status))||String(a.name||"").localeCompare(String(b.name||""));
      if(state.sort==="recent")return (Date.parse(b.checked||"")||0)-(Date.parse(a.checked||"")||0);
      return num(b.count)-num(a.count)||String(a.name||"").localeCompare(String(b.name||""));
    });
  }
  function render(){
    var root=document.getElementById(ROOT);if(!root)return;
    var activeId=root.contains(document.activeElement)?document.activeElement.id:"";var caret=activeId&&typeof document.activeElement.selectionStart==="number"?document.activeElement.selectionStart:null;
    var m=metrics(state.rows),rows=filtered();
    var categories=Array.from(new Set(state.rows.map(category))).sort();
    var statuses=Array.from(new Set(state.rows.map(function(s){return norm(s.status);}))).sort();
    root.innerHTML=
      '<div class="si-head"><div><div class="si-eyebrow">Phase 3 · Source intelligence</div><h3>Know what the collector actually found.</h3><p>Source-by-source status from the latest published inventory snapshot. Discovered feed rows, eligible listings, retained unverified rows and exclusions are kept separate.</p></div><a class="si-report-link" href="data/listings.json" target="_blank" rel="noopener">Open raw snapshot ↗</a></div>'+
      '<div class="si-metrics">'+
      '<div><strong>'+m.active.toLocaleString()+'</strong><span>source-reported eligible</span></div>'+
      '<div><strong>'+m.discovered.toLocaleString()+'</strong><span>feed rows discovered</span></div>'+
      '<div><strong>'+m.retained.toLocaleString()+'</strong><span>retained unverified</span></div>'+
      '<div><strong>'+m.excluded.toLocaleString()+'</strong><span>excluded by filters</span></div>'+
      '<div><strong>'+m.ok+'</strong><span>sources working</span></div>'+
      '<div><strong>'+m.issue+'</strong><span>sources need review</span></div></div>'+
      '<div class="si-controls"><label>Find source<input id="siSearch" type="search" maxlength="100" placeholder="Search name, category, status…"></label><label>Status<select id="siStatus"><option value="all">All statuses</option>'+statuses.map(function(s){return '<option value="'+esc(s)+'">'+esc(s.replace(/_/g," "))+'</option>';}).join("")+'</select></label><label>Source type<select id="siCategory"><option value="all">All source types</option>'+categories.map(function(s){return '<option value="'+esc(s)+'">'+esc(s)+'</option>';}).join("")+'</select></label><label>Sort<select id="siSort"><option value="active">Most eligible listings</option><option value="recent">Last checked</option><option value="status">Status</option><option value="name">Name</option></select></label></div>'+
      '<div class="si-results-head"><strong>'+rows.length+' of '+state.rows.length+' source records</strong><span>Snapshot updated '+esc(date(root.dataset.updated))+'</span></div>'+
      '<div class="si-source-grid">'+(rows.length?rows.map(function(s){
        var st=norm(s.status),active=num(s.count),discovered=s.discovered_count==null?null:num(s.discovered_count);
        var details=[];
        if(discovered!=null)details.push(discovered.toLocaleString()+" discovered");
        details.push(active.toLocaleString()+" eligible");
        if(num(s.retained_unverified_count))details.push(num(s.retained_unverified_count).toLocaleString()+" retained unverified");
        if(num(s.excluded_count))details.push(num(s.excluded_count).toLocaleString()+" excluded");
        return '<article class="si-source"><div class="si-source-top"><div><strong>'+esc(s.name||"Unnamed source")+'</strong><span>'+esc(category(s))+'</span></div><b class="si-state '+esc(st)+'">'+esc(st.replace(/_/g," "))+'</b></div><p>'+esc(s.message||"No collector message was supplied.")+'</p><div class="si-counts">'+details.map(function(x){return '<span>'+esc(x)+'</span>';}).join("")+'</div><footer><span>Checked '+esc(date(s.checked))+'</span><span>Last success '+esc(date(s.last_success))+'</span></footer>'+(s.error?'<div class="si-error">Reported issue: '+esc(s.error)+'</div>':"")+'</article>';
      }).join(""):'<div class="si-empty">No sources match these filters.</div>')+'</div>'+
      '<p class="si-footnote">“Working” means the collector reported a successful check or published snapshot; it does not guarantee that every returned listing is active or available. Search shortcuts are not collected sources. A zero eligible count can mean feed rows were filtered out, not that the collector failed.</p>';
    var search=root.querySelector("#siSearch"),status=root.querySelector("#siStatus"),cat=root.querySelector("#siCategory"),sort=root.querySelector("#siSort");
    search.value=state.query;status.value=state.status;cat.value=state.category;sort.value=state.sort;
    search.addEventListener("input",function(){state.query=search.value.trim().toLowerCase();render();});
    status.addEventListener("change",function(){state.status=status.value;render();});
    cat.addEventListener("change",function(){state.category=cat.value;render();});
    sort.addEventListener("change",function(){state.sort=sort.value;render();});
    if(activeId){var restore=root.querySelector("#"+activeId);if(restore){restore.focus();if(caret!==null&&typeof restore.setSelectionRange==="function")restore.setSelectionRange(caret,caret);}}
  }
  function init(){
    var root=document.getElementById(ROOT);if(!root)return;
    fetch(DATA+"?t="+Date.now(),{cache:"no-store"}).then(function(r){if(!r.ok)throw new Error("Inventory snapshot unavailable");return r.json();}).then(function(data){
      state.rows=Array.isArray(data.sources)?data.sources.filter(function(s){return s&&typeof s==="object";}):[];
      root.dataset.updated=data.updated||"";
      render();
    }).catch(function(){
      root.innerHTML='<div class="si-head"><div><div class="si-eyebrow">Source intelligence</div><h3>Source report unavailable</h3><p>The published listing snapshot could not be loaded. Existing inventory and search shortcuts remain available.</p></div></div>';
    });
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();