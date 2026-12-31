/* Attic Radar Cloudflare Worker client helpers. */
(function(root){
 "use strict";
 root.ATTIC_RADAR_API_URL=root.ATTIC_RADAR_API_URL||"https://attic-radar-api.attic-radar-feedback.workers.dev";
 const api=root.ATTIC_RADAR_API_URL.replace(/\/+$/,"");
 let readSyncTimer=null,readSyncPending=null,readSyncWaiters=[];
 async function request(path,options){
  const r=await fetch(api+path,{...options,headers:{"Content-Type":"application/json",...(options&&options.headers||{})},cache:"no-store"});
  const type=r.headers.get("content-type")||"";
  if(!/application\/json/i.test(type))throw Error("Worker returned non-JSON HTTP "+r.status+".");
  const data=await r.json();if(!r.ok)throw Error(data.error||"HTTP "+r.status);return data;
 }
 const helper={
  apiUrl:api,request,
  loadReadState:async()=>{const x=await request("/api/notifications/read");const ids=Array.isArray(x.readIds)?x.readIds:[];try{localStorage.setItem("attic-radar-notifications-read",JSON.stringify(ids))}catch{};window.dispatchEvent(new CustomEvent("attic-radar:shared-read-state",{detail:ids}));return ids},
  syncReadIds:ids=>new Promise((resolve,reject)=>{
   readSyncPending=Array.isArray(ids)?ids:[];
   readSyncWaiters.push({resolve,reject});
   if(readSyncTimer)clearTimeout(readSyncTimer);
   readSyncTimer=setTimeout(async()=>{
    const waiters=readSyncWaiters.splice(0),payload=readSyncPending;
    readSyncTimer=null;
    try{const x=await request("/api/notifications/read",{method:"POST",body:JSON.stringify({ids:payload})});waiters.forEach(w=>w.resolve(x.readIds||[]))}
    catch(e){waiters.forEach(w=>w.reject(e))}
   },1200);
  }),
  pullPinterestRss:async()=>{const pulled=await request("/api/pinterest-rss/pull",{method:"POST",body:"{}"});const cached=await request("/api/pinterest-rss");return{pull:pulled,cache:cached}}
 };
 root.AtticRadarCloudflare=Object.freeze(helper);
})(typeof window!=="undefined"?window:globalThis);
