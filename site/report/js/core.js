/* Shared core for version B: colour scales, formatting, data loading,
   the canvas grid-map renderer, segmented controls and the entrance. */

export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];

export const reduceMQ = matchMedia("(prefers-reduced-motion: reduce)");
export const darkMQ = matchMedia("(prefers-color-scheme: dark)");
export const reduced = () => reduceMQ.matches;
export const theme = () => {
  const t = document.documentElement.dataset.theme;   // an explicit page/viewer choice wins
  if (t === "dark" || t === "light") return t;
  return darkMQ.matches ? "dark" : "light";
};
export const gsapOK = () => typeof window.gsap !== "undefined";

/* Input modality. Emil: "Never animate keyboard-initiated actions", so state
   changes that come from the keyboard are applied instantly. */
export let lastInput = "pointer";
addEventListener("keydown", (e) => { if (!e.metaKey && !e.ctrlKey) lastInput = "key"; }, true);
addEventListener("pointerdown", () => { lastInput = "pointer"; }, true);
export const animateOK = () => !reduced() && lastInput !== "key";

/* ------------------------------------------------------------ OKLab ramps */
const toLin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const toSrgb = (c) => { const v = c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055; return Math.round(Math.max(0, Math.min(1, v)) * 255); };
function hexToLab(hex) {
  const n = parseInt(hex.slice(1), 16);
  const r = toLin((n >> 16) & 255), g = toLin((n >> 8) & 255), b = toLin(n & 255);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
function labToRgb([L, A, B]) {
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  return [toSrgb(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s), toSrgb(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s), toSrgb(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)];
}
/** Build a 256-entry lookup table (CSS colour strings) from [t, hex] stops, interpolated in OKLab. */
export function buildLUT(stops, n = 256) {
  const labs = stops.map(([t, h]) => [t, hexToLab(h)]);
  const out = new Array(n);
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    let k = 1;
    while (k < labs.length - 1 && t > labs[k][0]) k++;
    const [t0, a] = labs[k - 1], [t1, b] = labs[k];
    const u = Math.max(0, Math.min(1, (t - t0) / (t1 - t0)));
    const [r, g, bb] = labToRgb([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u]);
    out[i] = `rgb(${r},${g},${bb})`;
  }
  return out;
}

/* ------------------------------------------------------------ data scales
   Fixed per view, identical for every frame and both regions (honesty rule).
   Ratio: diverging, centred on ×1, symmetric in log space from ×1/3 to ×3. */
const LOG3 = Math.log(3);
export const SCALES = {
  ratio: {
    t: (v) => 0.5 + 0.5 * Math.max(-1, Math.min(1, Math.log(v) / LOG3)),
    ticks: [[1 / 3, "×0.33"], [0.5, "×0.5"], [1, "×1"], [1.5, "×1.5"], [2, "×2"], [3, "≥×3"]],
    light: [[0, "#183f78"], [0.2, "#3f6fb2"], [0.36, "#8fb0da"], [0.47, "#dcdedb"], [0.5, "#e8e7e2"], [0.53, "#f3dcc0"], [0.62, "#f2b27a"], [0.74, "#e57a45"], [0.86, "#c3401f"], [1, "#6a1208"]],
    dark: [[0, "#bcd6ff"], [0.2, "#79a6e6"], [0.36, "#4f73a3"], [0.47, "#5a6670"], [0.5, "#646a6e"], [0.53, "#6f625a"], [0.62, "#8a5434"], [0.74, "#cc6534"], [0.86, "#f0794a"], [1, "#ffc7a3"]],
  },
  year: {
    t: (y) => Math.max(0, Math.min(1, (2090 - y) / (2090 - 2020))),
    ticks: [[2090, "2090"], [2070, "2070"], [2050, "2050"], [2030, "2030"], [2020, "2020"]],
    light: [[0, "#e3cdea"], [0.35, "#b384c6"], [0.7, "#6e2f86"], [1, "#2e0b40"]],
    dark: [[0, "#4e3260"], [0.35, "#8a52a6"], [0.7, "#c690de"], [1, "#f3d9ff"]],
    none: { light: "#c9cdca", dark: "#3d4448" },
  },
  share: {
    t: (s) => Math.max(0, Math.min(1, s / 0.7)),
    ticks: [[0, "0%"], [0.1, "10%"], [0.3, "30%"], [0.5, "50%"], [0.7, "≥70%"]],
    light: [[0, "#efeee6"], [0.15, "#ecd9a0"], [0.45, "#cf9d36"], [0.75, "#8f610f"], [1, "#4a3005"]],
    dark: [[0, "#2c3134"], [0.15, "#5a4b26"], [0.45, "#a37a26"], [0.75, "#dcae4c"], [1, "#ffe3a1"]],
  },
  risk: {
    // replays: raw daily score, log10; domain set from both replay files at load
    lo: -5.4, hi: -1.4,
    t(l10) { return Math.max(0, Math.min(1, (l10 - this.lo) / (this.hi - this.lo))); },
    light: [[0, "#f2f1ec"], [0.25, "#efdcb6"], [0.5, "#eda66a"], [0.75, "#cf5427"], [1, "#6e140a"]],
    dark: [[0, "#20262a"], [0.25, "#4a3b2c"], [0.5, "#9c4f2a"], [0.75, "#ea7a3e"], [1, "#ffd2a8"]],
  },
};
const lutCache = {};
export function lut(name) {
  const key = name + theme();
  if (!lutCache[key]) lutCache[key] = buildLUT(SCALES[name][theme()]);
  return lutCache[key];
}
export const colorAt = (name, t) => lut(name)[Math.round(t * 255)];

