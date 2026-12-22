/* Replays: daily modelled risk on observed weather + real large fires, animated from data. */
import {
  $, h, s, SCALES, lut, theme, reduced, darkMQ, animateOK, gsapOK, fmtInt, getJSON,
  rampLegend, GridMap, cssVar, failed,
} from "./core.js";

const DATA = "../data/";
const REGIONS = ["california", "southeast"];
const REGION_NAME = { california: "California", southeast: "Southeast" };
const RATE = 12;          // days per second of playback
const LIFE = 12;          // a fire marker fades out over this many days after discovery
const HOLD = 3;           // ...after staying fully visible for this many days

const seasons = [];
const bundles = {};
let cur = null, tween = null, playing = false;
const proxy = { day: 0 };

const dateFmt = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const monthFmt = new Intl.DateTimeFormat("en-US", { month: "short", timeZone: "UTC" });
const asDate = (iso) => new Date(`${iso}T00:00:00Z`);

function decode(b64) {
  const bin = atob(b64), out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/* byte -> colour, through the shared (fixed, cross-region) log10 domain */
const byteLUT = new Map();
function colorsForBytes(scale) {
  const key = `${scale.log10_lo}|${scale.log10_hi}|${theme()}`;
  if (!byteLUT.has(key)) {
    const L = lut("risk"), arr = new Array(256);
    for (let b = 0; b < 255; b++) {
      const l10 = scale.log10_lo + (b / 254) * (scale.log10_hi - scale.log10_lo);
      arr[b] = L[Math.round(SCALES.risk.t(l10) * 255)];
    }
    arr[255] = null; // missing
    byteLUT.set(key, arr);
  }
  return byteLUT.get(key);
}

const titleOf = (x) => `${REGION_NAME[x.region]} ${x.s.year}: ${x.s.role === "showcase" ? "Busiest season (most large-fire starts)" : "Season the model got most wrong"}`;
const captionOf = (x) => `Fire season: model expected ${fmtInt(x.s.model_expected_starts)} large-fire starts; ${fmtInt(x.s.observed_starts)} observed. Model ranked it ${x.s.model_rank} of 10 years, reality ${x.s.observed_rank} of 10.`;

function radius(acres) {
  const k = cur && cur.map ? Math.max(0.6, Math.min(1, cur.map.w / 760)) : 1;
  return (2.5 + 22 * Math.sqrt(acres / 600000)) * k;
}

function render() {
  if (!cur || !cur.map) return;
  const x = cur, m = x.map, S = x.s, n = S.cells.lat.length, N = S.dates.length;
  const day = Math.max(0, Math.min(N - 1, proxy.day)), di = Math.floor(day + 1e-6);
  const cols = colorsForBytes(S.scale), off = di * n, colors = new Array(n);
  for (let i = 0; i < n; i++) colors[i] = cols[x.bytes[off + i]];
  m.clear(cssVar("--surface"));
  m.cells(colors);
  m.outlines(theme() === "dark" ? "rgba(230,235,238,0.5)" : "rgba(23,32,39,0.5)", 0.9);
  // fires: appear on discovery day, sized by final acres, then fade
  const c = m.ctx; c.setTransform(m.dpr, 0, 0, m.dpr, 0, 0);
  const dark = theme() === "dark";
  const still = reduced();
  let count = 0;
  for (const f of x.fires) {
    if (f.day > day) break;
    count++;
    const age = day - f.day;
    if (age >= LIFE) continue;
    const a = age <= HOLD ? 1 : 1 - (age - HOLD) / (LIFE - HOLD);
    const pop = still || age > 0.6 ? 1 : 1 + 0.35 * (1 - age / 0.6); // starts slightly large, settles (never from scale 0)
    const [px, py] = m.px(f.lon, f.lat), r = radius(f.acres) * pop;
    c.globalAlpha = a;
    c.beginPath(); c.arc(px, py, r, 0, Math.PI * 2);
    c.fillStyle = dark ? "rgba(255,255,255,0.16)" : "rgba(255,255,255,0.4)"; c.fill();
    c.lineWidth = 3.4; c.strokeStyle = dark ? "rgba(20,25,29,0.85)" : "rgba(255,255,255,0.85)"; c.stroke(); // halo keeps the ring legible on any risk colour
    c.lineWidth = age < 1 ? 2 : 1.4; c.strokeStyle = dark ? "#ffffff" : "#172027"; c.stroke();
  }
  c.globalAlpha = 1;
  const iso = S.dates[di];
  $("#rp-date").textContent = dateFmt.format(asDate(iso));
  $("#rp-count").textContent = `${fmtInt(count)} large ${count === 1 ? "fire" : "fires"} discovered so far`;
  const sc = $("#rp-scrub");
  if (+sc.value !== di) sc.value = String(di);
  sc.setAttribute("aria-valuetext", `${dateFmt.format(asDate(iso))}, ${count} large fires so far`);
  $("#rp-desc").textContent = `Map of the model's daily risk score for ${titleOf(x)}. ${dateFmt.format(asDate(iso))}: ${count} large fires discovered so far.`;
}

function setPlaying(p) {
  playing = p;
  $("#rp-play").setAttribute("aria-label", p ? "Pause season" : "Play season");
  $("#rp-icon").innerHTML = p ? '<path d="M5 3.5h3.5v13H5zM11.5 3.5H15v13h-3.5z" fill="currentColor"/>' : '<path d="M5 3.5v13l11-6.5z" fill="currentColor"/>';
}
function buildTween() {
  if (tween) tween.kill();
  const N = cur.s.dates.length;
  tween = gsapOK() ? gsap.to(proxy, { day: N - 1, duration: (N - 1) / RATE, ease: "none", paused: true, onUpdate: render, onComplete: () => setPlaying(false) }) : null;
}
function play() {
  const N = cur.s.dates.length;
  if (!tween) return;
  if (proxy.day >= N - 1.001) proxy.day = 0;
  // GSAP re-records the start each time: rebuild from the current day so the rate stays constant.
  tween.kill();
  tween = gsap.to(proxy, { day: N - 1, duration: (N - 1 - proxy.day) / RATE, ease: "none", onUpdate: render, onComplete: () => setPlaying(false) });
  setPlaying(true);
}
function pause() { if (tween) tween.pause(); setPlaying(false); $("#rp-live").textContent = $("#rp-scrub").getAttribute("aria-valuetext") || ""; }
function seek(d) {
  if (tween) tween.pause();
  setPlaying(false);
  proxy.day = Math.max(0, Math.min(cur.s.dates.length - 1, d));
  render();
}

function ticks() {
  const D = cur.s.dates, wrap = $("#rp-ticks");
  wrap.replaceChildren();
  D.forEach((iso, i) => {
    if (iso.endsWith("-01")) wrap.append(h("span", { style: `left:calc(8px + (100% - 16px) * ${i / (D.length - 1)})` }, monthFmt.format(asDate(iso))));
  });
}

function sizeKey() {
  const sizes = [100, 10000, 100000], W = 280, H = 62, base = 40;
  const g = s("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, "aria-hidden": "true" });
  let x = 10;
  sizes.forEach((a) => {
    const r = radius(a); x += Math.max(r, 24);
    g.append(s("circle", { cx: x, cy: base - r, r, fill: "none", stroke: cssVar("--ink"), "stroke-width": "1.4" }));
    g.append(s("text", { x, y: H - 4, "text-anchor": "middle", text: `${fmtInt(a)} acres` }));
    x += Math.max(r, 24) + 36;
  });
  return h("div", { class: "size-key" }, g);
}

function legend() {
  const ticksR = [-5, -4, -3, -2].map((p) => [p, `10${String(p).replace("-", "⁻").replace(/\d/g, (dd) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[dd])}`]);
  const ramp = rampLegend("risk", ticksR);
  $("#rp-legend").replaceChildren(
    h("p", { class: "legend-title" }, "Model’s raw daily score (log scale)"),
    ramp,
    h("p", { class: "note flagged" }, "Colours are the model’s raw daily score on a log scale (compare places and days, not absolute chances). It is a score, not a probability."),
    h("p", { class: "legend-title" }, "Real fires"),
    sizeKey(),
    h("p", { class: "note" }, "Circles: fires ≥ 100 acres on their discovery day, sized by final acres."));
}

function sizeMap() {
  if (!cur) return;
  const wrap = $("#rp-wrap"), w = wrap.clientWidth;
  if (!cur.map) cur.map = new GridMap($("#rp-map"), cur.s.cells, bundles[cur.region].st);
  const desktop = innerWidth >= 1024;
  const maxH = desktop ? Math.max(360, Math.min(720, innerHeight - 400)) : Math.round(innerHeight * 0.6);
  const hgt = Math.max(220, Math.min(maxH, Math.round(w * cur.map.aspect() + 24)));
  wrap.style.height = `${hgt}px`;
  cur.map.layout(w, hgt, 12);
  render();
}

function choose(id, { animate = true } = {}) {
  const next = seasons.find((x) => x.id === id) || seasons[0];
  if (tween) tween.kill();
  tween = null;
  setPlaying(false);
  cur = next;
  proxy.day = 0;
  const sc = $("#rp-scrub");
  sc.max = String(cur.s.dates.length - 1); sc.value = "0";
  $("#season-title").textContent = titleOf(cur);
  $("#season-caption").textContent = captionOf(cur);
  // Dates may skip months outside the fire season (Southeast): say where, from the data.
  const gaps = [];
  cur.s.dates.forEach((iso, i) => { if (i && (asDate(iso) - asDate(cur.s.dates[i - 1])) > 864e5) gaps.push([cur.s.dates[i - 1], iso]); });
  const gapEl = $("#season-gap");
  gapEl.hidden = !gaps.length;
  gapEl.textContent = gaps.length ? `Fire-season months only: the replay jumps from ${gaps.map(([a, b]) => `${dateFmt.format(asDate(a))} to ${dateFmt.format(asDate(b))}`).join(" and ")}.` : "";
  const radio = document.getElementById(`s-${cur.id}`); if (radio) radio.checked = true;
  sizeMap();
  ticks();
  buildTween();
  legend();
  if (animate && gsapOK() && animateOK()) gsap.fromTo("#rp-map", { autoAlpha: 0.15, filter: "blur(2px)" }, { autoAlpha: 1, filter: "blur(0px)", duration: 0.26, ease: "power2.out", clearProps: "filter,visibility,opacity" });
}

export async function initReplay() {
  if (seasons.length) return;   // already set up
  const wrap = $("#rp-wrap");
  try {
    const got = await Promise.all(REGIONS.map((r) => Promise.all([getJSON(`${DATA}replay_${r}.json`), getJSON(`${DATA}states_${r}.geojson`)])));
    got.forEach(([rp, st], k) => {
      const region = REGIONS[k];
      bundles[region] = { st };
      for (const S of rp.seasons) {
        const fires = [...S.fires].sort((a, b) => a.day - b.day);
        seasons.push({ id: `${region}-${S.year}`, region, s: S, bytes: decode(S.risk_b64), fires, map: null });
      }
    });
  } catch (e) { failed(wrap, e); return; }
  // One fixed colour domain across both regions (honesty rule: fixed per view across regions).
  SCALES.risk.lo = Math.min(...seasons.map((x) => x.s.scale.log10_lo));
  SCALES.risk.hi = Math.max(...seasons.map((x) => x.s.scale.log10_hi));
  // GridMap per season shares the region's cells; reuse one per region+cells length
  const fs = $("#seasons");
  for (const x of seasons) {
    fs.append(h("input", { type: "radio", name: "season", id: `s-${x.id}`, value: x.id }),
      h("label", { for: `s-${x.id}` }, h("span", { class: "s-year" }, `${REGION_NAME[x.region]} ${x.s.year}`),
        h("span", { class: "s-role" }, x.s.role === "showcase" ? "Busiest season (most large-fire starts)" : "Season the model got most wrong")));
  }
  fs.addEventListener("change", (e) => choose(e.target.value));
  $("#rp-play").addEventListener("click", () => (playing ? pause() : play()));
  $("#rp-scrub").addEventListener("input", (e) => seek(+e.target.value));
  $("#rp-prev").addEventListener("click", () => seek(Math.floor(proxy.day + 1e-6) - 1));
  $("#rp-next").addEventListener("click", () => seek(Math.floor(proxy.day + 1e-6) + 1));
  const want = new URLSearchParams(location.search).get("season");
  const first = seasons.find((x) => x.region === "california" && x.s.role === "showcase") || seasons[0];
  choose(seasons.some((x) => x.id === want) ? want : first.id, { animate: false });
  let lastW = 0;
  new ResizeObserver(() => { const w = $("#rp-wrap").clientWidth; if (w !== lastW) { lastW = w; sizeMap(); legend(); } }).observe($("#rp-wrap").parentElement);
  const retheme = () => { byteLUT.clear(); render(); legend(); };
  darkMQ.addEventListener("change", retheme);
  new MutationObserver(retheme).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  document.addEventListener("visibilitychange", () => { if (document.hidden && playing) pause(); });
}

