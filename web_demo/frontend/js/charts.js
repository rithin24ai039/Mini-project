import {names,dates,dayOffset,today} from "./api.js";
import {empty,esc} from "./ui.js";
const colors=["#F25623","#797979","#f9a98d","#aaa","#4d4d4d","#171717"];
export function donut(items){
 if(!items)return empty("Inspection data unavailable","warning");
 const total=items.length;
 let offset=0;
 const values=names.map(c=>items.filter(r=>r.category===c).length);
 const segments=values.map((n,i)=>{
   if(!n)return "";
   const len=n*100/total, start=offset;offset+=len;
   return `<circle cx="60" cy="60" r="50" fill="none" stroke="${colors[i]}" stroke-width="14" pathLength="100" stroke-dasharray="${Math.max(.05,len-(n===total?0:1.1))} 100" stroke-dashoffset="-${start}" transform="rotate(-90 60 60)"><title>${names[i]} · ${n}</title></circle>`;
 }).join("");
 return `<div class="donut"><div class="ring"><svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="50" fill="none" stroke="#eee" stroke-width="14"/>${segments}</svg><div><strong>${total}</strong><span>Objects</span></div></div><div class="legend">${names.map((c,i)=>`<a href="#/inspections?cat=${c}"><i style="background:${colors[i]}"></i>${c}<b>${values[i]}</b></a>`).join("")}</div></div>`;
}
export function bars(items,key="captured"){
 if(!items)return empty("Activity unavailable","warning");
 const {start,end}=dates(), span=Math.round((Date.parse(end)-Date.parse(start))/86400000)+1;
 const hours=span===1,step=Math.ceil(span/10),count=hours?8:Math.ceil(span/step);
 const slots=Array.from({length:count},(_,i)=>({day:dayOffset(start,i*step),n:0}));
 for(const row of items){
   const index=hours?Math.floor(new Date(Date.parse(row[key])+19800000).getUTCHours()/3):Math.floor((Date.parse(today(row[key]))-Date.parse(start))/86400000/step);
   if(slots[index])slots[index].n++;
 }
 const peak=Math.max(...slots.map(x=>x.n)), interval=Math.max(1,Math.ceil(peak/4)),max=interval*4;
 const labels=slots.map(({day},i)=>hours?String(i*3).padStart(2,"0")+"h":new Date(day).toLocaleDateString("en-GB",{timeZone:"UTC",...(span<=7?{weekday:"short"}:{day:"numeric",month:"short"})}));
 return `<div class="bars">${Array.from({length:5},(_,i)=>`<div class="gridline" style="top:${i*25}%"><span>${max-interval*i}</span></div>`).join("")}
 ${slots.map(({day,n},i)=>{
   const label=(hours?labels[i]+" IST":day+(step>1?" to "+[end,dayOffset(day,step-1)].sort()[0]:""))+" · "+n;
   return `<div class="bar-slot" title="${label}" aria-label="${label}"><div class="bar ${n&&n===peak?"peak":""}" style="height:${n*100/max}%">${n?`<b>${n}</b>`:""}</div><span>${labels[i]}</span></div>`;
 }).join("")}</div>${!peak?'<p class="muted">No activity in this period.</p>':step>1?`<small>Grouped in ${step}-day intervals</small>`:""}`;
}
export function breakdown(series){
 const max=Math.max(1,...series.map(([,n])=>n||0));
 return `<div class="breakdown">${series.map(([label,n,suffix=""])=>`<div><span>${esc(label)}</span><progress max="${max}" value="${n||0}"></progress><b>${n==null?"—":n+suffix}</b></div>`).join("")}</div>`;
}
