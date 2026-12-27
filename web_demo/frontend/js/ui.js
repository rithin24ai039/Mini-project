import {state as S,names,statusOf,stamp,today,dates} from "./api.js";
import {icon} from "./icons.js";
export const $=s=>document.querySelector(s);
export const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export const pretty=v=>String(v||"").replaceAll("_"," ").toLowerCase().replace(/\b\w/g,c=>c.toUpperCase());
export const route=(name,params={})=>"#/"+name+(Object.keys(params).length?"?"+new URLSearchParams(params):"");
export const go=(page,params)=>location.hash=route(page,params);
export const href=(page,label,ico,cls="button",params={})=>`<a class="${cls}" href="${esc(route(page,params))}">${ico?icon(ico):""}${esc(label)}</a>`;
export const jump=(page,label="View all")=>`<a class="circle" aria-label="${esc(label)}" title="${esc(label)}" href="#/${page}">${icon("arrow",17)}</a>`;
export const btn=(action,label,ico="",cls="button",val="")=>`<button type="button" data-act="${action}" data-val="${esc(val)}" class="${cls}" title="${esc(label)}" aria-label="${esc(label)}">${ico?icon(ico):""}${cls.includes("circle")?"":esc(label)}</button>`;
export const badge=label=>`<span class="badge ${["Pending","Created","Awaiting weight","Review","Stopped","Rejected","Disconnected"].includes(label)?"attention":""}">${esc(label)}</span>`;
export const card=(title,body,actions="",cls="")=>`<section class="card ${cls}"><div class="card-head"><h2>${esc(title)}</h2>${actions}</div>${body}</section>`;
export const heading=(title,sub="",actions="")=>`<div class="heading"><div><h1>${esc(title)}</h1>${sub?`<p>${esc(sub)}</p>`:""}</div><div class="actions">${actions}</div></div>`;
export const empty=(text,ico="list",actions="")=>`<div class="empty">${icon(ico,25)}<span>${esc(text)}</span>${actions}</div>`;
export const unavailable=(name="Batch data")=>empty(name+" unavailable. Check the server version and connection.","warning",btn("refresh","Retry","refresh","chip"));
export const stat=(label,value,ico)=>`<div class="card metric"><div>${icon(ico)}${esc(label)}</div><strong>${esc(value??"Unavailable")}</strong></div>`;
export const facts=rows=>`<dl>${rows.map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v??"—")}</dd></div>`).join("")}</dl>`;
export const select=(name,items,selected,label)=>`<select aria-label="${esc(label||name)}" name="${name}">${items.map(item=>{const [v,t]=Array.isArray(item)?item:[item,item];return `<option value="${esc(v)}" ${v===selected?"selected":""}>${esc(t)}</option>`}).join("")}</select>`;
export const table=(cols,rows)=>rows.length?`<div class="scroll"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`:empty("No matching records");
export const thumb=r=>`<img loading="lazy" class="thumb" src="/inspections/${encodeURIComponent(r.id)}/thumbnail" alt="${esc(r.category)} object ${r.number}">`;
export const object=r=>`<button class="object" data-act="detail" data-val="${esc(r.id)}">${thumb(r)}<span>${esc(r.category)} <small>${r.source==="camera"?"Track":"Upload"} #${r.number}</small></span></button>`;
export const confidence=r=>`<span class="confidence">${Number(r.confidence).toFixed(1)}% ${r.confidence<50?'<i title="Low confidence" aria-label="Low confidence">!</i>':""}</span>`;
export function recent(items){
 if(!items)return unavailable("Inspections");
 return table(["Object","Source","Confidence","Status","Time (IST)",""],items.map(r=>[object(r),pretty(r.source),confidence(r),badge(statusOf(r)),stamp(r.captured,"time"),btn("detail","Open inspection","arrow","circle",r.id)]));
}
export const operator=()=>`<label>Operator ID<input name="operator" maxlength="80" required autocomplete="off" value="${esc(S.operator)}" placeholder="Enter ID"></label>`;
export const period=()=>`<label class="period">${icon("calendar",17)}${select("period",[["1","Today"],["7","Last 7 days"],["30","Last 30 days"],["month","This month"],["custom",S.period==="custom"?dates().start+" – "+dates().end:"Custom dates"]],S.period,"Reporting period")}${icon("down",16)}</label>`;
export const reportURL=id=>"/batches/"+encodeURIComponent(id);
export function modal(title,content){
 $("#dialogTitle").textContent=title;$("#dialogBody").innerHTML=content;
 if(!$("#dialog").open)$("#dialog").showModal();
 $("#dialog").scrollTop=0;
}
export const close=()=>$("#dialog").close();
let timer;
export function toast(message,error=false){
 const target=$("#dialog").open?$("#modalNotice"):$("#toast");
 target.textContent=message;target.hidden=false;target.classList.toggle("error",error);
 clearTimeout(timer);timer=setTimeout(()=>{for(const el of [$("#toast"),$("#modalNotice")]) el.hidden=true},5500);
}
export function paged(rows,render,size=10){
 let current=0;
 function draw(){
   const total=Math.ceil(rows.length/size);
   $("#results").innerHTML=render(rows.slice(current*size,(current+1)*size))+(total>1?`<div class="pager"><button class="chip" id="backPage" ${current?"":"disabled"}>Previous</button>Page ${current+1} of ${total}<button class="chip" id="nextPage" ${current+1===total?"disabled":""}>Next</button></div>`:"");
   if(total>1){
     $("#backPage").onclick=()=>{current--;draw()};
     $("#nextPage").onclick=()=>{current++;draw()};
   }
 }
 draw();
}
export function csv(filename,rows){
 const cell=value=>{
   const s=String(value??"");
   return '"'+(/^[\s]*[=+@-]/.test(s)?"'":"")+s.replaceAll('"','""')+'"';
 };
 const blob=new Blob(["\uFEFF"+rows.map(r=>r.map(cell).join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"});
 const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=filename+"-"+today()+".csv";a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
export function progress(){
 if(!S.progress)return unavailable("Production progress");
 return `<div class="progress">${names.map(c=>{
  const p=S.progress[c];return `<a href="#/batches?cat=${c}"><b>${c}</b><progress value="${p.pending}" max="25"></progress><span>${p.pending} / 25</span></a>`;
 }).join("")}</div>`;
}
export const params=()=>Object.fromEntries(new URLSearchParams(location.hash.split("?")[1]||""));
export function formValues(form){return Object.fromEntries(new FormData(form))}
