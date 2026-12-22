/* Map explorer (landing page). Reads ../data/<region>.json and states_<region>.geojson. */
import {
  $, $$, h, s, SCALES, lut, colorAt, theme, reduced, reduceMQ, darkMQ, animateOK, gsapOK, lastInput,
  fmtRatio, fmtShare, fmtDays, monthRuns, monthName, fmtLatLon, getJSON, rampLegend, segmented,
  GridMap, cssVar, seriesColor, entrance, failed,
} from "./core.js";

const DATA = "../data/";
const REGIONS = ["california", "southeast"];
const REGION_NAME = { california: "California", southeast: "Southeast" };
const VIEWS = ["change", "decade", "emergence", "novelty"];
const WINDOWS = ["GWL 1.5C", "GWL 2.0C", "GWL 3.0C", "GWL 4.0C", "mid_century", "late_century"];
const WIN_LABEL = { "GWL 1.5C": "+1.5 °C", "GWL 2.0C": "+2 °C", "GWL 3.0C": "+3 °C", "GWL 4.0C": "+4 °C", mid_century: "2041–70", late_century: "2071–2100" };
const SCEN_WORD = { ssp245: "middle emissions", ssp585: "high emissions" };
const SCEN_SHORT = { ssp245: "Middle", ssp585: "High" };
const VER_LABEL = { tfree: "Temperature-free", tcons: "Temperature-constrained" };
const isGWL = (w) => w.startsWith("GWL");

/* ------------------------------------------------------------ state (deep-linkable) */
const q = new URLSearchParams(location.search);
const pick = (v, list, d) => (list.includes(v) ? v : d);
const state = {
  region: pick(q.get("region"), REGIONS, "california"),
  view: pick(q.get("view"), VIEWS, "decade"),
  win: pick(q.get("window"), WINDOWS, "GWL 2.0C"),
  scen: pick(q.get("scen"), ["ssp245", "ssp585"], "ssp585"),
  ver: pick(q.get("model"), ["tfree", "tcons"], "tfree"),
  cell: q.has("cell") && /^\d+$/.test(q.get("cell")) ? +q.get("cell") : null,
};
const decadeFromURL = q.has("decade") && /^\d+$/.test(q.get("decade")) ? Math.min(10, +q.get("decade")) : null;
const STRESS = q.get("stress") === "1" && /^(localhost|127\.0\.0\.1)$/.test(location.hostname);

function syncURL() {
  const p = new URLSearchParams();
  p.set("region", state.region); p.set("view", state.view); p.set("model", state.ver);
  if (state.view === "change") p.set("window", state.win);
  if (state.view !== "change" || !isGWL(state.win)) p.set("scen", state.scen);
  if (state.view === "decade") p.set("decade", String(shownDecade()));
  if (state.cell != null) p.set("cell", String(state.cell));
  if (STRESS) p.set("stress", "1");
  try { history.replaceState(null, "", `?${p}`); } catch (e) { /* some hosts refuse; links still work without it */ }
}

/* ------------------------------------------------------------ data */
const store = {};
async function load(region) {
  if (!store[region]) {
    store[region] = Promise.all([getJSON(`${DATA}${region}.json`), getJSON(`${DATA}states_${region}.geojson`)]).then(([d, st]) => {
      if (STRESS) stress(d);
      return { d, st, map: null };
    });
  }
  return store[region];
}
/* break-ui: worst-case fixture injected at the data boundary (dev only, localhost + ?stress=1). */
function stress(d) {
  const n = d.cells.lat.length;
  for (const k of Object.keys(d.layers)) {
    const L = d.layers[k];
    if (L.ratio) for (let i = 0; i < 12; i++) { L.ratio[i] = null; L.ratio[n - 1 - i] = 6.2; L.agree[n - 1 - i] = false; }
    if (L.year) for (let i = 0; i < n; i++) { L.year[i] = null; L.n2090[i] = 0; }
    if (L.share) for (let i = 0; i < n; i++) L.share[i] = i % 2 ? 0 : 1;
  }
  d.summary.emergence_2090 = [];
  d.summary.strain_by_month = d.summary.strain_by_month.map((r) => ({ ...r, high_days: r.window === "baseline" ? 0 : r.high_days }));
  d.summary.ensemble = d.summary.ensemble.filter((r) => r.window !== "GWL 3.0C").map((r) => ({ ...r, models_agree: false }));
}

let R = null; // current region bundle
const winKey = () => (isGWL(state.win) ? `${state.win}|both` : `${state.win}|${state.scen}`);

/* ------------------------------------------------------------ frames (colour arrays) */
const frameCache = new Map();
function frame(view, k) {
  const d = R.d;
  const key = `${state.region}|${view}|${state.ver}|${view === "change" ? winKey() : state.scen}|${view === "decade" ? k : ""}|${theme()}`;
  if (frameCache.has(key)) return frameCache.get(key);
  const n = d.cells.lat.length;
  let colors = new Array(n), dots = null, nulls = 0;
  if (view === "change") {
    const L = d.layers[`change|${state.ver}|${winKey()}`];
    dots = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const v = L.ratio[i];
      if (v == null) { colors[i] = null; nulls++; continue; }
      colors[i] = colorAt("ratio", SCALES.ratio.t(v));
      dots[i] = L.agree[i] === false ? 1 : 0;
    }
  } else if (view === "decade") {
    const D = d.decades[`${state.ver}|${state.scen}`].median;
    for (let i = 0; i < n; i++) { const v = D[i][k]; if (v == null) { colors[i] = null; nulls++; } else colors[i] = colorAt("ratio", SCALES.ratio.t(v)); }
  } else if (view === "emergence") {
    const L = d.layers[`emergence|${state.ver}|${state.scen}`];
    const none = SCALES.year.none[theme()];
    for (let i = 0; i < n; i++) colors[i] = L.year[i] == null ? none : colorAt("year", SCALES.year.t(L.year[i]));
  } else {
    const L = d.layers[`novelty|${state.ver}|${state.scen}`];
    for (let i = 0; i < n; i++) { const v = L.share[i]; if (v == null) { colors[i] = null; nulls++; } else colors[i] = colorAt("share", SCALES.share.t(v)); }
  }
  const f = { colors, dots, nulls };
  frameCache.set(key, f);
  return f;
}

