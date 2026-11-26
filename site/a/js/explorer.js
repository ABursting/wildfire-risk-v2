/* Map explorer. Reads ../data/<region>.json and ../data/states_<region>.geojson (built by scripts/build_site.py). */
import {
  $, $$, initChrome, onThemeChange, isDark, makeScales, ratioT, yearT, shareT, lutAt, paintLegendBar, DOMAIN,
  fmtX, fmtPct, monthRuns, monthName, fmtLatLon, safeRich, esc, REGION_NAME, GridMap, tweenColors, getJSON, reducedMotion,
} from "./core.js";

initChrome();

const state = { region: "california", view: "decade", window: "GWL 2.0C|both", decade: 0, scen: "ssp585", ver: "tfree", cell: -1, hover: -1, kbd: -1 };
const cache = {};
let scales = makeScales(isDark());
let shown = null;            // colours currently on screen (for tweening)
let stopTween = () => {};
const VER_NAME = { tfree: "Temperature-free", tcons: "Temperature-constrained" };
const SCEN_NAME = { ssp245: "Middle emissions", ssp585: "High emissions" };
const SCEN_SHORT = { ssp245: "middle", ssp585: "high" };
const WIN_NAME = {
  "GWL 1.5C|both": "+1.5 °C", "GWL 2.0C|both": "+2 °C", "GWL 3.0C|both": "+3 °C", "GWL 4.0C|both": "+4 °C",
  "mid_century|ssp245": "2041–70, middle emissions", "mid_century|ssp585": "2041–70, high emissions",
  "late_century|ssp245": "2071–2100, middle emissions", "late_century|ssp585": "2071–2100, high emissions",
};

const frame = $("#map-frame"), canvas = $("#map");
const gm = new GridMap(canvas, { pad: 16, padTop: 84 });

/* ------------------------------------------------------------------ data */
async function load(region) {
  if (!cache[region]) {
    const [d, s] = await Promise.all([getJSON(`../data/${region}.json`), getJSON(`../data/states_${region}.geojson`)]);
    d.states = s;
    cache[region] = d;
  }
  return cache[region];
}
const D = () => cache[state.region];
const baseline = () => D().summary.baseline;

function layer(d = D()) {
  const v = state.ver;
  if (state.view === "change") {
    const L = d.layers[`change|${v}|${state.window}`];
    return { kind: "ratio", vals: L.ratio, agree: L.agree };
  }
  if (state.view === "decade") {
    const M = d.decades[`${v}|${state.scen}`].median;
    return { kind: "ratio", vals: M.map((row) => row[state.decade]) };
  }
  if (state.view === "emergence") {
    const L = d.layers[`emergence|${v}|${state.scen}`];
    return { kind: "year", vals: L.year, n: L.n2090 };
  }
  const L = d.layers[`novelty|${v}|${state.scen}`];
  return { kind: "share", vals: L.share };
}
const tOf = (kind, v) => (kind === "ratio" ? ratioT(v) : kind === "year" ? yearT(v) : shareT(v));

function targetColors(L) {
  const n = L.vals.length, out = new Uint8ClampedArray(3 * n), lut = scales[L.kind];
  for (let i = 0; i < n; i++) {
    const t = tOf(L.kind, L.vals[i]);
    const c = t == null ? scales.nodata : lutAt(lut, t);
    out[3 * i] = c[0]; out[3 * i + 1] = c[1]; out[3 * i + 2] = c[2];
  }
  return out;
}

/* ------------------------------------------------------------------ map drawing */
let curLayer = null;
function drawMap() {
  if (!gm.n) return;
  const dots = curLayer && curLayer.agree ? curLayer.agree.map((a, i) => !a && curLayer.vals[i] != null) : null;
  gm.draw({ scales, dots, selected: state.cell, hover: state.hover >= 0 ? state.hover : state.kbd });
}

function paint({ animate = true } = {}) {
  curLayer = layer();
  const target = targetColors(curLayer);
  stopTween();
  const ms = animate && shown && shown.length === target.length && !reducedMotion() ? (state.view === "decade" ? 700 : 450) : 0;
  stopTween = tweenColors(shown, target, ms, (c) => { gm.setColors(c); shown = c === target ? target : c; drawMap(); }, () => { shown = target; });
}

function sizeFrame() {
  if (!gm.n) return;
  const w = frame.getBoundingClientRect().width;
  if (window.innerWidth < 760) {
    const h = Math.round(Math.max(320, Math.min(640, (w - 32) * gm.aspect() + 84 + 16)));
    frame.style.height = `${h}px`;
  } else frame.style.height = "";
  gm.resize();
}
new ResizeObserver(() => { sizeFrame(); if (shown) { gm.setColors(shown); drawMap(); } }).observe(frame);

