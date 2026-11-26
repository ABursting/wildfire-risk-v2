/* Replays: daily modelled risk on observed weather, animated from ../data/replay_<region>.json, with real fires. */
import { $, $$, initChrome, onThemeChange, isDark, makeScales, paintLegendBar, lutAt, GridMap, getJSON, reducedMotion, fmtDate, monthRuns, esc, REGION_NAME } from "./core.js";

initChrome();

const REGIONS = ["california", "southeast"];
let scales = makeScales(isDark());
const frame = $("#map-frame"), canvas = $("#map");
const gm = new GridMap(canvas, { pad: 16, padTop: 70 });
let R = {}, seasons = [], cur = null, lo = 0, hi = 1;
let t = 0, playing = false, speed = 1, lastTs = 0, raf = 0, shownDay = -1;
const FADE = 14;           // days a fire stays on the map after discovery
const BASE_DPS = 6;        // days per second at 1×

/* ------------------------------------------------------------------ data */
function decode(b64) { const s = atob(b64), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return a; }
function titleOf(region, s) {
  return `${REGION_NAME[region]} ${s.year}: ${s.role === "showcase" ? "Busiest season (most large-fire starts)" : "Season the model got most wrong"}`;
}
function captionOf(s) {
  return `Fire season: model expected ${Math.round(s.model_expected_starts)} large-fire starts; ${s.observed_starts} observed. Model ranked it ${s.model_rank} of 10 years, reality ${s.observed_rank} of 10.`;
}
/* byte -> colour, on one log10 scale shared by every season and region */
function byteLut(scale) {
  const out = [];
  for (let b = 0; b < 256; b++) {
    if (b === scale.missing) { out.push(scales.nodata); continue; }
    const l10 = scale.log10_lo + (b / 254) * (scale.log10_hi - scale.log10_lo);
    out.push(lutAt(scales.heat, Math.max(0, Math.min(1, (l10 - lo) / (hi - lo)))));
  }
  return out;
}

/* ------------------------------------------------------------------ rendering */
const fireScale = () => Math.max(0.75, Math.min(1.4, gm.cellPx / 10));
const fireR = (acres) => (2.2 + 2.7 * Math.log10(Math.max(100, acres) / 100)) * fireScale();

function paintDay(day) {
  const s = cur, n = s.n, base = day * n, rgb = s.rgb;
  for (let i = 0; i < n; i++) { const c = s.lut[s.risk[base + i]]; rgb[3 * i] = c[0]; rgb[3 * i + 1] = c[1]; rgb[3 * i + 2] = c[2]; }
  gm.setColors(rgb);
  shownDay = day;
}
function drawFires(ctx) {
  const s = cur, rm = reducedMotion();
  const ink = `rgb(${scales.ink})`, surf = `rgb(${scales.surface})`;
  for (const f of s.fires) {
    const age = t - f.day;
    if (age < 0 || age > FADE) continue;
    const a = 1 - age / FADE;
    const [x, y] = gm.px(f.lon, f.lat);
    const pop = rm ? 1 : Math.min(1, age / 0.35);
    const r = fireR(f.acres) * (0.4 + 0.6 * pop);
    // fresh-discovery pulse
    if (!rm && age < 1.6) {
      ctx.beginPath(); ctx.arc(x, y, r + 4 + age * 9, 0, 2 * Math.PI);
      ctx.strokeStyle = ink; ctx.globalAlpha = 0.5 * (1 - age / 1.6); ctx.lineWidth = 1.5; ctx.stroke();
    }
    ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI);
    ctx.globalAlpha = 0.9 * a; ctx.lineWidth = 3.5; ctx.strokeStyle = surf; ctx.stroke();
    ctx.globalAlpha = 0.2 * a; ctx.fillStyle = ink; ctx.fill();
    ctx.globalAlpha = a; ctx.lineWidth = 1.6; ctx.strokeStyle = ink; ctx.stroke();
  }
  ctx.globalAlpha = 1;
}
function render() {
  const day = Math.min(cur.dates.length - 1, Math.floor(t));
  if (day !== shownDay) { paintDay(day); updateReadouts(day); }
  gm.draw({ scales, gridLines: true, after: drawFires });
  drawHist(day);
}

