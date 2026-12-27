import {state as S,refresh,cameraStatus,setOperator,today,dates} from "./api.js";
import {$,esc,btn,href,modal,close,toast,go,formValues,reportURL,empty} from "./ui.js";
import {icon,logo} from "./icons.js";
import {overview,categories} from "./pages/overview.js";
import {inspections,bindInspections,verification,bindVerification,detail,upload} from "./pages/inspections.js";
import {production,bindProduction,batchDialog} from "./pages/production.js";
import {analytics,audit,bindAudit,notifications,settings,alerts,exportReport} from "./pages/reports.js";
import {monitoring,syncCamera,control,recentCamera} from "./pages/monitoring.js";

const titles={overview:"Overview",monitoring:"Live monitoring",inspections:"AI inspections",verification:"Human verification",categories:"Plastic categories",batches:"Batch management",weights:"Weight management",traceability:"QR traceability",dispatch:"Recycler dispatch",history:"Inspection history",analytics:"Reports & analytics",audit:"Audit & integrity",notifications:"Notifications",settings:"Settings"};
const groups=[["Workspace","overview","monitoring","inspections","verification","categories"],["Production","batches","weights","traceability","dispatch"],["Insights","history","analytics","audit"],["System","notifications","settings"]];
const views={overview,monitoring,verification,categories,analytics,audit,notifications,settings};
const batchPages=["batches","weights","traceability","dispatch"];
const page=()=>location.hash.slice(2).split("?")[0]||"overview";
const compact=matchMedia("(max-width: 850px)");
let dirty=false,loaded=false;
function profile(){
 $("#avatar").textContent=S.operator?S.operator.slice(0,2).toUpperCase():"";
 if(!S.operator)$("#avatar").innerHTML=icon("user");
 $("#account").title=S.operator||"Operator menu";
}
function shell(){
 $("#header").innerHTML=`<div class="brand">${btn("menu","Toggle sidebar","menu","circle")}<a href="#/overview">${logo}<b>EPR MRF <em>AI</em></b></a></div>
 <nav class="top-tabs" aria-label="Sections">${[["overview","Overview"],["inspections","Inspections"],["batches","Production"],["analytics","Reports"]].map(([id,name])=>href(id,name,"","top-link")).join("")}</nav>
 <div class="utilities"><a id="cameraBadge" href="#/monitoring" aria-label="Camera status"></a>
 ${btn("search","Search records (Ctrl+K)","search","circle")}
 <a href="#/notifications" class="circle" id="bell" aria-label="Notifications">${icon("notifications")}<i hidden></i></a>
 <button id="account" aria-label="Operator menu" data-act="account"><span id="avatar"></span>${icon("down",15)}</button></div>`;
 $("#rail").innerHTML=groups.map(([title,...ids])=>`<div class="navgroup"><small>${title}</small>${ids.map(id=>`<a href="#/${id}" title="${titles[id]}" aria-label="${titles[id]}">${icon(id,20)}<span>${titles[id]}</span></a>`).join("")}</div>`).join("");
 document.body.classList.toggle("wide-nav",localStorage.sidebar==="wide");
 $("#dialogClose").innerHTML=icon("close");
 $("#dialog").onclose=()=>{$("#dialogBody").replaceChildren();$("#modalNotice").hidden=true;delete $("#dialog").dataset.batch};
 profile();
}
function updateNav(){
 const id=page();
 const section=id==="overview"?id:batchPages.includes(id)?"batches":["monitoring","inspections","verification","categories"].includes(id)?"inspections":["analytics","history","audit"].includes(id)?"analytics":"";
 for(const a of document.querySelectorAll("#rail a,.top-link")){
   const selected=a.hash==="#/"+(a.classList.contains("top-link")?section:id);
   if(selected)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
 }
 $("#bell i").hidden=!alerts().length;
 $("#bell").title=alerts().length+" current alerts";
}
function render(){
 if(!loaded)return;
 const id=page();
 if(!Object.hasOwn(titles,id)){location.replace("#/overview");return}
 dirty=false;document.title=titles[id]+" · EPR MRF AI";
 const main=$("#main");
 const viewer=$("#feed");
 if(main.contains(viewer))$("#mini").append(viewer);
 main.innerHTML=(!S.system?'<div class="hint">Station offline. Check the backend and retry. '+btn("refresh","Retry","refresh","chip")+'</div>':"")+
 (batchPages.includes(id)?production(id):["inspections","history"].includes(id)?inspections(id==="history"):views[id]());
 updateNav();syncCamera();
 if(batchPages.includes(id))bindProduction(id);
 if(["inspections","history"].includes(id))bindInspections(id==="history");
 if(id==="verification")bindVerification();
 if(id==="audit")bindAudit();
 if(id==="settings")$("#preferences").onsubmit=e=>{
  e.preventDefault();const v=formValues(e.target);if(!v.operator.trim())return toast("Enter an operator ID.",true);
  setOperator(v.operator);S.bin=localStorage.bin=v.bin.trim();localStorage.sidebar=v.sidebar;S.period=localStorage.period=v.periodDefault;
  document.body.classList.toggle("wide-nav",v.sidebar==="wide");dirty=false;toast("Preferences saved on this device.");
 };
}
function search(){
 modal("Search the station",'<input id="query" type="search" aria-label="Search" placeholder="Inspection, category, operator, bin or batch"><div id="hits"></div>');
 const q=$("#query");q.focus();
 q.oninput=()=>{
  const text=q.value.toLowerCase().trim();
  const match=fields=>fields.join(" ").toLowerCase().includes(text);
  const hits=[...Object.entries(titles).filter(([,v])=>match([v])).slice(0,5).map(([k,v])=>href(k,v,k,"line")),
   ...(S.items||[]).filter(r=>match([r.id,r.batch,r.number,r.verified,r.category,r.reviewer,r.sorter,r.bin_id])).slice(0,12).map(r=>btn("detail",r.category+" · "+r.source+" #"+r.number+" · "+r.id,"inspections","line",r.id)),
   ...(S.batches||[]).filter(b=>match([b.id,b.operator,b.bins,b.status])).slice(0,12).map(b=>btn("batch",b.id,"batches","line",b.id))];
  $("#hits").innerHTML=hits.join("")||empty("No matching records.");
 };
 q.oninput();
}
function custom(){
 const {start,end}=dates();
 modal("Reporting period",`<form id="range" class="stack"><label>From<input required type="date" name="start" max="${today()}" value="${start}"></label><label>Through<input required type="date" name="end" max="${today()}" value="${end}"></label><button class="button primary">Apply dates</button></form>`);
 $("#range").onsubmit=e=>{e.preventDefault();const v=formValues(e.target);if(v.start>v.end)return toast("Choose a start date before the end date.",true);Object.assign(S,v,{period:"custom"});close();render()};
}
function menu(forceClose=false){
 if(compact.matches){
  document.body.classList.toggle("drawer",!forceClose&&!document.body.classList.contains("drawer"));
 }else if(!forceClose){
  localStorage.sidebar=document.body.classList.toggle("wide-nav")?"wide":"compact";
 }
}
async function reload(){
 await refresh();await cameraStatus();render();
}
const actions={
 menu:()=>menu(),close,search,refresh:reload,upload,detail,start:()=>control("start"),stop:()=>control("stop"),
 batch:id=>batchDialog(id),label:id=>batchDialog(id,true),csv:exportReport,print:()=>window.print(),
 account:()=>modal("Operator profile",`<p>${esc(S.operator||"No operator selected")} · Local station</p><p>Operator IDs identify declarations on this laptop. They are not authenticated accounts.</p><div class="actions">${href("settings","Operator settings","settings","button")}${S.operator?btn("clearOperator","Clear operator","close","chip"):""}</div>`),
 clearOperator:()=>{setOperator("");close();render()}
};
document.addEventListener("click",async e=>{
 const a=e.target.closest("a");
 if(a?.hash.startsWith("#/")){menu(true);if($("#dialog").open)close()}
 const el=e.target.closest("[data-act]");if(!el)return;
 try{await actions[el.dataset.act]?.(el.dataset.val)}catch(error){toast(error.message,true)}
});
document.addEventListener("input",e=>{if(e.target.closest("#main form"))dirty=true});
document.addEventListener("change",e=>{
 if(e.target.name==="period"){
   if(e.target.value==="custom"){e.target.value=S.period;custom()}else{S.period=e.target.value;render()}
 }
});
document.addEventListener("keydown",e=>{
 if(e.key==="Escape")menu(true);
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();search()}
});
document.addEventListener("operatorchange",profile);
document.addEventListener("datachange",render);
window.addEventListener("hashchange",()=>{close();menu(true);render();window.scrollTo(0,0);$("#main").focus({preventScroll:true})});
$("#scrim").onclick=()=>menu(true);
shell();
let lastRefresh=0;
async function tick(){
 try{
  if(!document.hidden){
   await cameraStatus();
   const id=page(),due=Date.now()-lastRefresh>(["verification","monitoring"].includes(id)?5000:20000);
   if(due){
    await refresh();lastRefresh=Date.now();
    if(!loaded||(!dirty&&!$("#dialog").open&&!$("#main").contains(document.activeElement)&&["overview","verification","notifications"].includes(id))){
     loaded=true;render();
    }
    if(id==="monitoring"&&$("#liveRecent"))$("#liveRecent").innerHTML=recentCamera();
   }
   syncCamera();updateNav();
  }
 }catch(err){toast(err.message,true)}
 finally{setTimeout(tick,document.hidden?4000:page()==="monitoring"||S.camera?.running?1000:4000)}
}
tick();