/* display = crossfade of frame a -> b at t (b null = static) */
const show = { a: null, b: null, t: 0 };
let fadeTween = null;

function paint() {
  if (!R || !R.map) return;
  const m = R.map;
  m.clear(cssVar("--surface"));
  const ink = cssVar("--ink"), ring = cssVar("--surface");
  const { a, b, t } = show;
  if (a) m.cells(a.colors, 1);
  if (b && t > 0) m.cells(b.colors, t);
  if (a && a.dots) m.dots(a.dots, ink, ring, b ? 1 - t : 1);
  if (b && b.dots && t > 0) m.dots(b.dots, ink, ring, t);
  m.outlines(theme() === "dark" ? "rgba(230,235,238,0.55)" : "rgba(23,32,39,0.55)", 0.9);
  m.highlight(state.cell, ink, ring);
}

/** Swap to a new static frame; crossfade only for pointer-driven changes (Emil: no motion on keyboard actions). */
function swapTo(f, { animate = true } = {}) {
  if (fadeTween) { fadeTween.kill(); fadeTween = null; }
  const from = show.b && show.t >= 0.5 ? show.b : show.a;
  if (!animate || !from || !gsapOK() || !animateOK()) { show.a = f; show.b = null; show.t = 0; paint(); return; }
  show.a = from; show.b = f; show.t = 0;
  fadeTween = gsap.to(show, { t: 1, duration: 0.24, ease: "power2.out", onUpdate: paint, onComplete: () => { show.a = f; show.b = null; show.t = 0; fadeTween = null; paint(); } });
}

/* ------------------------------------------------------------ decade playback (GSAP timeline)
   Each frame is a 10-year mean. The timeline holds a frame, then dissolves to
   the next (power2.inOut, 0.75 s). The decade label switches once per frame,
   so nothing suggests year-by-year data. */
const HOLD = 0.55, FADE = 0.5;   // owner 2026-12-22: faster than the first version (1.05 s hold, 0.75 s dissolve)
const proxy = { pos: 0 };
let tl = null, playing = false;
function buildTimeline() {
  if (!gsapOK()) return;
  tl = gsap.timeline({ paused: true, onUpdate: onPos, onComplete: () => setPlaying(false) });
  tl.addLabel("d0", 0);
  for (let i = 1; i <= 10; i++) {
    // fromTo with explicit start + immediateRender:false (gsap-core: stacked fromTo on one property)
    tl.fromTo(proxy, { pos: i - 1 }, { pos: i, duration: reduced() ? 0.001 : FADE, ease: "power2.inOut", immediateRender: false }, `+=${HOLD}`);
    tl.addLabel(`d${i}`);
  }
}
const shownDecade = () => { const b = Math.floor(proxy.pos + 1e-6); return proxy.pos - b > 1e-6 ? b + 1 : b; };

function onPos() {
  if (state.view !== "decade") return;
  const b = Math.min(10, Math.floor(proxy.pos + 1e-6)), t = proxy.pos - b;
  show.a = frame("decade", b);
  show.b = t > 1e-6 && b < 10 ? frame("decade", b + 1) : null;
  show.t = show.b ? t : 0;
  paint();
  updateDecadeUI();
}

let lastStamp = null;
function updateDecadeUI() {
  const k = shownDecade(), dec = R.d.decade_starts[k];
  const slider = $("#decade");
  if (+slider.value !== k) slider.value = String(k);
  slider.setAttribute("aria-valuetext", `${dec}s (10-year mean)`);
  $$("#ticks span").forEach((sp, i) => sp.toggleAttribute("data-on", i === k));
  if (lastStamp !== k) {
    stampSet(`${dec}s`, "10-year mean", playing);
    lastStamp = k;
    if (!playing) $("#live").textContent = `${dec}s`;
    tipRefresh();
    renderPlace();
    syncURLSoon();
  }
}

function setPlaying(p) {
  playing = p;
  const btn = $("#play");
  btn.setAttribute("aria-label", p ? "Pause decades" : "Play decades");
  $("#play-icon").innerHTML = p ? '<path d="M5 3.5h3.5v13H5zM11.5 3.5H15v13h-3.5z" fill="currentColor"/>' : '<path d="M5 3.5v13l11-6.5z" fill="currentColor"/>';
}
function play() {
  if (!tl) return;
  const k = Math.round(proxy.pos);
  if (k >= 10) { proxy.pos = 0; tl.seek("d0", false); onPos(); }
  else tl.seek(`d${k}`, false);
  setPlaying(true);
  tl.play();
}
function pause() { if (tl) tl.pause(); setPlaying(false); }
function seekDecade(k) {
  if (tl) { tl.pause(); tl.seek(`d${k}`, false); }
  proxy.pos = k; setPlaying(false); onPos();
}

/* ------------------------------------------------------------ stamp (big type label on the map) */
function stampSet(big, small, animate) {
  const st = $("#stamp"), bigEl = $("#stamp-big");
  st.hidden = !big;
  $("#stamp-small").textContent = small || "";
  if (!big) return;
  const old = bigEl.firstElementChild;
  if (old && old.textContent === big) return;
  const span = h("span", {}, big);
  if (!animate || !old || !gsapOK() || !animateOK()) { bigEl.replaceChildren(span); return; }
  // Lead-only swap: old leaves upward, new rises in; blur masks the overlap (Emil: blur bridges crossfades).
  gsap.killTweensOf(bigEl.children);
  bigEl.replaceChildren(span);
  gsap.fromTo(span, { yPercent: 38, autoAlpha: 0, filter: "blur(3px)" }, { yPercent: 0, autoAlpha: 1, filter: "blur(0px)", duration: 0.28, ease: "expo.out", clearProps: "filter" });
}