/* ------------------------------------------------------------------ text helpers */
function valueText(L, i, d = D()) {
  const v = L.vals[i];
  if (L.kind === "ratio") return v == null ? "No data" : fmtX(v);
  if (L.kind === "year") return v == null ? "Not emerged by 2090" : String(Math.round(v));
  return v == null ? "No data" : fmtPct(v);
}
function valueSub(L, i) {
  if (L.kind === "ratio") {
    const s = state.view === "decade" ? `fire-season risk vs ${baseline()}, ${D().decade_starts[state.decade]}s` : `fire-season risk vs ${baseline()}, ${WIN_NAME[state.window]}`;
    if (L.agree && L.vals[i] != null) return `${s}. ${L.agree[i] ? "At least 5 of 6 climate models agree on the direction." : "Fewer than 5 of 6 climate models agree on the direction."}`;
    return s;
  }
  if (L.kind === "year") return `${L.n[i]} of 6 models emerge by 2090${L.vals[i] == null ? " (grey: fewer than 4)" : ""}`;
  return `of late-century fire-season days hotter than the 1992–2014 record`;
}
function emergeShares() {
  const rows = D().summary.emergence_2090 || [];
  const g = (t) => (rows.find((r) => r.version === state.ver && r.scenario === state.scen && r.threshold_sn === t) || {}).share_cells;
  return [g(1), g(2)];
}

/* ------------------------------------------------------------------ legend + notes */
function legend() {
  const d = D(), L = curLayer, bl = baseline();
  let title, ticks, keys = [];
  if (L.kind === "ratio") {
    title = state.view === "decade"
      ? `Fire-season risk relative to ${bl}, decade by decade`
      : `Fire-season risk relative to ${bl} (median of 6 climate models)`;
    const m = DOMAIN.ratioLog2;
    ticks = [-m, -1, 0, 1, m].map((e) => [0.5 + e / (2 * m), e === 0 ? "×1 (no change)" : e < 0 ? `×1/${2 ** -e}` : `×${2 ** e}`]);
    ticks[0][1] = `≤ ${ticks[0][1]}`; ticks[4][1] = `≥ ${ticks[4][1]}`;
    if (L.agree) keys.push(`<span class="key"><i class="sw dot"></i>Dots: fewer than 5 of 6 climate models agree on the direction</span>`);
    if (L.vals.some((v) => v == null)) keys.push(`<span class="key"><i class="sw" style="background:rgb(${scales.nodata})"></i>No data</span>`);
  } else if (L.kind === "year") {
    title = "Year the 21-year average rises more than one typical year-to-year swing above today's (median of models)";
    ticks = [2020, 2040, 2060, 2080, 2090].map((y) => [(y - DOMAIN.yearLo) / (DOMAIN.yearHi - DOMAIN.yearLo), String(y)]);
    keys.push(`<span class="key"><i class="sw" style="background:rgb(${scales.nodata})"></i>Grey: fewer than 4 of 6 models emerge by 2090</span>`);
  } else {
    title = "Late-century fire-season days hotter (30-day mean) than the place's 1992–2014 record";
    ticks = [0, 0.2, 0.4, 0.6].map((s) => [s / DOMAIN.shareHi, s === DOMAIN.shareHi ? `≥ ${Math.round(s * 100)} %` : `${Math.round(s * 100)} %`]);
    keys.push(`<span class="key">Share of late-century (2071–2100) fire-season days, ${SCEN_NAME[state.scen].toLowerCase()}</span>`);
  }
  const el = $("#legend");
  el.innerHTML = `<div class="lt">${esc(title)}</div>
    <div class="bar-row"><div class="scale"><canvas class="bar" aria-hidden="true"></canvas>
    <div class="lticks">${ticks.map(([t, s]) => `<span style="left:${(t * 100).toFixed(2)}%">${esc(s)}</span>`).join("")}</div></div></div>
    ${keys.length ? `<div class="keys">${keys.join("")}</div>` : ""}`;
  paintLegendBar($("canvas.bar", el), scales[L.kind]);

  // notes (required labels where they apply)
  const notes = [];
  if (state.view === "decade") notes.push(`<div class="note">Each frame is a 10-year mean (median of 6 climate models); the map has no data between frames.</div>`);
  if (state.view === "change" && state.window.startsWith("GWL 4")) notes.push(`<div class="note warn"><b>At +4 °C: rests on only 3 model runs.</b></div>`);
  if (d.region === "southeast" && (state.view === "change" || state.view === "decade"))
    notes.push(`<div class="note warn"><b>Today's fire season only (Feb–Apr, Oct–Nov).</b> Risk also shifts into May–October: see the whole-year numbers in “Region at a glance” below.</div>`);
  if (state.view === "emergence") {
    const [a, b] = emergeShares();
    notes.push(`<div class="note warn">By 2090: <b>${fmtPct(a)}</b> of cells. With the stricter test (two swings): <b>${fmtPct(b)}</b>. At one swing, about half of individual years still look normal.</div>`);
  }
  if (state.view === "novelty") notes.push(`<div class="note">This view describes weather only, so it is the same for both fire models.</div>`);
  $("#notes").innerHTML = notes.join("");
}

