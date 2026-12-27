import {state as S,api,post,statusOf,afterWrite,names,stamp,setOperator} from "../api.js";
import {esc,$,card,heading,btn,href,thumb,object,confidence,badge,table,formValues,paged,params,go,modal,close,toast,facts,operator,select,empty,unavailable,reportURL} from "../ui.js";
import {icon} from "../icons.js";

const idText=r=>(r.source==="camera"?"Track ":"Upload object ")+"#"+r.number;
const info=r=>facts([["Inspection ID",r.id],["Session",r.batch],["Source",r.source],["Detected (IST)",stamp(r.captured)],["Prediction",r.category+" · "+r.confidence+"%"],["Verified category",r.verified],["Reviewer",r.reviewer],["Reviewed",stamp(r.reviewed)],["Sorting operator",r.sorter],["Physical declaration",stamp(r.segregated)],["Bin",r.bin_id]]);
const photo=r=>`<div class="preview">${thumb(r)}</div>`;
export function detail(id){
 const r=S.items?.find(x=>x.id===id);
 if(!r)return toast("Inspection unavailable. Refresh the list.",true);
 modal(idText(r),photo(r)+info(r)+`<div class="actions">${badge(statusOf(r))}${!r.segregated&&(!r.reviewed||r.verified)?href("verification","Open in verification","right","button primary",{id:r.id}):""}${r.production_batch?`<a class="button" href="${reportURL(r.production_batch)}">Batch report</a>`:""}</div>`);
}
export function inspections(history){
 const p=params();
 return heading(history?"Inspection history":"AI inspections",history?"Search recorded decisions, operators and physical declarations.":"Review AI predictions from the camera and uploaded images.",history?btn("refresh","Refresh","refresh"):btn("upload","Upload image","upload","button primary"))+
 `<section class="card"><form class="filters" id="filters">
 <input type="search" name="q" value="${esc(p.q)}" aria-label="Search inspections" placeholder="Search ID, operator, bin…">
 ${select("cat",[["","AI category"],...names],p.cat,"AI category")}
 ${select("verified",[["","Verified category"],...names],p.verified,"Verified category")}
 ${select("source",[["","All sources"],["camera","Camera"],["upload","Upload"]],p.source,"Source")}
 ${select("status",[["","All statuses"],"Pending","Verified","Segregated","Rejected"],p.status,"Review status")}
 ${select("confidence",[["","Confidence"],["low","Below 50%"],["high","50% or higher"]],p.confidence,"Confidence")}
 ${history?'<label>From<input name="start" type="date"></label><label>Through<input name="end" type="date"></label>':select("layout",["Gallery","Table"],p.layout,"Layout")}
 <button type="reset" class="chip">Clear</button></form><div id="results"></div></section>`;
}
export function bindInspections(history){
 const f=$("#filters");
 function filter(){
   if(!S.items){$("#results").innerHTML=unavailable("Inspections");return}
   const v=formValues(f);
   const rows=S.items.filter(r=>{
     const day=new Date(Date.parse(r.captured)+19800000).toISOString().slice(0,10);
     return (!v.cat||v.cat===r.category)&&(!v.verified||v.verified===r.verified)&&(!v.source||v.source===r.source)&&(!v.status||v.status===statusOf(r))&&(!v.confidence||(v.confidence==="low")===(r.confidence<50))&&(!v.start||day>=v.start)&&(!v.end||day<=v.end)&&
      [r.id,r.number,r.batch,r.category,r.verified,r.reviewer,r.sorter,r.bin_id,r.production_batch].join(" ").toLowerCase().includes(v.q.trim().toLowerCase());
   });
   paged(rows,page=>{
     if(!rows.length)return empty("No inspections match these filters.");
     if(v.layout==="Gallery")return `<div class="gallery">${page.map(r=>`<button class="gallery-item" data-act="detail" data-val="${esc(r.id)}">${thumb(r)}<div class="line"><strong>${r.category} · ${idText(r)}</strong>${confidence(r)}</div><small>${stamp(r.captured)}</small><div class="line">${badge(statusOf(r))}${r.confidence<50?"Low confidence":""}</div></button>`).join("")}</div>`;
     return table(["Object","Inspection ID","Confidence","Verified","Reviewer","Status","Sorter / Bin","Captured (IST)"],page.map(r=>[object(r),`<button class="link mono" data-act="detail" data-val="${esc(r.id)}">${esc(r.id)}</button>`,confidence(r),esc(r.verified||"—"),esc(r.reviewer||"—"),badge(statusOf(r)),esc([r.sorter,r.bin_id].filter(Boolean).join(" / ")||"—"),stamp(r.captured)]));
   },v.layout==="Gallery"?12:15);
 }
 f.oninput=filter;f.onsubmit=e=>e.preventDefault();f.onreset=e=>{e.preventDefault();for(const x of f.elements)if(x.name)x.value=x.tagName==="SELECT"?x.options[0].value:"";filter()};filter();
}
export function upload(){
 modal("Image inspection",`<form id="uploadForm"><label class="drop" id="drop">${icon("upload",30)}<b>Choose or drop a plastic image</b>JPEG, PNG or WebP · maximum 10 MB<input required type="file" name="file" accept="image/jpeg,image/png,image/webp"></label>
 <div id="uploadPreview"></div><div class="actions"><button class="button primary">Run AI detection</button><button class="chip" type="reset">Clear</button></div></form><div id="uploadResult"></div>`);
 const form=$("#uploadForm"),file=form.elements.file,preview=$("#uploadPreview"),out=$("#uploadResult"),run=form.querySelector("button");
 let url;
 const clear=()=>{if(url)URL.revokeObjectURL(url);preview.replaceChildren();out.replaceChildren()};
 form.onreset=clear;$("#dialog").addEventListener("close",clear,{once:true});
 $("#drop").ondragover=e=>e.preventDefault();
 $("#drop").ondrop=e=>{e.preventDefault();if(!run.disabled){file.files=e.dataTransfer.files;file.onchange()}};
 file.onchange=()=>{
   clear();const f=file.files[0];if(!f)return;
   if(!["image/jpeg","image/png","image/webp"].includes(f.type)||f.size>10485760){file.value="";return toast("Choose a JPEG, PNG or WebP up to 10 MB.",true)}
   url=URL.createObjectURL(f);const img=new Image();img.alt="Upload preview";img.src=url;preview.append(img);
 };
 form.onsubmit=async e=>{
   e.preventDefault();if(run.disabled)return;
   const body=new FormData(form);for(const control of form.elements)control.disabled=true;
   out.textContent="Running detection…";
   try{
     const d=await api("/predict",{method:"POST",body});preview.replaceChildren();
     out.innerHTML=`<h3>${d.total_detections} detections · ${esc(d.device)}</h3><img alt="Annotated result" src="data:image/jpeg;base64,${esc(d.annotated_image)}"><p>${esc(d.disclaimer)}</p><p>Verify each distinct object and confirm physical placement to count it.</p>${d.total_detections?href("inspections","Open session","right","button",{q:d.batch}):""}`;
     await afterWrite();document.dispatchEvent(new Event("datachange"));
   }catch(err){out.textContent=err.message}
   finally{for(const control of form.elements)control.disabled=false}
 };
}

