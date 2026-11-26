/* Wildfire Risk Futures, version A: shared helpers (theme, colour, map canvas, formatting).
   No dependencies. Every number shown on the site is read from ../data/; nothing here is a result. */

export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => [...el.querySelectorAll(s)];

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ------------------------------------------------------------------ theme */
const THEME_KEY = "wrf-a-theme";
function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function safeSet(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }

export function isDark() {
  const t = document.documentElement.dataset.theme;
  if (t === "dark") return true;
  if (t === "light") return false;
  return matchMedia("(prefers-color-scheme: dark)").matches;
}

const themeListeners = [];
export function onThemeChange(fn) { themeListeners.push(fn); }
function fireTheme() { themeListeners.forEach((f) => f(isDark())); }

export function initTheme() {
  const saved = safeGet(THEME_KEY);
  if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", fireTheme);
  const btn = $("#theme-toggle");
  if (!btn) return;
  const label = () => {
    const t = document.documentElement.dataset.theme || "auto";
    btn.dataset.mode = t;
    btn.setAttribute("aria-label", `Colour theme: ${t === "auto" ? "match system" : t}. Click to change.`);
    btn.title = `Theme: ${t === "auto" ? "system" : t}`;
  };
  label();
  btn.addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme || "auto";
    const next = cur === "auto" ? (isDark() ? "light" : "dark") : cur === "dark" ? "light" : "auto";
    if (next === "auto") { delete document.documentElement.dataset.theme; safeSet(THEME_KEY, null); }
    else { document.documentElement.dataset.theme = next; safeSet(THEME_KEY, next); }
    label();
    fireTheme();
  });
}

export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/* ------------------------------------------------------------------ OKLCH colour maths */
function oklabToLinear(L, a, b) {
  const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
  const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
  const s_ = L - 0.0894841775 * a - 1.291485548 * b;
  const l = l_ ** 3, m = m_ ** 3, s = s_ ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}
