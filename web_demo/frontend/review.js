const byId = id => document.getElementById(id);
let batch = null, offset = 0, requestNumber = 0;
const element = (tag, text, className = "") => {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
};

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Request failed.");
  return data;
}

function record(item, categories) {
  const row = element("article", "", "result-item");
  const image = element("img", "");
  image.src = "/inspections/" + item.id + "/thumbnail";
  image.alt = "Object #" + item.number;
  const body = element("div", "");
  const local = stamp => new Date(stamp).toLocaleString();
  body.append(element("strong", "#" + item.number + "  " + item.category + " (" + item.confidence + "%)"),
    element("p", item.source + " / " + item.batch.slice(0,8) + " / " + local(item.captured), "muted"));
  if (item.confidence < 50) body.append(element("span", "Low confidence", "tag review"));
  const actions = element("div", "", "verification-actions");
  const bin = element("input", "");
  bin.placeholder = "Bin / container ID (optional)";
  bin.maxLength = 80;
  bin.setAttribute("aria-label", "Bin or container for #" + item.number);
  const error = element("div", "", "verify-error");
  error.setAttribute("role", "alert");
  function button(label, action, select) {
    const btn = element("button", label, action === "reject" ? "verify-reject" : "");
    btn.onclick = async () => {
      const operator = byId("operator").value.trim();
      if (!operator) {
        error.textContent = "Enter your operator ID above.";
        byId("operator").focus();
        return;
      }
      const decision = {operator, action, category: select?.value};
      if (action === "segregate") {
        decision.category = item.verified;
        decision.bin_id = bin.value.trim();
      }
      for (const control of actions.children) control.disabled = true;
      try {
        await api("/inspections/" + item.id, {
          method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(decision)
        });
        await loadRecords();
      } catch (e) {
        error.textContent = e.message;
        for (const control of actions.children) control.disabled = false;
      }
    };
    actions.append(btn);
  }
  if (!item.reviewed) {
    const select = element("select", "");
    select.setAttribute("aria-label", "Verified category for #" + item.number);
    for (const category of categories) select.append(new Option(category, category));
    select.value = item.category;
    actions.append(select);
    button("Verify category", "verify", select);
    button("Reject", "reject");
  } else {
    body.append(element("p", (item.verified ? "Verified as " + item.verified : "Rejected") +
      " by " + item.reviewer + " / " + local(item.reviewed)));
    if (item.segregated) {
      body.append(element("p", "Segregation declared by " + item.sorter + " / " + local(item.segregated)));
      if (item.bin_id) body.append(element("p", "Bin " + item.bin_id));
      if (item.production_batch) body.append(reportLink(item.production_batch));
    } else if (item.verified) {
      const correction = element("select", "");
      correction.setAttribute("aria-label", "Correct category for #" + item.number);
      for (const category of categories) correction.append(new Option(category, category));
      correction.value = item.verified;
      actions.append(correction);
      button("Save correction", "correct", correction);
      actions.append(bin);
      button("I physically segregated this as " + item.verified, "segregate");
      correction.onchange = () => {
        actions.lastElementChild.disabled = correction.value !== item.verified;
      };
    }
  }
  body.append(actions, error);
  row.append(image, body);
  return row;
}

function reportLink(id) {
  const link = element("a", id);
  link.href = "/batches/" + encodeURIComponent(id);
  link.target = "_blank";
  link.rel = "noopener";
  return link;
}

async function loadRecords(filter = batch, start = offset) {
  const token = ++requestNumber;
  try {
    const data = await api("/inspections?offset=" + start + (filter ? "&batch=" + encodeURIComponent(filter) : ""));
    if (token !== requestNumber) return;
    batch = filter;
    offset = start;
    byId("notice").textContent = "";
    byId("scope").textContent = (batch ? "Inspection " + batch.slice(0,8) : "All inspections") +
      " / Page " + (1 + offset / 20) + " / Newest first";
    byId("counts").replaceChildren(...Object.entries(data.counts).map(([name, count]) => {
      const tile = element("div", name);
      tile.append(element("strong", count.verified + " verified"), element("span", count.segregated + " segregated"));
      return tile;
    }));
    byId("records").replaceChildren(...data.items.map(item => record(item, Object.keys(data.counts))));
    if (!data.items.length) byId("records").textContent = "No items recorded.";
    byId("prev").disabled = !offset;
    byId("next").disabled = !data.more;
    const [progress, batches] = await Promise.all([api("/batches/progress"), api("/batches")]);
    if (token !== requestNumber) return;
    byId("production").textContent = Object.entries(progress).map(([name,p]) =>
      name + " " + p.pending + "/25 (" + p.completed + " complete)").join(" · ");
    byId("batchSummary").textContent = "Completed batches (" + batches.length + ")";
    byId("batchList").replaceChildren(...batches.map(b => {
      const row = element("li", "");
      row.append(reportLink(b.id), " · " + b.status + (b.net_kg == null ? "" : " · " + b.net_kg + " kg"));
      return row;
    }));
  } catch (e) {
    if (token === requestNumber) byId("notice").textContent = e.message + " Refresh records to retry.";
  }
}
byId("prev").onclick = () => loadRecords(batch, Math.max(0, offset-20));
byId("next").onclick = () => loadRecords(batch, offset+20);
byId("all").onclick = () => loadRecords(null, 0);
byId("refresh").onclick = () => loadRecords();

let cameraBatch;
async function cameraControl(start) {
  const stream = byId("stream");
  byId("start").disabled = byId("stop").disabled = true;
  byId("cameraStatus").textContent = start ? "Connecting..." : "Stopping...";
  try {
    const data = await api(start ? "/camera/start" : "/camera/stop", {method:"POST"});
    byId("cameraStatus").textContent = data.message;
    if (start) {
      cameraBatch = data.batch;
      stream.hidden = false;
      stream.src = "/camera/stream?t=" + Date.now();
    } else {
      stream.hidden = true;
      stream.removeAttribute("src");
    }
    await loadRecords(cameraBatch, 0);
    byId("start").disabled = start;
    byId("stop").disabled = !start;
  } catch (e) {
    byId("cameraStatus").textContent = e.message;
    byId("start").disabled = !start;
    byId("stop").disabled = start;
  }
}
byId("stream").onerror = () => {
  if (!byId("stream").hidden) byId("cameraStatus").textContent = "Stream interrupted. Stop the camera and reconnect.";
};
byId("start").onclick = () => cameraControl(true);
byId("stop").onclick = () => cameraControl(false);
loadRecords();
