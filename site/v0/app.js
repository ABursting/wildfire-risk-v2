/* Wildfire Risk Futures: static map viewer. Data: site/data/<region>.json (scripts/build_site.py). */
const state = { region: "california", view: "change", window: "GWL 2.0C|both", decade: 6, scen: "ssp585", ver: "tfree", cell: null };
const cache = {};
const NAMES = { california: "California", southeast: "Southeast US" };
const VIEW_TO = { california: [-119.4, 37.2, 4.6], southeast: [-85.0, 30.6, 4.4] };
const TIPS = {
  model: "Two fire models are carried as a range. The temperature-free model learns any effect of heat from the data; the constrained model is not allowed to lower risk when it gets hotter. The data can't choose between them. Most of the gap between them comes from the models' dry-spell safeguards.",
};

const $ = (s) => document.querySelector(s);
const fmtX = (r) => (r == null ? "n/a" : `×${r.toFixed(2)}`);

// ---------------------------------------------------------------- colour scales
const RATIO_STOPS = [[0.8, "#3b6fb6"], [0.95, "#a9c1e3"], [1.0, "#f2efe9"], [1.15, "#f6c38a"], [1.35, "#ec8a4c"], [1.7, "#cf4a2a"], [2.3, "#7d1d12"]];
const YEAR_STOPS = [[2030, "#7d1d12"], [2050, "#cf4a2a"], [2070, "#f0a35e"], [2090, "#f8dfb4"]];
const SHARE_STOPS = [[0, "#f2efe9"], [0.1, "#d7c3e4"], [0.3, "#9b72c4"], [0.6, "#4b2a7b"]];
function lerpColor(stops, v) {
  if (v == null || Number.isNaN(v)) return null;
  if (v <= stops[0][0]) return stops[0][1];
  for (let i = 1; i < stops.length; i++) {
    if (v <= stops[i][0]) {
      const [a, ca] = stops[i - 1], [b, cb] = stops[i];
      const t = (v - a) / (b - a);
      const p = (c) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16));
      const x = p(ca), y = p(cb);
      return "#" + x.map((xv, j) => Math.round(xv + t * (y[j] - xv)).toString(16).padStart(2, "0")).join("");
    }
  }
  return stops[stops.length - 1][1];
}

// ---------------------------------------------------------------- data
async function load(region) {
  if (!cache[region]) {
    const [d, s] = await Promise.all([fetch(`../data/${region}.json`).then((r) => r.json()),
      fetch(`../data/states_${region}.geojson`).then((r) => r.json())]);
    const h = 0.125;
    d.geo = { type: "FeatureCollection", features: d.cells.lat.map((la, i) => ({
      type: "Feature", id: i, properties: { i },
      geometry: { type: "Polygon", coordinates: [[[d.cells.lon[i] - h, la - h], [d.cells.lon[i] + h, la - h], [d.cells.lon[i] + h, la + h], [d.cells.lon[i] - h, la + h], [d.cells.lon[i] - h, la - h]]] } })) };
    d.states = s;
    cache[region] = d;
  }
  return cache[region];
}

function currentValues(d) {
  const n = d.cells.lat.length;
  const v = state.ver;
  if (state.view === "change") {
    const L = d.layers[`change|${v}|${state.window}`];
    return { vals: L.ratio, agree: L.agree, stops: RATIO_STOPS, kind: "ratio" };
  }
  if (state.view === "decade") {
    const D = d.decades[`${v}|${state.scen}`].median;
    return { vals: D.map((row) => row[state.decade]), agree: null, stops: RATIO_STOPS, kind: "ratio" };
  }
  if (state.view === "emergence") {
    const L = d.layers[`emergence|${v}|${state.scen}`];
    return { vals: L.year, agree: null, stops: YEAR_STOPS, kind: "year", n: L.n2090 };
  }
  const L = d.layers[`novelty|${v}|${state.scen}`];
  return { vals: L.share, agree: null, stops: SHARE_STOPS, kind: "share", n };
}

