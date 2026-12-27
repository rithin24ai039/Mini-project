export const names = ["PET","HDPE","PVC","LDPE","PP","PS"];
export const materials = ["Polyethylene terephthalate","High-density polyethylene","Polyvinyl chloride","Low-density polyethylene","Polypropylene","Polystyrene"];
export const state = {items:null,batches:null,progress:null,events:null,system:null,camera:null,errors:{},updated:null,period:localStorage.period||"7",operator:localStorage.operator||"",bin:localStorage.bin||""};

export async function api(url, options={}) {
 const response=await fetch("/api"+url,{cache:"no-store",headers:{Accept:"application/json"},signal:AbortSignal.timeout(45000),...options});
 const data=await response.json().catch(()=>null);
 if(!response.ok || data===null){
   const message=response.status===404?"Service unavailable on this server":typeof data?.detail==="string"?data.detail:"Request failed ("+response.status+")";
   throw Object.assign(new Error(message),{status:response.status});
 }
 return data;
}
export const post=(url,body)=>api(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});

// Older stations expose only the paginated inspection endpoint. Never total just the first page.
async function legacyItems(){
 const rows=new Map();
 for(let offset=0;;) {
   const page=await api("/inspections?offset="+offset);
   for(const row of page.items) rows.set(row.id,row);
   if(!page.more) return [...rows.values()];
   if(!page.items.length) throw new Error("Incomplete inspection history");
   offset+=page.items.length;
 }
}
let inFlight;
async function fetchAll(){
 const errors={};
 const read=async(key,fn)=>{try{return await fn()}catch(e){errors[key]=e.message;return null}};
 const [system,snapshot]=await Promise.all([read("system",()=>api("/")),read("snapshot",()=>api("/dashboard/snapshot"))]);
 if(snapshot){
   Object.assign(state,snapshot,{system,errors,updated:new Date(),modern:true});
   return;
 }
 const [items,batches,progress]=await Promise.all([read("items",legacyItems),read("batches",()=>api("/batches")),read("progress",()=>api("/batches/progress"))]);
 Object.assign(state,{system,items,batches,progress,events:null,config:null,errors,updated:new Date(),modern:false});
}
export function refresh(){
 if(!inFlight) inFlight=fetchAll().finally(()=>{inFlight=null});
 return inFlight;
}
export async function afterWrite(){
 if(inFlight) await inFlight;
 await refresh();
}
export async function cameraStatus(){
 try{state.camera=await api("/camera/status",{signal:AbortSignal.timeout(4500)})}
 catch{state.camera=null}
}
export function setOperator(value){
 state.operator=value.trim();localStorage.operator=state.operator;
 document.dispatchEvent(new Event("operatorchange"));
}
export const statusOf=r=>r.segregated?"Segregated":r.verified?"Verified":r.reviewed?"Rejected":"Pending";
export const basis=r=>r.verified||r.category;
export const kg=n=>n==null?"Unweighed":Number(n).toLocaleString("en-IN",{maximumFractionDigits:3})+" kg";
export const net=rows=>rows==null?"Unavailable":rows.some(b=>b.net_kg!=null)?kg(rows.reduce((s,b)=>s+Math.round((b.net_kg||0)*1000),0)/1000):"Unmeasured";
export const today=(time=new Date())=>new Date(new Date(time).getTime()+19800000).toISOString().slice(0,10);
export const dayOffset=(day,n)=>new Date(Date.parse(day)+86400000*n).toISOString().slice(0,10);
export function dates(){
 const end=state.period==="custom"?state.end:today();
 const start=state.period==="custom"?state.start:state.period==="month"?end.slice(0,8)+"01":dayOffset(end,1-Number(state.period));
 return {start,end};
}
export const during=(rows,field="captured")=>{
 const {start,end}=dates();
 return rows?.filter(row=>row[field]&&today(row[field])>=start&&today(row[field])<=end)??null;
};
export function stamp(time,mode="full"){
 if(!time)return "—";
 const day={day:"2-digit",month:"short",year:"numeric"},clock={hour:"2-digit",minute:"2-digit",hour12:true};
 return new Intl.DateTimeFormat("en-IN",{timeZone:"Asia/Kolkata",...mode==="day"?day:mode==="time"?clock:{...day,...clock}}).format(new Date(time));
}
