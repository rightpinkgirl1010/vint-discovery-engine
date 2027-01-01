(function(){
"use strict";
const KEY="arx",STATUSES=["Wanted","Watching","Bought","Passed","No"],EXCLUDED=/\b(?:sean(?:\s+john)?|akademiks|mystery(?:\s+bundle)?)\b/i;
const defaults=()=>({who:"Me",p:{Me:{},Sister:{}},items:{},hunts:{Me:[],Sister:[]},seen:{Me:[],Sister:[]}});
function read(){try{const raw=JSON.parse(localStorage.getItem(KEY)||"{}"),base=defaults(),hunts=Array.isArray(raw.hunts)?{Me:raw.hunts,Sister:[]}:{Me:Array.isArray(raw.hunts&&raw.hunts.Me)?raw.hunts.Me:[],Sister:Array.isArray(raw.hunts&&raw.hunts.Sister)?raw.hunts.Sister:[]},seen=Array.isArray(raw.seen)?{Me:raw.seen,Sister:[]}:{Me:Array.isArray(raw.seen&&raw.seen.Me)?raw.seen.Me:[],Sister:Array.isArray(raw.seen&&raw.seen.Sister)?raw.seen.Sister:[]};return {...base,...raw,p:{Me:{...(raw.p&&raw.p.Me||{})},Sister:{...(raw.p&&raw.p.Sister||{})}},items:{...(raw.items||{})},hunts,seen}}catch{return defaults()}}
let state=read();
function save(){try{localStorage.setItem(KEY,JSON.stringify(state))}catch{}}
function who(){return state.who==="Sister"?"Sister":"Me"}
function setWho(value){state.who=value==="Sister"?"Sister":"Me";save();return who()}
function switchWho(){return setWho(who()==="Me"?"Sister":"Me")}
function snapshot(item){if(!item||!item.id)return;state.items[String(item.id)]={id:String(item.id),title:String(item.title||"Untitled find"),price:item.price??"",url:String(item.url||item.link||item.source_url||""),image:String(item.image||item.photo||""),platform:String(item.platform||item.source||""),brand:String(item.brand||""),category:String(item.category||""),description:String(item.description||""),address:String(item.address||""),city:String(item.city||""),state:String(item.state||""),event_date:String(item.event_date||item.start_date||item.date||""),end_date:String(item.end_date||item.endDate||""),latitude:item.latitude??item.lat??null,longitude:item.longitude??item.lon??item.lng??null}}
function status(id){return state.p[who()][String(id)]||""}
function setStatus(item,value){const id=String(typeof item==="object"?item.id:item||"");if(!id||!STATUSES.includes(value))return false;if(typeof item==="object")snapshot(item);state.p[who()][id]=value;save();return true}
function clearStatus(id){delete state.p[who()][String(id)];save()}
function getItem(id,live){return (Array.isArray(live)?live.find(x=>String(x.id)===String(id)):null)||state.items[String(id)]||null}
function list(live){return Object.keys(state.p[who()]).filter(id=>state.p[who()][id]&&state.p[who()][id]!=="No").map(id=>({item:getItem(id,live),status:state.p[who()][id]})).filter(x=>x.item)}
function count(){return Object.values(state.p[who()]).filter(v=>v&&v!=="No").length}
function exportObject(){return {who:who(),marks:{...state.p[who()]},items:{...state.items},hunts:hunts(),seen:state.seen[who()].slice()}}
function importObject(value){if(!value||typeof value!=="object"||!value.marks||typeof value.marks!=="object")throw Error("That file is not an Attic Radar trunk.");const source=value.who==="Sister"?"Sister":"Me",target=source===who()?(source==="Me"?"Sister":"Me"):who();state.p[target]={...state.p[target],...value.marks};state.items={...state.items,...(value.items&&typeof value.items==="object"?value.items:{})};const importedHunts=Array.isArray(value.hunts)?value.hunts:[];state.hunts[target]=[...new Set([...(state.hunts[target]||[]),...importedHunts.map(String)])].slice(0,100);state.seen[target]=[...new Set([...(state.seen[target]||[]),...(Array.isArray(value.seen)?value.seen.map(String):[])])].slice(-5000);save();return target}
function csv(){const rows=list(),cell=v=>'"'+String(v??"").replace(/^[=+@-]/,"'$&").replace(/"/g,'""')+'"';return [["Name","Price","Link","Status","Source","Listing ID","Event date","End date","Address","City","State"].map(cell).join(","),...rows.map(({item,status})=>[item.title,item.price,item.url,status,item.platform,item.id,item.event_date,item.end_date,item.address,item.city,item.state].map(cell).join(","))].join("\r\n")}
function addHunt(query,listings){const q=String(query||"").trim().replace(/\s+/g," ").slice(0,100);if(!q)return false;const current=state.hunts[who()]||(state.hunts[who()]=[]);if(!current.some(x=>x.toLowerCase()===q.toLowerCase()))current.push(q);const seen=new Set(state.seen[who()]||[]);for(const x of Array.isArray(listings)?listings:[])if(matches(x,q))seen.add(String(x.id));state.seen[who()]=[...seen].slice(-5000);save();return true}
function removeHunt(index){state.hunts[who()].splice(Number(index),1);save()}
function hunts(){return (state.hunts[who()]||[]).slice()}
function matches(item,query){if(!item||!item.id||EXCLUDED.test([item.title,item.brand,item.description].filter(Boolean).join(" ")))return false;const hay=[item.title,item.brand,item.description,item.category].join(" ").toLowerCase();return String(query).toLowerCase().split(/\s+/).filter(Boolean).every(w=>hay.includes(w))}
function checkNewMatches(listings){const seen=new Set(state.seen[who()]||[]),fresh=(Array.isArray(listings)?listings:[]).filter(x=>!seen.has(String(x.id))&&(state.hunts[who()]||[]).some(h=>matches(x,h)));fresh.forEach(x=>{seen.add(String(x.id));snapshot(x)});state.seen[who()]=[...seen].slice(-5000);if(fresh.length)save();return fresh}
function isHidden(id){return ["No","Passed"].includes(status(id))}
function getState(){return JSON.parse(JSON.stringify(state))}
function refresh(){state=read();return getState()}
window.AtticRadarTrunk={who,setWho,switchWho,status,setStatus,clearStatus,list,count,getItem,exportObject,importObject,csv,addHunt,removeHunt,hunts,checkNewMatches,isHidden,getState,refresh};
})();