export function verification(){
 const p=params(),pending=S.items?.filter(r=>!r.reviewed)||[],sorted=S.items?.filter(r=>r.verified&&!r.segregated)||[];
 const target=[...pending,...sorted].find(r=>r.id===p.id);
 const mode=target?(target.verified?"sort":"review"):p.mode||(pending.length?"review":"sort");
 const queue=mode==="review"?pending:sorted,r=target||queue[0];
 const tabs=`<div class="tabs">${href("verification","Review ("+pending.length+")","",mode==="review"?"selected":"",{mode:"review"})}${href("verification","Placement ("+sorted.length+")","",mode==="sort"?"selected":"",{mode:"sort"})}</div>`;
 const header=heading("Human verification","Verify and confirm placement. Each 25 items generate a batch QR.",btn("refresh","Refresh","refresh"));
 if(!S.items)return header+unavailable("Inspections");
 const list=`<section class="card queue">${tabs}${queue.map(row=>`<a class="line ${row===r?"selected":""}" href="#/verification?id=${row.id}">${thumb(row)}<div><b>${row.verified||row.category} · ${idText(row)}</b><small>${stamp(row.captured)}</small></div>${confidence(row)}</a>`).join("")}</section>`;
 if(!r)return header+list+card("Queue",empty("No records awaiting "+(mode==="review"?"review.":"placement."),"check"));
 const ready=!!r.verified;
 const choices=ready?`<p>Verified as <b>${r.verified}</b> by ${esc(r.reviewer)}</p>
 ${S.modern?`<label>Correct category ${select("category",names,r.verified)}</label><button class="button" name="correct" disabled>Save correction</button>
 <label>Destination bin / container<input name="bin" list="bins" maxlength="80" value="${esc(S.bin)}" placeholder="Optional bin ID"></label><datalist id="bins">${[...new Set(S.items.map(x=>x.bin_id).filter(Boolean))].map(x=>`<option value="${esc(x)}"></option>`).join("")}</datalist>`:'<p class="hint">The running server lacks bin recording and category corrections. Restart the updated backend before production sorting.</p>'}
 <button class="button primary" name="segregate">Confirm physical placement · ${r.verified}</button>`:
 `<label>Approve or correct category ${select("category",names,r.category)}</label><label>Bin ID (optional)<input name="bin" maxlength="80" value="${esc(S.bin)}"></label><button class="button primary" name="both" type="button">Verify &amp; confirm placement</button><button class="button" name="verify">Verify category</button><button class="button" name="reject">Reject this object</button>`;
 return header+`<div class="review-layout">${list}${card(idText(r),photo(r)+facts([["AI prediction",r.category],["Confidence",r.confidence+"%"],["Source",r.source],["Captured",stamp(r.captured)]])+btn("detail","Full record","list","chip",r.id),badge(statusOf(r)))}
 ${card(ready?"Physical segregation":"Operator decision",`<form id="decision" data-id="${r.id}" class="stack">${operator()}${r.confidence<50?'<p class="hint">Low confidence. Check the material carefully.</p>':""}${choices}<small>${r.source==="upload"?"Reject repeated photos of the same physical object.":"Reject repeat tracks. Each physical item should be declared once."}</small></form>`)}</div>`;
}
export function bindVerification(){
 const f=$("#decision");if(!f)return;
 const r=S.items.find(x=>x.id===f.dataset.id),c=f.elements.category;
 const sync=()=>{
   if(!c)return;
   if(!r.verified)f.elements.verify.textContent=c.value===r.category?"Verify "+c.value:"Correct to "+c.value+" and verify";
   else {f.elements.correct.disabled=c.value===r.verified;f.elements.segregate.disabled=c.value!==r.verified}
 };
 if(c)c.onchange=sync;sync();
 if(f.elements.both)f.elements.both.onclick=()=>submit("both");
 f.onsubmit=e=>{e.preventDefault();submit(e.submitter?.name)};
 async function submit(action){if(!action||f.dataset.busy)return;
   const v=formValues(f),op=v.operator.trim();if(!op)return toast("Enter an operator ID.",true);
   const body={action,operator:op};
   if(action==="reject"&&!confirm("Reject this inspection permanently?"))return;
   if(["verify","correct"].includes(action))body.category=v.category;
   if(action==="both"){if(!confirm("Verify "+v.category+" and confirm this distinct item is already in the correct bin?"))return;body.action="verify";body.category=v.category}
   if(action==="segregate"){
     if(!confirm("Confirm this object has physically been placed in the "+r.verified+" bin"+(v.bin?" ("+v.bin+")":"")+"? This is final."))return;
     if(S.modern){body.bin_id=v.bin;body.category=r.verified}
   }
   f.dataset.busy="1";for(const x of f.elements)x.disabled=true;
   try{
     setOperator(op);await post("/inspections/"+r.id,body);
     if(action==="both"){try{await post("/inspections/"+r.id,{action:"segregate",operator:op,category:v.category,bin_id:v.bin})}catch(err){await afterWrite();document.dispatchEvent(new Event("datachange"));throw Error("Verified. Check placement queue: "+err.message)}}
     await afterWrite();
     const updated=S.items?.find(x=>x.id===r.id);
     toast(updated?.production_batch?"Batch created · "+updated.production_batch:"Decision saved.");
     if(updated?.production_batch){go("traceability",{q:updated.production_batch});return}
     if(f.isConnected){go("verification",action==="correct"?{id:r.id}:{mode:r.verified?"sort":"review"});document.dispatchEvent(new Event("datachange"))}
   }catch(err){toast(err.message,true)}
   finally{delete f.dataset.busy;for(const x of f.elements)x.disabled=false;sync()}
 };
}