/* ------------------------------------------------------------ map layout + interaction */
function sizeMap() {
  if (!R) return;
  const wrap = $("#map-wrap");
  if (!R.map) R.map = new GridMap($("#map"), R.d.cells, R.st);
  const w = wrap.clientWidth;
  const desktop = innerWidth >= 1024;
  const maxH = desktop ? Math.max(360, Math.min(760, innerHeight - 335)) : Math.round(innerHeight * 0.62);
  const hgt = Math.max(220, Math.min(maxH, Math.round(w * R.map.aspect() + 24)));
  wrap.style.height = `${hgt}px`;
  R.map.layout(w, hgt, 12);
  const z = R.map.view.k > 1;
  $("#map").style.touchAction = z ? "none" : "manipulation";   // zoomed: the map takes drags; else the page scrolls
  const zo = $("#zoom-out"), zr = $("#zoom-reset");
  if (zo) { zo.disabled = !z; zr.hidden = !z; }
  paint();
}
function zoomTo(k, lon, lat) {
  if (!R || !R.map) return;
  const v = R.map.view;
  v.k = Math.max(1, Math.min(8, k));
  if (v.k === 1) { v.cx = v.cy = null; } else { v.cx = lon; v.cy = lat; }
  tipHide();
  sizeMap();
}
function zoomBy(f) {
  if (!R || !R.map) return;
  const c = state.cell != null && R.map.view.k === 1 ? [R.d.cells.lon[state.cell], R.d.cells.lat[state.cell]] : R.map.unpx(R.map.w / 2, R.map.h / 2);
  zoomTo(R.map.view.k * f, ...c);
}

const tip = $("#tip");
let tipCell = null, tipHideTimer = 0, tipWarm = false;
function cellText(i) {
  const d = R.d, bl = d.summary.baseline;
  const out = { main: "", sub: [] };
  if (state.view === "change") {
    const L = d.layers[`change|${state.ver}|${winKey()}`];
    out.main = `${fmtRatio(L.ratio[i])} fire-season risk vs ${bl}`;
    if (L.ratio[i] != null && L.agree[i] === false) out.sub.push("Results from fewer than 5 of the 6 climate models’ futures point the same way.");
  } else if (state.view === "decade") {
    const D = d.decades[`${state.ver}|${state.scen}`], k = shownDecade();
    out.main = `${d.decade_starts[k]}s: ${fmtRatio(D.median[i][k])}`;
    if (D.median[i][k] != null) out.sub.push(`Range of 6 climate models ${fmtRatio(D.min[i][k])} to ${fmtRatio(D.max[i][k])}`);
  } else if (state.view === "emergence") {
    const L = d.layers[`emergence|${state.ver}|${state.scen}`];
    out.main = L.year[i] == null ? "Not emerged by 2090" : `Emerges: ${L.year[i]}`;
    out.sub.push(`${L.n2090[i]} of 6 models emerge by 2090`);
  } else {
    const L = d.layers[`novelty|${state.ver}|${state.scen}`];
    out.main = `${fmtShare(L.share[i])} of late-century fire-season days`;
    out.sub.push("hotter (30-day mean) than the 1992–2014 record");
  }
  out.sub.push(fmtLatLon(d.cells.lat[i], d.cells.lon[i]));
  return out;
}
function tipShow(i) {
  clearTimeout(tipHideTimer);
  if (i == null || !R.map) { tipHide(); return; }
  tipCell = i;
  const t = cellText(i);
  tip.replaceChildren(h("b", {}, t.main), ...t.sub.map((x) => h("span", { class: "t-sub" }, x)));
  const [cx, cy] = R.map.center(i);
  const W = R.map.w, tw = tip.offsetWidth, th = tip.offsetHeight;
  let x = Math.max(6, Math.min(W - tw - 6, cx - tw / 2));
  let y = cy - th - 12, origin = "50% 100%";
  if (y < 6) { y = cy + 12; origin = "50% 0%"; }
  tip.style.left = `${x}px`; tip.style.top = `${y}px`;
  tip.style.setProperty("--tip-origin", origin);
  // Vercel/Emil: delay the first tooltip, then peers are instant.
  if (tipWarm) tip.setAttribute("data-instant", ""); else tip.removeAttribute("data-instant");
  tip.setAttribute("data-show", "");
  tipWarm = true;
}
function tipHide() {
  tipCell = null; tip.removeAttribute("data-show");
  clearTimeout(tipHideTimer);
  tipHideTimer = setTimeout(() => { tipWarm = false; }, 400);
}
function tipRefresh() { if (tipCell != null) tipShow(tipCell); }

function selectCell(i, { announce = true } = {}) {
  state.cell = i;
  paint(); renderPlace(); syncURLSoon();
  if (i != null && announce) { const t = cellText(i); $("#live").textContent = `${t.main}. ${t.sub.join(". ")}`; }
}

