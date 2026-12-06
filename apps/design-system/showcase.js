"use strict";

const alerts = [
  { id:"NTX-1042", name:"Unusual service account sign-in", severity:"Critical", time:"09:42:16", source:"Identity", detail:"A synthetic service account signed in outside its expected access window." },
  { id:"NTX-1041", name:"Endpoint policy changed", severity:"High", time:"09:35:02", source:"Endpoint", detail:"A synthetic host registered a change to its endpoint monitoring policy." },
  { id:"NTX-1040", name:"New external DNS pattern", severity:"Medium", time:"09:27:51", source:"Network", detail:"A synthetic resolver observed a new destination category for this host." },
  { id:"NTX-1039", name:"Asset inventory mismatch", severity:"Low", time:"09:14:08", source:"Inventory", detail:"A synthetic asset has a software version that differs from inventory." },
  { id:"NTX-1038", name:"Unexpected role assignment", severity:"High", time:"09:03:24", source:"Identity", detail:"A synthetic identity received a role outside its baseline." },
];
const byId = id => document.getElementById(id);
const query = byId("query");
const severity = byId("severity");
const dialog = byId("dialog");
const reviewed = new Set();
let selected = alerts[0];
let pendingReview = null;
let invoker = null;

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value) element.textContent = value;
  if (className) element.className = className;
  return element;
}

function badge(value, tone) {
  const item = node("span", value, "badge");
  item.dataset.tone = tone;
  return item;
}

function renderInspector() {
  byId("inspect-title").textContent = selected?.name ?? "No alert selected";
  byId("inspect-copy").textContent = selected?.detail ?? "Change the filters to find an alert.";
  const metadata = byId("inspect-meta");
  metadata.replaceChildren();
  if (selected) {
    for (const [key, value] of [["Reference", selected.id], ["Source", selected.source], ["Observed UTC", selected.time]]) {
      metadata.append(node("dt", key, "muted"), node("dd", value, "mono"));
    }
  }
  const isReviewed = selected && reviewed.has(selected.id);
  byId("review").disabled = !selected || isReviewed;
  byId("review-state").textContent = isReviewed ? "Reviewed in this session" : "";
}

function selectAlert(alert) {
  selected = alert;
  for (const button of byId("records").querySelectorAll("button")) {
    const active = button.dataset.alert === alert.id;
    button.setAttribute("aria-pressed", String(active));
    button.closest("tr").dataset.selected = String(active);
  }
  renderInspector();
}

function renderQueue() {
  const filter = query.value.trim().toLowerCase();
  const visible = alerts.filter(alert =>
    (!severity.value || alert.severity === severity.value) &&
    (alert.id + " " + alert.name + " " + alert.source).toLowerCase().includes(filter)
  );
  if (!visible.includes(selected)) selected = visible[0];
  const rows = visible.map(alert => {
    const row = node("tr");
    row.dataset.selected = String(alert === selected);
    const signal = node("td");
    const select = node("button", alert.name, "record");
    select.type = "button";
    select.dataset.alert = alert.id;
    select.setAttribute("aria-pressed", String(alert === selected));
    select.addEventListener("click", () => selectAlert(alert));
    signal.append(node("div", alert.id, "mono muted"), select);
    const level = node("td");
    level.append(badge(alert.severity, alert.severity.toLowerCase()));
    const state = node("td");
    const isReviewed = reviewed.has(alert.id);
    state.append(badge(isReviewed ? "Reviewed" : "New", isReviewed ? "success" : "info"));
    row.append(signal, level, state, node("td", alert.time, "mono"));
    return row;
  });
  byId("records").replaceChildren(...rows);
  byId("empty").hidden = visible.length !== 0;
  byId("count").textContent = visible.length + (visible.length === 1 ? " alert" : " alerts");
  const bars = ["Critical", "High", "Medium", "Low"].map(level => {
    const count = visible.filter(alert => alert.severity === level).length;
    const item = node("div", "", "bar-row");
    item.setAttribute("role", "listitem");
    item.dataset.tone = level.toLowerCase();
    const track = node("div", "", "bar-track");
    track.setAttribute("aria-hidden", "true");
    const fill = node("span");
    fill.style.width = (visible.length ? count / visible.length * 100 : 0) + "%";
    track.append(fill);
    item.append(node("span", level), track, node("span", String(count)));
    return item;
  });
  byId("distribution").replaceChildren(...bars);
  renderInspector();
}

function openDialog(source, alert = null) {
  invoker = source;
  pendingReview = alert;
  byId("confirm").hidden = !alert;
  byId("dialog-title").textContent = alert ? "Review " + alert.id : "Dialog preview";
  byId("dialog-copy").textContent = alert
    ? "Mark this synthetic alert reviewed for the current showcase session."
    : "Press Escape or Close to return to the component that opened this dialog.";
  dialog.showModal();
}

query.addEventListener("input", renderQueue);
severity.addEventListener("change", renderQueue);
byId("reset").addEventListener("click", () => {
  query.value = "";
  severity.value = "";
  renderQueue();
  query.focus();
});
byId("review").addEventListener("click", event => openDialog(event.currentTarget, selected));
byId("preview").addEventListener("click", event => openDialog(event.currentTarget));
byId("cancel").addEventListener("click", () => dialog.close());
byId("confirm").addEventListener("click", () => {
  if (!pendingReview) return;
  reviewed.add(pendingReview.id);
  renderQueue();
  dialog.close();
});
dialog.addEventListener("close", () => {
  if (invoker?.disabled) {
    byId("records").querySelector('[aria-pressed="true"]')?.focus();
  } else {
    invoker?.focus();
  }
  pendingReview = null;
});

const sample = byId("sample-input");
sample.addEventListener("input", () => {
  const valid = /^NTX-\d{4}$/.test(sample.value);
  const invalid = sample.value.length > 0 && !valid;
  sample.setAttribute("aria-invalid", String(invalid));
  byId("sample-help").textContent = valid ? "Reference format is valid." : "Use NTX- followed by four digits.";
});

const theme = byId("theme");
function setTheme(light) {
  document.documentElement.dataset.theme = light ? "light" : "dark";
  theme.setAttribute("aria-pressed", String(light));
}
try { setTheme(localStorage.getItem("noctyrax-theme") === "light"); }
catch { setTheme(false); }
theme.addEventListener("click", () => {
  const light = theme.getAttribute("aria-pressed") !== "true";
  setTheme(light);
  try { localStorage.setItem("noctyrax-theme", light ? "light" : "dark"); }
  catch { /* The current theme still applies in restricted storage contexts. */ }
});

const canvas = byId("field");
const context = canvas.getContext("2d");

function drawSignal() {
  if (!context) return;
  const { width, height } = canvas.getBoundingClientRect();
  const scale = Math.min(window.devicePixelRatio || 1, 1.5);
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  context.scale(scale, scale);
  const origin = width * (width < 720 ? .91 : .75);
  const fieldWidth = Math.min(width * .66, 880);
  const center = height * .53;
  for (let line = -22; line <= 22; line++) {
    context.beginPath();
    for (let step = 0; step <= 160; step++) {
      const t = step / 160;
      const x = origin + (t - .5) * fieldWidth;
      const envelope = Math.exp(-Math.pow((t - .58) * 4.6, 2));
      const ridge = Math.sin(t * 23 + line * .12) * envelope;
      const y = center + line * height * .015 + ridge * height * .18;
      if (step === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    }
    context.strokeStyle = line % 7 === 0 ? "#d7f46785" : "#aab96d35";
    context.stroke();
  }
}
if (context) new ResizeObserver(drawSignal).observe(canvas);
renderQueue();
