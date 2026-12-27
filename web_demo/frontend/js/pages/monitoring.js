import {state as S,post,cameraStatus} from "../api.js";
import {esc,$,heading,card,btn,facts,empty,toast,recent,href,badge} from "../ui.js";
import {icon} from "../icons.js";
let busy=false,attached=null,broken=false;
export const recentCamera=()=>recent(S.items?.filter(i=>i.source==="camera").slice(0,5));
export function monitoring(){
 return heading("Live monitoring","Phone camera · YOLO26n-OBB · ByteTrack",btn("start","Start camera","monitoring","button primary")+btn("stop","Stop camera","close"))+
 `<div class="monitor"><section class="card"><div class="card-head"><h2>Inspection feed</h2><span id="connection"></span></div><div id="viewer"></div><p id="cameraInfo"></p></section>
 <div class="stack">${card("Station telemetry",'<div id="telemetry"></div>')}${card("Active detections",'<div id="tracks"></div>')}</div></div>${card("Recent camera records",'<div id="liveRecent">'+recentCamera()+'</div>',href("inspections","View all","right","text-link",{source:"camera"}))}`;
}
export function syncCamera(){
 const c=S.camera,on=c?.running,feed=$("#feed"),host=$("#viewer")||$("#mini");
 if(feed.parentNode!==host)host.append(feed);
 $("#mini").hidden=!!$("#viewer")||!on;
 if(on&&attached!==c.batch){
  attached=c.batch;broken=false;feed.onerror=()=>{if(attached){broken=true;syncCamera()}};
  feed.src="/camera/stream?t="+Date.now();
 }else if(!on&&attached&&c){attached=null;broken=false;feed.removeAttribute("src")}
 feed.hidden=!on||broken;
 const status=!c?"Unavailable":busy?"Connecting…":broken?"Interrupted":c.error?"Disconnected":on?"Running":"Stopped";
 $("#cameraBadge").innerHTML=icon("monitoring",17)+"<span>"+status+"</span>";
 if(!$("#viewer"))return;
 $("#connection").innerHTML=badge(status);
 $('[data-act="start"]').disabled=busy||!!on;
 $('[data-act="stop"]').disabled=busy||(!on&&!!c&&!c.error);
 $("#viewer .empty")?.remove();
 if(feed.hidden)$("#viewer").insertAdjacentHTML("beforeend",empty(broken?"Stream interrupted. Stop and restart the camera.":busy?"Waiting for camera…":!c?"Camera status unavailable":"Camera stopped","monitoring"));
 $("#cameraInfo").textContent=c?.error||c?.warning||(on?"Live frame · ID numbers are temporary within this session.":"Start IP Webcam on the same Wi-Fi network, then select Start camera.");
 $("#telemetry").innerHTML=facts([["Model",S.system?.model],["Device",S.system?.device],["Live FPS",on?c.fps:null],["Active IDs",on?c.detections.length:null],[on?"Frames received":"Last session received",c?.received],[on?"Frames processed":"Last session processed",c?.processed],["Frame age",on&&c.age_seconds!=null?c.age_seconds+" s":null]]);
 $("#tracks").innerHTML=on&&c.detections.length?c.detections.map(t=>`<div class="line"><b>#${t.track_id} · ${esc(t.category)}</b>${t.confidence}% ${t.review_required?badge("Review"):""}</div>`).join(""):empty(on?"No tracked objects in this frame":"No active feed","inspections");
}
export async function control(action){
 if(busy)return;
 busy=true;syncCamera();
 try{const result=await post("/camera/"+action);toast(result.message)}
 finally{await cameraStatus();busy=false;syncCamera()}
}