function wireMap() {
  const cv = $("#map");
  let hoverTimer = 0;
  cv.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || !R || !R.map) return;
    const r = cv.getBoundingClientRect();
    const i = R.map.pick(e.clientX - r.left, e.clientY - r.top);
    cv.style.cursor = i == null ? "default" : "pointer";
    clearTimeout(hoverTimer);
    if (i == null) { tipHide(); return; }
    if (tipWarm) tipShow(i); else hoverTimer = setTimeout(() => tipShow(i), 140);
  });
  cv.addEventListener("pointerleave", () => { clearTimeout(hoverTimer); tipHide(); });
  // Tap / click: on small cells (phones) the first tap zooms in around the tap; once cells are
  // big enough, a tap picks the cell. When zoomed in, drag pans and two fingers pinch.
  const pts = new Map();
  let drag = null, pinch = null;
  const local = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  cv.addEventListener("pointerdown", (e) => {
    pts.set(e.pointerId, local(e));
    if (pts.size === 2) {
      const [a, b] = [...pts.values()];
      pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), k: R.map.view.k, mid: R.map.unpx((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) };
      drag = null;
    } else if (pts.size === 1) drag = { last: local(e), moved: false };
  });
  cv.addEventListener("pointermove", (e) => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, local(e));
    if (pinch && pts.size === 2) {
      const [a, b] = [...pts.values()];
      zoomTo(pinch.k * Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d, ...pinch.mid);
      return;
    }
    if (!drag || R.map.view.k === 1) return;
    const [x, y] = local(e);
    const dx = x - drag.last[0], dy = y - drag.last[1];
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true; drag.last = [x, y];
    const [lon, lat] = R.map.unpx(R.map.w / 2 - dx, R.map.h / 2 - dy);   // move the centre against the drag
    R.map.view.cx = lon; R.map.view.cy = lat;
    sizeMap();
  });
  const end = (e) => {
    const wasTap = drag && !drag.moved && !pinch;
    pts.delete(e.pointerId);
    if (pts.size < 2) pinch = null;
    if (!pts.size) drag = null;
    if (!wasTap) return;
    const [x, y] = local(e);
    if (e.pointerType !== "mouse" && R.map.cellPx < 11 && R.map.view.k === 1) {
      const [lon, lat] = R.map.unpx(x, y);
      zoomTo(Math.min(8, Math.max(2.5, 14 / R.map.cellPx)), lon, lat);
      return;
    }
    const i = R.map.pick(x, y);
    if (i == null) return;
    selectCell(i);
    if (e.pointerType !== "mouse") tipShow(i);
  };
  cv.addEventListener("pointerup", end);
  cv.addEventListener("pointercancel", (e) => { pts.delete(e.pointerId); pinch = null; drag = null; });
  cv.addEventListener("keydown", (e) => {
    if (!R || !R.map) return;
    const dirs = { ArrowUp: [1, 0], ArrowDown: [-1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
    if (dirs[e.key]) {
      e.preventDefault();
      let i = state.cell;
      if (i == null) i = nearestToCentre();
      else i = R.map.neighbour(i, ...dirs[e.key]);
      selectCell(i); tipShow(i);
    } else if (e.key === "Escape") { tipHide(); selectCell(null); }
    else if (e.key === " " && state.view === "decade") { e.preventDefault(); playing ? pause() : play(); }
  });
  cv.addEventListener("focus", () => { if (state.cell != null) tipShow(state.cell); });
  cv.addEventListener("blur", tipHide);
}
function nearestToCentre() {
  const m = R.map; let best = 0, bd = Infinity;
  for (let i = 0; i < m.n; i++) { const [x, y] = m.center(i); const dd = (x - m.w / 2) ** 2 + (y - m.h / 2) ** 2; if (dd < bd) { bd = dd; best = i; } }
  return best;
}

/* ------------------------------------------------------------ legend + notes */
function emergeShares() {
  const rows = R.d.summary.emergence_2090 || [];
  const get = (t) => rows.find((r) => r.version === state.ver && r.scenario === state.scen && r.threshold_sn === t);
  return [get(1), get(2)];
}
function fewRuns() {
  const r = R.d.summary.ensemble.find((x) => x.version === state.ver && x.window === state.win && x.quantity === "risk_season_mean_ratio");
  return r ? r.few_runs : false;
}
const seText = () => `Today’s fire season only (${monthRuns(R.d.fire_season_months)}). Risk also shifts into May–October: see the whole-year numbers in “Region at a glance”.`;
const seNote = () => h("div", { class: "key flag" }, h("span", { class: "key-sw", "aria-hidden": "true" }), h("span", {}, `Southeast: ${seText()}`));

function renderLegend() {
  const d = R.d, bl = d.summary.baseline, L = $("#legend");
  const kids = [], keys = [];
  const f = show.b || show.a;
  if (state.view === "change") {
    kids.push(h("p", { class: "legend-title" }, `Fire-season risk relative to ${bl} (median of 6 climate models)`), rampLegend("ratio"));
    keys.push(h("div", { class: "key" }, h("span", { class: "key-sw dot", "aria-hidden": "true" }), h("span", {}, "Dots: results from fewer than 5 of the 6 climate models’ futures point the same way.")));
    if (state.win === "GWL 4.0C" && fewRuns()) keys.push(h("div", { class: "key flag" }, h("span", { class: "key-sw", "aria-hidden": "true" }), h("span", {}, "At +4 °C: rests on only 3 model runs.")));
    if (state.region === "southeast") keys.push(seNote());
  } else if (state.view === "decade") {
    kids.push(h("p", { class: "legend-title" }, `Fire-season risk relative to ${bl}, decade by decade`),
      h("p", {}, "Each frame is a 10-year mean; the map has no data between frames."), rampLegend("ratio"));
    if (state.region === "southeast") keys.push(seNote());
  } else if (state.view === "emergence") {
    kids.push(h("p", { class: "legend-title" }, "Year the 21-year average rises more than one typical year-to-year swing above today’s (median of models)"), yearLegend());
    keys.push(h("div", { class: "key" }, h("span", { class: "key-sw", style: `background:${SCALES.year.none[theme()]}`, "aria-hidden": "true" }), h("span", {}, "Grey: fewer than 4 of 6 models emerge by 2090.")));
    const [a, b] = emergeShares();
    const txt = a && b
      ? `By 2090: ${fmtShare(a.share_cells)} of cells. With the stricter test (two swings): ${fmtShare(b.share_cells)}. At one swing, about half of individual years still look normal.`
      : "Share of cells emerged by 2090: not available for this selection. At one swing, about half of individual years still look normal.";
    keys.push(h("div", { class: "key flag" }, h("span", { class: "key-sw", "aria-hidden": "true" }), h("span", {}, txt)));
  } else {
    kids.push(h("p", { class: "legend-title" }, "Late-century fire-season days hotter (30-day mean) than the place’s 1992–2014 record"), h("p", {}, "Share of days"), rampLegend("share"));
  }
  if (f && f.nulls) keys.push(h("div", { class: "key" }, h("span", { class: "key-sw", style: "background:var(--surface)", "aria-hidden": "true" }), h("span", {}, "Blank cells inside the region: no data.")));
  keys.push(h("p", { class: "control-note" }, "Click or tap a cell, or focus the map and use the arrow keys, to see its decade-by-decade chart."));
  L.replaceChildren(...kids, h("div", { class: "keys" }, ...keys));
}
function yearLegend() {
  // Time reads left to right: 2020 (dark, early) to 2090 (light, late).
  const Lu = lut("year"), n = 24;
  const stops = Array.from({ length: n + 1 }, (_, i) => `${Lu[Math.round((1 - i / n) * 255)]} ${((i / n) * 100).toFixed(1)}%`);
  const pos = (y) => ((y - 2020) / 70) * 100;
  return h("div", { class: "ramp" }, h("div", { class: "ramp-bar", style: `background:linear-gradient(90deg,${stops.join(",")})`, "aria-hidden": "true" }),
    ...[2020, 2040, 2060, 2090].map((y) => h("span", { class: `ramp-tick${y === 2020 ? " edge-l" : y === 2090 ? " edge-r" : ""}`, style: `left:${pos(y)}%` }, String(y))));
}

function renderStamp(animate) {
  if (state.view === "change") stampSet(WIN_LABEL[state.win], isGWL(state.win) ? (state.win === "GWL 4.0C" && fewRuns() ? "only 3 model runs reach it" : "both emissions scenarios") : SCEN_WORD[state.scen], animate);
  else if (state.view === "decade") { lastStamp = null; updateDecadeUI(); }
  else stampSet("", "", false);
}

function renderControls() {
  $("#c-window").hidden = state.view !== "change";
  const gwl = state.view === "change" && isGWL(state.win);
  $$("#f-scen input").forEach((i) => (i.disabled = false));
  const wn = $("#window-note");
  wn.className = "control-note";
  if (state.win === "GWL 4.0C") { wn.textContent = "+4 °C: only 3 model runs reach it."; wn.classList.add("flag"); }
  else wn.textContent = isGWL(state.win) ? "Warming levels pool both emissions scenarios." : "";
  $("#scen-note").textContent = gwl ? "Warming levels don’t use this setting; it applies to the periods and to the charts below." : "";
  $("#player").hidden = state.view !== "decade";
  const desc = `${REGION_NAME[state.region]} map, ${R.d.cells.lat.length} grid cells of 0.25°. ${$("#legend").textContent}`;
  $("#map-desc").textContent = desc;
  $("#map").setAttribute("aria-label", `${REGION_NAME[state.region]}: ${viewName()} map`);
}
const viewName = () => ({ change: "change", decade: "by decade", emergence: "when change stands out", novelty: "hotter than past records" })[state.view];

/* ------------------------------------------------------------ chart tooltip helper */
function ctipFor(container) {
  let el = container.querySelector(".ctip");
  if (!el) { el = h("div", { class: "ctip", "aria-hidden": "true" }); container.append(el); }
  return {
    show(rows, x, y) {
      el.replaceChildren(...rows);
      const cw = container.clientWidth, tw = el.offsetWidth;
      el.style.left = `${Math.max(0, Math.min(cw - tw, x - tw / 2))}px`;
      el.style.top = `${Math.max(0, y - el.offsetHeight - 10)}px`;
      if (el.hasAttribute("data-show")) el.setAttribute("data-instant", ""); else el.removeAttribute("data-instant");
      el.setAttribute("data-show", "");
    },
    hide() { el.removeAttribute("data-show"); },
  };
}
const ctRow = (color, label, value) => h("div", { class: "row" }, h("span", {}, h("i", { style: `background:${color}` }), label), h("b", {}, value));

/* ------------------------------------------------------------ place panel */
function renderPlace() {
  const P = $("#place");
  if (!R) return;
  const d = R.d, bl = d.summary.baseline;
  if (state.cell == null || state.cell >= d.cells.lat.length) {
    P.replaceChildren(h("h2", { id: "place-h" }, "Pick a place"),
      h("p", { class: "lede" }, "Click the map to see how risk changes decade by decade there, with the spread across six climate models."));
    return;
  }
  const i = state.cell;
  const head = h("div", { class: "place-head" }, h("h2", { id: "place-h" }, fmtLatLon(d.cells.lat[i], d.cells.lon[i])),
    h("button", { class: "btn-ghost", type: "button", id: "place-clear" }, "Clear place"));
  const series = ["ssp245", "ssp585"].map((sc) => ({ sc, D: d.decades[`${state.ver}|${sc}`] }));
  const all = series.flatMap(({ D }) => [...D.min[i], ...D.max[i], ...D.median[i]]).filter((v) => v != null);
  const caption = h("p", { class: "caption" }, `Fire-season risk relative to ${bl}, by decade. Line: median of 6 climate models; band: their range. ${VER_LABEL[state.ver]} model. Middle and high emissions.`);
  if (!all.length) {
    P.replaceChildren(head, h("p", { class: "lede" }, "No decade data for this cell."), caption);
  } else {
    const key = h("div", { class: "series-key" }, ...series.map(({ sc }) => h("span", {}, h("i", { style: `background:${seriesColor(sc)}` }), `${SCEN_SHORT[sc]} emissions (${sc === "ssp245" ? "SSP2-4.5" : "SSP5-8.5"})`)));
    const chart = h("div", { class: "chart" });
    P.replaceChildren(head, key, chart, caption, placeTable(d, i, series));
    drawPlaceChart(chart, d, i, series, all);
  }
  $("#place-clear")?.addEventListener("click", () => selectCell(null));
}
function logTicks(lo, hi) {
  const cand = [0.25, 0.33, 0.5, 0.67, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6];
  let t = cand.filter((v) => v >= lo && v <= hi);
  while (t.length > 5) t = t.filter((v, j) => v === 1 || j % 2 === 0);
  return t;
}
function drawPlaceChart(el, d, i, series, all) {
  const W = 360, H = 200, L = 40, Rr = 52, T = 10, B = 24;
  const dec = d.decade_starts;
  const lo = Math.min(1, ...all) * 0.94, hi = Math.max(1, ...all) * 1.06;
  const x = (k) => L + ((W - L - Rr) * k) / (dec.length - 1);
  const y = (v) => T + (H - T - B) * (1 - (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)));
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Decade chart for the selected place. Table below.`, tabindex: "0" });
  for (const v of logTicks(lo, hi)) {
    svg.append(s("line", { class: v === 1 ? "ref" : "grid", x1: L, x2: W - Rr, y1: y(v), y2: y(v) }));
    svg.append(s("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", text: `×${v}` }));
  }
  dec.forEach((dd, k) => { if (k % 2 === 0) svg.append(s("text", { x: x(k), y: H - 6, "text-anchor": "middle", text: `${dd}s` })); });
  const ends = [];
  for (const { sc, D } of series) {
    const col = seriesColor(sc);
    const seg = (arr) => arr.map((v, k) => (v == null ? null : [x(k), y(v)])).filter(Boolean);
    const up = seg(D.max[i]), dn = seg(D.min[i]).reverse();
    if (up.length) svg.append(s("polygon", { points: [...up, ...dn].map((p) => p.map((n) => n.toFixed(1)).join(",")).join(" "), fill: col, "fill-opacity": "0.16" }));
    const med = seg(D.median[i]);
    if (med.length) {
      svg.append(s("polyline", { points: med.map((p) => p.map((n) => n.toFixed(1)).join(",")).join(" "), fill: "none", stroke: col, "stroke-width": "2", "stroke-linejoin": "round", "stroke-linecap": "round" }));
      ends.push({ sc, y: med[med.length - 1][1], x: med[med.length - 1][0] });
    }
  }
  // direct labels at line ends, nudged apart if they collide
  ends.sort((a, b) => a.y - b.y);
  if (ends.length === 2 && ends[1].y - ends[0].y < 13) { const m = (ends[0].y + ends[1].y) / 2; ends[0].y = m - 7; ends[1].y = m + 7; }
  for (const e of ends) svg.append(s("text", { class: "lbl", x: e.x + 6, y: e.y + 4, text: SCEN_SHORT[e.sc] }));
  if (state.view === "decade") {
    const k = shownDecade();
    svg.append(s("line", { class: "now", x1: x(k), x2: x(k), y1: T, y2: H - B }));
  }
  const hair = s("line", { class: "hair", y1: T, y2: H - B, visibility: "hidden" });
  const hit = s("rect", { x: L, y: T, width: W - L - Rr, height: H - T - B, fill: "transparent" });
  svg.append(hair, hit);
  el.append(svg);
  const tipc = ctipFor(el);
  const showK = (k) => {
    hair.setAttribute("x1", x(k)); hair.setAttribute("x2", x(k)); hair.setAttribute("visibility", "visible");
    const rows = [h("span", { class: "hd" }, `${dec[k]}s, 10-year mean`)];
    for (const { sc, D } of series) {
      const m = D.median[i][k];
      rows.push(ctRow(seriesColor(sc), SCEN_SHORT[sc], m == null ? "no data" : `${fmtRatio(m)} (${fmtRatio(D.min[i][k])}–${fmtRatio(D.max[i][k])})`));
    }
    const sc = el.clientWidth / W;
    tipc.show(rows, x(k) * sc, T * sc + 8);
  };
  let focusK = state.view === "decade" ? shownDecade() : 10;
  hit.addEventListener("pointermove", (e) => {
    const r = svg.getBoundingClientRect();
    const k = Math.round(((e.clientX - r.left) / r.width * W - L) / ((W - L - Rr) / (dec.length - 1)));
    showK(Math.max(0, Math.min(dec.length - 1, k)));
  });
  hit.addEventListener("pointerleave", () => { hair.setAttribute("visibility", "hidden"); tipc.hide(); });
  svg.addEventListener("focus", () => showK(focusK));
  svg.addEventListener("blur", () => { hair.setAttribute("visibility", "hidden"); tipc.hide(); });
  svg.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); focusK = Math.max(0, Math.min(10, focusK + (e.key === "ArrowRight" ? 1 : -1))); showK(focusK); }
  });
}
function placeTable(d, i, series) {
  const head = h("tr", {}, h("th", { scope: "col" }, "Decade"), ...series.map(({ sc }) => h("th", { scope: "col" }, `${SCEN_SHORT[sc]}: median (range)`)));
  const rows = d.decade_starts.map((dd, k) => h("tr", {}, h("td", {}, `${dd}s`),
    ...series.map(({ D }) => h("td", {}, D.median[i][k] == null ? "no data" : `${fmtRatio(D.median[i][k])} (${fmtRatio(D.min[i][k])}–${fmtRatio(D.max[i][k])})`))));
  return h("details", { class: "table" }, h("summary", {}, "Show as table"), h("div", { class: "table-scroll" }, h("table", {}, h("thead", {}, head), h("tbody", {}, rows))));
}

/* ------------------------------------------------------------ region at a glance */
const GLANCE = [["+1.5 °C", "GWL 1.5C", "both"], ["+2 °C", "GWL 2.0C", "both"], ["+3 °C", "GWL 3.0C", "both"], ["2071–2100, middle emissions", "late_century", "ssp245"], ["2071–2100, high emissions", "late_century", "ssp585"]];
function renderGlance() {
  const d = R.d, ens = d.summary.ensemble, bl = d.summary.baseline;
  const find = (v, w, sc, qn) => ens.find((r) => r.version === v && r.window === w && r.window_scenario === sc && r.quantity === qn);
  // one shared log axis per region (both fire models), so toggling the model is comparable
  const vals = ens.filter((r) => GLANCE.some(([, w, sc]) => r.window === w && r.window_scenario === sc)).flatMap((r) => [r.min, r.max, r.median]).filter((v) => v != null);
  const lo = Math.min(1, ...vals) * 0.97, hi = Math.max(1, ...vals) * 1.03;
  const W = Math.max(200, ($("#glance").clientWidth || 332) - 34), X = (v) => 6 + (W - 12) * (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo));
  const col = cssVar("--ink"), mut = cssVar("--muted");
  const rows = GLANCE.map(([label, w, sc]) => {
    const r = find(state.ver, w, sc, "risk_season_mean_ratio"), y = find(state.ver, w, sc, "risk_annual_mean_ratio");
    if (!r) return h("div", { class: "g-row" }, h("div", { class: "g-top" }, h("span", { class: "g-label" }, label), h("span", { class: "g-nums" }, "no data")));
    const plot = s("svg", { viewBox: `0 0 ${W} 22`, "aria-hidden": "true" },
      s("line", { x1: X(1), x2: X(1), y1: 1, y2: 21, stroke: mut, "stroke-width": "1", opacity: "0.6" }),
      s("line", { x1: X(r.min), x2: X(r.max), y1: 11, y2: 11, stroke: col, "stroke-width": "2", "stroke-linecap": "round", opacity: "0.45" }),
      y ? s("rect", { x: X(y.median) - 4.5, y: 6.5, width: 9, height: 9, fill: "none", stroke: col, "stroke-width": "1.5", transform: `rotate(45 ${X(y.median)} 11)` }) : null,
      s("circle", { cx: X(r.median), cy: 11, r: 4.5, fill: col }));
    return h("div", { class: "g-row" },
      h("div", { class: "g-top" }, h("span", { class: "g-label" }, label),
        h("span", { class: "g-nums" }, h("b", {}, fmtRatio(r.median)), ` (${fmtRatio(r.min)}–${fmtRatio(r.max)})`, y ? h("span", {}, h("br"), `whole year ${fmtRatio(y.median)}`) : "")),
      h("div", { class: "g-plot" }, plot),
      r.models_agree === false ? h("p", { class: "g-flag" }, "Results from fewer than 5 of the 6 climate models’ futures point the same way.") : null,
      r.few_runs ? h("p", { class: "g-flag" }, "Rests on only 3 model runs.") : null);
  });
  const axis = s("svg", { viewBox: `0 0 ${W} 14`, "aria-hidden": "true" },
    ...[1, 1.5, 2, 2.5, 3].filter((v) => v >= lo && v <= hi).map((v) => s("text", { x: X(v), y: 11, "text-anchor": "middle", text: `×${v}`, style: "font-size:10px" })));
  const key = h("div", { class: "series-key" },
    h("span", {}, h("i", { class: "box", style: `background:${col};border-radius:50%` }), "fire season, median"),
    h("span", {}, h("i", { style: `background:${col};opacity:.45` }), "range of 6 models"),
    h("span", {}, h("i", { class: "box", style: `border:1.5px solid ${col};background:none;transform:rotate(45deg) scale(.8)` }), "whole year, median"));
  $("#glance").replaceChildren(...[
    h("h2", { id: "glance-h" }, "Region at a glance"),
    h("p", { class: "lede" }, `Risk relative to ${bl}: fire season (${monthRuns(d.fire_season_months)}), median of 6 climate models with range; whole year, median. ${VER_LABEL[state.ver]} model.`),
    key, h("div", { class: "glance-rows" }, ...rows), h("div", { class: "g-plot chart" }, axis),
    state.region === "southeast" ? h("p", { class: "note flagged" }, `Today’s fire season only (${monthRuns(d.fire_season_months)}). Risk also shifts into May–October: see the whole-year numbers above.`) : null].filter(Boolean));
}

/* ------------------------------------------------------------ simultaneous extreme fire weather */
function richNote(html) {
  // strain_note contains <b>…</b> only; build it with text nodes, never innerHTML.
  const p = h("p", { class: "note flagged" });
  String(html).split(/(<b>.*?<\/b>)/g).forEach((part) => {
    const m = part.match(/^<b>(.*)<\/b>$/);
    p.append(m ? h("b", {}, m[1]) : document.createTextNode(part));
  });
  return p;
}
function renderStrain() {
  const d = R.d, S = d.summary, bl = S.baseline;
  const note = S.strain_note ? richNote(S.strain_note)
    : richNote("Days per year when an unusually large share of the region’s fire threat is extreme at once. <b>Not validated as firefighting strain</b>: in tests it did not track how many fires were burning. Shown as fire-weather overlap only.");
  const rowsAll = S.strain_by_month;
  const get = (v, sc, w) => Array.from({ length: 12 }, (_, m) => { const r = rowsAll.find((x) => x.version === v && x.scenario === sc && x.window === w && x.month === m + 1); return r ? r.high_days : null; });
  const base = get(state.ver, state.scen, "baseline"), late = get(state.ver, state.scen, "late_century");
  const ymax = Math.max(1, ...rowsAll.filter((r) => r.window !== "mid_century").map((r) => r.high_days));
  const W = 360, H = 180, L = 28, Rr = 4, T = 12, B = 34;
  const bw = (W - L - Rr) / 12;
  const y = (v) => T + (H - T - B) * (1 - v / ymax);
  const step = ymax > 12 ? 5 : ymax > 6 ? 2 : 1;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "High days per month, today versus late century. Table below." });
  for (let v = 0; v <= ymax; v += step) {
    svg.append(s("line", { class: v === 0 ? "axis" : "grid", x1: L, x2: W - Rr, y1: y(v), y2: y(v) }));
    svg.append(s("text", { x: L - 5, y: y(v) + 4, "text-anchor": "end", text: String(v) }));
  }
  const cBase = seriesColor("base"), cLate = seriesColor(state.scen);
  const fs = new Set(d.fire_season_months);
  const bar = (x0, w, v, fill) => {
    if (v == null || v <= 0) return null;
    const y0 = y(v), y1 = y(0), r = Math.min(3, w / 2, y1 - y0);
    return s("path", { d: `M${x0},${y1}V${y0 + r}Q${x0},${y0} ${x0 + r},${y0}H${x0 + w - r}Q${x0 + w},${y0} ${x0 + w},${y0 + r}V${y1}Z`, fill });
  };
  const hits = [];
  for (let m = 0; m < 12; m++) {
    const x0 = L + m * bw, inner = bw - 6, w = (inner - 2) / 2;
    svg.append(bar(x0 + 3, w, base[m], cBase) || s("g"), bar(x0 + 3 + w + 2, w, late[m], cLate) || s("g"));
    svg.append(s("text", { x: x0 + bw / 2, y: H - B + 15, "text-anchor": "middle", text: monthName(m + 1).slice(0, 1) }));
    if (fs.has(m + 1)) svg.append(s("rect", { x: x0 + 2, y: H - B + 21, width: bw - 4, height: 3, rx: 1.5, fill: cssVar("--ink-2"), opacity: "0.55" }));
    const hit = s("rect", { x: x0, y: T, width: bw, height: H - T - B + 4, fill: "transparent" });
    hits.push([hit, m]); svg.append(hit);
  }
  const chart = h("div", { class: "chart" }, svg);
  const tipc = ctipFor(chart);
  for (const [hit, m] of hits) {
    hit.addEventListener("pointerenter", () => {
      const sc = chart.clientWidth / W;
      tipc.show([h("span", { class: "hd" }, `${monthName(m + 1)}${fs.has(m + 1) ? ", fire season" : ""}`),
        ctRow(cBase, bl, `${fmtDays(base[m] ?? 0)} days`), ctRow(cLate, `2071–2100, ${SCEN_SHORT[state.scen].toLowerCase()}`, `${fmtDays(late[m] ?? 0)} days`)], (L + (m + 0.5) * bw) * sc, y(Math.max(base[m] || 0, late[m] || 0)) * sc);
    });
    hit.addEventListener("pointerleave", () => tipc.hide());
  }
  const key = h("div", { class: "series-key" },
    h("span", {}, h("i", { class: "box", style: `background:${cBase}` }), bl),
    h("span", {}, h("i", { class: "box", style: `background:${cLate}` }), `2071–2100, ${SCEN_WORD[state.scen]}`),
    h("span", {}, h("i", { style: `background:${cssVar("--ink-2")};opacity:.55` }), "fire-season months"));
  const table = h("details", { class: "table" }, h("summary", {}, "Show as table"), h("div", { class: "table-scroll" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Month"), h("th", { scope: "col" }, bl), h("th", { scope: "col" }, "2071–2100"))),
    h("tbody", {}, ...base.map((v, m) => h("tr", {}, h("td", {}, monthName(m + 1)), h("td", {}, v == null ? "no data" : fmtDays(v)), h("td", {}, late[m] == null ? "no data" : fmtDays(late[m]))))))));
  $("#strain").replaceChildren(h("h2", { id: "strain-h" }, "Simultaneous extreme fire weather"), note,
    h("p", { class: "lede" }, `High days per month, ${bl} vs 2071–2100 (${SCEN_WORD[state.scen]}). ${VER_LABEL[state.ver]} model.`), key, chart, table);
}

/* ------------------------------------------------------------ orchestration */
let urlTimer = 0;
const syncURLSoon = () => { clearTimeout(urlTimer); urlTimer = setTimeout(syncURL, 150); };

function currentStatic() { return state.view === "decade" ? null : frame(state.view); }
function renderAll({ animate = true, panels = true } = {}) {
  if (state.view === "decade") { onPos(); }
  else swapTo(currentStatic(), { animate });
  renderStamp(animate);
  renderLegend();
  renderControls();
  if (panels) { renderPlace(); renderGlance(); renderStrain(); }
  syncURLSoon();
}

async function setRegion(region) {
  const wrap = $("#map-wrap");
  state.region = region; state.cell = null;
  frameCache.clear();
  try { R = await load(region); } catch (e) { failed(wrap, e); return; }
  show.a = show.b = null; show.t = 0;
  sizeMap();
  renderAll({ animate: false });
  if (gsapOK() && animateOK()) gsap.fromTo("#map", { autoAlpha: 0.15, filter: "blur(2px)" }, { autoAlpha: 1, filter: "blur(0px)", duration: 0.26, ease: "power2.out", clearProps: "filter,visibility,opacity" });
}

async function init() {
  // decade ticks
  $("#ticks").replaceChildren(...Array.from({ length: 11 }, (_, k) => h("span", {}, `${1990 + 10 * k}s`)));
  const segs = {
    region: segmented($("#f-region"), (v) => setRegion(v)),
    view: segmented($("#f-view"), (v) => { state.view = v; if (v !== "decade") pause(); renderAll({ panels: true }); }),
    win: segmented($("#f-window"), (v) => { state.win = v; renderAll({ panels: false }); }),
    scen: segmented($("#f-scen"), (v) => { state.scen = v; renderAll(); }),
    ver: segmented($("#f-ver"), (v) => { state.ver = v; renderAll(); }),
  };
  segs.region.set(state.region); segs.view.set(state.view); segs.win.set(state.win); segs.scen.set(state.scen); segs.ver.set(state.ver);

  wireMap();
  $("#play").addEventListener("click", () => (playing ? pause() : play()));
  $("#decade").addEventListener("input", (e) => seekDecade(+e.target.value));

  try { R = await load(state.region); } catch (e) { failed($("#map-wrap"), e); return; }
  if (state.cell != null && state.cell >= R.d.cells.lat.length) state.cell = null;
  buildTimeline();
  const autoplay = state.view === "decade" && decadeFromURL == null && !reduced() && tl;
  proxy.pos = decadeFromURL != null ? decadeFromURL : autoplay ? 0 : 10;
  sizeMap();
  renderAll({ animate: false });
  let lastW = 0, lastH = 0;
  new ResizeObserver(() => {
    const w = $("#map-wrap").clientWidth;
    if (w === lastW && innerHeight === lastH) return;
    lastW = w; lastH = innerHeight; sizeMap(); renderGlance();
  }).observe($("#map-wrap").parentElement);
  entrance(() => { if (autoplay) setTimeout(play, 350); });
  load(REGIONS.find((r) => r !== state.region)).catch(() => {});

  const retheme = () => { frameCache.clear(); renderAll({ animate: false }); };
  darkMQ.addEventListener("change", retheme);
  new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  $("#zoom-in")?.addEventListener("click", () => zoomBy(2));
  $("#zoom-out")?.addEventListener("click", () => zoomBy(0.5));
  $("#zoom-reset")?.addEventListener("click", () => zoomTo(1));
  reduceMQ.addEventListener("change", () => { pause(); buildTimeline(); seekDecade(Math.round(proxy.pos)); });
  document.addEventListener("visibilitychange", () => { if (document.hidden && playing) pause(); });
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
