/* Attic Radar shared favorites + notifications on Cloudflare KV.
 * Firebase is read once, only to migrate the existing public saved list.
 */
(function(root){
 "use strict";
 const API=String(root.ATTIC_RADAR_API_URL||"").replace(/\/+$/,"");
 const FAV="attic-radar-favorites",READ="attic-radar-notifications-read";
 const normalizeIds=(values,max=1000)=>{if(!Array.isArray(values))return[];const out=[],seen=new Set();for(const x of values){if(typeof x!=="string")continue;const id=x.trim();if(!id||id.length>200||/[\u0000-\u001f\u007f]/.test(id)||seen.has(id))continue;seen.add(id);out.push(id);if(out.length>=max)break}return out};
 const localIds=()=>{try{const x=JSON.parse(localStorage.getItem(FAV)||"[]");return Array.isArray(x)?normalizeIds(x):Object.keys(x||{}).filter(k=>x[k]).slice(0,1000)}catch{return[]}};
 const writeLocal=(key,ids)=>{try{localStorage.setItem(key,JSON.stringify(ids))}catch{}};
 async function request(path,options){
  if(!API)throw Error("Cloudflare Worker URL is not configured.");
  const r=await fetch(API+path,{...options,headers:{"Content-Type":"application/json",...(options&&options.headers||{})},cache:"no-store"});
  const ct=r.headers.get("content-type")||"";
  if(!/application\/json/i.test(ct))throw Error("Worker returned non-JSON HTTP "+r.status+".");
  const data=await r.json();if(!r.ok)throw Error(data.error||"Worker HTTP "+r.status);return data;
 }
 async function legacyFirebaseIds(){
  const c=root.ATTIC_RADAR_FIREBASE_CONFIG;
  if(!c||!c.apiKey||!c.projectId)return{ids:[],read:false};
  try{
   const base="https://www.gstatic.com/firebasejs/13.5.1/";
   const [appSdk,authSdk,fs]=await Promise.all([import(base+"firebase-app.js"),import(base+"firebase-auth.js"),import(base+"firebase-firestore.js")]);
   let app;try{app=appSdk.getApp("attic-radar-shared-favorites")}catch{app=appSdk.initializeApp(c,"attic-radar-shared-favorites")}
   const auth=authSdk.getAuth(app);if(!auth.currentUser)await authSdk.signInAnonymously(auth);
   const db=fs.getFirestore(app),snap=await fs.getDoc(fs.doc(db,"publicData","sharedFavorites"));
   return{ids:snap.exists()?normalizeIds(snap.data()?.ids):[],read:true};
  }catch(e){console.warn("Legacy Firebase favorites migration was unavailable:",e);return{ids:[],read:false}}
 }
 async function connect(options){
  const settings=options||{},subscribers=new Set();let ids=[],available=false,stopped=false,poll=null;
  const emit=(error)=>subscribers.forEach(fn=>{try{fn(error?null:ids.slice(),error||null)}catch(e){console.error(e)}});
  const refresh=async()=>{const data=await request("/api/favorites");const next=normalizeIds(data.ids);if(JSON.stringify(next)!==JSON.stringify(ids)){ids=next;writeLocal(FAV,ids);if(typeof window!=="undefined"&&typeof CustomEvent!=="undefined")window.dispatchEvent(new CustomEvent("attic-radar:favorites-updated",{detail:{ids}}));emit()}available=true;return ids.slice()};
  let current=await request("/api/favorites");
  ids=normalizeIds(current.ids);
  if(current.updatedAt==null){
   const legacy=await legacyFirebaseIds();
   const initial=normalizeIds([...legacy.ids,...(settings.seedIds||[]),...localIds()]);
   if(legacy.read||initial.length){
    try{await request("/api/favorites/initialize",{method:"POST",body:JSON.stringify({ids:initial})});current={ids:initial,updatedAt:new Date().toISOString()};ids=initial}
    catch(e){if(!/already initialized|409/i.test(e.message))console.warn("Could not initialize the Worker favorites list:",e);current=await request("/api/favorites");ids=normalizeIds(current.ids)}
   }
  }
  available=true;writeLocal(FAV,ids);if(typeof window!=="undefined"&&typeof CustomEvent!=="undefined")window.dispatchEvent(new CustomEvent("attic-radar:favorites-updated",{detail:{ids}}));
  const backend={
   mode:"cloudflare",
   subscribe(fn){if(typeof fn!=="function")throw TypeError("Listener required.");subscribers.add(fn);fn(ids.slice());if(!poll)poll=setInterval(()=>{if(!stopped)refresh().catch(e=>{available=false;emit(e)})},60000);return()=>subscribers.delete(fn)},
   async setSaved(rawId,shouldSave){
    const id=String(rawId||"").trim();if(!id||id.length>200)throw Error("Saved-find ID must be 1–200 characters.");
    if(typeof shouldSave!=="boolean")throw TypeError("Saved state must be true or false.");
    await refresh();const has=ids.includes(id);if(has===shouldSave)return false;
    const result=await request("/api/favorites/toggle",{method:"POST",body:JSON.stringify({id})});
    ids=normalizeIds(result.ids);writeLocal(FAV,ids);if(typeof window!=="undefined"&&typeof CustomEvent!=="undefined")window.dispatchEvent(new CustomEvent("attic-radar:favorites-updated",{detail:{ids}}));emit();return result.saved===shouldSave;
   },
   getIds(){return ids.slice()},
   async loadReadState(){const data=await request("/api/notifications/read");const readIds=normalizeIds(data.readIds,5000);writeLocal(READ,readIds);root.dispatchEvent(new CustomEvent("attic-radar:shared-read-state",{detail:readIds}));return readIds},
   async syncReadIds(values){const readIds=normalizeIds(values,5000);const result=await request("/api/notifications/read",{method:"POST",body:JSON.stringify({ids:readIds})});writeLocal(READ,result.readIds||readIds);return result.readIds||readIds},
   disconnect(){stopped=true;if(poll)clearInterval(poll);subscribers.clear()}
  };
  backend.loadReadState().catch(e=>console.warn("Shared notification state unavailable:",e));
  return backend;
 }
 root.AtticRadarSharedFavorites=Object.freeze({connect,normalizeIds,request,apiUrl:API});
})(typeof window!=="undefined"?window:globalThis);
