"use strict";

// ---------- state ----------
const EXAMPLE = () => ({
  city: "Boston, MA",
  mode: "car",
  day: { start_location: "Park Plaza Hotel", end_location: "Park Plaza Hotel", start_time: "09:00", end_time: "20:00" },
  stops: [
    { name: "Boston Common", address: "139 Tremont St", opens: "06:00", closes: "23:30", visit: 60, reservation: "" },
    { name: "Museum of Fine Arts", address: "465 Huntington Ave", opens: "10:00", closes: "17:00", visit: 120, reservation: "11:00" },
    { name: "Isabella Stewart Gardner Museum", address: "25 Evans Way", opens: "11:00", closes: "17:00", visit: 90, reservation: "" },
  ],
  breaks: [{ name: "Lunch", earliest: "11:30", latest_end: "14:30", duration: 45 }],
});
const BLANK = () => ({
  city: "", mode: "car",
  day: { start_location: "", end_location: "", start_time: "09:00", end_time: "20:00" },
  stops: [{ name: "", address: "", opens: "09:00", closes: "18:00", visit: 60, reservation: "" }],
  breaks: [],
});
let state = EXAMPLE();
let clock = "12";
let lastResult = null;
let map = null;

const $ = (sel) => document.querySelector(sel);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null) n.append(kid.nodeType ? kid : document.createTextNode(kid));
  return n;
};
const pad = (n) => String(n).padStart(2, "0");
const toMin = (s) => { const [h, m] = s.split(":").map(Number); return h * 60 + m; };

function fmtTime(mins) {
  mins = ((mins % 1440) + 1440) % 1440;
  const h = Math.floor(mins / 60), m = mins % 60;
  if (clock === "24") return `${pad(h)}:${pad(m)}`;
  return `${h % 12 || 12}:${pad(m)} ${h < 12 ? "AM" : "PM"}`;
}
function fmtDur(mins) {
  const h = Math.floor(mins / 60), m = mins % 60;
  return h ? (m ? `${h} hr ${m} min` : `${h} hr`) : `${m} min`;
}

// ---------- form widgets ----------
// obj[key] is "HH:MM" (or "" when optional and unset).
function timeInput(obj, key, { optional = false } = {}) {
  const wrap = el("div", { class: "time" });
  const val = obj[key];
  let h = val ? Number(val.split(":")[0]) : null;
  let m = val ? Number(val.split(":")[1]) : 0;
  const commit = () => { obj[key] = h == null ? "" : `${pad(h)}:${pad(m)}`; };
  const opt = (v, label, sel) => el("option", { value: v, selected: sel }, label);

  const hourSel = el("select", { "aria-label": "Hour", onchange: (e) => {
    const v = e.target.value;
    if (v === "") { h = null; } else if (clock === "24") { h = Number(v); }
    else { const pm = h != null ? h >= 12 : false; h = (Number(v) % 12) + (pm ? 12 : 0); }
    commit(); render();
  } });
  if (optional) hourSel.append(opt("", "—", h == null));
  if (clock === "24") for (let i = 0; i < 24; i++) hourSel.append(opt(i, pad(i), h === i));
  else for (let i = 1; i <= 12; i++) hourSel.append(opt(i, i, h != null && (h % 12 || 12) === i));
  wrap.append(hourSel);

  if (h == null) { wrap.append(el("span", { class: "none" }, "not set")); return wrap; }

  const minSel = el("select", { "aria-label": "Minute", onchange: (e) => { m = Number(e.target.value); commit(); } });
  const mins = new Set([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, m]);
  [...mins].sort((a, b) => a - b).forEach((i) => minSel.append(opt(i, pad(i), m === i)));
  wrap.append(minSel);

  if (clock === "12") {
    wrap.append(el("select", { "aria-label": "AM or PM", onchange: (e) => {
      const pm = e.target.value === "PM";
      h = (h % 12) + (pm ? 12 : 0); commit();
    } }, opt("AM", "AM", h < 12), opt("PM", "PM", h >= 12)));
  }
  return wrap;
}

function field(label, control, extraClass = "") {
  return el("div", { class: extraClass }, el("label", { class: "f" }, label), control);
}
function textInput(obj, key, placeholder = "", type = "text", attrs = {}) {
  return el("input", { type, value: obj[key], placeholder, ...attrs, oninput: (e) => {
    obj[key] = type === "number" ? e.target.value : e.target.value;
  } });
}

