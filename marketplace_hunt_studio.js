/* Marketplace Hunt Studio — no scraping, no paid services, no fabricated inventory. */
(function () {
  "use strict";
  var ROOT_ID = "arHuntStudio";
  var STORAGE_KEY = "attic-radar-saved-hunts-v1";
  var EXCLUDED = /\b(?:sean(?:\s+john)?|akademiks|baby[\s_-]*me)\b/i;
  var SITES = [
    ["eBay","https://www.ebay.com/sch/i.html","_nkw","peer"],
    ["Mercari","https://www.mercari.com/search/","keyword","peer"],
    ["Depop","https://www.depop.com/search/","q","peer"],
    ["Poshmark","https://poshmark.com/search","query","peer"],
    ["Grailed","https://www.grailed.com/shop","query","peer"],
    ["Etsy","https://www.etsy.com/search","q","curated"],
    ["The RealReal","https://www.therealreal.com/products","keywords","curated"],
    ["ShopGoodwill","https://shopgoodwill.com/search","st","auction"],
    ["GoodwillFinds","https://www.goodwillfinds.com/search/","q","curated"],
    ["OfferUp","https://offerup.com/search","q","peer"],
    ["Facebook Marketplace","https://www.facebook.com/marketplace/search/","query","local"],
    ["Craigslist DC/MD","https://washingtondc.craigslist.org/search/sss","query","local"]
  ];
  var KITS = [
    {id:"bags",name:"Vintage bags & pocketbooks",desc:"Coach, Dooney, Brighton, leather shoulder bags and unbranded pieces.",terms:["vintage Coach bags","Dooney Bourke bags","Brighton handbags","unbranded vintage leather handbag"],tags:["handbags","leather","90s"]},
    {id:"plus",name:"Plus-size vintage",desc:"Search beyond the usual size range: 1X–4X, roomy cuts and vintage labels.",terms:["plus size vintage clothing","plus size vintage 1X","plus size vintage 2X","vintage plus size 3X","plus size vintage 4X","oversized vintage women's streetwear"],tags:["extended sizes","roomy fit"]},
    {id:"mens",name:"Men's baggy streetwear",desc:"Oversized denim, hip-hop labels, wide-leg cuts and forgotten mall-era brands.",terms:["vintage men's baggy jeans","vintage men's baggy jeans size 38","vintage men's oversized 2XL streetwear","FUBU jackets","Phat Farm denim","Rocawear vintage jeans"],tags:["baggy","90s/Y2K"]},
    {id:"wide",name:"Wide-fit shoes & boots",desc:"Search by actual size and width, plus wide-calf and hard-to-find silhouettes.",terms:["women shoes size 10 wide","women shoes size 11 wide","women shoes size 12 wide","wide width sneakers","wide calf boots"],tags:["extended sizing","footwear"]},
    {id:"alt",name:"Y2K, goth & alternative",desc:"Statement pieces, dark romantic details, cargo silhouettes and unusual accessories.",terms:["Y2K cargo pants","vintage goth clothing","90s grunge clothing","vintage leather mini skirts"],tags:["Y2K","alternative"]},
    {id:"overlooked",name:"Overlooked & mislabelled",desc:"Broader wording for listings with weak titles or no obvious brand attribution.",terms:["unbranded vintage leather handbag","mislabelled vintage bag","vintage purse lot","estate cleanout vintage clothing"],tags:["unbranded","seller wording"]},
    {id:"jewelry",name:"Jewelry & accessories",desc:"Costume jewelry, statement belts, scarves, brooches and small vintage finds.",terms:["vintage costume jewelry","statement buckle belt","vintage brooches","vintage leather wallets"],tags:["accessories","small finds"]},
    {id:"home",name:"Vintage home & curiosities",desc:"A separate lane for estate-sale objects, cameras, decor and collectible oddities.",terms:["vintage home decor","film cameras","brass lamps","vintage collectibles"],tags:["estate finds","objects"]}
  ];
  var state = { searches:[], current:"", currentKit:"", group:"all", saved:[] };
  function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
  function readSaved(){try{var x=JSON.parse(localStorage.getItem(STORAGE_KEY)||"[]");return Array.isArray(x)?x.filter(function(y){return y&&typeof y.query==="string"&&!EXCLUDED.test(y.query);}).slice(0,20):[];}catch(_){return [];}}
  function writeSaved(){try{localStorage.setItem(STORAGE_KEY,JSON.stringify(state.saved.slice(0,20)));return true;}catch(_){status("Browser storage is unavailable; this hunt was not saved.");return false;}}
  function status(message){var el=document.getElementById("arHuntStatus");if(el)el.textContent=message;}
  function makeUrl(site,query,max){var url=new URL(site[1]);url.searchParams.set(site[2],query);if(max>0&&site[0]==="eBay")url.searchParams.set("_udhi",String(max));if(max>0&&site[0]==="Etsy")url.searchParams.set("max_price",String(max));return url.toString();}
  function cleanQuery(value){return String(value||"").replace(/[\r\n]+/g," ").replace(/\s+/g," ").trim().slice(0,120);}
  function withoutTerm(value,term){var text=cleanQuery(value),needle=cleanQuery(term);if(!needle)return text;var at=text.toLowerCase().indexOf(needle.toLowerCase());if(at<0)return text;var before=text.slice(0,at),after=text.slice(at+needle.length);if((!before||/\s$/.test(before))&&(!after||/^\s/.test(after)))return (before+" "+after).replace(/\s+/g," ").trim();return text;}
  function compose(){var item=cleanQuery(document.getElementById("arHuntItem").value),brand=cleanQuery(document.getElementById("arHuntBrand").value),size=cleanQuery(document.getElementById("arHuntSize").value),max=Number(document.getElementById("arHuntMax").value)||0;var query=[brand,item,size].filter(Boolean).join(" ");return {query:query,max:Math.min(10000,Math.max(0,max))};}
  function renderResults(query,max,group){state.current=query;state.group=group||"all";var host=document.getElementById("arHuntPlatforms");if(!host)return;var sites=SITES.filter(function(s){return state.group==="all"||s[3]===state.group;});host.innerHTML=sites.map(function(s){return '<a class="ar-hunt-platform" href="'+esc(makeUrl(s,query,max))+'" target="_blank" rel="noopener noreferrer"><span>'+esc(s[0])+'</span><small>Open search ↗</small></a>';}).join("");document.getElementById("arHuntResultsTitle").textContent="Search: “"+query+"”";document.getElementById("arHuntResultsCount").textContent=sites.length+" destinations";document.getElementById("arHuntResults").hidden=false;status("Search links prepared. Open the marketplaces you want to check.");}
  function run(){var q=compose();if(!q.query){status("Add an item or brand to build a hunt.");document.getElementById("arHuntItem").focus();return;}if(EXCLUDED.test(q.query)){status("That search contains a blocked brand or phrase. Try a different description.");return;}renderResults(q.query,q.max,document.getElementById("arHuntGroup").value);}
  function chooseKit(kit){state.currentKit=kit.id;document.getElementById("arHuntItem").value=kit.terms[0];document.getElementById("arHuntBrand").value="";document.getElementById("arHuntSize").value="";document.querySelectorAll("[data-ar-kit]").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.arKit===kit.id?"true":"false");});renderResults(kit.terms[0],0,"all");var terms=document.getElementById("arHuntKitTerms");terms.innerHTML=kit.terms.map(function(t){return '<button type="button" class="ar-hunt-preset" data-ar-term="'+esc(t)+'">'+esc(t)+'</button>';}).join("");}
  function saveCurrent(){var q=compose();if(!q.query)q={query:state.current,max:0};if(!q.query){status("Build a hunt before saving it.");return;}if(EXCLUDED.test(q.query)){status("That search contains a blocked brand or phrase. It cannot be saved.");return;}var previous=state.saved.slice();state.saved=state.saved.filter(function(x){return x.query.toLowerCase()!==q.query.toLowerCase()||x.max!==q.max;});state.saved.unshift({query:q.query,max:q.max,group:document.getElementById("arHuntGroup").value});state.saved=state.saved.slice(0,20);if(!writeSaved()){state.saved=previous;return;}renderSaved();status("Saved this hunt in this browser. Your 20 most recent hunts are kept.");}
  function renderSaved(){var host=document.getElementById("arHuntSaved");if(!host)return;host.innerHTML='<span class="ar-hunt-saved-label">Saved hunts</span>'+ (state.saved.length?state.saved.map(function(x,i){return '<span class="ar-hunt-saved-item"><button type="button" data-ar-saved="'+i+'" title="Run '+esc(x.query)+'">'+esc(x.query)+(x.max?' · under $'+x.max:'')+'</button><button type="button" class="ar-hunt-remove" data-ar-remove="'+i+'" aria-label="Remove saved hunt: '+esc(x.query)+'" title="Remove saved hunt">×</button></span>';}).join(""):'<span class="ar-hunt-note">Save a query to keep it here for your next visit on this browser.</span>');}
  function renderKits(){var host=document.getElementById("arHuntKits");if(!host)return;host.innerHTML=KITS.map(function(k){return '<button type="button" class="ar-hunt-kit" data-ar-kit="'+k.id+'" aria-pressed="false"><strong>'+esc(k.name)+'</strong><span>'+esc(k.desc)+'</span><small>'+esc(k.tags.join(" · "))+' · '+k.terms.length+' query angles</small></button>';}).join("");}

  var WATCH_KEY = "attic-radar-persistent-hunts-v1";
  var watchState = readWatchState();
  function readWatchState(){
    try { var value=JSON.parse(localStorage.getItem(WATCH_KEY)||"{}"); return value&&typeof value==="object"&&!Array.isArray(value)?value:{}; }
    catch(_){ return {}; }
  }
  function writeWatchState(){
    try { localStorage.setItem(WATCH_KEY,JSON.stringify(watchState)); return true; }
    catch(_){ status("Saved hunts remain available, but match history could not be stored in this browser."); return false; }
  }
  function huntKey(hunt){ return [String(hunt.query||"").toLowerCase(),Number(hunt.max)||0,String(hunt.group||"all")].join("|"); }
  function itemText(item){ return [item.title,item.name,item.brand,item.description,item.category,item.model,item.size,item.size_label].filter(Boolean).join(" ").toLowerCase().replace(/[^a-z0-9]+/g," ").trim(); }
  function itemId(item){ return String(item.id||item.listing_id||item.url||item.link||"").trim(); }
  function itemPrice(item){ var raw=item.price??item.price_usd??item.current_price; var n=Number(String(raw==null?"":raw).replace(/[^0-9.]/g,"")); return Number.isFinite(n)&&n>0?n:null; }
  function eligibleListing(item){
    if(!item||item.active===false||item.is_sold===true||item.sold===true||item.availability==="sold")return false;
    if(/\\b(sold|ended|removed|unavailable)\\b/i.test(String(item.status||"")))return false;
    var url=String(item.url||item.link||item.listing_url||"");
    return /^https?:\\/\\//i.test(url)&&!EXCLUDED.test(itemText(item));
  }
  function huntTokens(query){
    return cleanQuery(query).toLowerCase().split(/[^a-z0-9]+/).filter(function(t){return t.length>1&&!/^(the|and|for|with|from|vintage|style|size|women|woman|mens|men|womens|unisex)$/.test(t);});
  }
  function listingMatchesHunt(item,hunt){
    if(!eligibleListing(item))return false;
    var price=itemPrice(item);
    if(Number(hunt.max)>0&&price!==null&&price>Number(hunt.max))return false;
    var tokens=huntTokens(hunt.query),text=itemText(item);
    if(!tokens.length)return false;
    var hits=tokens.filter(function(token){return new RegExp("(^| )"+token.replace(/[.*+?^${}()|[\\]\\\\]/g,"\\\\  function init(){if(!document.querySelector("link[data-ar-hunt-style]")){var css=document.createElement("link");css.rel="stylesheet";css.href="marketplace_hunt_studio.css";css.setAttribute("data-ar-hunt-style","true");document.head.appendChild(css);}var panel=document.querySelector("#collection .market-panel");")+"( |$)").test(text);}).length;
    return hits>=Math.max(1,Math.ceil(tokens.length*0.5));
  }
  function renderWatchResults(){
    var host=document.getElementById("arHuntWatch"); if(!host)return;
    var keys=Object.keys(watchState);
    if(!state.saved.length){host.innerHTML='<div class="ar-hunt-watch-empty">Save a hunt to start checking the current collected inventory for matching listings.</div>';return;}
    host.innerHTML='<div class="ar-hunt-watch-head"><div><strong>Persistent match tracker</strong><small>Rechecks the latest collected listing snapshot when this dashboard opens or when you press Check now.</small></div><button type="button" class="ar-hunt-btn" data-ar-check-hunts>Check now</button></div>'+
      state.saved.map(function(hunt){var record=watchState[huntKey(hunt)]||{},rows=Array.isArray(record.matches)?record.matches:[],fresh=Array.isArray(record.newMatches)?record.newMatches:[];return '<article class="ar-hunt-watch-row"><div><b>'+esc(hunt.query)+'</b><small>'+rows.length+' current snapshot match(es) · '+fresh.length+' new since last check · '+(record.checkedAt?'checked '+esc(new Date(record.checkedAt).toLocaleString()):'not checked yet')+'</small></div>'+(fresh.length?'<span class="ar-hunt-watch-new">'+fresh.length+' NEW</span>':'<span class="ar-hunt-watch-count">'+rows.length+' MATCHES</span>')+'</article>';}).join("");
  }
  async function checkSavedHunts(){
    if(!state.saved.length){renderWatchResults();return;}
    status("Checking saved hunts against the latest collected listing snapshot…");
    try{
      var response=await fetch("./data/listings.json?hunt_check="+Date.now(),{cache:"no-store"});
      if(!response.ok)throw Error("Listing snapshot returned HTTP "+response.status);
      var payload=await response.json(),listings=Array.isArray(payload)?payload:(Array.isArray(payload.listings)?payload.listings:(Array.isArray(payload.items)?payload.items:[]));
      var changed=false;
      state.saved.forEach(function(hunt){
        var key=huntKey(hunt),previous=watchState[key]||{},seen=Array.isArray(previous.seenIds)?previous.seenIds:[];
        var matches=listings.filter(function(item){return listingMatchesHunt(item,hunt);}).map(function(item){return {id:itemId(item),title:String(item.title||item.name||"Untitled listing").slice(0,180),url:String(item.url||item.link||item.listing_url||""),image:String(item.image||item.image_url||"")};}).filter(function(item){return item.id;});
        var fresh=previous.checkedAt?matches.filter(function(item){return seen.indexOf(item.id)<0;}):[];
        var nextSeen=Array.from(new Set(seen.concat(matches.map(function(item){return item.id;})))).slice(-1500);
        watchState[key]={seenIds:nextSeen,matches:matches.slice(0,80),newMatches:Array.from(new Map(fresh.concat(Array.isArray(previous.newMatches)?previous.newMatches:[]).map(function(row){return [row.id,row];})).values()).slice(0,20),checkedAt:new Date().toISOString(),snapshotUpdatedAt:String(payload.updated||payload.updated_at||payload.generated_at||"")};
        changed=true;
      });
      if(changed)writeWatchState();
      renderWatchResults();
      var newCount=state.saved.reduce(function(sum,hunt){return sum+((watchState[huntKey(hunt)]||{}).newMatches||[]).length;},0);
      status("Checked "+state.saved.length+" saved hunt(s) against "+listings.length+" collected listings. "+newCount+" new match(es) since the previous check.");
    }catch(error){renderWatchResults();status("Saved hunts are intact, but the inventory check could not complete: "+(error.message||"snapshot unavailable"));}
  }
  function addHuntSimilarButtons(){
    document.querySelectorAll("#recentGrid .card,#findsGrid .card,#matchesGrid .card").forEach(function(card){
      var actions=card.querySelector(".card-actions"); if(!actions||actions.querySelector("[data-marketplace-hunt]"))return;
      var title=card.querySelector("h3"); if(!title)return;
      var kicker=card.querySelector(".card-kicker"),parts=(kicker?kicker.textContent:"").split(" · "),brand=parts.length>1?parts[0].trim():"";
      var button=document.createElement("button");button.type="button";button.className="details-btn";button.textContent="Hunt similar";
      button.setAttribute("data-marketplace-hunt",title.textContent.trim());button.setAttribute("data-hunt-brand",brand);
      actions.appendChild(button);
    });
  }
\n  function init(){var panel=document.querySelector("#collection .market-panel");if(!panel||document.getElementById(ROOT_ID))return;var root=document.createElement("section");root.id=ROOT_ID;root.className="ar-hunt-studio";root.setAttribute("aria-labelledby","arHuntTitle");root.innerHTML=
    '<div class="ar-hunt-heading"><div><div class="ar-hunt-eyebrow">Curated discovery · Marketplace radar</div><h3 id="arHuntTitle">Build a better hunt.</h3><p>Start with a curated hunting lane or build your own query. Attic Radar prepares direct searches across the marketplaces; it does not pretend these links are collected inventory.</p></div><span class="ar-hunt-count">12 destinations · 8 hunt kits</span></div>'+
    '<div class="ar-hunt-composer"><div class="ar-hunt-field"><label for="arHuntItem">What are you hunting?</label><input id="arHuntItem" maxlength="100" placeholder="e.g. leather shoulder bag, baggy jeans, platform boots"></div><div class="ar-hunt-field"><label for="arHuntBrand">Brand (optional)</label><input id="arHuntBrand" maxlength="60" placeholder="Coach, FUBU, unbranded"></div><div class="ar-hunt-field"><label for="arHuntSize">Size / fit (optional)</label><input id="arHuntSize" maxlength="35" placeholder="2X, waist 38, women size 12"></div><div class="ar-hunt-field"><label for="arHuntMax">Max price (USD)</label><input id="arHuntMax" type="number" min="1" max="10000" step="1" placeholder="Any price"></div><div class="ar-hunt-actions"><button type="button" class="ar-hunt-btn primary" id="arHuntRun">Build hunt</button><button type="button" class="ar-hunt-btn" id="arHuntSave">Save</button></div></div>'+
    '<div class="ar-hunt-field" style="max-width:260px"><label for="arHuntGroup">Marketplace group</label><select id="arHuntGroup"><option value="all">All 12 destinations</option><option value="peer">Peer-to-peer resale</option><option value="curated">Curated resale</option><option value="auction">Auctions</option><option value="local">Local marketplaces</option></select></div>'+
    '<div class="ar-hunt-eyebrow" style="margin-top:18px">Choose a curated hunting lane</div><div id="arHuntKits" class="ar-hunt-kits"></div><div id="arHuntKitTerms" class="ar-hunt-presets" aria-label="Alternative search phrases"></div>'+
    '<section id="arHuntResults" class="ar-hunt-results" hidden aria-live="polite"><div class="ar-hunt-results-head"><strong id="arHuntResultsTitle">Your search</strong><span id="arHuntResultsCount"></span></div><div id="arHuntPlatforms" class="ar-hunt-platforms"></div><p class="ar-hunt-note">Price caps are passed only to destinations with supported search parameters (currently eBay and Etsy). Other sites may require setting the price filter after opening. Search results and availability are controlled by each marketplace.</p></section>'+
    '<div id="arHuntSaved" class="ar-hunt-saved"></div><section id="arHuntWatch" class="ar-hunt-watch" aria-live="polite"></section><p id="arHuntStatus" class="ar-hunt-note" role="status" aria-live="polite">Tip: choose a kit to see focused search phrases, or build your own.</p>'+
    '<details class="ar-hunt-library"><summary>Browse the full saved search library</summary><p class="ar-hunt-library-copy">The original 4,494 curated search links remain available below. Use its platform and text filters when you want to browse the entire phrase catalog.</p></details>';
    panel.insertBefore(root,panel.querySelector(".market-tools"));var legacy=[panel.querySelector("#marketSearchFilter"),panel.querySelector("#marketPlatform"),panel.querySelector("#marketTopics"),panel.querySelector("#marketCount"),panel.querySelector("#marketplaceLinks")];var details=root.querySelector(".ar-hunt-library");legacy.forEach(function(el){if(el){details.appendChild(el);}});Array.prototype.slice.call(panel.querySelectorAll(".market-tools")).forEach(function(el){details.appendChild(el);});
    renderKits();state.saved=readSaved();renderSaved();renderWatchResults();checkSavedHunts();
    root.addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;if(b.id==="arHuntRun"){run();return;}if(b.id==="arHuntSave"){saveCurrent();renderWatchResults();return;}if(b.hasAttribute("data-ar-check-hunts")){checkSavedHunts();return;}if(b.dataset.arKit){var kit=KITS.find(function(k){return k.id===b.dataset.arKit;});if(kit)chooseKit(kit);return;}if(b.dataset.arTerm){document.getElementById("arHuntItem").value=b.dataset.arTerm;run();return;}if(b.dataset.arRemove!=null){var index=Number(b.dataset.arRemove),previous=state.saved.slice();if(!Number.isInteger(index)||index<0||index>=state.saved.length)return;state.saved.splice(index,1);delete watchState[huntKey({query:previous[index].query,max:previous[index].max,group:previous[index].group})];writeWatchState();if(!writeSaved()){state.saved=previous;return;}renderSaved();status("Removed saved hunt.");return;}if(b.dataset.arSaved!=null){var saved=state.saved[Number(b.dataset.arSaved)];if(saved){document.getElementById("arHuntItem").value=saved.query;document.getElementById("arHuntMax").value=saved.max||"";document.getElementById("arHuntGroup").value=saved.group||"all";renderResults(saved.query,saved.max||0,saved.group||"all");}return;}});
    document.addEventListener("click",function(e){var button=e.target.closest("[data-marketplace-hunt]");if(!button)return;var fullTitle=cleanQuery(button.dataset.marketplaceHunt),brand=cleanQuery(button.dataset.huntBrand),item=withoutTerm(fullTitle,brand),size=cleanQuery(button.dataset.huntSize),query=[brand,item,size].filter(Boolean).join(" ");if(!query)return;document.getElementById("arHuntItem").value=item;document.getElementById("arHuntBrand").value=brand;document.getElementById("arHuntSize").value=size;document.getElementById("arHuntMax").value="";document.getElementById("arHuntGroup").value="all";document.querySelectorAll("[data-ar-kit]").forEach(function(b){b.setAttribute("aria-pressed","false");});document.getElementById("arHuntKitTerms").innerHTML="";renderResults(query,0,"all");var nav=document.querySelector('[data-view="collection"]');if(nav)nav.click();requestAnimationFrame(function(){root.scrollIntoView({behavior:"smooth",block:"start"});});});
    addHuntSimilarButtons();new MutationObserver(addHuntSimilarButtons).observe(document.body,{childList:true,subtree:true});\n    root.querySelector("#arHuntItem").addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();run();}});
    root.querySelector("#arHuntBrand").addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();run();}});
    root.querySelector("#arHuntSize").addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();run();}});
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();