/* Series colours, validated with the dataviz skill's validate_palette.js
   (light on #f6f7f5, dark on #1c2227: all checks PASS). IPCC-like hues. */
export const SERIES = {
  light: { ssp245: "#c46f0a", ssp585: "#951b1e", base: "#7d878e" },
  dark: { ssp245: "#c08a1a", ssp585: "#d13a42", base: "#7f8a92" },
};
export const seriesColor = (k) => SERIES[theme()][k];

/* ------------------------------------------------------------ formatting */
const nf2 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nf1 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
export const fmtRatio = (v) => (v == null || Number.isNaN(v) ? "no data" : `×${nf2.format(v)}`);
export const fmtNum2 = (v) => nf2.format(v);
export const fmtDays = (v) => nf1.format(v);
export const fmtInt = (v) => nf0.format(v);
export function fmtShare(s) {
  if (s == null) return "no data";
  const p = s * 100;
  if (p === 0) return "0%";
  if (p < 1) return `${nf1.format(p)}%`;
  return `${nf0.format(p)}%`;
}
const monthFmt = new Intl.DateTimeFormat("en-US", { month: "short", timeZone: "UTC" });
export const monthName = (m) => monthFmt.format(new Date(Date.UTC(2001, m - 1, 1)));
/** [2,3,4,10,11] -> "Feb–Apr, Oct–Nov" */
export function monthRuns(ms) {
  const s = [...ms].sort((a, b) => a - b), runs = [];
  for (const m of s) { const r = runs[runs.length - 1]; if (r && m === r[1] + 1) r[1] = m; else runs.push([m, m]); }
  return runs.map(([a, b]) => (a === b ? monthName(a) : `${monthName(a)}–${monthName(b)}`)).join(", ");
}
export function fmtLatLon(lat, lon) {
  return `${nf2.format(Math.abs(lat))}° ${lat >= 0 ? "N" : "S"}, ${nf2.format(Math.abs(lon))}° ${lon >= 0 ? "E" : "W"}`;
}

/* ------------------------------------------------------------ DOM helpers */
export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k === "style") el.setAttribute("style", v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}
const SVGNS = "http://www.w3.org/2000/svg";
export function s(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v != null && v !== false) { if (k === "text") el.textContent = v; else el.setAttribute(k, v); }
  for (const c of kids.flat()) if (c) el.append(c);
  return el;
}

export async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}

/* ------------------------------------------------------------ legend */
/** Continuous ramp with ticks placed at their true scale position. */
export function rampLegend(name, ticks) {
  const L = lut(name), n = 24;
  const stops = Array.from({ length: n + 1 }, (_, i) => `${L[Math.round((i / n) * 255)]} ${((i / n) * 100).toFixed(1)}%`);
  const sc = SCALES[name];
  return h("div", { class: "ramp" },
    h("div", { class: "ramp-bar", style: `background:linear-gradient(90deg,${stops.join(",")})`, "aria-hidden": "true" }),
    ...(ticks || sc.ticks).map(([v, label]) => { const p = sc.t(v) * 100; return h("span", { class: `ramp-tick${p < 3 ? " edge-l" : p > 97 ? " edge-r" : ""}`, style: `left:${p.toFixed(2)}%`, text: label }); }));
}

/* ------------------------------------------------------------ segmented control
   Native radios (arrow keys, labels, form semantics). The selected state is a
   duplicate of the option row styled "active" and clipped to the checked
   option; the clip-path animates (Emil, emil-design-eng "Tabs with perfect
   color transitions"; clip-path is the sanctioned non-transform property).
   Keyboard-initiated changes jump instantly (Emil: never animate keyboard actions). */
