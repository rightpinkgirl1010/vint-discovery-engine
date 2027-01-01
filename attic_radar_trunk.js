(function(){
"use strict";
const KEY="arx",STATUSES=["Wanted","Watching","Claimed","Bought","Passed","No"],EXCLUDED=/\b(?:sean(?:\s+john)?|akademiks|baby[\s_-]*me|mystery(?:\s+bundle)?)\b/i,DANGEROUS=new Set(["__proto__","constructor","prototype"]);
const defaults=()=>({who:"Me",p:{Me:{},Sister:{}},items:{},hunts:{Me:[],Sister:[]},seen:{Me:[],Sister:[]},changes:{Me:{},Sister:{}},huntUpdated:{Me:0,Sister:0}});
function read(){try{const raw=JSON.parse(localStorage.getItem(KEY)||"{}"),base=defaults(),hunts=Array.isArray(raw.hunts)?{Me:raw.hunts,Sister:[]}:{Me:Array.isArray(raw.hunts&&raw.hunts.Me)?raw.hunts.Me:[],Sister:Array.isArray(raw.hunts&&raw.hunts.Sister)?raw.hunts.Sister:[]},seen=Array.isArray(raw.seen)?{Me:raw.seen,Sister:[]}:{Me:Array.isArray(raw.seen&&raw.seen.Me)?raw.seen.Me:[],Sister:Array.isArray(raw.seen&&raw.seen.Sister)?raw.seen.Sister:[]};return {...base,...raw,p:{Me:{...(raw.p&&raw.p.Me||{})},Sister:{...(raw.p&&raw.p.Sister||{})}},items:{...(raw.items||{})},hunts,seen,changes:{Me:{...(raw.changes&&raw.changes.Me||{})},Sister:{...(raw.changes&&raw.changes.Sister||{})}},huntUpdated:{Me:Number(raw.huntUpdated&&raw.huntUpdated.Me)||0,Sister:Number(raw.huntUpdated&&raw.huntUpdated.Sister)||0}}}catch{return defaults()}}
let state=read(),syncTimer=null,syncPromise=null,syncAgain=false,syncMessage="Set the same family code in Fit Passport on both devices to sync trunks.";
function save(){try{localStorage.setItem(KEY,JSON.stringify(state))}catch{}}
function who(){return state.who==="Sister"?"Sister":"Me"}
function setWho(value){state.who=value==="Sister"?"Sister":"Me";save();scheduleSync();return who()}
function switchWho(){return setWho(who()==="Me"?"Sister":"Me")}
function snapshot(item){if(!item||!item.id)return;state.items[String(item.id)]={id:String(item.id),title:String(item.title||"Untitled find"),price:item.price??"",url:String(item.url||item.link||item.source_url||""),image:String(item.image||item.photo||""),platform:String(item.platform||item.source||""),brand:String(item.brand||""),category:String(item.category||""),description:String(item.description||""),address:String(item.address||""),city:String(item.city||""),state:String(item.state||""),event_date:String(item.event_date||item.start_date||item.date||""),end_date:String(item.end_date||item.endDate||""),latitude:item.latitude??item.lat??null,longitude:item.longitude??item.lon??item.lng??null,_t:Date.now()}}
function status(id){return state.p[who()][String(id)]||""}
function setStatus(item,value){const id=String(typeof item==="object"?item.id:item||"");if(!id||DANGEROUS.has(id)||!STATUSES.includes(value))return false;if(typeof item==="object"&&EXCLUDED.test([item.title,item.brand,item.description].filter(Boolean).join(" ")))return false;if(typeof item==="object")snapshot(item);state.p[who()][id]=value;state.changes[who()][id]={status:value,t:Date.now()};save();scheduleSync();return true}
function clearStatus(id){const key=String(id);if(!key||DANGEROUS.has(key))return;delete state.p[who()][key];state.changes[who()][key]={status:null,t:Date.now()};save();scheduleSync()}
function getItem(id,live){return (Array.isArray(live)?live.find(x=>String(x.id)===String(id)):null)||state.items[String(id)]||null}
function list(live){return Object.keys(state.p[who()]).filter(id=>state.p[who()][id]&&state.p[who()][id]!=="No").map(id=>({item:getItem(id,live),status:state.p[who()][id]})).filter(x=>x.item)}
function count(){return Object.values(state.p[who()]).filter(v=>v&&v!=="No").length}
function exportObject(){return {who:who(),marks:{...state.p[who()]},items:{...state.items},changes:{...state.changes[who()]},hunts:hunts(),huntUpdated:state.huntUpdated[who()],seen:state.seen[who()].slice()}}
function importObject(value){if(!value||typeof value!=="object"||!value.marks||typeof value.marks!=="object")throw Error("That file is not an Attic Radar trunk.");const source=value.who==="Sister"?"Sister":"Me",target=source===who()?(source==="Me"?"Sister":"Me"):who();state.p[target]={...state.p[target],...value.marks};for(const [id,status] of Object.entries(value.marks))state.changes[target][id]={status,t:Date.now()};for(const [id,change] of Object.entries(value.changes||{}))if(change&&typeof change==="object"&&Number(change.t)>Number(state.changes[target][id]?.t||0)){state.changes[target][id]=change;if(change.status==null)delete state.p[target][id];else if(STATUSES.includes(change.status))state.p[target][id]=change.status}state.items={...state.items,...(value.items&&typeof value.items==="object"?value.items:{})};const importedHunts=Array.isArray(value.hunts)?value.hunts:[];if(importedHunts.length)state.huntUpdated[target]=Date.now();importedHunts.map(normalizeHunt).forEach(h=>{const key=JSON.stringify(h);if(!(state.hunts[target]||[]).some(x=>JSON.stringify(normalizeHunt(x))===key))state.hunts[target].push(h)});state.hunts[target]=state.hunts[target].slice(0,100);state.seen[target]=[...new Set([...(state.seen[target]||[]),...(Array.isArray(value.seen)?value.seen.map(String):[])])].slice(-5000);save();scheduleSync();return target}
function csv(){const rows=list(),cell=v=>'"'+String(v??"").replace(/^[=+@-]/,"'$&").replace(/"/g,'""')+'"';return [["Name","Price","Link","Status","Source","Listing ID","Event date","End date","Address","City","State"].map(cell).join(","),...rows.map(({item,status})=>[item.title,item.price,item.url,status,item.platform,item.id,item.event_date,item.end_date,item.address,item.city,item.state].map(cell).join(","))].join("\r\n")}
function normalizeHunt(value){const h=typeof value==="string"?{query:value}:value&&typeof value==="object"?value:{};return {query:String(h.query||"").trim().replace(/\s+/g," ").slice(0,100),brand:String(h.brand||"").trim().slice(0,60),category:String(h.category||""),maxPrice:String(h.maxPrice||"").trim(),fitMode:String(h.fitMode||"")}}
function addHunt(value,listings){const h=normalizeHunt(value);if(!h.query&&!h.brand&&!h.category&&!h.maxPrice&&!h.fitMode)return false;const current=state.hunts[who()]||(state.hunts[who()]=[]),key=JSON.stringify(h);if(!current.some(x=>JSON.stringify(normalizeHunt(x))===key))current.push(h);state.huntUpdated[who()]=Date.now();const seen=new Set(state.seen[who()]||[]);for(const x of Array.isArray(listings)?listings:[])if(matches(x,h))seen.add(String(x.id));state.seen[who()]=[...seen].slice(-5000);save();scheduleSync();return true}
function removeHunt(index){state.hunts[who()].splice(Number(index),1);state.huntUpdated[who()]=Date.now();save();scheduleSync()}
function hunts(){return (state.hunts[who()]||[]).map(normalizeHunt)}
function itemCategory(item){const t=[item.title,item.category,item.description].filter(Boolean).join(" ").toLowerCase();if(/\b(bag|bags|purse|purses|tote|totes|satchel|handbag|handbags|clutch|hobo)\b/.test(t))return"bags";if(/\b(shoe|shoes|boot|boots|heel|heels|sneaker|sneakers|loafer|loafers|sandal|sandals|pump|pumps|mule|mules)\b/.test(t))return"shoes";if(/\b(clothing|apparel|jacket|coat|jean|jeans|shirt|dress|skirt|sweater|hoodie|pant|pants|blouse|cardigan|top)\b/.test(t))return"clothes";return"other"}
function matches(item,hunt){const h=normalizeHunt(hunt);if(!item||!item.id||EXCLUDED.test([item.title,item.brand,item.description].filter(Boolean).join(" ")))return false;const hay=[item.title,item.brand,item.description,item.category].join(" ").toLowerCase();if(h.query&&!h.query.toLowerCase().split(/\s+/).filter(Boolean).every(w=>hay.includes(w)))return false;if(h.brand&&!String(item.brand||"").toLowerCase().includes(h.brand.toLowerCase()))return false;if(h.category&&itemCategory(item)!==h.category)return false;if(h.maxPrice){const price=Number(String(item.price??"").replace(/[^0-9.]/g,""));if(!Number.isFinite(price)||price>Number(h.maxPrice))return false}if(h.fitMode&&window.ArPassport&&typeof window.ArPassport.fit==="function"){const v=String(window.ArPassport.fit(item)||"").toLowerCase();if(h.fitMode==="likely"&&!/likely fits|usual size range|measurement is close/.test(v))return false;if(h.fitMode==="avoid"&&/wrong size|too small|may be tight|smaller than your usual size|measured waist appears smaller|waist may feel snug/.test(v))return false}return true}
function checkNewMatches(listings){const seen=new Set(state.seen[who()]||[]),fresh=(Array.isArray(listings)?listings:[]).filter(x=>!seen.has(String(x.id))&&(state.hunts[who()]||[]).some(h=>matches(x,h)));fresh.forEach(x=>{seen.add(String(x.id));snapshot(x)});state.seen[who()]=[...seen].slice(-5000);if(fresh.length){save();scheduleSync()}return fresh}
function isHidden(id){return ["No","Passed"].includes(status(id))}
function getState(){return JSON.parse(JSON.stringify(state))}
function refresh(){state=read();return getState()}

function familyCode(){try{return String(localStorage.getItem("ar-family-code")||"").trim()}catch{return""}}
function mergeRemote(remote){
 if(!remote||typeof remote!=="object")return;
 for(const person of ["Me","Sister"]){
  const incoming=remote.changes&&remote.changes[person]||{};
  for(const [id,change] of Object.entries(incoming)){
   if(DANGEROUS.has(id)||!change||typeof change!=="object"||!Number.isFinite(Number(change.t)))continue;
   const local=state.changes[person][id];
   if(!local||Number(change.t)>Number(local.t||0)){
    state.changes[person][id]=change;
    if(change.status==null)delete state.p[person][id];
    else if(STATUSES.includes(change.status))state.p[person][id]=change.status;
   }
  }
  const remoteHuntTime=Number(remote.huntUpdated&&remote.huntUpdated[person])||0;
  if(remoteHuntTime>Number(state.huntUpdated[person]||0)){state.hunts[person]=(Array.isArray(remote.hunts&&remote.hunts[person])?remote.hunts[person]:[]).map(normalizeHunt).slice(-100);state.huntUpdated[person]=remoteHuntTime}
  state.seen[person]=[...new Set([...(state.seen[person]||[]),...(Array.isArray(remote.seen&&remote.seen[person])?remote.seen[person].map(String):[])])].slice(-5000);
 }
 for(const [id,item] of Object.entries(remote.items||{})){if(!DANGEROUS.has(id)&&item&&typeof item==="object"&&Number(item._t||0)>Number(state.items[id]?._t||0))state.items[id]=item}
}
async function syncNow(){
 if(syncTimer){clearTimeout(syncTimer);syncTimer=null}
 if(syncPromise){syncAgain=true;return syncPromise}
 syncPromise=(async()=>{
  const code=familyCode(),api=String(window.ATTIC_RADAR_API_URL||"").replace(/\/+$/,"");
  if(!code){syncMessage="Add the same family code in Fit Passport on both devices to sync trunks.";return false}
  if(code.length<12){syncMessage="Family code must be at least 12 characters.";return false}
  if(!api){syncMessage="Sync service is not configured on this page.";return false}
  try{
   const response=await fetch(api+"/api/trunk",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({code,doc:{changes:state.changes,items:state.items,hunts:state.hunts,huntUpdated:state.huntUpdated,seen:state.seen}})});
   let data;try{data=await response.json()}catch{throw Error("The sync service returned an unreadable response.")}
   if(!response.ok||!data.ok)throw Error(data.error||"HTTP "+response.status);
   mergeRemote(data.doc||{});save();syncMessage="Trunk synced "+new Date().toLocaleTimeString();return true;
  }catch(error){syncMessage="Sync unavailable; your local trunk is safe. "+String(error.message||"");return false}
 })();
 try{return await syncPromise}finally{syncPromise=null;if(syncAgain){syncAgain=false;scheduleSync()}}
}
function scheduleSync(){if(!familyCode())return;if(syncPromise){syncAgain=true;return}if(syncTimer)clearTimeout(syncTimer);syncTimer=setTimeout(()=>syncNow(),900)}
function syncStatus(){return syncMessage}

if(typeof window!=="undefined"&&window.addEventListener){window.addEventListener("focus",()=>syncNow());window.addEventListener("storage",e=>{if(e.key==="ar-family-code")syncNow()});setInterval(()=>{if(typeof document!=="undefined"&&document.visibilityState!=="hidden")syncNow()},30000)}
window.AtticRadarTrunk={who,setWho,switchWho,status,setStatus,clearStatus,list,count,getItem,exportObject,importObject,csv,addHunt,removeHunt,hunts,checkNewMatches,isHidden,getState,refresh,syncNow,syncStatus};
})();