function mapTitle() {
  const parts = [REGION_NAME[state.region]];
  if (state.view === "change") parts.push(`Change at ${WIN_NAME[state.window]}`);
  if (state.view === "decade") parts.push(`By decade, ${SCEN_NAME[state.scen].toLowerCase()}`);
  if (state.view === "emergence") parts.push(`When it emerges, ${SCEN_NAME[state.scen].toLowerCase()}`);
  if (state.view === "novelty") parts.push(`Beyond past weather, ${SCEN_NAME[state.scen].toLowerCase()}`);
  if (state.view !== "novelty") parts.push(VER_NAME[state.ver].toLowerCase());
  $("#map-title").textContent = parts.join(" · ");
  canvas.setAttribute("aria-label", `Map of ${REGION_NAME[state.region]}: ${parts.slice(1).join(", ")}. ${gm.n} grid cells of 0.25 degrees. Arrow keys move between cells; Enter shows a cell's decade-by-decade chart.`);
}

let lastBadge = "";
function decadeBadge() {
  const b = $("#decade-badge");
  b.hidden = state.view !== "decade";
  const txt = `${D().decade_starts[state.decade]}s`;
  const big = $("#decade-big");
  if (txt !== lastBadge) {
    big.textContent = txt; lastBadge = txt;
    if (!reducedMotion()) { big.classList.remove("flip"); void big.offsetWidth; big.classList.add("flip"); }
  }
  $$("#decade-ticks span").forEach((s, k) => s.classList.toggle("on", k === state.decade));
  $("#decade").value = state.decade;
  $("#decade").setAttribute("aria-valuetext", `${txt}, 10-year mean`);
}

/* ------------------------------------------------------------------ controls */
function setPressed(groupSel, v) { $$(`${groupSel} button`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === v))); }
function syncControls() {
  setPressed("#ctl-region", state.region); setPressed("#ctl-view", state.view); setPressed("#ctl-ver", state.ver);
  setPressed("#ctl-scen", state.scen); setPressed("#ctl-scen2", state.scen);
  setPressed("#ctl-gwl", state.window); setPressed("#ctl-period", state.window);
  $("#g-window").hidden = state.view !== "change";
  $("#g-scen").hidden = state.view === "change";
  $("#g-decade").hidden = state.view !== "decade";
  $$("#ctl-ver button").forEach((b) => { b.disabled = state.view === "novelty"; });
}
function bindSeg(sel, key, after) {
  $(sel).addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b || b.disabled) return;
    if (state[key] === b.dataset.v) return;
    state[key] = b.dataset.v;
    after ? after() : update();
  });
}
bindSeg("#ctl-region", "region", () => { pause(); state.cell = -1; state.hover = -1; state.kbd = -1; update({ region: true }); });
bindSeg("#ctl-view", "view", () => { if (state.view !== "decade") pause(); update(); });
bindSeg("#ctl-ver", "ver");
bindSeg("#ctl-scen", "scen");
bindSeg("#ctl-scen2", "scen");
bindSeg("#ctl-gwl", "window");
bindSeg("#ctl-period", "window");

// fire-model help popover
const pop = $("#ver-pop"), info = $("#ver-info");
info.addEventListener("click", (e) => {
  e.stopPropagation();
  const open = pop.hidden;
  pop.hidden = !open; info.setAttribute("aria-expanded", String(open));
  if (open) { const r = info.getBoundingClientRect(); pop.style.top = `${r.bottom + window.scrollY + 8}px`; pop.style.left = `${Math.max(16, Math.min(r.left + window.scrollX - 20, window.innerWidth - pop.offsetWidth - 16))}px`; }
});
document.addEventListener("click", (e) => { if (!pop.hidden && !pop.contains(e.target)) { pop.hidden = true; info.setAttribute("aria-expanded", "false"); } });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !pop.hidden) { pop.hidden = true; info.setAttribute("aria-expanded", "false"); info.focus(); } });