function render() {
  const root = $("#form");
  root.replaceChildren();

  // 1: day
  const d = state.day;
  root.append(el("section", { class: "card" },
    el("h2", {}, el("span", { class: "num" }, "1"), "Your day"),
    el("p", { class: "sub" }, "Where you start and finish, and when. Include the city so we can find your places."),
    el("div", { class: "grid g2 row-top" },
      field("City or area", textInput(state, "city", "e.g. Boston, MA")),
      field("How are you getting around?", el("div", { class: "seg wide" },
        ...[["car", "Driving"], ["bike", "Biking"], ["foot", "Walking"]].map(([v, l]) =>
          el("button", { type: "button", class: state.mode === v ? "on" : "", onclick: () => { state.mode = v; render(); } }, l))))),
    el("div", { class: "grid g2 row-top" },
      field("Starting location", textInput(d, "start_location", "Hotel name or address")),
      field("Ending location", textInput(d, "end_location", "Same as start if left blank"))),
    el("div", { class: "grid g2" },
      field("Day starts", timeInput(d, "start_time")),
      field("Day ends (latest you want to be back)", timeInput(d, "end_time")))));

  // 2: destinations
  const stops = el("section", { class: "card" },
    el("h2", {}, el("span", { class: "num" }, "2"), "Destinations"),
    el("p", { class: "sub" }, "Up to 12 places. If you have a booking, tick “Reservation” and set its time: we'll arrive for it exactly."));
  state.stops.forEach((s, i) => {
    const hasRes = !!s.reservation;
    stops.append(el("div", { class: "stop" },
      el("div", { class: "stop-head" },
        el("span", { class: "badge" }, i + 1),
        textInput(s, "name", "Name, e.g. Museum of Fine Arts"),
        el("button", { type: "button", class: "x", "aria-label": `Remove destination ${i + 1}`,
          onclick: () => { state.stops.splice(i, 1); render(); } }, "×")),
      el("div", { class: "stop-fields" },
        field("Address (optional)", textInput(s, "address", "Street address")),
        field("Opens", timeInput(s, "opens")),
        field("Closes", timeInput(s, "closes")),
        field("Stay (min)", textInput(s, "visit", "", "number", { min: 5, max: 720, step: 5 })),
        el("div", {},
          el("label", { class: "f" }, "Reservation"),
          el("div", { class: "res" },
            el("input", { type: "checkbox", checked: hasRes, "aria-label": "Has a reservation", onchange: (e) => {
              s.reservation = e.target.checked ? (s.opens || "12:00") : ""; render(); } }),
            hasRes ? timeInput(s, "reservation") : el("span", {}, "None"))))));
  });
  const addStop = el("button", { type: "button", class: "btn add", onclick: () => {
    state.stops.push({ name: "", address: "", opens: "09:00", closes: "18:00", visit: 60, reservation: "" }); render();
  } }, "+ Add destination");
  if (state.stops.length >= 12) { addStop.disabled = true; addStop.textContent = "12 destination limit reached"; }
  stops.append(addStop);
  root.append(stops);

  // 3: breaks
  const brk = el("section", { class: "card" },
    el("h2", {}, el("span", { class: "num" }, "3"), "Breaks (optional)"),
    el("p", { class: "sub" }, "Meals and rests happen wherever you are, inside the window you choose, and show up as “break” in the plan."));
  state.breaks.forEach((b, i) => {
    brk.append(el("div", { class: "stop" },
      el("div", { class: "stop-head" },
        el("span", { class: "badge brk" }, "☕"),
        textInput(b, "name", "Break name"),
        el("button", { type: "button", class: "x", "aria-label": `Remove break ${i + 1}`,
          onclick: () => { state.breaks.splice(i, 1); render(); } }, "×")),
      el("div", { class: "stop-fields brk" },
        field("No earlier than", timeInput(b, "earliest")),
        field("Finished by", timeInput(b, "latest_end")),
        field("Length (min)", textInput(b, "duration", "", "number", { min: 5, max: 240, step: 5 })))));
  });
  const presets = [["Lunch", "11:30", "14:30", 45], ["Dinner", "17:30", "20:30", 60], ["Coffee", "09:00", "17:00", 20], ["Other break", "09:00", "17:00", 15]];
  const chips = el("div", { class: "chips" });
  presets.forEach(([name, earliest, latest_end, duration]) =>
    chips.append(el("button", { type: "button", class: "btn add", style: "margin:0", disabled: state.breaks.length >= 4,
      onclick: () => { state.breaks.push({ name, earliest, latest_end, duration }); render(); } }, `+ ${name}`)));
  brk.append(chips);
  root.append(brk);
}

