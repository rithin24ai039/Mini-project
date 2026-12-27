import {state as S,during,net,names,materials,today,kg,stamp} from "../api.js";
import {esc,card,heading,jump,stat,recent,period,href,progress,empty,badge,reportURL,unavailable,facts} from "../ui.js";
import {icon} from "../icons.js";
import {bars,donut} from "../charts.js";

// Three separated isometric inspection layers, independent of the live feed.
function layers(){
 const slab=(y,fill)=>`<g transform="translate(0 ${y})"><path d="M15 41 85 5 155 41V51L85 87 15 51Z" fill="#242424" stroke="${fill}"/><path d="M15 41 85 5 155 41 85 77Z" stroke="${fill}" fill="${fill}" fill-opacity=".21"/><path d="M85 77v10" stroke="${fill}"/></g>`;
 return `<svg class="layers" viewBox="0 0 170 159" fill="none" aria-hidden="true">
 ${slab(62,"#7b7b7b")}${slab(35,"#f25623")}${slab(8,"#f25623")}
 <path d="M15 49 85 13 155 49 85 85Z" fill="#F25623"/>
 <g transform="matrix(1 .51 -1 .51 85 13)" stroke="#171717" stroke-width="2.4">
 <path d="M14 25V14h11m20 0h11v11m0 20v11H45m-20 0H14V45M11 35h48"/>
 <path d="M26 29v-4h18v4M26 42v4h18v-4"/></g>
 <path d="M15 16v130m70-10v22M155 15v128" stroke="#fff" stroke-dasharray="2 5" opacity=".5"/></svg>`;
}
export function overview(){
 const rows=during(S.items), b=during(S.batches,"created"), verified=rows?.filter(r=>r.verified).length;
 const waiting=S.items?.filter(r=>!r.reviewed).length, sorted=rows?.filter(r=>r.segregated).length;
 const newToday=S.items?.filter(r=>today(r.captured)===today()).length;
 const batchRows=S.batches?.slice(0,4);
 return heading("Operations overview","",period()+href("monitoring","Live monitoring","monitoring","button primary"))+
 `<div class="overview">
 <div class="summary-stack"><section class="card hero">${layers()}<div class="card-head"><h2>${icon("inspections")} AI inspections</h2>${jump("inspections","Open AI inspections")}</div>
 <div class="number">${rows?.length??"—"}</div><p>Objects detected</p>
 <div class="hero-base"><span>${icon("check",16)} ${verified??"—"} verified</span><span>${newToday??"—"} today</span></div></section>
 <a href="#/verification" class="card pending"><div><span>Pending review</span><strong>${waiting??"—"}</strong></div><div class="circle">${icon("arrow")}</div></a></div>
 ${card("Inspection activity",`<div class="chart-key"><i></i> Detected objects <span>IST</span></div>${bars(rows)}`,jump("analytics","View analytics"),"activity")}
 ${card("Plastic distribution",donut(rows),jump("categories","Open plastic categories"),"distribution")}
 <div class="metrics">${stat("Physically segregated",sorted,"verification")}${stat("Batches created",b?.length,"batches")}${stat("Measured net weight",net(b),"weights")}${stat("Dispatched batches",b?.filter(r=>r.status==="DISPATCHED").length,"dispatch")}</div>
 ${card("Recent inspections",recent(S.items?.slice(0,5)),href("history","View all","right","text-link"),"wide")}
 ${card("Batch progress",progress(),jump("batches","View batches"))}
 ${card("Recent batches",!batchRows?unavailable():batchRows.length?batchRows.map(r=>`<a class="line" href="${reportURL(r.id)}"><span>${esc(r.id)}<small>${stamp(r.created)} · ${kg(r.net_kg)}</small></span>${badge(r.status)}</a>`).join(""):empty("No completed batches yet"),jump("batches","View batches"),"wide")}
 ${card("Station status",facts([["AI model",S.system?.model],["Device",S.system?.device],["Camera",!S.camera?"Unavailable":S.camera.running?"Running":"Stopped"],["Live FPS",S.camera?.running?S.camera.fps:null]]),jump("monitoring","Open monitoring"))}
 ${card("Recent audit events",S.events?S.events.slice(0,4).map(e=>`<div class="line">${esc(e.kind.replaceAll("_"," "))} · ${esc(e.operator)}<small>${stamp(e.at)}</small></div>`).join("")||empty("No events yet"):unavailable("Event history"),jump("audit","View audit events"),"full")}
 </div><p class="foot">Period totals use inspection and batch creation dates in IST. Queues, status and recent activity show the latest records.</p>`;
}
export function categories(){
 return heading("Plastic categories","All-time records · Predictions and verified materials are counted separately.")+
 `<div class="tiles">${names.map((c,i)=>{
 const batches=S.batches?.filter(b=>b.category===c),p=S.progress?.[c];
 const predicted=S.items?.filter(r=>r.category===c),approved=S.items?.filter(r=>r.verified===c);
 return card(c,`<p>${materials[i]}</p>${facts([["AI detections",predicted?.length],["Verified",approved?.length],["Segregated",approved?.filter(r=>r.segregated).length],["Rejected predictions",predicted?.filter(r=>r.reviewed&&!r.verified).length],["Completed batches",batches?.length],["Net weight",net(batches)]])}
 <div class="line">Next batch <b>${p?p.pending+" / 25":"Unavailable"}</b></div>${p?`<progress value="${p.pending}" max="25"></progress>`:""}
 <div class="actions">${href("inspections","Predictions",null,"chip",{cat:c})}${href("history","Verified",null,"chip",{verified:c})}</div>`,`<span class="resin">0${i+1}</span>`,"material");
 }).join("")}</div><p class="foot">Contamination is not recorded by this station. AI categories are visual estimates.</p>`;
}