const gam = (x) => (x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1 / 2.4) - 0.055);
const ungam = (x) => (x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4));
export function oklch(L, C, h) {
  // reduce chroma until in gamut
  for (let c = C; c >= 0; c -= 0.005) {
    const hr = (h * Math.PI) / 180;
    const rgb = oklabToLinear(L, c * Math.cos(hr), c * Math.sin(hr)).map(gam);
    if (rgb.every((v) => v >= -0.001 && v <= 1.001)) return rgb.map((v) => Math.round(Math.min(1, Math.max(0, v)) * 255));
  }
  const g = Math.round(gam(L ** 3) * 255);
  return [g, g, g];
}
export function hexToRgb(h) { h = h.replace("#", ""); return [0, 2, 4].map((k) => parseInt(h.slice(k, k + 2), 16)); }
export const rgbStr = (c) => `rgb(${c[0]},${c[1]},${c[2]})`;
function rgbToOklab([r, g, b]) {
  const [R, G, B] = [r, g, b].map((v) => ungam(v / 255));
  const l = Math.cbrt(0.4122214708 * R + 0.5363015887 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
function lchOf(hex) { const [L, a, b] = rgbToOklab(hexToRgb(hex)); return [L, Math.hypot(a, b), ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360]; }

/* A LUT is an array of N [r,g,b] entries for t in [0,1]. */
function lutFromStops(stops, n = 256) {
  // stops: [[t, L, C, h], ...] interpolated in OKLCH (hue taken from the stop with more chroma)
  const out = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    let k = 1; while (k < stops.length - 1 && t > stops[k][0]) k++;
    const [t0, L0, C0, h0] = stops[k - 1], [t1, L1, C1, h1] = stops[k];
    const u = Math.max(0, Math.min(1, (t - t0) / (t1 - t0)));
    let dh = h1 - h0; if (dh > 180) dh -= 360; if (dh < -180) dh += 360;
    const h = C0 < 0.02 ? h1 : C1 < 0.02 ? h0 : h0 + dh * u;
    out.push(oklch(L0 + (L1 - L0) * u, C0 + (C1 - C0) * u, h));
  }
  return out;
}

/* Fixed colour scales, one per view, identical across frames and regions.
   Light and dark are stepped separately from the same hues (the dark set is selected, not inverted). */
export function makeScales(dark) {
  const mid = dark ? lchOf("#383835") : lchOf("#f0efec");
  const BLUE = 255, RED = 27;
  // symmetric stop positions on each arm (equal steps per arm), neutral grey at ×1
  const divStops = dark
    ? [[0, 0.86, 0.11, BLUE], [0.15, 0.72, 0.13, BLUE], [0.3, 0.58, 0.13, BLUE], [0.44, 0.44, 0.08, BLUE], [0.5, mid[0], 0.004, 90],
       [0.56, 0.45, 0.1, RED], [0.7, 0.6, 0.16, RED + 4], [0.85, 0.73, 0.16, RED + 12], [1, 0.87, 0.11, 45]]
    : [[0, 0.34, 0.12, BLUE], [0.15, 0.5, 0.14, BLUE], [0.3, 0.66, 0.12, BLUE], [0.44, 0.84, 0.06, BLUE], [0.5, mid[0], 0.004, 90],
       [0.56, 0.85, 0.07, RED + 12], [0.7, 0.68, 0.15, RED + 6], [0.85, 0.52, 0.17, RED], [1, 0.34, 0.12, RED - 8]];
  // emergence: early (t=0) is the strongest
  const emStops = dark
    ? [[0, 0.88, 0.14, 75], [0.5, 0.66, 0.15, 50], [1, 0.42, 0.09, 40]]
    : [[0, 0.34, 0.1, 40], [0.5, 0.6, 0.15, 50], [1, 0.9, 0.07, 80]];
  const novStops = dark
    ? [[0, 0.3, 0.02, 300], [0.4, 0.5, 0.12, 300], [1, 0.84, 0.1, 305]]
    : [[0, 0.95, 0.015, 300], [0.4, 0.72, 0.1, 300], [1, 0.36, 0.14, 300]];
  const heatStops = dark
    ? [[0, 0.24, 0.02, 30], [0.35, 0.42, 0.13, 25], [0.65, 0.66, 0.18, 45], [1, 0.95, 0.12, 95]]
    : [[0, 0.97, 0.025, 90], [0.35, 0.83, 0.12, 75], [0.65, 0.62, 0.18, 40], [1, 0.32, 0.12, 20]];
  return {
    ratio: lutFromStops(divStops),
    year: lutFromStops(emStops),
    share: lutFromStops(novStops),
    heat: lutFromStops(heatStops),
    nodata: dark ? [74, 73, 69] : [196, 194, 187],
    land: dark ? [33, 33, 31] : [236, 234, 228],
    ink: dark ? [240, 239, 236] : [11, 11, 11],
    surface: dark ? [26, 26, 25] : [252, 252, 251],
  };
}

/* Scale domains: display choices (not results), fixed per view so colours compare across frames and regions. */
export const DOMAIN = {
  ratioLog2: 2, // ×1/4 … ×4, symmetric on a log scale, centred on ×1
  yearLo: 2020, yearHi: 2090,
  shareHi: 0.6,
};
export function ratioT(v) { return v == null ? null : Math.max(0, Math.min(1, 0.5 + Math.log2(v) / (2 * DOMAIN.ratioLog2))); }
export function yearT(v) { return v == null ? null : Math.max(0, Math.min(1, (v - DOMAIN.yearLo) / (DOMAIN.yearHi - DOMAIN.yearLo))); }
export function shareT(v) { return v == null ? null : Math.max(0, Math.min(1, v / DOMAIN.shareHi)); }
export const lutAt = (lut, t) => lut[Math.round(t * (lut.length - 1))];

/* Paint a LUT into a <canvas> legend bar. */
export function paintLegendBar(canvas, lut) {
  const w = 256; canvas.width = w; canvas.height = 1;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(w, 1);
  for (let i = 0; i < w; i++) { const c = lut[Math.round((i / (w - 1)) * (lut.length - 1))]; img.data.set([c[0], c[1], c[2], 255], i * 4); }
  ctx.putImageData(img, 0, 0);
}

/* ------------------------------------------------------------------ formatting */
export const fmtX = (r, d = 2) => (r == null ? "n/a" : `×${r.toFixed(d)}`);
export const fmtPct = (s) => (s == null ? "n/a" : `${Math.round(100 * s)} %`);
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const monthName = (m) => MON[m - 1];
export function monthRuns(months) {
  const s = [...months].sort((a, b) => a - b), runs = [];
  for (const m of s) { const r = runs[runs.length - 1]; if (r && m === r[1] + 1) r[1] = m; else runs.push([m, m]); }
  return runs.map(([a, b]) => (a === b ? MON[a - 1] : `${MON[a - 1]}–${MON[b - 1]}`)).join(", ");
}
export function fmtDate(iso, opts = { day: "numeric", month: "short", year: "numeric" }) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
}
export const fmtLatLon = (la, lo) => `${Math.abs(la).toFixed(2)}° ${la >= 0 ? "N" : "S"}, ${Math.abs(lo).toFixed(2)}° ${lo >= 0 ? "E" : "W"}`;
export function esc(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
/* Data notes may carry <b>…</b>; keep only that tag. */
export function safeRich(s) { return esc(s).replace(/&lt;b&gt;(.*?)&lt;\/b&gt;/g, "<b>$1</b>"); }

export const REGION_NAME = { california: "California", southeast: "Southeast" };

/* ------------------------------------------------------------------ easing / tweening */
export const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

/* ------------------------------------------------------------------ grid map on canvas
   Equirectangular projection scaled by cos(mid-latitude). The 0.25° cells form a regular grid,
   so the whole field is one W×H image drawn with crisp (nearest-neighbour) scaling. */
export class GridMap {
  constructor(canvas, { pad = 18, padTop = null } = {}) {
    this.canvas = canvas; this.ctx = canvas.getContext("2d"); this.pad = pad; this.padTop = padTop == null ? pad : padTop;
    this.off = document.createElement("canvas"); this.offCtx = this.off.getContext("2d");
    this.states = null; this.overlay = null;
  }
  setCells(cells, step = 0.25) {
    const { lat, lon } = cells;
    this.n = lat.length; this.lat = lat; this.lon = lon; this.step = step;
    this.lonMin = Math.min(...lon); this.lonMax = Math.max(...lon);
    this.latMin = Math.min(...lat); this.latMax = Math.max(...lat);
    this.W = Math.round((this.lonMax - this.lonMin) / step) + 1;
    this.H = Math.round((this.latMax - this.latMin) / step) + 1;
    this.gi = new Int32Array(this.n); this.lookup = new Int32Array(this.W * this.H).fill(-1);
    for (let i = 0; i < this.n; i++) {
      const x = Math.round((lon[i] - this.lonMin) / step), y = Math.round((this.latMax - lat[i]) / step);
      this.gi[i] = y * this.W + x; this.lookup[y * this.W + x] = i;
    }
    this.off.width = this.W; this.off.height = this.H;
    this.img = this.offCtx.createImageData(this.W, this.H); this.clipPath = null;
    this.cosPhi = Math.cos((((this.latMin + this.latMax) / 2) * Math.PI) / 180);
    this.resize();
  }
  /* aspect (height / width) of the cell field */
  aspect() { return ((this.H) * this.step) / ((this.W) * this.step * this.cosPhi); }
  resize() {
    const r = this.canvas.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.cw = Math.max(50, r.width); this.ch = Math.max(50, r.height); this.dpr = dpr;
    this.canvas.width = Math.round(this.cw * dpr); this.canvas.height = Math.round(this.ch * dpr);
    if (!this.n) return;
    const gw = this.W * this.step * this.cosPhi, gh = this.H * this.step; // degrees (scaled)
    const p = this.pad, pt = this.padTop;
    this.k = Math.min((this.cw - 2 * p) / gw, (this.ch - p - pt) / gh);
    this.ox = (this.cw - gw * this.k) / 2; this.oy = pt + (this.ch - p - pt - gh * this.k) / 2;
    this.cellPx = this.step * this.k * this.cosPhi;
  }
  /* geographic -> CSS px */
  px(lon, lat) {
    return [this.ox + (lon - (this.lonMin - this.step / 2)) * this.cosPhi * this.k, this.oy + ((this.latMax + this.step / 2) - lat) * this.k];
  }
  /* CSS px -> cell index or -1 */
  hit(x, y) {
    const lon = (x - this.ox) / (this.cosPhi * this.k) + (this.lonMin - this.step / 2);
    const lat = (this.latMax + this.step / 2) - (y - this.oy) / this.k;
    const gx = Math.floor((lon - (this.lonMin - this.step / 2)) / this.step), gy = Math.floor(((this.latMax + this.step / 2) - lat) / this.step);
    if (gx < 0 || gy < 0 || gx >= this.W || gy >= this.H) return -1;
    return this.lookup[gy * this.W + gx];
  }
  /* colours: Uint8ClampedArray(n*3) */
  setColors(rgb) {
    const d = this.img.data; d.fill(0);
    for (let i = 0; i < this.n; i++) { const o = this.gi[i] * 4; d[o] = rgb[3 * i]; d[o + 1] = rgb[3 * i + 1]; d[o + 2] = rgb[3 * i + 2]; d[o + 3] = 255; }
    this.offCtx.putImageData(this.img, 0, 0);
  }
  drawStatesPath(ctx) {
    if (!this.states) return;
    ctx.beginPath();
    const ring = (r) => r.forEach(([lo, la], j) => { const [x, y] = this.px(lo, la); j ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    for (const f of this.states.features) {
      const g = f.geometry; if (!g) continue;
      const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
      polys.forEach((p) => p.forEach(ring));
    }
  }
  draw({ scales, dots = null, selected = -1, hover = -1, gridLines = true, after = null }) {
    const ctx = this.ctx, dpr = this.dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, this.cw, this.ch);
    // the cell field
    ctx.imageSmoothingEnabled = false;
    const [x0, y0] = this.px(this.lonMin - this.step / 2, this.latMax + this.step / 2);
    ctx.drawImage(this.off, x0, y0, this.W * this.cellPx, this.H * this.step * this.k);
    // hairline cell gaps when the cells are large enough to read as tiles
    if (gridLines && this.cellPx >= 7) {
      const ck = `${this.k}|${this.ox}|${this.oy}`;
      if (!this.clipPath || this.clipK !== ck) {
        const cp = new Path2D(), hgt = this.step * this.k;
        for (let i = 0; i < this.n; i++) { const [x, y] = this.px(this.lon[i] - this.step / 2, this.lat[i] + this.step / 2); cp.rect(x, y, this.cellPx, hgt); }
        this.clipPath = cp; this.clipK = ck;
      }
      ctx.save(); ctx.clip(this.clipPath);
      ctx.strokeStyle = rgbStr(scales.surface); ctx.globalAlpha = 0.55; ctx.lineWidth = 0.6;
      ctx.beginPath();
      for (let gx = 0; gx <= this.W; gx++) { const x = x0 + gx * this.cellPx; ctx.moveTo(x, y0); ctx.lineTo(x, y0 + this.H * this.step * this.k); }
      for (let gy = 0; gy <= this.H; gy++) { const y = y0 + gy * this.step * this.k; ctx.moveTo(x0, y); ctx.lineTo(x0 + this.W * this.cellPx, y); }
      ctx.stroke(); ctx.restore(); ctx.globalAlpha = 1;
    }
    // agreement dots
    if (dots) {
      const r = Math.max(0.9, Math.min(2.6, this.cellPx * 0.17));
      ctx.fillStyle = rgbStr(scales.ink); ctx.globalAlpha = 0.78;
      ctx.beginPath();
      for (let i = 0; i < this.n; i++) if (dots[i]) { const [x, y] = this.px(this.lon[i], this.lat[i]); ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, 2 * Math.PI); }
      ctx.fill(); ctx.globalAlpha = 1;
    }
    // state outlines
    this.drawStatesPath(ctx);
    ctx.strokeStyle = rgbStr(scales.ink); ctx.globalAlpha = 0.45; ctx.lineWidth = 0.8; ctx.lineJoin = "round"; ctx.stroke(); ctx.globalAlpha = 1;
    // hover / selection
    const box = (i, w, col) => {
      if (i < 0) return;
      const [x, y] = this.px(this.lon[i] - this.step / 2, this.lat[i] + this.step / 2);
      const s = this.cellPx, hgt = this.step * this.k;
      ctx.lineWidth = w + 2; ctx.strokeStyle = rgbStr(scales.surface); ctx.strokeRect(x - 1, y - 1, s + 2, hgt + 2);
      ctx.lineWidth = w; ctx.strokeStyle = col; ctx.strokeRect(x - 1, y - 1, s + 2, hgt + 2);
    };
    box(hover, 1.25, rgbStr(scales.ink));
    box(selected, 2.25, rgbStr(scales.ink));
    if (after) after(ctx, this);
  }
}

/* Tween helper for colour arrays. */
export function tweenColors(from, to, ms, onFrame, onDone) {
  if (ms <= 0 || !from) { onFrame(to); onDone && onDone(); return () => {}; }
  const out = new Uint8ClampedArray(to.length);
  const t0 = performance.now(); let raf, stopped = false;
  const step = (now) => {
    if (stopped) return;
    const u = easeInOut(Math.min(1, (now - t0) / ms));
    for (let i = 0; i < to.length; i++) out[i] = from[i] + (to[i] - from[i]) * u;
    onFrame(out);
    if (u < 1) raf = requestAnimationFrame(step); else onDone && onDone();
  };
  raf = requestAnimationFrame(step);
  return () => { stopped = true; cancelAnimationFrame(raf); };
}

export async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

/* Reveal-on-scroll for .reveal elements (no-op under reduced motion). */
export function initReveal() {
  const els = $$(".reveal");
  if (reducedMotion() || !("IntersectionObserver" in window)) { els.forEach((e) => e.classList.add("in")); return; }
  const io = new IntersectionObserver((ents) => ents.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  els.forEach((e) => io.observe(e));
}

/* Mobile menu + theme toggle + reveal: common page chrome. */
export function initChrome() {
  initTheme();
  const btn = $("#menu-btn"), nav = $("#nav");
  if (btn && nav) btn.addEventListener("click", () => { const o = nav.classList.toggle("open"); btn.setAttribute("aria-expanded", String(o)); });
  initReveal();
}