// ---------- planning ----------
async function plan() {
  const btn = $("#plan");
  const errBox = $("#errors");
  errBox.hidden = true;
  btn.disabled = true;
  btn.textContent = "Finding the best route…";
  try {
    const payload = {
      city: state.city, mode: state.mode,
      day: state.day,
      stops: state.stops.map((s) => ({ ...s })),
      breaks: state.breaks.map((b) => ({ ...b })),
    };
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (!data.ok) return showErrors("Please fix the following:", data.errors);
    lastResult = data;
    showResult();
  } catch (e) {
    showErrors("Couldn't reach the planner.", ["Check your connection and that the server is running, then try again."]);
  } finally {
    btn.disabled = false;
    btn.textContent = "Plan my day";
  }
}

function showErrors(title, list) {
  const box = $("#errors");
  box.replaceChildren(el("strong", {}, title), el("ul", {}, list.map((t) => el("li", {}, t))));
  box.hidden = false;
  $("#results").hidden = true;
  box.scrollIntoView({ behavior: "smooth", block: "center" });
}

function showResult() {
  const r = lastResult;
  const out = $("#results");
  out.replaceChildren();
  out.hidden = false;
  if (map) { map.remove(); map = null; }

  if (r.warning) out.append(el("div", { class: "notice warn" }, r.warning));

  if (!r.feasible) {
    out.append(el("div", { class: "notice error" },
      el("strong", {}, "This day isn't possible as entered."),
      el("ul", {}, r.problems.map((p) => el("li", {}, p))),
      r.suggestions.length ? el("strong", { style: "margin-top:10px" }, "What could help:") : null,
      r.suggestions.length ? el("ul", {}, r.suggestions.map((p) => el("li", {}, p))) : null));
    out.scrollIntoView({ behavior: "smooth" });
    return;
  }

  const stopCount = r.events.filter((e) => e.kind === "visit").length;
  out.append(
    el("h1", { class: "print-title" }, "Daytrip itinerary"),
    el("div", { class: "stats" },
      stat(fmtTime(r.finish), "Back at"),
      stat(fmtDur(r.finish - r.day_start), "Total day length"),
      stat(fmtDur(r.total_travel), "Time travelling"),
      stat(String(stopCount), stopCount === 1 ? "Stop" : "Stops")));

  const list = el("ol", { class: "timeline" });
  let n = 0;
  r.events.forEach((e) => {
    const t = el("div", { class: "t" }, fmtTime(e.start));
    if (e.kind === "visit") {
      n += 1;
      list.append(el("li", { class: "ev visit" }, t, el("div", { class: "body" }, el("div", { class: "card-ev" },
        el("b", {}, `${n}. ${e.name}`, e.detail ? el("span", { class: "tag" }, "Reservation") : null),
        el("span", { class: "meta" }, `${fmtTime(e.start)} – ${fmtTime(e.end)} · ${fmtDur(e.end - e.start)}`)))));
    } else if (e.kind === "break") {
      list.append(el("li", { class: "ev break" }, t, el("div", { class: "body" }, el("div", { class: "card-ev" },
        el("b", {}, `${e.name} (break)`),
        el("span", { class: "meta" }, `${fmtTime(e.start)} – ${fmtTime(e.end)} · ${fmtDur(e.end - e.start)}`)))));
    } else {
      const label = e.kind === "travel" ? `${fmtDur(e.end - e.start)} ${verb()} → ${e.name.replace(/^To /, "")}` : `${e.name} · ${fmtDur(e.end - e.start)}`;
      list.append(el("li", { class: `ev ${e.kind}` }, el("div", { class: "t" }), el("div", { class: "body" }, el("div", { class: "line" }, label))));
    }
  });
  list.append(el("li", { class: "ev visit" }, el("div", { class: "t" }, fmtTime(r.finish)),
    el("div", { class: "body" }, el("div", { class: "card-ev" }, el("b", {}, "Back at your end location"),
      el("span", { class: "meta" }, r.finish <= r.day_end ? `${fmtDur(r.day_end - r.finish)} before your day ends` : "")))));

  out.append(el("div", { class: "result-grid card" },
    el("div", {}, list,
      el("div", { class: "res-actions" },
        el("button", { class: "btn primary", type: "button", onclick: () => window.print() }, "Save as PDF / Print"),
        el("button", { class: "btn", type: "button", id: "copy", onclick: copyText }, "Copy as text"))),
    el("div", {}, el("div", { id: "map" }),
      el("p", { class: "map-note" }, "Lines connect stops in order and are straight-line, not the actual road route."))));

  drawMap(r.route);
  out.scrollIntoView({ behavior: "smooth" });
}