/* ------------------------------------------------------------------ readouts */
function updateReadouts(day) {
  const s = cur;
  $("#date-big").textContent = fmtDate(s.dates[day], { day: "numeric", month: "short" });
  $("#date-tiny").textContent = `${s.year} · day ${day + 1} of ${s.dates.length}`;
  $("#scrub").value = day;
  $("#scrub").setAttribute("aria-valuetext", `${fmtDate(s.dates[day])}, day ${day + 1} of ${s.dates.length}`);
  const sofar = s.cum[day], today = s.perDay[day];
  $("#counter").innerHTML = `<span>Large fires discovered so far: <b>${sofar}</b> of ${s.fires.length}</span><span>On this day: <b>${today}</b></span>`;
}
function drawHist(day) {
  const c = $("#hist"), r = c.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
  if (c.width !== Math.round(r.width * dpr)) { c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr); }
  const ctx = c.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, r.width, r.height);
  const s = cur, N = s.dates.length, pad = 9, w = r.width - 2 * pad, h = r.height - 4;
  const mx = Math.max(1, ...s.perDay), x = (k) => pad + (w * k) / (N - 1);
  const css = getComputedStyle(document.documentElement);
  const ember = css.getPropertyValue("--ember").trim(), axis = css.getPropertyValue("--axis").trim(), muted = css.getPropertyValue("--muted").trim();
  const bw = Math.max(1, w / N - 0.6);
  for (let k = 0; k < N; k++) {
    if (!s.perDay[k]) continue;
    const bh = Math.max(1.5, (h - 10) * s.perDay[k] / mx);
    ctx.fillStyle = k <= day ? ember : axis;
    ctx.fillRect(x(k) - bw / 2, h - bh, bw, bh);
  }
  ctx.fillStyle = axis; ctx.fillRect(pad, h, w, 1);
  // breaks in the date sequence (months outside the fire season)
  ctx.font = "10px system-ui, sans-serif"; ctx.textAlign = "center";
  for (const g of s.gaps) {
    const gx = (x(g.k - 1) + x(g.k)) / 2;
    ctx.fillStyle = css.getPropertyValue("--surface").trim(); ctx.fillRect(gx - 3, 0, 6, h + 1);
    ctx.strokeStyle = muted; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(gx - 3, h + 3); ctx.lineTo(gx - 1, h - 5); ctx.moveTo(gx + 1, h + 3); ctx.lineTo(gx + 3, h - 5); ctx.stroke();
    ctx.fillStyle = muted; ctx.fillText(g.label, gx, 9);
  }
}

/* ------------------------------------------------------------------ playback */
function loop(ts) {
  if (!playing) return;
  const dt = lastTs ? (ts - lastTs) / 1000 : 0; lastTs = ts;
  t += dt * BASE_DPS * speed;
  if (t >= cur.dates.length - 1 + 0.999) { t = cur.dates.length - 1 + 0.999; render(); pause(); return; }
  render();
  raf = requestAnimationFrame(loop);
}
function play() {
  if (playing) return;
  if (t >= cur.dates.length - 1) { t = 0; shownDay = -1; }
  playing = true; lastTs = 0;
  $("#play").setAttribute("aria-pressed", "true"); $("#play").setAttribute("aria-label", "Pause replay");
  raf = requestAnimationFrame(loop);
}
function pause() {
  playing = false; cancelAnimationFrame(raf);
  $("#play").setAttribute("aria-pressed", "false"); $("#play").setAttribute("aria-label", "Play replay");
}
$("#play").addEventListener("click", () => (playing ? pause() : play()));
$("#scrub").addEventListener("input", (e) => { pause(); t = +e.target.value + 0.5; render(); });
$("#speed").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  speed = +b.dataset.v; $$("#speed button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
});

