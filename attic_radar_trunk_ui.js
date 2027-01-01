(function(){
"use strict";
const $=(s,r=document)=>r.querySelector(s), esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const STATUSES=["Wanted","Watching","Claimed","Bought","Passed","No"];
function itemFromDetail(){
 const modal=$("#detailModal"),content=$("#detailContent"),actions=content&&$(".detail-actions",content);
 if(!modal||modal.hidden||!content||!actions||$(".ar-trunk-control",content))return;
 const save=$("[data-save]",actions),id=save&&save.dataset.save,title=$(".detail-title",content)?.textContent?.trim();
 if(!id||!title||!window.AtticRadarTrunk)return;
 const item={id,title,price:$(".detail-price",content)?.textContent?.trim()||"",platform:$(".detail-eyebrow",content)?.textContent?.trim()||"",url:$("a[href]",actions)?.href||"",image:$(".detail-image",content)?.src||"",description:$(".detail-description",content)?.textContent?.trim()||""};
 const wrap=document.createElement("div");wrap.className="ar-trunk-control";wrap.style.cssText="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px;padding-top:12px;border-top:1px solid #e7dfd2";
 const label=document.createElement("label");label.textContent="My trunk";label.style.cssText="font-weight:700;font-size:12px";
 const select=document.createElement("select");select.setAttribute("aria-label","Trunk status");select.style.cssText="min-height:40px;padding:8px;border:1px solid #cfc6b8;border-radius:8px;background:#fff;color:#25251f";
 const current=window.AtticRadarTrunk.status(id);select.add(new Option("Not saved", ""));STATUSES.forEach(v=>select.add(new Option(v,v)));select.value=current;
 select.addEventListener("change",()=>{if(select.value)window.AtticRadarTrunk.setStatus(item,select.value);else window.AtticRadarTrunk.clearStatus(id);renderStatus();});
 const status=document.createElement("small");status.className="ar-trunk-sync-status";status.textContent=window.AtticRadarTrunk.syncStatus();status.style.cssText="flex-basis:100%;color:#71695f";
 wrap.append(label,select,status);actions.after(wrap);
}
function renderStatus(){document.querySelectorAll(".ar-trunk-sync-status").forEach(x=>x.textContent=window.AtticRadarTrunk?.syncStatus?.()||"");}
function initDetail(){
 const modal=$("#detailModal");if(!modal)return;
 new MutationObserver(()=>{itemFromDetail();renderStatus()}).observe(modal,{subtree:true,childList:true,attributes:true,attributeFilter:["hidden"]});
 document.addEventListener("visibilitychange",renderStatus);
}
function initTrunkPage(){
 const root=$("[data-trunk-page]");if(!root||!window.AtticRadarTrunk)return;
 const api=window.AtticRadarTrunk, list=$("#trunkItems"), message=$("#trunkMessage"), code=$("#familyCode");
 code.value=localStorage.getItem("ar-family-code")||"";
 function say(s){message.textContent=s}
 function render(){
  const who=api.who();$("#trunkMe").setAttribute("aria-pressed",String(who==="Me"));$("#trunkSister").setAttribute("aria-pressed",String(who==="Sister"));
  const rows=api.list();
  $("#trunkCount").textContent=rows.length+" saved finds";
  if(!rows.length){list.innerHTML='<div class="empty"><strong>Your trunk is empty.</strong>Open a find on the radar and choose Wanted or Watching to start collecting it here.</div>';return}
  list.innerHTML=rows.map(({item,status})=>'<article class="trunk-item" data-id="'+esc(item.id)+'">'+(item.image?'<img loading="lazy" src="'+esc(item.image)+'" alt="">':'<div class="trunk-placeholder">No photo</div>')+'<div class="trunk-info"><b>'+esc(item.title)+'</b><span>'+esc(item.price||"Price not listed")+' · '+esc(item.platform||"Source not listed")+'</span>'+(item.url?'<a href="'+esc(item.url)+'" target="_blank" rel="noopener">Open original listing ↗</a>':'')+'</div><label class="trunk-status-label">Status<select data-trunk-status="'+esc(item.id)+'">'+STATUSES.map(v=>'<option value="'+v+'" '+(status===v?'selected':'')+'>'+v+'</option>').join("")+'</select></label><button type="button" class="trunk-remove" data-trunk-remove="'+esc(item.id)+'">Remove</button></article>').join("");
 }
 $("#trunkMe").addEventListener("click",()=>{api.setWho("Me");render()});
 $("#trunkSister").addEventListener("click",()=>{api.setWho("Sister");render()});
 $("#saveFamilyCode").addEventListener("click",async()=>{const v=code.value.trim();if(v&&v.length<12){say("Use a family code at least 12 characters long.");return}localStorage.setItem("ar-family-code",v);say(v?"Connecting and syncing…":"Family code removed. This device will keep its local trunk.");const ok=await api.syncNow();say(ok?api.syncStatus():api.syncStatus());});
 $("#syncTrunk").addEventListener("click",async()=>{say("Syncing…");await api.syncNow();render();say(api.syncStatus())});
 $("#exportTrunk").addEventListener("click",()=>{const blob=new Blob([JSON.stringify(api.exportObject(),null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="attic-radar-trunk-"+api.who().toLowerCase()+".json";a.click();URL.revokeObjectURL(a.href)});
 $("#exportTrunkCsv").addEventListener("click",()=>{const blob=new Blob([api.csv()],{type:"text/csv;charset=utf-8"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="attic-radar-trunk-"+api.who().toLowerCase()+".csv";a.click();URL.revokeObjectURL(a.href)});
 $("#importTrunk").addEventListener("change",async e=>{const file=e.target.files?.[0];if(!file)return;try{if(file.size>2*1024*1024)throw Error("File is too large (2 MB maximum).");api.importObject(JSON.parse(await file.text()));render();say("Trunk imported. "+api.syncStatus())}catch(err){say(err.message||"Could not import that trunk file.")}finally{e.target.value=""}});
 list.addEventListener("change",e=>{const s=e.target.closest("[data-trunk-status]");if(!s)return;const item=api.getItem(s.dataset.trunkStatus);if(s.value)api.setStatus(item||{id:s.dataset.trunkStatus},s.value);else api.clearStatus(s.dataset.trunkStatus);render()});
 list.addEventListener("click",e=>{const b=e.target.closest("[data-trunk-remove]");if(!b)return;api.clearStatus(b.dataset.trunkRemove);render()});
 render();api.syncNow().then(()=>{render();say(api.syncStatus())});
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",()=>{initDetail();initTrunkPage()});else{initDetail();initTrunkPage()}
})();