// ---------------------------------------------------------------- map
let map;
function initMap() {
  map = new maplibregl.Map({
    container: "map", attributionControl: false,
    style: { version: 8, sources: {}, layers: [{ id: "bg", type: "background", paint: { "background-color": getComputedStyle(document.body).getPropertyValue("--panel").trim() || "#fff" } }] },
    center: VIEW_TO.california.slice(0, 2), zoom: VIEW_TO.california[2],
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
  map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: "Data: NEX-GDDP-CMIP6, gridMET, FPA-FOD" }));
  map.on("load", () => {
    map.addSource("cells", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addSource("states", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addSource("disagree", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({ id: "fill", type: "fill", source: "cells", paint: { "fill-color": ["coalesce", ["get", "c"], "#bdb8ae"], "fill-opacity": 0.92 } });
    map.addLayer({ id: "dots", type: "circle", source: "disagree", paint: { "circle-radius": 1.6, "circle-color": "#222", "circle-opacity": 0.7 } });
    map.addLayer({ id: "states", type: "line", source: "states", paint: { "line-color": "#6b6760", "line-width": 0.8 } });
    map.addLayer({ id: "sel", type: "line", source: "cells", paint: { "line-color": "#111", "line-width": 2 }, filter: ["==", ["get", "i"], -1] });
    map.on("click", "fill", (e) => { state.cell = e.features[0].properties.i; render(); });
    map.on("mouseenter", "fill", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "fill", () => { map.getCanvas().style.cursor = ""; });
    render(true);
  });
}

async function render(recenter = false) {
  const d = await load(state.region);
  const cv = currentValues(d);
  d.geo.features.forEach((f, i) => { f.properties.c = lerpColor(cv.stops, cv.vals[i]); });
  map.getSource("cells").setData(d.geo);
  map.getSource("states").setData(d.states);
  const dis = cv.agree ? d.geo.features.filter((f, i) => !cv.agree[i] && cv.vals[i] != null).map((f) => ({
    type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [d.cells.lon[f.id], d.cells.lat[f.id]] } })) : [];
  map.getSource("disagree").setData({ type: "FeatureCollection", features: dis });
  map.setFilter("sel", ["==", ["get", "i"], state.cell == null ? -1 : state.cell]);
  if (recenter) {
    const lo = d.cells.lon, la = d.cells.lat;
    map.fitBounds([[Math.min(...lo) - 0.3, Math.min(...la) - 0.3], [Math.max(...lo) + 0.3, Math.max(...la) + 0.3]], { padding: 24, duration: 0 });
  }
  legend(cv);
  controlsVisibility();
  glance(d);
  strain(d);
  cellChart(d);
}

function legend(cv) {
  const grad = (stops) => `linear-gradient(90deg, ${stops.map((s, i) => `${s[1]} ${(100 * i) / (stops.length - 1)}%`).join(", ")})`;
  let title, ticks;
  if (cv.kind === "ratio") {
    const bl = (cache[state.region] && cache[state.region].summary.baseline) || "1991–2020";
    title = state.view === "decade" ? `Fire-season risk vs ${bl}, ${$("#decade-label").textContent}` : `Fire-season risk vs ${bl} (median of models)`;
    ticks = ["×0.8", "×1", "×1.35", "×2.3"];
  } else if (cv.kind === "year") {
    title = "Year the 21-year average rises more than one typical year-to-year swing above today's (median of models)";
    ticks = ["2030", "2050", "2070", "2090"];
  } else {
    title = "Late-century fire-season days hotter (30-day mean) than the place's 1992–2014 record";
    ticks = ["0 %", "10 %", "30 %", "60 %"];
  }
  const extra = cv.kind === "ratio" && state.view === "change"
    ? `<div class="muted">Dots: fewer than 5 of 6 climate models agree on the direction.${state.window.startsWith("GWL 4") ? " +4 °C rests on only 3 model runs." : ""}</div>`
    : cv.kind === "year" ? `<div class="muted">Grey: fewer than 4 of 6 models emerge by 2090.${emergeNote()}</div>` : "";
  const sn = state.region === "southeast" && cv.kind === "ratio"
    ? `<div class="muted">Today's fire season only (Feb–Apr, Oct–Nov). Risk also shifts into May–October: see the whole-year column in "Region at a glance".</div>` : "";
  $("#legend").innerHTML = `<b>${title}</b><div class="bar" style="background:${grad(cv.stops)}"></div><div class="ticks">${ticks.map((t) => `<span>${t}</span>`).join("")}</div>${extra}${sn}`;
}

function controlsVisibility() {
  $("#g-window").classList.toggle("hidden", state.view !== "change");
  $("#g-decade").classList.toggle("hidden", state.view !== "decade");
  $("#g-scen").classList.toggle("hidden", state.view === "change");
}

// ---------------------------------------------------------------- side panels
function emergeNote() {
  const d = cache[state.region];
  if (!d || !d.summary.emergence_2090) return "";
  const get = (t) => (d.summary.emergence_2090.find((r) => r.version === state.ver && r.scenario === state.scen && r.threshold_sn === t) || {}).share_cells;
  const a = get(1), b = get(2);
  if (a === undefined) return "";
  return ` By 2090: ${Math.round(100 * a)} % of cells. With the stricter test (two swings): ${Math.round(100 * b)} %. At one swing, about half of individual years still look normal.`;
}

function glance(d) {
  const all = d.summary.ensemble.filter((r) => r.version === state.ver);
  const rows = all.filter((r) => r.quantity === "risk_season_mean_ratio");
  const yr = all.filter((r) => r.quantity === "risk_annual_mean_ratio");
  const pick = (w, s) => rows.find((r) => r.window === w && r.window_scenario === s);
  const pickY = (w, s) => yr.find((r) => r.window === w && r.window_scenario === s);
  const items = [["+1.5 °C", "GWL 1.5C", "both"], ["+2 °C", "GWL 2.0C", "both"], ["+3 °C", "GWL 3.0C", "both"],
    ["2071–2100, middle emissions", "late_century", "ssp245"], ["2071–2100, high emissions", "late_century", "ssp585"]];
  const html = items.map(([lab, w, s]) => {
    const r = pick(w, s);
    if (!r) return "";
    const y = pickY(w, s);
    return `<div class="glance-row"><span>${lab}</span><b>${fmtX(r.median)} <span class="muted">(${r.min.toFixed(2)}–${r.max.toFixed(2)})</span>${y ? ` · ${fmtX(y.median)}` : ""}</b></div>`;
  }).join("");
  const season = d.fire_season_months.map((m) => "JFMAMJJASOND"[m - 1]).join("");
  $("#glance").innerHTML = `<p class="muted">Risk relative to ${d.summary.baseline || "1991–2020"}: fire season (${season}), median of 6 climate models with range in brackets · whole year, median. ${state.ver === "tfree" ? "Temperature-free" : "Temperature-constrained"} model.</p>${html}`;
}

function strain(d) {
  const ok = d.summary.strain_validated;
  $("#strain-note").innerHTML = d.summary.strain_note ? d.summary.strain_note : ok
    ? "Days per year when an unusually large share of the region's fire threat is extreme at once. <b>Validated</b> against same-region large fires (2015–2024)."
    : "Days per year when an unusually large share of the region's fire threat is extreme at once. <b>Not validated as firefighting strain</b>: in tests it did not track how many fires were burning. Shown as fire-weather overlap only.";
  const rows = d.summary.strain_by_month.filter((r) => r.version === state.ver && r.scenario === state.scen);
  const get = (w) => Array.from({ length: 12 }, (_, m) => (rows.find((r) => r.window === w && r.month === m + 1) || { high_days: 0 }).high_days);
  const base = get("baseline"), late = get("late_century");
  const W = 360, H = 170, L = 26, B = 22, T = 10;
  const mx = Math.max(1, ...base, ...late);
  const bw = (W - L - 6) / 12;
  const y = (v) => H - B - ((H - B - T) * v) / mx;
  let s = `<line class="axis" x1="${L}" y1="${H - B}" x2="${W}" y2="${H - B}"/>`;
  for (let m = 0; m < 12; m++) {
    const x = L + m * bw;
    s += `<rect x="${x + 2}" y="${y(base[m])}" width="${bw / 2 - 2}" height="${H - B - y(base[m])}" fill="var(--muted)" opacity="0.55"><title>${d.summary.baseline || "1991–2020"}: ${base[m].toFixed(1)} days</title></rect>`;
    s += `<rect x="${x + bw / 2}" y="${y(late[m])}" width="${bw / 2 - 2}" height="${H - B - y(late[m])}" fill="var(--accent)"><title>2071–2100: ${late[m].toFixed(1)} days</title></rect>`;
    s += `<text x="${x + bw / 2}" y="${H - 8}" text-anchor="middle">${"JFMAMJJASOND"[m]}</text>`;
  }
  s += `<text x="${L - 4}" y="${y(mx) + 4}" text-anchor="end">${mx.toFixed(0)}</text><text x="${L - 4}" y="${H - B}" text-anchor="end">0</text>`;
  s += `<text x="${W - 4}" y="${T + 4}" text-anchor="end">grey ${d.summary.baseline || "1991–2020"} · red 2071–2100 (${state.scen === "ssp585" ? "high" : "middle"} emissions), days per month</text>`;
  $("#strain").innerHTML = s;
}

function cellChart(d) {
  if (state.cell == null) { $("#chart").innerHTML = ""; return; }
  const i = state.cell;
  $("#cell-title").textContent = `${Math.abs(d.cells.lat[i]).toFixed(2)}°N, ${Math.abs(d.cells.lon[i]).toFixed(2)}°W`;
  $("#cell-sub").textContent = `Fire-season risk relative to ${(cache[state.region] && cache[state.region].summary.baseline) || "1991–2020"}, by decade. Line: median of 6 climate models; band: their range. ${state.ver === "tfree" ? "Temperature-free" : "Temperature-constrained"} model.`;
  const W = 360, H = 200, L = 34, B = 22, T = 10, R = 8;
  const dec = d.decade_starts;
  const series = ["ssp245", "ssp585"].map((s) => ({ s, D: d.decades[`${state.ver}|${s}`] }));
  const all = series.flatMap(({ D }) => [...D.min[i], ...D.max[i]]).filter((v) => v != null);
  const lo = Math.min(0.8, ...all), hi = Math.max(1.2, ...all);
  const x = (k) => L + ((W - L - R) * k) / (dec.length - 1);
  const y = (v) => H - B - ((H - B - T) * (v - lo)) / (hi - lo);
  let s = `<line class="axis" x1="${L}" y1="${y(1)}" x2="${W - R}" y2="${y(1)}" stroke-dasharray="3 3"/>`;
  const col = { ssp245: ["var(--band2)", "var(--blue)"], ssp585: ["var(--band)", "var(--accent)"] };
  for (const { s: sc, D } of series) {
    const pts = (arr) => arr.map((v, k) => (v == null ? null : [x(k), y(v)])).filter(Boolean);
    const up = pts(D.max[i]), dn = pts(D.min[i]).reverse();
    s += `<polygon points="${[...up, ...dn].map((p) => p.join(",")).join(" ")}" fill="${col[sc][0]}"/>`;
    s += `<polyline points="${pts(D.median[i]).map((p) => p.join(",")).join(" ")}" fill="none" stroke="${col[sc][1]}" stroke-width="2"/>`;
  }
  dec.forEach((dd, k) => { if (k % 2 === 1) s += `<text x="${x(k)}" y="${H - 6}" text-anchor="middle">${dd}s</text>`; });
  [lo, 1, hi].forEach((v) => { s += `<text x="${L - 4}" y="${y(v) + 3}" text-anchor="end">×${v.toFixed(1)}</text>`; });
  s += `<text x="${W - R}" y="${T + 4}" text-anchor="end">blue: middle emissions · red: high emissions</text>`;
  $("#chart").innerHTML = s;
}

// ---------------------------------------------------------------- replays
async function gifs() {
  try {
    const r = await fetch("../data/replays.json").then((x) => x.json());
    $("#gifs").innerHTML = r.map((g) => `<figure><img src="../${g.src}" alt="${g.alt}" loading="lazy"><figcaption><b>${g.title}</b><br>${g.caption}</figcaption></figure>`).join("");
  } catch (e) { $("#gifs").textContent = "Replays not available."; }
}

// ---------------------------------------------------------------- wiring
function seg(id, key, after) {
  $(id).addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    [...$(id).children].forEach((c) => c.classList.toggle("on", c === b));
    state[key] = b.dataset.v;
    after && after();
    render(key === "region");
  });
}
seg("#region", "region", () => { state.cell = null; $("#cell-title").textContent = "Pick a place"; });
seg("#view", "view");
seg("#window", "window");
seg("#scen", "scen");
seg("#ver", "ver");
$("#decade").addEventListener("input", (e) => {
  state.decade = +e.target.value;
  $("#decade-label").textContent = `${1990 + 10 * state.decade}s`;
  render();
});
document.addEventListener("click", (e) => {
  const t = e.target.closest(".info");
  const tip = $("#tip");
  if (t) { tip.textContent = TIPS[t.dataset.tip]; const r = t.getBoundingClientRect(); tip.style.left = `${Math.min(r.left, innerWidth - 340)}px`; tip.style.top = `${r.bottom + 6}px`; tip.classList.remove("hidden"); }
  else tip.classList.add("hidden");
});
initMap();
gifs();