export function segmented(fieldset, onChange) {
  const track = fieldset.querySelector(".seg-track");
  let over = track.querySelector(".seg-over");
  if (!over) {
    over = h("div", { class: "seg-track seg-over", "aria-hidden": "true" });
    for (const lab of track.querySelectorAll("label")) over.append(h("span", { class: `seg-o ${lab.className}`.trim() }, lab.textContent));
    track.append(over);
  }
  const place = (instant) => {
    const input = fieldset.querySelector("input:checked");
    if (!input) { over.style.opacity = "0"; return; }
    const lab = input.nextElementSibling;
    const o = over.getBoundingClientRect(), l = lab.getBoundingClientRect();
    if (!o.width) return;
    if (instant || !animateOK()) over.setAttribute("data-instant", ""); else over.removeAttribute("data-instant");
    over.style.opacity = "1";
    const r = getComputedStyle(lab).borderTopLeftRadius;
    over.style.clipPath = `inset(${(l.top - o.top).toFixed(1)}px ${(o.right - l.right).toFixed(1)}px ${(o.bottom - l.bottom).toFixed(1)}px ${(l.left - o.left).toFixed(1)}px round ${r})`;
  };
  fieldset.addEventListener("change", (e) => { place(false); onChange && onChange(e.target.value, e); });
  new ResizeObserver(() => place(true)).observe(track);
  requestAnimationFrame(() => place(true));
  return {
    set(value) { const i = fieldset.querySelector(`input[value="${CSS.escape(value)}"]`); if (i) { i.checked = true; place(true); } },
    place,
  };
}

/* ------------------------------------------------------------ grid map renderer */
export class GridMap {
  constructor(canvas, cells, states) {
    this.canvas = canvas; this.ctx = canvas.getContext("2d");
    this.lat = cells.lat; this.lon = cells.lon; this.n = cells.lat.length;
    this.states = states;
    const pad = 0.125;
    this.b = { x0: Math.min(...this.lon) - pad, x1: Math.max(...this.lon) + pad, y0: Math.min(...this.lat) - pad, y1: Math.max(...this.lat) + pad };
    this.k = Math.cos(((this.b.y0 + this.b.y1) / 2) * Math.PI / 180);
    this.view = { k: 1, cx: null, cy: null };   // zoom factor and centre (phone tap-to-zoom)
    this.index = new Map();
    for (let i = 0; i < this.n; i++) this.index.set(this.key(this.lat[i], this.lon[i]), i);
  }
  key(lat, lon) { return `${Math.floor(lat * 4)}:${Math.floor(lon * 4)}`; }
  aspect() { return (this.b.y1 - this.b.y0) / ((this.b.x1 - this.b.x0) * this.k); }
  layout(w, hgt, margin = 10) {
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.w = w; this.h = hgt; this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr); this.canvas.height = Math.round(hgt * dpr);
    const gw = (this.b.x1 - this.b.x0) * this.k, gh = this.b.y1 - this.b.y0;
    const base = Math.min((w - 2 * margin) / gw, (hgt - 2 * margin) / gh);
    const v = this.view;
    this.s = base * v.k;
    if (v.k === 1 || v.cx == null) { this.ox = (w - gw * this.s) / 2; this.oy = (hgt - gh * this.s) / 2; }
    else {
      // put the chosen centre in the middle, then clamp so the map never leaves the frame
      this.ox = w / 2 - (v.cx - this.b.x0) * this.k * this.s;
      this.oy = hgt / 2 - (this.b.y1 - v.cy) * this.s;
      const mw = gw * this.s, mh = gh * this.s;
      this.ox = mw <= w - 2 * margin ? (w - mw) / 2 : Math.min(margin, Math.max(w - margin - mw, this.ox));
      this.oy = mh <= hgt - 2 * margin ? (hgt - mh) / 2 : Math.min(margin, Math.max(hgt - margin - mh, this.oy));
    }
    // integer-snapped cell rects in device px: shared edges, no hairline gaps
    this.rects = new Float32Array(this.n * 4);
    for (let i = 0; i < this.n; i++) {
      const [ax, ay] = this.px(this.lon[i] - 0.125, this.lat[i] + 0.125);
      const [bx, by] = this.px(this.lon[i] + 0.125, this.lat[i] - 0.125);
      const x0 = Math.round(ax * dpr), y0 = Math.round(ay * dpr), x1 = Math.round(bx * dpr), y1 = Math.round(by * dpr);
      this.rects.set([x0, y0, x1 - x0, y1 - y0], i * 4);
    }
    this.cellPx = 0.25 * this.s;
  }
  px(lon, lat) { return [this.ox + (lon - this.b.x0) * this.k * this.s, this.oy + (this.b.y1 - lat) * this.s]; }
  unpx(x, y) { return [this.b.x0 + (x - this.ox) / (this.k * this.s), this.b.y1 - (y - this.oy) / this.s]; }
  pick(x, y) {
    const [lon, lat] = this.unpx(x, y);
    const i = this.index.get(this.key(lat, lon));
    return i === undefined ? null : i;
  }
  neighbour(i, dLat, dLon) {
    for (let step = 1; step <= 12; step++) {
      const j = this.index.get(this.key(this.lat[i] + dLat * 0.25 * step, this.lon[i] + dLon * 0.25 * step));
      if (j !== undefined) return j;
    }
    return i;
  }
  clear(bg) {
    const c = this.ctx; c.setTransform(1, 0, 0, 1, 0, 0);
    c.globalAlpha = 1; c.fillStyle = bg; c.fillRect(0, 0, this.canvas.width, this.canvas.height);
  }
  /** colours: array of CSS colours (null = skip). alpha for crossfades. */
  cells(colors, alpha = 1) {
    const c = this.ctx, R = this.rects; c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = alpha;
    for (let i = 0; i < this.n; i++) {
      const col = colors[i]; if (!col) continue;
      c.fillStyle = col; c.fillRect(R[i * 4], R[i * 4 + 1], R[i * 4 + 2], R[i * 4 + 3]);
    }
    c.globalAlpha = 1;
  }
  outlines(stroke, width = 1) {
    if (!this.states) return;
    const c = this.ctx; c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    c.beginPath();
    const ring = (r) => r.forEach(([lo, la], j) => { const [x, y] = this.px(lo, la); j ? c.lineTo(x, y) : c.moveTo(x, y); });
    for (const f of this.states.features) {
      const g = f.geometry; if (!g) continue;
      if (g.type === "Polygon") g.coordinates.forEach(ring);
      else if (g.type === "MultiPolygon") g.coordinates.forEach((p) => p.forEach(ring));
    }
    c.strokeStyle = stroke; c.lineWidth = width; c.lineJoin = "round"; c.stroke();
  }
  dots(mask, ink, ring, alpha = 1) {
    const c = this.ctx; c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0); c.globalAlpha = alpha;
    const r = Math.max(1.1, Math.min(2.6, this.cellPx * 0.17));
    c.fillStyle = ring; c.beginPath();
    for (let i = 0; i < this.n; i++) if (mask[i]) { const [x, y] = this.px(this.lon[i], this.lat[i]); c.moveTo(x + r + 1, y); c.arc(x, y, r + 1, 0, 7); }
    c.fill();
    c.fillStyle = ink; c.beginPath();
    for (let i = 0; i < this.n; i++) if (mask[i]) { const [x, y] = this.px(this.lon[i], this.lat[i]); c.moveTo(x + r, y); c.arc(x, y, r, 0, 7); }
    c.fill(); c.globalAlpha = 1;
  }
  highlight(i, ink, ring) {
    if (i == null) return;
    const c = this.ctx; c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    const [x, y] = this.px(this.lon[i] - 0.125, this.lat[i] + 0.125);
    const w = this.cellPx;
    c.lineWidth = 3; c.strokeStyle = ring; c.strokeRect(x - 1.5, y - 1.5, w + 3, w + 3);
    c.lineWidth = 1.75; c.strokeStyle = ink; c.strokeRect(x - 1, y - 1, w + 2, w + 2);
  }
  center(i) { return this.px(this.lon[i], this.lat[i]); }
}

