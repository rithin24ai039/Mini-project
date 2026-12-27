"use strict";
const el = id => document.getElementById(id);
const path = location.pathname.replace(/\/$/, "");
const stamp = value => new Date(value).toLocaleString();
const unique = values => [...new Set(values.filter(Boolean))].join(", ") || "Unrecorded";
let current;
function list(id, values) {
  el(id).replaceChildren(...values.map(value => {
    const li = document.createElement("li");
    li.textContent = value;
    return li;
  }));
}
function weightText(w) {
  return w.net + " kg net" + (w.gross == null ? "" : " (" + w.gross + " kg gross, " + w.tare +
    " kg tare)") + " · " + stamp(w.measured) + " · " + w.operator;
}
function render(data) {
  current = data;
  el("key").textContent = document.title = data.id;
  el("summary").textContent = data.category + " · " + data.item_count + " verified items · " + stamp(data.created);
  el("bins").textContent = "Bins / containers · " + unique(data.items.map(i => i.bin_id));
  el("details").textContent = data.status + " · Created by " + data.operator +
    " · Reviewers · " + unique(data.items.map(i => i.reviewer)) +
    " · Sorting operators · " + unique(data.items.map(i => i.sorter));
  el("measurement").textContent = data.weight ? weightText(data.weight) : "Awaiting scale measurement";
  el("url").textContent = "Label URL · " + data.qr_url +
    (data.label_current ? "" : " · Server address changed. Update and reprint this label on the laptop.");
  el("print").disabled = true;
  el("qr").onload = () => { el("print").disabled = false; };
  el("qr").onerror = () => { el("notice").textContent = "QR image unavailable. Reload the report."; };
  el("qr").src = path + "/qr?t=" + Date.now();
  el("saveQR").href = path + "/qr?download=true";
  el("download").href = path + "/download";
  el("controls").hidden = !!data.read_only;
  el("reissue").hidden = data.label_current;
  el("weight").hidden = data.status === "DISPATCHED";
  el("status").hidden = !data.next_status || data.next_status === "WEIGHED";
  el("advance").textContent = "Confirm " + (data.next_status || "");
  list("items", data.items.map(i => i.id + " · AI " + i.prediction + " (" + i.confidence +
    "%) · Verified " + i.verified + " by " + i.reviewer + " · Sorted by " + i.sorter +
    " · " + stamp(i.segregated) + " · Bin " + (i.bin_id || "unrecorded")));
  list("weights", data.weights.map(weightText));
  list("history", data.history.map(e => stamp(e.at) + " · " + e.kind + " · " + e.operator +
    (e.item_id ? " · " + e.item_id : "") + " · " + Object.entries(e.details)
      .filter(([,v]) => v != null && v !== "").map(([k,v]) => k + " = " + v).join(", ")));
  el("report").hidden = false;
}
async function request(action="", values={}) {
  const operator = el("operator").value.trim();
  const notice = el("notice");
  if (action && !operator) {
    notice.textContent = "Enter the operator ID.";
    el("operator").focus();
    return;
  }
  const buttons = document.querySelectorAll("#controls button");
  buttons.forEach(b => b.disabled = true);
  try {
    const response = await fetch(path + action, action ? {
      method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify({...values,operator})
    } : {headers:{Accept:"application/json"},cache:"no-store"});
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the entered values.");
    render(data);
    notice.textContent = action ? "Saved." : "";
    if (action) { el("weight").reset(); el("status").reset(); }
  } catch (error) {
    notice.textContent = error.message;
    notice.scrollIntoView();
  } finally { buttons.forEach(b => b.disabled = false); }
}
el("weight").onsubmit = event => {
  event.preventDefault();
  request("/weight", Object.fromEntries(["net","gross","tare"].map(k => [k,el(k).value || null])));
};
el("status").onsubmit = event => {
  event.preventDefault();
  if (confirm("Confirm the batch is physically " + current.next_status + "?"))
    request("/status", {status:current.next_status,note:el("note").value});
};
el("reissue").onclick = () => {
  if (confirm("Update the QR destination? Replace any printed labels.")) request("/qr");
};
el("print").onclick = () => window.print();
request();