/* ------------------------------------------------------------------ decade player */
let timer = null, playing = false;
const playBtn = $("#play");
function setDecade(k, animate = true) {
  state.decade = Math.max(0, Math.min(D().decade_starts.length - 1, k));
  decadeBadge(); paint({ animate }); legend(); placePanel({ redraw: false });
}
function step() {
  const last = D().decade_starts.length - 1;
  if (state.decade >= last) { pause(); return; }
  setDecade(state.decade + 1);
  timer = setTimeout(step, reducedMotion() ? 1500 : 1700);
}
function play() {
  if (playing) return;
  if (state.view !== "decade") return;
  playing = true; playBtn.setAttribute("aria-pressed", "true"); playBtn.setAttribute("aria-label", "Pause decade animation");
  if (state.decade >= D().decade_starts.length - 1) { setDecade(0, false); timer = setTimeout(step, 1000); }
  else step();
}
function pause() {
  playing = false; clearTimeout(timer);
  playBtn.setAttribute("aria-pressed", "false"); playBtn.setAttribute("aria-label", "Play decade animation");
}
playBtn.addEventListener("click", () => (playing ? pause() : play()));
$("#decade").addEventListener("input", (e) => { pause(); setDecade(+e.target.value); });

/* ------------------------------------------------------------------ map interaction */
const tip = $("#tip");
function showTip(i, x, y) {
  if (i < 0) { tip.classList.remove("on"); return; }
  const d = D();
  tip.innerHTML = `<span class="v">${esc(valueText(curLayer, i))}</span><span class="k">${esc(valueSub(curLayer, i))}</span><br><span class="k" style="font-size:11.5px">${fmtLatLon(d.cells.lat[i], d.cells.lon[i])}</span>`;
  const fw = frame.clientWidth, fh = frame.clientHeight;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  let tx = x + 14, ty = y + 14;
  if (tx + tw > fw - 8) tx = x - tw - 14;
  if (ty + th > fh - 8) ty = y - th - 14;
  tip.style.left = `${Math.max(6, tx)}px`; tip.style.top = `${Math.max(6, ty)}px`;
  tip.classList.add("on");
}
canvas.addEventListener("pointermove", (e) => {
  if (e.pointerType === "touch") return;
  const r = canvas.getBoundingClientRect();
  const i = gm.hit(e.clientX - r.left, e.clientY - r.top);
  if (i !== state.hover) { state.hover = i; drawMap(); }
  canvas.style.cursor = i >= 0 ? "pointer" : "default";
  showTip(i, e.clientX - r.left, e.clientY - r.top);
});
canvas.addEventListener("pointerleave", () => { state.hover = -1; drawMap(); showTip(-1); });
canvas.addEventListener("click", (e) => {
  const r = canvas.getBoundingClientRect();
  const i = gm.hit(e.clientX - r.left, e.clientY - r.top);
  if (i < 0) return;
  selectCell(i);
});
function selectCell(i) {
  state.cell = i; drawMap(); placePanel({ redraw: true });
  if (window.innerWidth < 1060 && !reducedMotion()) $("#place").scrollIntoView({ behavior: "smooth", block: "nearest" });
}
// keyboard: arrows move a cursor over the grid, Enter selects
canvas.addEventListener("keydown", (e) => {
  const dirs = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  if (dirs[e.key]) {
    e.preventDefault();
    let i = state.kbd >= 0 ? state.kbd : state.cell >= 0 ? state.cell : nearestCenter();
    const [dx, dy] = dirs[e.key];
    let gx = gm.gi[i] % gm.W, gy = Math.floor(gm.gi[i] / gm.W);
    for (let s = 0; s < Math.max(gm.W, gm.H); s++) { gx += dx; gy += dy; if (gx < 0 || gy < 0 || gx >= gm.W || gy >= gm.H) break; const j = gm.lookup[gy * gm.W + gx]; if (j >= 0) { i = j; break; } }
    state.kbd = i; drawMap();
    const [x, y] = gm.px(gm.lon[i], gm.lat[i]);
    showTip(i, x, y);
    $("#live").textContent = `${fmtLatLon(gm.lat[i], gm.lon[i])}: ${valueText(curLayer, i)}, ${valueSub(curLayer, i)}`;
  } else if ((e.key === "Enter" || e.key === " ") && state.kbd >= 0) { e.preventDefault(); selectCell(state.kbd); }
  else if (e.key === "Escape") { state.kbd = -1; showTip(-1); drawMap(); }
});
canvas.addEventListener("blur", () => { state.kbd = -1; showTip(-1); drawMap(); });
function nearestCenter() {
  const cx = (gm.lonMin + gm.lonMax) / 2, cy = (gm.latMin + gm.latMax) / 2; let best = 0, bd = Infinity;
  for (let i = 0; i < gm.n; i++) { const dd = (gm.lon[i] - cx) ** 2 + (gm.lat[i] - cy) ** 2; if (dd < bd) { bd = dd; best = i; } }
  return best;
}