/* ------------------------------------------------------------------ season selection */
function select(idx, { autoplay = false } = {}) {
  pause();
  const s = seasons[idx]; cur = s;
  $$("#tabs .season-tab").forEach((b, k) => { b.setAttribute("aria-selected", String(k === idx)); b.tabIndex = k === idx ? 0 : -1; });
  gm.setCells(s.cells); gm.states = R[s.region].states; sizeFrame();
  t = 0; shownDay = -1;
  $("#scrub").max = s.dates.length - 1;
  $("#map-title").textContent = `${REGION_NAME[s.region]} ${s.year} · fire-season months ${monthRuns(R[s.region].fire_season_months)}`;
  canvas.setAttribute("aria-label", `Replay map of ${REGION_NAME[s.region]}, ${s.year}: daily modelled risk with real large fires appearing on their discovery day. ${captionOf(s)}`);
  $("#season-title").textContent = s.title;
  $("#season-caption").textContent = captionOf(s);
  $("#model-note").textContent = `Fire model: ${R[s.region].fire_model}.`;
  seasonStats(s);
  sizeLegend();
  if (!reducedMotion()) { frame.classList.remove("fade-swap"); void frame.offsetWidth; frame.classList.add("fade-swap"); }
  render();
  if (autoplay && !reducedMotion()) setTimeout(play, 500);
}
function seasonStats(s) {
  const mx = Math.max(s.model_expected_starts, s.observed_starts);
  const bar = (v, lab, col) => `<div style="display:grid;grid-template-columns:78px 1fr 44px;gap:8px;align-items:center;font-size:13px;margin:4px 0">
    <span style="color:var(--ink-2)">${lab}</span>
    <span style="height:10px;border-radius:0 4px 4px 0;background:${col};width:${(100 * v / mx).toFixed(1)}%"></span>
    <b style="text-align:right">${Math.round(v)}</b></div>`;
  const rank = (k, col, lab) => `<span title="${lab}: ${k} of 10" style="position:absolute;left:${((k - 1) / 9) * 100}%;top:${lab === "Model" ? 0 : 14}px;transform:translateX(-50%);width:12px;height:12px;border-radius:50%;background:${col};border:2px solid var(--surface)"></span>`;
  $("#season-stats").innerHTML = `
    <div class="eyebrow" style="margin:0 0 4px">Large-fire starts, fire season</div>
    ${bar(s.model_expected_starts, "Model expected", "var(--s-base)")}${bar(s.observed_starts, "Observed", "var(--ember)")}
    <div class="eyebrow" style="margin:14px 0 6px">Rank among 10 unseen years (1 = busiest)</div>
    <div style="position:relative;height:28px;margin:0 8px">
      <span style="position:absolute;left:0;right:0;top:12px;height:2px;background:var(--line)"></span>
      ${rank(s.model_rank, "var(--s-base)", "Model")}${rank(s.observed_rank, "var(--ember)", "Reality")}
    </div>
    <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin:2px 0 6px"><span>1</span><span>10</span></div>
    <div class="legend-inline" style="margin:0"><span class="lkey"><i class="box" style="background:var(--s-base)"></i>Model: rank ${s.model_rank}</span><span class="lkey"><i class="box" style="background:var(--ember)"></i>Reality: rank ${s.observed_rank}</span></div>`;
}
function legend() {
  const el = $("#legend");
  const e0 = Math.ceil(lo), e1 = Math.floor(hi), ticks = [];
  for (let e = e0; e <= e1; e++) ticks.push([(e - lo) / (hi - lo), `10<sup>${e}</sup>`]);
  el.innerHTML = `<div class="lt">Modelled daily score (raw, log scale)</div><div class="scale" style="width:100%"><canvas class="bar" aria-hidden="true"></canvas>
    <div class="lticks">${ticks.map(([p, s]) => `<span style="left:${(p * 100).toFixed(1)}%">${s}</span>`).join("")}</div></div>
    <div class="keys"><span>lower</span><span style="margin-left:auto">higher</span></div>`;
  // ticks are interior, so keep them centred
  $$(".lticks span", el).forEach((s) => { s.style.transform = "translateX(-50%)"; });
  paintLegendBar($("canvas.bar", el), scales.heat);
}
function sizeLegend() {
  $("#size-legend").innerHTML = [100, 1000, 10000, 100000].map((a) => { const d = 2 * fireR(a); return `<span><i style="width:${d}px;height:${d}px"></i>${a.toLocaleString("en-US")} acres</span>`; }).join("");
}