const verb = () => ({ car: "driving", bike: "biking", foot: "walking" })[state.mode];
const stat = (big, small) => el("div", { class: "stat" }, el("b", {}, big), el("span", {}, small));

function drawMap(route) {
  const box = $("#map");
  if (!window.L) { box.append(el("p", { class: "map-note", style: "padding:16px" }, "Map unavailable (couldn't load the map library).")); return; }
  map = L.map("map", { scrollWheelZoom: false });
  // Key-free basemaps, tried in order; if tiles keep failing we move to the next provider.
  const providers = [
    { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
      opts: { maxZoom: 19, attribution: "Tiles &copy; Esri" } },
    { url: "https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
      opts: { maxZoom: 19, subdomains: "abc", attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' } },
  ];
  let which = 0, failures = 0, layer = null;
  const useProvider = (i) => {
    if (layer) map.removeLayer(layer);
    layer = L.tileLayer(providers[i].url, providers[i].opts).addTo(map);
    failures = 0;
    layer.on("tileerror", () => {
      if (++failures >= 4 && which < providers.length - 1) useProvider(++which);
    });
  };
  useProvider(0);
  const pts = route.map((p) => [p.lat, p.lon]);
  L.polyline(pts, { color: "#2457d6", weight: 3, opacity: 0.7, dashArray: "6 6" }).addTo(map);
  route.forEach((p, i) => {
    const first = i === 0, last = i === route.length - 1;
    const text = first ? "S" : last ? "E" : String(i);
    L.marker([p.lat, p.lon], { icon: L.divIcon({ className: "", html: `<div class="marker ${last ? "end" : ""}">${text}</div>`, iconSize: [26, 26], iconAnchor: [13, 13] }) })
      .addTo(map).bindTooltip(first ? "Start" : last ? "End" : p.name);
  });
  map.fitBounds(L.latLngBounds(pts).pad(0.2));
}

function copyText() {
  const r = lastResult;
  const lines = ["Daytrip itinerary", ""];
  let n = 0;
  r.events.forEach((e) => {
    if (e.kind === "visit") lines.push(`${fmtTime(e.start)}  ${++n}. ${e.name} (${fmtDur(e.end - e.start)})${e.detail ? " – reservation" : ""}`);
    else if (e.kind === "break") lines.push(`${fmtTime(e.start)}  ${e.name} break (${fmtDur(e.end - e.start)})`);
  });
  lines.push(`${fmtTime(r.finish)}  Back at end location`);
  navigator.clipboard.writeText(lines.join("\n")).then(() => {
    const b = $("#copy"); b.textContent = "Copied ✓"; setTimeout(() => (b.textContent = "Copy as text"), 1800);
  });
}

// ---------- wiring ----------
document.querySelectorAll("[data-clock]").forEach((b) => b.addEventListener("click", () => {
  clock = b.dataset.clock;
  document.querySelectorAll("[data-clock]").forEach((x) => x.classList.toggle("on", x === b));
  render();
  if (lastResult && lastResult.feasible) showResult();
}));
$("#plan").addEventListener("click", plan);
$("#example").addEventListener("click", () => { state = EXAMPLE(); render(); });
$("#clear").addEventListener("click", () => { state = BLANK(); render(); $("#results").hidden = true; $("#errors").hidden = true; });
render();
