import {state as S,stamp,names,statusOf,during,dates,net,today} from "../api.js";
import {esc,$,heading,period,card,stat,facts,empty,unavailable,btn,href,paged,formValues,select,csv,pretty,operator,reportURL} from "../ui.js";
import {icon} from "../icons.js";
import {bars,breakdown} from "../charts.js";

export function analytics(){
 const rows=during(S.items),b=during(S.batches,"created");
 const counts=names.map(c=>[c,rows?.filter(r=>r.category===c).length]);
 const weights=names.map(c=>{
  const list=b?.filter(row=>row.category===c&&row.net_kg!=null);
  return [c,list?.length?Number(list.reduce((n,row)=>n+row.net_kg,0).toFixed(3)):null," kg"];
 });
 const reviewed=rows?.filter(r=>r.reviewed),rejected=reviewed?.filter(r=>!r.verified);
 const dispatch=during(S.events,"at")?.filter(e=>e.kind==="STATUS_CHANGED"&&e.details.status==="DISPATCHED");
 return heading("Reports & analytics",dates().start+" — "+dates().end+" · IST",period()+btn("print","Print / PDF","print"))+
 `<div class="metrics">${stat("Inspection records",rows?.length,"inspections")}${stat("Rejection rate",reviewed?.length?(100*rejected.length/reviewed.length).toFixed(1)+"%":rows?"No reviews":null,"verification")}${stat("Measured net weight",net(b),"weights")}${stat("Dispatches",dispatch?.length,"dispatch")}</div>
 <div class="pair">
 ${card("Daily inspections",bars(rows),rows?btn("csv","Export inspections","download","circle","items"):"","activity")}
 ${card("Batch creation",b?bars(b,"created"):unavailable(),b?btn("csv","Export batches","download","circle","batches"):"","activity")}
 ${card("Predicted quantities",rows?breakdown(counts):unavailable("Inspections"))}
 ${card("Measured net weight",b?breakdown(weights):unavailable())}
 ${card("Review outcomes",rows?breakdown(["Verified","Segregated","Pending","Rejected"].map(label=>[label,rows.filter(r=>statusOf(r)===label).length])):unavailable("Inspections"))}
 ${card("Dispatch records",dispatch?dispatch.map(e=>eventRow(e)).join("")||empty("No dispatch events in this period."):unavailable("Dispatch history"),dispatch?btn("csv","Export dispatches","download","circle","dispatch"):"")}
 </div><p class="foot">Inspections use capture dates. Batch weights use the latest reading for each batch created in this period. A dash means no measurement. Dispatches use event dates. Rejection rate excludes pending reviews.</p>`;
}
export function exportReport(type){
 const [data,fields]=type==="items"?[during(S.items),["id","source","batch","number","captured","category","confidence","verified","reviewer","reviewed","sorter","segregated","bin_id","production_batch"]]:
 type==="batches"?[during(S.batches,"created"),["id","category","created","operator","bins","item_count","status","net_kg"]]:
 [during(S.events,"at")?.filter(e=>e.kind==="STATUS_CHANGED"&&e.details.status==="DISPATCHED").map(e=>({...e,reference:e.details.note})),["at","batch_id","operator","reference"]];
 if(data)csv(type,[fields,...data.map(r=>fields.map(k=>r[k]))]);
}
function eventRow(e){
 const text=Object.entries(e.details).filter(([,v])=>v!=null&&v!=="").map(([k,v])=>pretty(k)+" · "+v).join(" / ");
 return `<article class="event">${icon("clock")}<div><strong>${pretty(e.kind)}</strong><small>${stamp(e.at)} · ${esc(e.operator)}</small><p>${esc(text)}</p>
 ${e.batch_id?`<a class="link" href="${reportURL(e.batch_id)}">${esc(e.batch_id)}</a>`:""} ${e.item_id?btn("detail","Inspection "+e.item_id.slice(0,8),"","link",e.item_id):""}</div></article>`;
}
export function audit(){
 return heading("Audit & integrity","Inspection decisions, corrections and production events.",btn("refresh","Refresh","refresh"))+
 card("Record integrity","<p>SHA-256 verification is unavailable. This timeline displays recorded events. A QR label identifies a report and cannot confirm a container’s contents.</p>")+
 (S.events?`<section class="card"><form id="eventFilters" class="filters"><input name="q" aria-label="Search audit events" type="search" placeholder="Operator, batch or record ID">${select("kind",[["","All events"],...new Set(S.events.map(e=>e.kind))],"","Event type")}<label>From<input type="date" name="start"></label><label>Through<input name="end" type="date"></label></form><div id="results"></div></section>`:card("Event history",unavailable("Audit events")));
}
export function bindAudit(){
 const f=$("#eventFilters");if(!f)return;
 f.onsubmit=e=>e.preventDefault();
 f.oninput=()=>{
   const v=formValues(f);
   paged(S.events.filter(e=>(!v.kind||v.kind===e.kind)&&(!v.start||today(e.at)>=v.start)&&(!v.end||today(e.at)<=v.end)&&[e.operator,e.item_id,e.batch_id,e.kind].join(" ").toLowerCase().includes(v.q.trim().toLowerCase())),rows=>rows.map(eventRow).join("")||empty("No matching events"));
 };f.oninput();
}
export function alerts(){
 const list=[];
 const count=S.items?.filter(i=>!i.reviewed).length,waiting=S.items?.filter(i=>i.verified&&!i.segregated).length;
 const weight=S.batches?.filter(b=>b.net_kg==null).length;
 if(!S.system)list.push(["settings","Backend connection unavailable"]);
 if(!S.items)list.push(["inspections","Inspection records unavailable"]);
 if(!S.batches)list.push(["batches","Batch service unavailable"]);
 if(S.camera?.error||S.camera?.warning||!S.camera)list.push(["monitoring",S.camera?.error||S.camera?.warning||"Camera status unavailable"]);
 if(count)list.push(["verification",count+" inspection(s) awaiting review"]);
 if(waiting)list.push(["verification?mode=sort",waiting+" item(s) awaiting physical placement"]);
 if(weight)list.push(["weights",weight+" batch(es) awaiting a scale reading"]);
 return list;
}
export function notifications(){
 const events=S.events?.filter(e=>["CREATED","QR_GENERATED","QR_REISSUED","STATUS_CHANGED","WEIGHT_RECORDED","WEIGHT_CORRECTED"].includes(e.kind));
 return heading("Notifications","Current actions and recent production activity.",btn("refresh","Refresh","refresh"))+
 card("Needs attention",alerts().map(([path,label])=>`<a class="line" href="#/${path}">${esc(label)}${icon("right")}</a>`).join("")||empty("No current actions.","check"))+
 card("Latest production updates",events?events.slice(0,15).map(eventRow).join("")||empty("No production updates yet."):unavailable("Production events"),href("audit","Event history","right","text-link"));
}
export function settings(){
 const c=S.config;
 return heading("Settings","Operator preferences are saved in this browser only.",btn("refresh","Check connection","refresh"))+
 `<div class="pair">${card("Station preferences",`<form id="preferences" class="stack">${operator()}<label>Default bin or container<input maxlength="80" name="bin" value="${esc(S.bin)}" placeholder="Optional"></label>
 <label>Default report period ${select("periodDefault",[["1","Today"],["7","Last 7 days"],["30","Last 30 days"],["month","This month"]],localStorage.period||"7")}</label><label>Desktop sidebar ${select("sidebar",[["compact","Compact"],["wide","Expanded"]],localStorage.sidebar||"compact")}</label>
 <button class="button primary">Save preferences</button></form>`)}
 ${card("AI & camera",facts([["Model",S.system?.model],["Device",S.system?.device],["Classes",Object.values(S.system?.classes||{}).join(", ")||"Unavailable"],["Detection threshold",c?c.confidence*100+"%":"Unavailable"],["Review threshold",c?c.review*100+"%":"Unavailable"],["Camera",!S.camera?"Unavailable":S.camera.running?"Running":"Stopped"],["Production service",S.batches?"Connected":"Unavailable"]])+`<p class="hint">Use the launcher’s -CameraUrl option for a different snapshot source and -LaptopIp for read-only phone reports. Use a trusted private network.</p>`)}
 </div>`;
}