export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/* ------------------------------------------------------------ entrance
   Choreograph skill: one orchestrated first-run moment, lead + support,
   non-uniform overlap. Seen once per page load, so it can be a little longer
   than UI motion; under reduced motion it collapses to "appear together". */
export function entrance(onDone) {
  const els = $$("[data-enter]");
  const done = () => { document.documentElement.classList.remove("js-enter"); onDone && onDone(); };
  if (!gsapOK() || reduced() || !els.length) { els.forEach((e) => (e.style.opacity = "")); done(); return; }
  const lead = els.filter((e) => e.dataset.enter === "lead");
  const support = els.filter((e) => e.dataset.enter === "support");
  const deco = els.filter((e) => e.dataset.enter === "deco");
  const tl = gsap.timeline({ defaults: { ease: "expo.out" }, onComplete: done });
  if (lead.length) tl.fromTo(lead, { autoAlpha: 0, y: 14 }, { autoAlpha: 1, y: 0, duration: 0.6, clearProps: "transform,visibility" }, 0);
  if (support.length) tl.fromTo(support, { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: 0.5, stagger: { amount: 0.22, ease: "power2.out" }, clearProps: "transform,visibility" }, 0.1);
  if (deco.length) tl.fromTo(deco, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.4, clearProps: "visibility" }, 0);
}

export function failed(where, err) {
  console.error(err);
  where.replaceChildren(h("p", { class: "load-error", text: `The data could not be loaded (${err.message}). Serve the site/ folder with a static server and reload this page.` }));
}