function sizeFrame() {
  if (!gm.n) return;
  const w = frame.getBoundingClientRect().width;
  if (window.innerWidth < 760) frame.style.height = `${Math.round(Math.max(320, Math.min(620, (w - 32) * gm.aspect() + 70 + 16)))}px`;
  else frame.style.height = "";
  gm.resize();
}
new ResizeObserver(() => { if (!cur) return; sizeFrame(); shownDay = -1; render(); sizeLegend(); }).observe(frame);

function buildTabs() {
  const tabs = $("#tabs");
  tabs.innerHTML = seasons.map((s, k) => `<button type="button" role="tab" class="season-tab" aria-selected="false" tabindex="-1" data-k="${k}">
    <span class="rg">${REGION_NAME[s.region]}</span><span class="yr">${s.year}</span>
    <span class="role"><span class="role-pill ${s.role}">${s.role === "showcase" ? "Busiest season" : "Model got most wrong"}</span></span></button>`).join("");
  tabs.addEventListener("click", (e) => { const b = e.target.closest(".season-tab"); if (b) select(+b.dataset.k, { autoplay: true }); });
  tabs.addEventListener("keydown", (e) => {
    const k = seasons.indexOf(cur);
    const nk = e.key === "ArrowRight" ? (k + 1) % seasons.length : e.key === "ArrowLeft" ? (k - 1 + seasons.length) % seasons.length : -1;
    if (nk >= 0) { e.preventDefault(); select(nk); $$("#tabs .season-tab")[nk].focus(); }
  });
}

onThemeChange((dark) => {
  scales = makeScales(dark);
  seasons.forEach((s) => { s.lut = byteLut(s.scale); });
  legend(); shownDay = -1; if (cur) render();
});

(async () => {
  try {
    const [a, b] = await Promise.all(REGIONS.map((r) => getJSON(`../data/replay_${r}.json`)));
    const st = await Promise.all(REGIONS.map((r) => getJSON(`../data/states_${r}.geojson`)));
    R = { california: a, southeast: b };
    REGIONS.forEach((r, k) => { R[r].states = st[k]; });
    const all = REGIONS.flatMap((r) => R[r].seasons.map((s) => s.scale));
    lo = Math.min(...all.map((s) => s.log10_lo)); hi = Math.max(...all.map((s) => s.log10_hi));
    for (const r of REGIONS) {
      const ordered = [...R[r].seasons].sort((x, y) => (x.role === "showcase" ? -1 : 1) - (y.role === "showcase" ? -1 : 1));
      for (const s of ordered) {
        s.region = r; s.n = s.cells.lat.length; s.risk = decode(s.risk_b64); delete s.risk_b64;
        s.rgb = new Uint8ClampedArray(3 * s.n); s.lut = byteLut(s.scale); s.title = titleOf(r, s);
        s.perDay = new Array(s.dates.length).fill(0); s.fires.forEach((f) => { if (f.day >= 0 && f.day < s.dates.length) s.perDay[f.day]++; });
        s.cum = []; s.perDay.reduce((acc, v, k) => (s.cum[k] = acc + v), 0);
        s.gaps = [];
        for (let k = 1; k < s.dates.length; k++) {
          const d0 = Date.parse(s.dates[k - 1]), d1 = Date.parse(s.dates[k]);
          if (d1 - d0 > 86400000 * 1.5) s.gaps.push({ k, label: `${fmtDate(new Date(d0 + 86400000).toISOString().slice(0, 10), { month: "short" })}–${fmtDate(new Date(d1 - 86400000).toISOString().slice(0, 10), { month: "short" })} not shown` });
        }
        seasons.push(s);
      }
    }
    buildTabs(); legend();
    frame.classList.remove("loading");
    select(0, { autoplay: true });
  } catch (err) {
    console.error(err);
    $("#map-title").textContent = "The replay data could not be loaded.";
  }
})();
