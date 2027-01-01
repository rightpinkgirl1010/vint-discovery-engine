(function(){
"use strict";
const $=s=>document.querySelector(s),RAW="https://raw.githubusercontent.com/rightpinkgirl1010/vint-discovery-engine/main/";
const EXCLUDED=/\b(?:sean(?:\s+john)?|akademiks|mystery(?:\s+bundle)?)\b/i;
let all=[],saved=new Set(),hidden=new Set(),backend=null,view="radar",onlySaved=false,showHidden=false,undoId=null;
const HIDDEN_KEY="atticRadarHiddenFindsV1";
try{hidden=new Set(JSON.parse(localStorage.getItem(HIDDEN_KEY)||"[]").map(String))}catch{}
const params=new URLSearchParams(location.search);
if(params.get("q")) $("#search").value=params.get("q").slice(0,80);
const safeUrl=u=>{try{const x=new URL(String(u||""),location.href);return /^https?:$/.test(x.protocol)?x.href:""}catch{return""}};
const image=u=>safeUrl(u);
function fitVerdict(x){try{return window.ArPassport&&typeof window.ArPassport.fit==="function"?window.ArPassport.fit(x):""}catch{return""}}
function fitPasses(x,mode){const v=fitVerdict(x).toLowerCase();if(mode==="likely")return /likely fits|usual size range|measurement is close/.test(v);if(mode==="avoid")return !/wrong size|too small|may be tight|smaller than your usual size|measured waist appears smaller|waist may feel snug/.test(v);return true}
function updateFitStatus(){const p=window.ArPassport&&typeof window.ArPassport.profile==="function"?window.ArPassport.profile():null;const has=p&&["topSize","bottomSize","dressSize","shoe","foot","waist","hips","bust","inseam"].some(k=>String(p[k]||"").trim());$("#fitFilter").disabled=!has;$("#fitStatus").textContent=has?"Fit guidance uses "+(p.name||"your active profile")+". Labels are approximate; check seller measurements.":"Add your sizes in Fit Passport to enable fit-aware filtering."}
let profileSyncBusy=false;
async function syncFitProfile(){if(profileSyncBusy||document.visibilityState==="hidden"||!window.ArPassport||!window.ArPassport.syncForDiscovery)return;profileSyncBusy=true;try{await window.ArPassport.syncForDiscovery();window.ArPassport.refresh();updateFitStatus();render()}finally{profileSyncBusy=false}}
const pinImage=x=>{const p=(x.pinMatches||[])[0];if(!p||!p.src)return"";return /^https?:/i.test(p.src)?safeUrl(p.src):safeUrl(RAW+encodeURI(p.src))};
const money=v=>{const n=Number(String(v??"").replace(/[^0-9.]/g,""));return Number.isFinite(n)&&n>0?"$"+n.toFixed(0):"Price not listed"};
const category=x=>{const t=((x.title||"")+" "+(x.category||"")).toLowerCase();if(/\b(bag|bags|purse|purses|tote|totes|satchel|satchels|handbag|handbags|clutch|clutches|hobo)\b/.test(t))return"bags";if(/\b(shoe|shoes|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|sandal|sandals|pump|pumps|mule|mules)\b/.test(t))return"shoes";if(/\b(clothing|apparel|jacket|jackets|coat|coats|jean|jeans|shirt|shirts|dress|dresses|skirt|skirts|sweater|sweaters|hoodie|hoodies|pant|pants|blouse|blouses|cardigan|cardigans|top|tops)\b/.test(t))return"clothes";return"other"};
function filtered(){const q=$("#search").value.trim().toLowerCase(),cat=$("#category").value,rawMax=$("#maxPrice").value.trim(),max=rawMax===""?Infinity:Number(rawMax),fitMode=$("#fitFilter").value;return all.filter(x=>{const price=Number(String(x.price??"").replace(/[^0-9.]/g,""));return x.active!==false&&!EXCLUDED.test([x.title,x.brand,x.description].filter(Boolean).join(" "))&&(!q||[x.title,x.brand,x.description,x.source].join(" ").toLowerCase().includes(q))&&(!cat||category(x)===cat)&&(!price||price<=max)&&(!fitMode||fitPasses(x,fitMode))&&(!onlySaved||saved.has(String(x.id)))&&(showHidden||(!hidden.has(String(x.id))&&!(window.AtticRadarTrunk&&window.AtticRadarTrunk.isHidden(String(x.id)))))}).sort((a,b)=>(Number(b.sim)||0)-(Number(a.sim)||0))};
function node(tag,cls,txt){const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n}
function setHidden(x,shouldHide){const id=String(x.id);if(shouldHide){hidden.add(id);undoId=id;$("#hideMessage").textContent="Hidden: "+(x.title||"this find");$("#hideToast").hidden=false}else{hidden.delete(id);if(undoId===id){undoId=null;$("#hideToast").hidden=true}}try{localStorage.setItem(HIDDEN_KEY,JSON.stringify([...hidden]))}catch{}render()}
function updateTrunkButton(){if(!window.AtticRadarTrunk)return;$("#openTrunk").textContent=(window.AtticRadarTrunk.who()==="Me"?"My trunk":"Sister’s trunk")+" ("+window.AtticRadarTrunk.count()+")"}
function closeDetail(){const box=$("#detail");box.classList.remove("open");box.setAttribute("aria-hidden","true")}
function downloadFile(name,content,type){const blob=new Blob([content],{type:type||"application/octet-stream"}),href=URL.createObjectURL(blob),a=document.createElement("a");a.href=href;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1000)}
function openTrunk(){
 const t=window.AtticRadarTrunk;if(!t)return;
 const box=$("#detail");box.replaceChildren();
 const close=node("button","close","Close");close.onclick=closeDetail;
 box.append(close,node("p","eyebrow",t.who()+" · personal trunk"),node("h2","",t.who()==="Me"?"My trunk":"Sister’s trunk"));
 const switcher=node("button","", "Switch to "+(t.who()==="Me"?"Sister":"Me"));switcher.onclick=()=>{t.switchWho();updateTrunkButton();openTrunk()};box.append(switcher);
 const actions=node("div","trunk-actions");
 const exportJson=node("button","","Share trunk JSON");exportJson.onclick=()=>downloadFile("attic-radar-"+t.who().toLowerCase()+"-trunk.json",JSON.stringify(t.exportObject(),null,2),"application/json");
 const exportCsv=node("button","","Export trunk CSV");exportCsv.onclick=()=>downloadFile("attic-radar-"+t.who().toLowerCase()+"-trunk.csv",t.csv(),"text/csv;charset=utf-8");
 const importBtn=node("button","","Import trunk file");
 const file=node("input","");file.type="file";file.accept=".json,application/json";file.hidden=true;
 file.onchange=()=>{const chosen=file.files&&file.files[0];if(!chosen)return;if(chosen.size>5*1024*1024){alert("That trunk file is larger than 5 MB.");return}const reader=new FileReader();reader.onload=()=>{try{const target=t.importObject(JSON.parse(String(reader.result||"{}")));t.refresh();updateTrunkButton();openTrunk();$("#huntStatus").hidden=false;$("#huntStatus").textContent="Imported trunk into "+target+"."}catch(e){alert(e.message||"Could not import that trunk file.")}};reader.readAsText(chosen)};
 importBtn.onclick=()=>file.click();actions.append(exportJson,exportCsv,importBtn);box.append(actions,file);
 const state=t.getState(),marks=state.p[t.who()]||{},items=t.list(all);
 const noCount=Object.values(marks).filter(v=>v==="No").length;
 box.append(node("p","muted",items.length+" trunk finds · "+noCount+" marked Not for me. Your trunk is stored in this browser; share it with the JSON file."));
 const columns=node("div","trunk-columns");
 ["Wanted","Watching","Bought","Passed"].forEach(status=>{
  const group=node("section","trunk-section"),rows=items.filter(x=>x.status===status);
  group.append(node("h3","",status+" ("+rows.length+")"));
  if(!rows.length)group.append(node("small","muted","Nothing here yet."));
  rows.forEach(entry=>{const row=node("div","trunk-item");row.append(node("strong","",entry.item.title||"Untitled find"),node("small","",money(entry.item.price)+" · "+(entry.item.platform||"Listing")));const buttons=node("div","trunk-actions"),details=node("button","","Details"),remove=node("button","","Remove");details.onclick=()=>openDetail(entry.item);remove.onclick=()=>{t.clearStatus(entry.item.id);updateTrunkButton();openTrunk();render()};buttons.append(details,remove);row.append(buttons);group.append(row)});
  columns.append(group);
 });
 box.append(columns);
 const huntSection=node("section","trunk-section"),hunts=t.hunts();huntSection.append(node("h3","","Saved hunts ("+hunts.length+")"));
 if(!hunts.length)huntSection.append(node("small","muted","Use Keep listening to watch a search for new matches when you open Radar."));
 hunts.forEach((q,i)=>{const row=node("div","trunk-item"),label=node("strong","",q),remove=node("button","","Remove");remove.onclick=()=>{t.removeHunt(i);openTrunk()};row.append(label,remove);huntSection.append(row)});
 box.append(huntSection);
 box.classList.add("open");box.setAttribute("aria-hidden","false");
}
function openDetail(x){const box=$("#detail");box.replaceChildren();const close=node("button","close","Close");close.onclick=()=>{box.classList.remove("open");box.setAttribute("aria-hidden","true")};box.append(close);const kicker=node("p","eyebrow",x.platform||x.source||"Vintage find");box.append(kicker);const verdict=fitVerdict(x);if(verdict&&verdict!=="Fit: can’t tell")box.append(node("p","fit-note","Fit Passport · "+verdict));const im=image(x.image);if(im){const photo=node("img");photo.src=im;photo.alt=x.title||"Listing photo";photo.loading="lazy";box.append(photo)}box.append(node("h2","",x.title||"Untitled listing"),node("p","",money(x.price)));
const match=(x.pinMatches||[])[0];if(match){box.append(node("h3","","Your closest pin match"));const pi=pinImage(x);if(pi){const p=node("img","pin");p.src=pi;p.alt=match.title||"Pinterest reference";box.append(p)}box.append(node("p","muted",(match.title||"Reference image")+" · "+Math.round((Number(match.sim)||0)*100)+"% visual score"));if(match.match_reason)box.append(node("p","muted",match.match_reason))}
const save=node("button","primary",saved.has(String(x.id))?"Remove from shared saves":"Save to shared finds");save.onclick=async()=>{if(!backend){alert("Shared saving is unavailable right now.");return}save.disabled=true;try{await backend.setSaved(String(x.id),!saved.has(String(x.id)))}catch(e){alert(e.message||"Could not update shared saves.")}finally{save.disabled=false}};box.append(save);
if(window.AtticRadarTrunk){
 const current=window.AtticRadarTrunk.status(x.id),statusRow=node("div","status-row");
 [["Wanted","Wanted"],["Watching","Watching"],["Bought","Bought"],["Passed","Passed"],["No","Not for me"]].forEach(([value,label])=>{const b=node("button","",current===value?"✓ "+label:label);b.setAttribute("aria-pressed",String(current===value));b.onclick=()=>{window.AtticRadarTrunk.setStatus(x,value);updateTrunkButton();render();if(window.AtticRadarTrunk.isHidden(String(x.id))&&!showHidden)closeDetail();else openDetail(x)};statusRow.append(b)});
 box.append(statusRow);
}
const hide=node("button","",hidden.has(String(x.id))?"Restore this find":"Hide this find");
hide.onclick=()=>{const restore=hidden.has(String(x.id));setHidden(x,!restore);if(restore)openDetail(x);else{box.classList.remove("open");box.setAttribute("aria-hidden","true")}};
box.append(hide);
const href=safeUrl(x.url||x.link);if(href){const a=node("a","linkbtn","Open original listing");a.href=href;a.target="_blank";a.rel="noopener noreferrer";box.append(a)}box.classList.add("open");box.setAttribute("aria-hidden","false")}
function render(){updateTrunkButton();const items=filtered(),count=$("#count");count.textContent=items.length+" finds · sorted by visual similarity · "+saved.size+" shared saves · "+hidden.size+" hidden";const stage=$("#stage"),cards=$("#cards"),nodes=$("#nodes");nodes.replaceChildren();cards.replaceChildren();stage.hidden=view!=="radar";cards.hidden=view!=="list";
if(!items.length){const empty=node("div","empty",hidden.size&&!showHidden?"No visible finds. "+hidden.size+" hidden finds are available with Show hidden.":"No finds match those filters. Try clearing the search or raising the price limit.");(view==="radar"?nodes:cards).append(empty);return}
if(view==="radar"){const chosen=items.slice(0,40),n=chosen.length;chosen.forEach((x,i)=>{const angle=i*2.399963,r=7+41*Math.sqrt((i+1)/(n+1)),btn=node("button","node"+(saved.has(String(x.id))?" saved":""),""),im=node("img");btn.type="button";im.src=image(x.image)||"";im.alt="";im.loading="lazy";btn.append(im,node("span","",money(x.price)));btn.style.left=(50+r*Math.cos(angle))+"%";btn.style.top=(50+r*Math.sin(angle))+"%";btn.title=x.title||"Open find";btn.addEventListener("click",()=>openDetail(x));nodes.append(btn)})}
else items.forEach(x=>{const card=node("article","card"),im=node("img");im.src=image(x.image)||"";im.alt="";im.loading="lazy";const body=node("div","cardbody");body.append(node("div","muted",x.platform||x.source||"Vintage listing"),node("h2","",x.title||"Untitled"),node("strong","",money(x.price)));const fitText=fitVerdict(x);if(fitText&&fitText!=="Fit: can’t tell")body.append(node("div","fit-note",fitText));const b=node("button","",saved.has(String(x.id))?"Saved":"Save find");b.onclick=async()=>{if(!backend)return; b.disabled=true;try{await backend.setSaved(String(x.id),!saved.has(String(x.id)))}catch(e){alert(e.message||"Could not save")}finally{b.disabled=false}};const d=node("button","","Details");d.onclick=()=>openDetail(x);const hide=node("button","",hidden.has(String(x.id))?"Restore":"Hide");hide.onclick=()=>setHidden(x,!hidden.has(String(x.id)));body.append(b,d,hide);card.append(im,body);cards.append(card)})
}
$("#search").addEventListener("input",render);$("#category").addEventListener("change",render);$("#fitFilter").addEventListener("change",render);$("#maxPrice").addEventListener("input",render);$("#savedOnly").addEventListener("click",()=>{onlySaved=!onlySaved;$("#savedOnly").setAttribute("aria-pressed",String(onlySaved));render()});
$("#showHidden").addEventListener("click",()=>{showHidden=!showHidden;$("#showHidden").textContent=showHidden?"Hide hidden":"Show hidden";$("#showHidden").setAttribute("aria-pressed",String(showHidden));render()});
$("#clearFilters").addEventListener("click",()=>{$("#search").value="";$("#category").value="";$("#maxPrice").value="500";$("#fitFilter").value="";onlySaved=false;showHidden=false;$("#savedOnly").setAttribute("aria-pressed","false");$("#showHidden").textContent="Show hidden";$("#showHidden").setAttribute("aria-pressed","false");render()});
$("#undoHide").addEventListener("click",()=>{if(!undoId)return;hidden.delete(undoId);try{localStorage.setItem(HIDDEN_KEY,JSON.stringify([...hidden]))}catch{}undoId=null;$("#hideToast").hidden=true;render()});
$("#openTrunk").addEventListener("click",openTrunk);
$("#saveHunt").addEventListener("click",()=>{const q=$("#search").value.trim();if(!q){alert("Enter a search first, then choose Keep listening.");return}if(window.AtticRadarTrunk&&window.AtticRadarTrunk.addHunt(q,all)){$("#huntStatus").hidden=false;$("#huntStatus").textContent="Listening for new matches to “"+q+"” when you open Radar."}});

$("#exportSaved").addEventListener("click",()=>{
  const rows=all.filter(x=>saved.has(String(x.id)));
  if(!rows.length){$("#count").textContent="There are no shared saves to export yet.";return}
  const columns=["Title","Price","Source","Listing URL","Image URL","Closest Pinterest pin","Visual match","Listing ID"];
  const cell=value=>'"'+String(value??"").replace(/"/g,'""')+'"';
  const csv=[columns.map(cell).join(","),...rows.map(x=>[x.title,x.price,x.platform||x.source,x.url||x.link,x.image,(x.pinMatches||[])[0]?.title,Math.round((Number(x.sim)||0)*100)+"%",x.id].map(cell).join(","))].join("\r\n");
  const blob=new Blob([csv],{type:"text/csv;charset=utf-8"}),href=URL.createObjectURL(blob),a=document.createElement("a");
  a.href=href;a.download="attic-radar-saved-finds.csv";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1000);
});$("#toggleView").addEventListener("click",()=>{view=view==="radar"?"list":"radar";$("#toggleView").textContent=view==="radar"?"Show list":"Show radar";render()});
$("#detail").addEventListener("click",e=>{if(e.target.id==="detail")$("#detail").classList.remove("open")});
(async function start(){
  window.addEventListener("storage",e=>{if(e.key==="ar-passport-v1"||e.key==="ar-profile"){if(window.ArPassport&&window.ArPassport.refresh)window.ArPassport.refresh();updateFitStatus();render()}if(e.key==="arx"&&window.AtticRadarTrunk){window.AtticRadarTrunk.refresh();updateTrunkButton();render()}});
  try{
    const response=await fetch("data/listings.json",{cache:"no-store"});
    if(!response.ok)throw Error("Listings feed returned HTTP "+response.status);
    const data=await response.json();all=(data.listings||data||[]).filter(x=>x&&x.id);
    const newHunts=window.AtticRadarTrunk?window.AtticRadarTrunk.checkNewMatches(all):[];if(newHunts.length){$("#huntStatus").hidden=false;$("#huntStatus").textContent=newHunts.length+" new matches for your saved hunts."}
    $("#count").textContent=all.length+" listings loaded";
  }catch(e){$("#count").textContent="Could not load data/listings.json: "+e.message;return}
  await syncFitProfile();
  try{if(window.AtticRadarSharedFavorites){backend=await window.AtticRadarSharedFavorites.connect();backend.subscribe(ids=>{saved=new Set(ids||[]);render()})}}catch(e){$("#count").textContent+=" · shared saving unavailable";console.warn(e)}
  render();
  window.addEventListener("focus",syncFitProfile);
  setInterval(syncFitProfile,60000);
})();
})();