/* ------------------------------------------------------------------ place panel */
const NS = "http://www.w3.org/2000/svg";
function placePanel({ redraw }) {
  const body = $("#place-body"), d = D(), i = state.cell;
  if (i < 0) {
    $("#place-h").textContent = "Pick a place";
    body.innerHTML = `<div class="place-empty"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="6" width="36" height="36" rx="6"/><path d="M6 18h36M6 30h36M18 6v36M30 6v36"/><rect x="18" y="18" width="12" height="12" fill="currentColor" stroke="none" opacity=".5"/></svg>
      <p style="margin:0">Click the map to see how risk changes decade by decade there, with the spread across six climate models.</p></div>`;
    return;
  }
  $("#place-h").textContent = fmtLatLon(d.cells.lat[i], d.cells.lon[i]);
  const L = curLayer;
  const headline = `<div class="place-val"><b>${esc(valueText(L, i))}</b> <span>${esc(valueSub(L, i))}</span></div>`;
  if (!redraw && $("#place-chart")) {
    $(".place-val", body).outerHTML = headline;
    markNow();
    return;
  }
  body.innerHTML = `${headline}
    <div class="legend-inline"><span class="lkey"><i style="border-color:var(--s-mid)"></i>Middle emissions</span><span class="lkey"><i style="border-color:var(--s-high)"></i>High emissions</span><span class="lkey"><i class="box" style="background:color-mix(in srgb,var(--ink-2) 22%,transparent)"></i>Range of 6 models</span></div>
    <div class="chart" id="place-chart"></div>
    <p class="cap">Fire-season risk relative to ${esc(baseline())}, by decade. Line: median of 6 climate models; band: their range. ${VER_NAME[state.ver]} model. Middle and high emissions.${d.region === "southeast" ? " Today's fire season only (Feb–Apr, Oct–Nov)." : ""}</p>
    <details class="table"><summary>Show as a table</summary><div class="table-scroll" id="place-table"></div></details>`;
  drawPlaceChart(i);
}

