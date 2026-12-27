import {state as S,api,post,stamp,kg,names,afterWrite,setOperator} from "../api.js";
import {esc,$,heading,card,progress,params,btn,facts,badge,select,formValues,paged,table,modal,close,toast,reportURL,operator,empty,unavailable,pretty} from "../ui.js";
import {icon} from "../icons.js";
const titles={batches:"Batch management",weights:"Weight management",traceability:"QR traceability",dispatch:"Recycler dispatch"};
const help={batches:"Each batch contains 25 verified and physically segregated items of one category.",weights:"Record measurements from a weighing scale. Previous readings stay in the history.",traceability:"Scan with a phone camera to retrieve a report. Check the physical contents separately.",dispatch:"Record each handover step only after it takes place."};
const phases=["CREATED","WEIGHED","STORED","SEALED","DISPATCHED"];
const link=b=>`<a class="link mono" href="${reportURL(b.id)}" target="_blank" rel="noopener">${esc(b.id)}</a>`;
const qrActions=b=>`<div class="actions">${btn("label","Label","traceability","chip",b.id)}<a class="chip" download href="${reportURL(b.id)}/qr?download=true">${icon("download",16)} PNG</a></div>`;
export function production(page){
 const p=params();
 const top=heading(titles[page],help[page],btn("refresh","Refresh","refresh"));
 if(!S.batches)return top+card("Production service",unavailable("Batch records")+'<p class="foot">The current server did not return the batch list. Run the updated web_demo/start_live.ps1 and retry. Inspection records remain available.</p>');
 return top+(page==="batches"?card("Next batch · pending items",progress(),"","horizontal"):"")+
 `<section class="card"><form class="filters" id="batchFilters"><input type="search" name="q" value="${esc(p.q)}" placeholder="Batch ID, operator or bin" aria-label="Search batches">${select("cat",[["","All categories"],...names],p.cat,"Category")}${select("status",[["","All stages"],...phases.map(x=>[x,pretty(x)])],p.status,"Status")}<button type="reset" class="chip">Clear</button></form><div id="results"></div></section>`;
}
export function bindProduction(page){
 const f=$("#batchFilters");if(!f)return;
 function draw(){
  const v=formValues(f);
  const all=S.batches.filter(b=>(!v.cat||b.category===v.cat)&&(!v.status||b.status===v.status)&&[b.id,b.operator,b.bins,b.note].join(" ").toLowerCase().includes(v.q.trim().toLowerCase()));
  if(page==="weights")all.sort((a,b)=>Number(a.net_kg!=null)-Number(b.net_kg!=null));
  paged(all,rows=>{
   if(!rows.length)return empty(S.batches.length?"No batches match these filters.":"No completed batches yet.","batches");
   if(page==="traceability")return `<div class="gallery labels">${rows.map(b=>`<article class="gallery-item"><img loading="lazy" alt="QR for ${esc(b.id)}" src="${reportURL(b.id)}/qr">${link(b)}<p>${b.category} · ${b.item_count} items · ${kg(b.net_kg)}</p>${badge(pretty(b.status))}<small>${stamp(b.created)}</small>${qrActions(b)}</article>`).join("")}</div>`;
   const dispatch=page==="dispatch";
   return table(["Batch ID","Items","Net weight","Status",dispatch?"Last movement":"Created (IST)",dispatch?"Reference":"Operator / bins","Actions"],rows.map(b=>[
    link(b),b.item_count+" "+b.category,kg(b.net_kg),badge(pretty(b.status)),stamp(dispatch?b.moved||b.created:b.created),dispatch?esc(b.note||"—"):esc([b.operator,b.bins].filter(Boolean).join(" / ")||"—"),
    `<div class="actions">${btn("batch",page==="weights"?"Measurements":dispatch?"Lifecycle":"Manage","arrow","chip",b.id)}${page==="batches"?qrActions(b):""}</div>`]));
  },page==="traceability"?8:12);
 }
 f.oninput=draw;f.onsubmit=e=>e.preventDefault();f.onreset=e=>{e.preventDefault();for(const x of f.elements)if(x.name)x.value="";draw()};draw();
}
export async function batchDialog(id,label=false){
 const url=reportURL(id);
 modal("Batch details",'<p>Loading report…</p>');
 $("#dialog").dataset.batch=id;
 const b=await api(url);
 if(!$("#dialog").open||$("#dialog").dataset.batch!==id)return;
 const qr=`<div class="label-print"><img alt="QR for ${esc(id)}" src="${url}/qr"><b>${esc(id)}</b><p>${b.category} · ${b.item_count} items · ${stamp(b.created)}</p></div>
 <div class="actions"><a class="chip" href="${url}/qr?download=true">Download QR</a>${btn("print","Print label","print","chip")}</div>
 ${!b.label_current?'<p class="hint">The server address has changed. Use the full report to update and reprint the label.</p>':""}`;
 const links=`<div class="actions"><a class="button" href="${url}" target="_blank" rel="noopener">Full report ${icon("arrow")}</a><a class="chip" href="${url}/download">Download JSON</a></div>`;
 if(label){modal("QR label",qr+links);return}
 const history=b.history.filter(e=>e.kind==="STATUS_CHANGED");
 const form=`<form id="batchChange" class="stack">${operator()}
 <fieldset><legend>Measured weight · kg</legend>
 <div class="fields">${["net","gross","tare"].map(k=>`<label>${pretty(k)}<input name="${k}" type="number" min="${k==="tare"?0:0.001}" step="0.001" placeholder="kg"></label>`).join("")}</div>
 <p id="estimate">Enter net alone, or gross and tare together.</p>
 <button class="button primary" name="weight">${b.weight?"Save corrected weight":"Record weight"}</button></fieldset>
 ${b.next_status&&b.next_status!=="WEIGHED"?`<label>${b.next_status==="DISPATCHED"?"Handover note · recycler, vehicle, destination and acknowledgement":"Storage location or seal reference"}<input maxlength="300" name="note"></label><button class="button" name="status">Confirm ${pretty(b.next_status)}</button>`:""}</form>`;
 modal("Manage batch",`<h3>${esc(id)}</h3>${links}<div class="stages">${phases.map(x=>`<span class="${phases.indexOf(x)<=phases.indexOf(b.status)?"done":""}">${pretty(x)}</span>`).join("")}</div>
 ${facts([["Items",b.item_count+" "+b.category],["Net weight",kg(b.weight?.net)],["Created by",b.operator],["Containers",[...new Set(b.items.map(r=>r.bin_id).filter(Boolean))].join(", ")||"Unrecorded"]])}
 ${b.status==="DISPATCHED"||b.read_only?"":form}
 <h3>Measurement history</h3>${table(["Measured","Net","Gross","Tare","Operator"],b.weights.map(w=>[stamp(w.measured),kg(w.net),w.gross==null?"—":kg(w.gross),w.tare==null?"—":kg(w.tare),esc(w.operator)]))}
 <h3>Lifecycle history</h3>${history.map(e=>`<p>${stamp(e.at)} · ${esc(e.operator)} · ${pretty(e.details.status)} ${esc(e.details.note)}</p>`).join("")||"Created · "+stamp(b.created)}`);
 const f=$("#batchChange");if(!f)return;
 f.oninput=()=>{
  const {gross,tare}=formValues(f);
  $("#estimate").textContent=gross&&tare?"Net from scale readings · "+(Number(gross)-Number(tare)).toFixed(3)+" kg":"Enter net alone, or gross and tare together.";
 };
 f.onsubmit=async e=>{
   e.preventDefault();const action=e.submitter?.name;if(!action||f.dataset.busy)return;
   const v=formValues(f),op=v.operator.trim();if(!op)return toast("Enter an operator ID.",true);
   const payload=action==="weight"?{net:v.net||null,gross:v.gross||null,tare:v.tare||null}:{status:b.next_status,note:v.note};
   if(action==="status"&&!confirm("Confirm the batch is physically "+b.next_status+"?"))return;
   f.dataset.busy="1";for(const x of f.elements)x.disabled=true;
   try{
    setOperator(op);await post(url+"/"+action,{operator:op,...payload});await afterWrite();
    document.dispatchEvent(new Event("datachange"));
    if(f.isConnected&&$("#dialog").open)await batchDialog(id);
    toast("Batch updated.");
   }catch(err){toast(err.message,true)}
   finally{delete f.dataset.busy;for(const x of f.elements)x.disabled=false}
 };
}