let chartGeom = null;
function drawPlaceChart(i) {
  const d = D(), dec = d.decade_starts;
  const W = 360, H = 230, L = 40, R = 10, T = 12, B = 26;
  const series = ["ssp245", "ssp585"].map((s) => ({ s, X: d.decades[`${state.ver}|${s}`] }));
  const all = series.flatMap(({ X }) => [...X.min[i], ...X.max[i], ...X.median[i]]).filter((v) => v != null);
  const host = $("#place-chart");
  if (!all.length) { host.innerHTML = `<p class="muted small">No data for this cell.</p>`; $("#place-table").innerHTML = ""; return; }
  const lo = Math.log(Math.min(0.8, ...all) / 1.05), hi = Math.log(Math.max(1.25, ...all) * 1.05);
  const x = (k) => L + ((W - L - R) * k) / (dec.length - 1);
  const y = (v) => T + (H - T - B) * (1 - (Math.log(v) - lo) / (hi - lo));
  chartGeom = { x, y, W, H, L, R, T, B, dec };
  const cands = [0.25, 0.33, 0.5, 0.67, 0.75, 1, 1.25, 1.5, 2, 3, 4, 6, 8, 12];
  let ticks = cands.filter((v) => Math.log(v) >= lo && Math.log(v) <= hi);
  if (ticks.length > 6) ticks = ticks.filter((v) => [0.25, 0.5, 1, 2, 4, 8].includes(v) || ticks.length < 7);
  let s = "";
  ticks.forEach((v) => { s += `<line class="${v === 1 ? "one" : "grid"}" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 3.5}" text-anchor="end">×${v}</text>`; });
  s += `<line class="base" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>`;
  dec.forEach((dd, k) => { if (k % 2 === 0) s += `<text x="${x(k)}" y="${H - 8}" text-anchor="middle">${dd}s</text>`; });
  const col = { ssp245: "var(--s-mid)", ssp585: "var(--s-high)" };
  for (const { s: sc, X } of series) {
    const pts = (arr) => arr.map((v, k) => (v == null ? null : [x(k).toFixed(1), y(v).toFixed(1)])).filter(Boolean);
    const up = pts(X.max[i]), dn = pts(X.min[i]).reverse();
    s += `<polygon class="band-in" points="${[...up, ...dn].map((p) => p.join(",")).join(" ")}" fill="${col[sc]}" fill-opacity="0.16"/>`;
  }
  for (const { s: sc, X } of series) {
    const pts = X.median[i].map((v, k) => (v == null ? null : `${x(k).toFixed(1)},${y(v).toFixed(1)}`)).filter(Boolean);
    s += `<polyline class="med" points="${pts.join(" ")}" fill="none" stroke="${col[sc]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    const last = X.median[i][dec.length - 1];
    if (last != null) s += `<circle cx="${x(dec.length - 1)}" cy="${y(last)}" r="3.5" fill="${col[sc]}" stroke="var(--surface)" stroke-width="2"/>`;
  }
  s += `<line class="now" id="now-line" y1="${T}" y2="${H - B}" x1="0" x2="0" style="display:none"/>`;
  s += `<line class="xh" id="xh" y1="${T}" y2="${H - B}" x1="0" x2="0" style="display:none"/>`;
  s += `<rect id="chart-hit" x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent"/>`;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Decade-by-decade fire-season risk at this place for middle and high emissions; see the table below for values.">${s}</svg><div class="tip" id="ctip"></div>`;
  host.style.position = "relative";
  if (!reducedMotion()) $$("polyline.med", host).forEach((p) => { const len = p.getTotalLength(); p.style.setProperty("--len", len); p.classList.add("line-draw"); });
  markNow();
  // crosshair tooltip
  const svg = $("svg", host), ctip = $("#ctip"), xh = $("#xh");
  const move = (clientX) => {
    const r = svg.getBoundingClientRect(), sx = ((clientX - r.left) / r.width) * W;
    const k = Math.max(0, Math.min(dec.length - 1, Math.round(((sx - L) / (W - L - R)) * (dec.length - 1))));
    xh.setAttribute("x1", x(k)); xh.setAttribute("x2", x(k)); xh.style.display = "";
    const row = (sc, X, name) => { const m = X.median[i][k]; return `<div><span class="lkey"><i style="border-color:${col[sc]}"></i><b>${m == null ? "n/a" : fmtX(m)}</b></span> <span class="k">${name} (${X.min[i][k] == null ? "–" : X.min[i][k].toFixed(2)}–${X.max[i][k] == null ? "–" : X.max[i][k].toFixed(2)})</span></div>`; };
    ctip.innerHTML = `<div class="k" style="font-weight:650;color:var(--ink)">${dec[k]}s</div>${series.slice().reverse().map(({ s: sc, X }) => row(sc, X, SCEN_SHORT[sc])).join("")}`;
    const px = (x(k) / W) * r.width;
    ctip.style.left = `${px > r.width / 2 ? px - ctip.offsetWidth - 10 : px + 10}px`; ctip.style.top = `4px`;
    ctip.classList.add("on");
  };
  svg.addEventListener("pointermove", (e) => move(e.clientX));
  svg.addEventListener("pointerleave", () => { ctip.classList.remove("on"); xh.style.display = "none"; });
  // table
  const f = (X, k) => (X.median[i][k] == null ? "–" : `${fmtX(X.median[i][k])} (${X.min[i][k].toFixed(2)}–${X.max[i][k].toFixed(2)})`);
  $("#place-table").innerHTML = `<table><thead><tr><th>Decade</th><th>Middle: median (range)</th><th>High: median (range)</th></tr></thead><tbody>${dec.map((dd, k) => `<tr><td>${dd}s</td><td>${f(series[0].X, k)}</td><td>${f(series[1].X, k)}</td></tr>`).join("")}</tbody></table>`;
}
function markNow() {
  const nl = $("#now-line"); if (!nl || !chartGeom) return;
  if (state.view === "decade") { const xx = chartGeom.x(state.decade); nl.setAttribute("x1", xx); nl.setAttribute("x2", xx); nl.style.display = ""; }
  else nl.style.display = "none";
}

/* ------------------------------------------------------------------ region at a glance */
function glance() {
  const d = D(), bl = baseline();
  $("#region-eyebrow").textContent = `${REGION_NAME[d.region]} · ${VER_NAME[state.ver]} model`;
  $("#glance-cap").textContent = `Risk relative to ${bl}: fire season (${monthRuns(d.fire_season_months)}), median of 6 climate models with range · whole year, median.`;
  const ens = d.summary.ensemble;
  const find = (q, w, s) => ens.find((r) => r.version === state.ver && r.quantity === q && r.window === w && r.window_scenario === s);
  const items = [["+1.5 °C", "GWL 1.5C", "both"], ["+2 °C", "GWL 2.0C", "both"], ["+3 °C", "GWL 3.0C", "both"],
    ["2071–2100", "late_century", "ssp245", "middle emissions"], ["2071–2100", "late_century", "ssp585", "high emissions"]];
  // fixed axis per region (both fire models) so switching models doesn't rescale
  const vals = ens.filter((r) => items.some(([, w, s]) => r.window === w && r.window_scenario === s)).flatMap((r) => [r.min, r.max, r.median]);
  const lo = Math.log(Math.min(0.9, ...vals) / 1.03), hi = Math.log(Math.max(1.5, ...vals) * 1.03);
  const W = 240, xs = (v) => 6 + (W - 12) * (Math.log(v) - lo) / (hi - lo);
  const ticks = [];
  [1, 0.8, 0.9, 1.25, 1.5, 2, 2.5, 3, 4].filter((v) => Math.log(v) >= lo && Math.log(v) <= hi)
    .forEach((v) => { if (ticks.every((u) => Math.abs(xs(u) - xs(v)) >= 30)) ticks.push(v); });
  ticks.sort((a, b) => a - b);
  const axis = `<div class="glance-axis"><span></span><svg viewBox="0 0 ${W} 16" preserveAspectRatio="none" aria-hidden="true">${ticks.map((v) => `<text x="${xs(v)}" y="12" text-anchor="middle">×${v}</text>`).join("")}</svg><span></span></div>`;
  const rows = items.map(([lab, w, s, sub]) => {
    const r = find("risk_season_mean_ratio", w, s), yr = find("risk_annual_mean_ratio", w, s);
    if (!r) return "";
    const flags = [r.few_runs ? `only ${r.n_models} model runs` : "", r.models_agree === false ? "models disagree on direction" : ""].filter(Boolean).join(" · ");
    return `<div class="grow">
      <div class="gl">${lab}${sub ? `<small>${sub}</small>` : ""}${flags ? `<small style="color:var(--ember)">${flags}</small>` : ""}</div>
      <svg viewBox="0 0 ${W} 26" preserveAspectRatio="none" aria-hidden="true">
        ${ticks.map((v) => `<line class="${v === 1 ? "one" : ""}" x1="${xs(v)}" x2="${xs(v)}" y1="2" y2="24" stroke="var(--line)" ${v === 1 ? 'stroke-width="1.5" style="stroke:var(--axis)"' : ""}/>`).join("")}
        <line class="rng" x1="${xs(r.min)}" x2="${xs(r.max)}" y1="13" y2="13"/>
        ${yr ? `<circle class="yr" cx="${xs(yr.median)}" cy="13" r="4.5"/>` : ""}
        <circle class="med" cx="${xs(r.median)}" cy="13" r="6"/>
      </svg>
      <div class="gv"><b>${fmtX(r.median)}</b> <span>(${r.min.toFixed(2)}–${r.max.toFixed(2)})</span><br><span>whole year ${yr ? fmtX(yr.median) : "n/a"}</span></div>
    </div>`;
  }).join("");
  $("#glance").innerHTML = `<div class="legend-inline"><span class="lkey"><svg width="14" height="14"><circle cx="7" cy="7" r="5.5" fill="var(--ember)"/></svg>Fire season, median</span><span class="lkey"><i class="box" style="width:22px;background:var(--ember);opacity:.35;border-radius:4px"></i>Range of 6 models</span><span class="lkey"><svg width="14" height="14"><circle cx="7" cy="7" r="4.5" fill="var(--surface)" stroke="var(--ink)" stroke-width="1.5"/></svg>Whole year, median</span></div>
    <div class="glance-rows">${axis}${rows}</div>`;
}

/* ------------------------------------------------------------------ simultaneous extreme fire weather */
function strain() {
  const d = D(), sm = d.summary, bl = baseline();
  const ok = sm.strain_validated;
  $("#strain-badge").innerHTML = ok
    ? `<span class="val-badge ok"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 8.5l3 3 7-7"/></svg>Validated, with limits (see note)</span>`
    : `<span class="val-badge no"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4l8 8M12 4l-8 8"/></svg>Not validated as firefighting strain</span>`;
  $("#strain-note").innerHTML = sm.strain_note
    ? safeRich(sm.strain_note)
    : "Days per year when an unusually large share of the region's fire threat is extreme at once. <b>Not validated as firefighting strain</b>: in tests it did not track how many fires were burning. Shown as fire-weather overlap only.";
  const rows = sm.strain_by_month.filter((r) => r.version === state.ver && r.scenario === state.scen);
  const get = (w) => Array.from({ length: 12 }, (_, m) => { const r = rows.find((q) => q.window === w && q.month === m + 1); return r ? r.high_days : null; });
  const base = get("baseline"), late = get("late_century");
  const lateCol = state.scen === "ssp585" ? "var(--s-high)" : "var(--s-mid)";
  $("#strain-legend").innerHTML = `<span class="lkey"><i class="box" style="background:var(--s-base)"></i>${esc(bl)}</span><span class="lkey"><i class="box" style="background:${lateCol}"></i>2071–2100, ${SCEN_SHORT[state.scen]} emissions</span><span class="lkey"><i class="box" style="background:var(--surface-2);box-shadow:inset 0 0 0 1px var(--line)"></i>Today's fire season</span>`;
  const W = 380, H = 200, L = 30, R = 6, T = 10, B = 24;
  const mx = Math.max(1, ...base.filter((v) => v != null), ...late.filter((v) => v != null));
  const niceMax = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30].find((v) => v >= mx) || Math.ceil(mx);
  const bw = (W - L - R) / 12, barW = Math.min(12, bw / 2 - 2);
  const y = (v) => T + (H - T - B) * (1 - v / niceMax);
  let s = "";
  d.fire_season_months.forEach((m) => { s += `<rect class="season" x="${L + (m - 1) * bw}" y="${T}" width="${bw}" height="${H - T - B}"/>`; });
  [0, niceMax / 2, niceMax].forEach((v) => { s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 0 ? "var(--axis)" : "var(--line)"}"/><text x="${L - 5}" y="${y(v) + 3.5}" text-anchor="end">${+v.toFixed(1)}</text>`; });
  const bar = (xx, v, fill) => {
    if (v == null) return "";
    const h = Math.max(0, y(0) - y(v)); const r = Math.min(3, h / 2, barW / 2);
    // rounded data-end, square at the baseline
    return `<path d="M${xx},${y(0)} v${-(h - r)} q0,${-r} ${r},${-r} h${barW - 2 * r} q${r},0 ${r},${r} v${h - r} z" fill="${fill}"/>`;
  };
  for (let m = 0; m < 12; m++) {
    const cx = L + m * bw + bw / 2;
    s += `<g class="mbar" data-m="${m}">${bar(cx - barW - 1, base[m], "var(--s-base)")}${bar(cx + 1, late[m], lateCol)}</g>`;
    s += `<text x="${cx}" y="${H - 8}" text-anchor="middle">${monthName(m + 1)[0]}</text>`;
    s += `<rect class="hit" data-m="${m}" x="${L + m * bw}" y="${T}" width="${bw}" height="${H - T - B}"/>`;
  }
  const host = $("#strain");
  host.style.position = "relative";
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="High days per month, ${esc(bl)} versus 2071–2100; see the table for values.">${s}</svg><div class="tip" id="stip"></div>`;
  const stip = $("#stip"), svg = $("svg", host);
  $$("rect.hit", host).forEach((h) => {
    const show = () => {
      const m = +h.dataset.m;
      stip.innerHTML = `<div style="font-weight:650">${monthName(m + 1)}</div><div><b>${late[m] == null ? "n/a" : late[m].toFixed(1)}</b> <span class="k">days, 2071–2100</span></div><div><b>${base[m] == null ? "n/a" : base[m].toFixed(1)}</b> <span class="k">days, ${esc(bl)}</span></div>`;
      const r = svg.getBoundingClientRect(); const px = ((L + m * bw + bw / 2) / W) * r.width;
      stip.style.left = `${px > r.width / 2 ? px - stip.offsetWidth - 8 : px + 8}px`; stip.style.top = "0px"; stip.classList.add("on");
      $$("g.mbar", host).forEach((g) => g.classList.toggle("hov", g.dataset.m === h.dataset.m));
    };
    h.addEventListener("pointerenter", show);
    h.addEventListener("pointerleave", () => { stip.classList.remove("on"); $$("g.mbar", host).forEach((g) => g.classList.remove("hov")); });
  });
  $("#strain-cap").textContent = `High days per month, ${bl} vs 2071–2100 (${SCEN_SHORT[state.scen]} emissions). ${VER_NAME[state.ver]} model.`;
  $(".table-scroll", $("#strain-table")).innerHTML = `<table><thead><tr><th>Month</th><th>${esc(bl)}</th><th>2071–2100</th></tr></thead><tbody>${base.map((b, m) => `<tr><td>${monthName(m + 1)}</td><td>${b == null ? "–" : b.toFixed(1)}</td><td>${late[m] == null ? "–" : late[m].toFixed(1)}</td></tr>`).join("")}</tbody></table>`;
}

/* ------------------------------------------------------------------ update */
let first = true;
async function update({ region = false } = {}) {
  syncControls();
  if (region || !cache[state.region]) {
    frame.classList.add("loading");
    await load(state.region);
  }
  const d = D();
  if (region || first) {
    gm.setCells(d.cells); gm.states = d.states; sizeFrame(); shown = null;
    $("#decade-ticks").innerHTML = d.decade_starts.map((y) => `<span>${y}s</span>`).join("");
    $("#decade").max = d.decade_starts.length - 1;
  }
  frame.classList.remove("loading");
  if (region && !reducedMotion()) { frame.classList.remove("fade-swap"); void frame.offsetWidth; frame.classList.add("fade-swap"); }
  paint({ animate: !region && !first });
  mapTitle(); decadeBadge(); legend(); placePanel({ redraw: true }); glance(); strain();
  first = false;
}

onThemeChange((dark) => { scales = makeScales(dark); shown = null; paint({ animate: false }); legend(); });

(async () => {
  try {
    await update({ region: true });
    // The decade animation is the centrepiece: play it once on arrival, unless the visitor prefers reduced motion.
    if (!reducedMotion()) setTimeout(() => { if (state.view === "decade" && state.decade === 0 && !playing) play(); }, 900);
  } catch (err) {
    console.error(err);
    $("#map-title").textContent = "The map data could not be loaded.";
  }
})();
