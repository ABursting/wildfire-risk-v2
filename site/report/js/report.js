/* Report page: headline cards, key-findings charts, scroll reveals, lazy replay.
   Every number shown here is read from ../data/<region>.json (built by scripts/build_site.py). */
import { $, $$, h, s, getJSON, reduced, gsapOK, cssVar, darkMQ, seriesColor } from "./core.js";

const DATA = "../data/";
const LEVELS = [["GWL 1.5C", "+1.5 °C"], ["GWL 2.0C", "+2 °C"], ["GWL 3.0C", "+3 °C"], ["GWL 4.0C", "+4 °C"]];
const x2 = (v) => `×${v.toFixed(2)}`;
const pct = (v) => `${Math.round(100 * v)}%`;
const range = (a, b, f) => {
  const lo = Math.min(a, b), hi = Math.max(a, b);
  if (f(lo) === f(hi)) return f(lo);
  return `${f(lo).replace("%", "")}–${f(hi).replace("×", "")}`;   // "×1.19–1.32", "61–89%"
};

function ens(d, q, w, sc, ver) {
  return d.summary.ensemble.find((r) => r.quantity === q && r.window === w && r.window_scenario === sc && r.version === ver);
}
const agreeCount = (r) => Math.round(r.n_models * r.share_same_sign);
function emerge(d, thr, ver, scen = "ssp585") {
  const r = d.summary.emergence_2090.find((x) => x.threshold_sn === thr && x.version === ver && x.scenario === scen);
  return r ? r.share_cells : null;
}

/* ------------------------------------------------------------ headline cards (California) */
function cards(ca) {
  const a = ens(ca, "risk_season_mean_ratio", "GWL 2.0C", "both", "tfree"), b = ens(ca, "risk_season_mean_ratio", "GWL 2.0C", "both", "tcons");
  const n = Math.min(agreeCount(a), agreeCount(b)), of = Math.max(a.n_models, b.n_models);
  const e1 = emerge(ca, 1, "tfree"), e2 = emerge(ca, 1, "tcons");
  const vals = [
    { el: "#c1-num", lo: Math.min(a.median, b.median), hi: Math.max(a.median, b.median), fmt: (v) => v.toFixed(2), pre: "×" },
    { el: "#c2-num", text: `${n} of ${of}` },
    { el: "#c3-num", lo: Math.min(e1, e2) * 100, hi: Math.max(e1, e2) * 100, fmt: (v) => Math.round(v), post: "%" },
  ];
  for (const v of vals) {
    const el = $(v.el);
    if (v.text) { el.textContent = v.text; continue; }
    const final = `${v.pre || ""}${v.fmt(v.lo)}–${v.fmt(v.hi)}${v.post || ""}`;
    el.textContent = final;
    el.setAttribute("aria-label", final);
    if (gsapOK() && !reduced()) {
      // count up from the no-change value to the data's value (once)
      const o = { t: 0 };
      const start = v.pre === "×" ? 1 : 0;
      gsap.to(o, { t: 1, duration: 1.4, delay: 0.35, ease: "power3.out", onUpdate: () => {
        el.textContent = `${v.pre || ""}${v.fmt(start + (v.lo - start) * o.t)}–${v.fmt(start + (v.hi - start) * o.t)}${v.post || ""}`;
      }, onComplete: () => { el.textContent = final; } });
    }
  }
  if (n < of) $("#c2-txt").textContent = "climate models’ future weather, run through our fire model, point to higher risk";
}

/* ------------------------------------------------------------ chart helpers */
const W = 640;
function axisFrame(svg, H, L, R, T, B, y, ticks, fmt) {
  for (const v of ticks) {
    svg.append(s("line", { class: v === 1 && fmt === x2 ? "ref" : "grid", x1: L, x2: W - R, y1: y(v), y2: y(v) }));
    svg.append(s("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", text: fmt(v) }));
  }
}
/** Per warming level, one or more "dumbbells": a line from the temperature-free to the constrained
    model's median, dots at both ends. series: [{label, color, get(levelKey) -> [free, constrained] }] */
function dumbbells(host, series, note) {
  const H = 290, L = 56, R = 16, T = 18, B = 40;
  const all = series.flatMap((sr) => LEVELS.flatMap(([k]) => sr.get(k) || [])).filter((v) => v != null);
  const lo = Math.min(1, ...all), hi = Math.max(...all) * 1.04;
  const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const ticks = [1, 1.25, 1.5, 1.75, 2, 2.5].filter((v) => v >= lo && v <= hi);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": note });
  axisFrame(svg, H, L, R, T, B, y, ticks, x2);
  const band = (W - L - R) / LEVELS.length, gap = band / (series.length + 1);
  LEVELS.forEach(([k, lab], i) => {
    svg.append(s("text", { x: L + band * i + band / 2, y: H - 14, "text-anchor": "middle", class: "xlab", text: lab }));
    series.forEach((sr, j) => {
      const v = sr.get(k); if (!v) return;
      const x = L + band * i + gap * (j + 1);
      const g = s("g", { class: "db" });
      g.append(s("line", { x1: x, x2: x, y1: y(v[0]), y2: y(v[1]), stroke: sr.color, "stroke-width": 6, "stroke-linecap": "round", opacity: 0.35 }));
      g.append(s("circle", { cx: x, cy: y(v[0]), r: 6, fill: "var(--surface)", stroke: sr.color, "stroke-width": 2.5 }));
      g.append(s("circle", { cx: x, cy: y(v[1]), r: 6, fill: sr.color }));
      g.append(s("title", { text: `${sr.label}, ${lab}: ${x2(v[0])} (temperature-free) to ${x2(v[1])} (constrained)` }));
      svg.append(g);
    });
  });
  const key = h("div", { class: "fig-key" },
    ...series.map((sr) => h("span", {}, h("i", { style: `background:${sr.color}` }), sr.label)),
    h("span", {}, h("i", { class: "hollow" }), "temperature-free"), h("span", {}, h("i", { class: "solid" }), "constrained"));
  host.replaceChildren(key, h("div", { class: "fig" }, svg), h("p", { class: "fig-note" }, note));
}
/** Horizontal rows of share-of-cells dumbbells on a 0–100 % axis. rows: [{label, sub, v:[free,cons], color}] */
function shareRows(host, rows, note) {
  const rowH = 46, L = 168, R = 24, T = 10, B = 30, H = T + B + rowH * rows.length;
  const x = (v) => L + (W - L - R) * v;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": note });
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    svg.append(s("line", { class: "grid", x1: x(v), x2: x(v), y1: T, y2: H - B }));
    svg.append(s("text", { x: x(v), y: H - 10, "text-anchor": "middle", text: pct(v) }));
  }
  rows.forEach((r, i) => {
    const yy = T + rowH * i + rowH / 2;
    svg.append(s("text", { x: L - 12, y: yy - 2, "text-anchor": "end", class: "rlab", text: r.label }));
    svg.append(s("text", { x: L - 12, y: yy + 13, "text-anchor": "end", class: "rsub", text: r.sub }));
    const [a, b] = r.v;
    const g = s("g", { class: "db" });
    g.append(s("line", { x1: x(a), x2: x(b), y1: yy, y2: yy, stroke: r.color, "stroke-width": 6, "stroke-linecap": "round", opacity: 0.35 }));
    g.append(s("circle", { cx: x(a), cy: yy, r: 6, fill: "var(--surface)", stroke: r.color, "stroke-width": 2.5 }));
    g.append(s("circle", { cx: x(b), cy: yy, r: 6, fill: r.color }));
    g.append(s("text", { x: x(Math.max(a, b)) + 12, y: yy + 4, class: "vlab", text: range(a, b, pct) }));
    svg.append(g);
  });
  host.replaceChildren(h("div", { class: "fig" }, svg), h("p", { class: "fig-note" }, note));
}

/* ------------------------------------------------------------ the four findings */
function findings(ca, se) {
  const caCol = cssVar("--ca"), seCol = cssVar("--se"), yrCol = cssVar("--yr");
  const pair = (d, q) => (k) => { const a = ens(d, q, k, "both", "tfree"), b = ens(d, q, k, "both", "tcons"); return a && b ? [a.median, b.median] : null; };

  // 1. California rises with every degree (Southeast alongside)
  const c2 = pair(ca, "risk_season_mean_ratio")("GWL 2.0C"), s2 = pair(se, "risk_season_mean_ratio")("GWL 2.0C");
  const caAgree = LEVELS.every(([k]) => ["tfree", "tcons"].every((v) => { const r = ens(ca, "risk_season_mean_ratio", k, "both", v); return r && agreeCount(r) === r.n_models; }));
  $("#f1-p").textContent = `At +2 °C, fire-season risk in California is ${range(c2[0], c2[1], x2)}, against ${range(s2[0], s2[1], x2)} in the Southeast. ${caAgree ? "In California, the fire model shows higher risk with every climate model’s future weather, at every warming level." : ""}`;
  const four = ens(ca, "risk_season_mean_ratio", "GWL 4.0C", "both", "tfree");
  dumbbells($("#f1-fig"), [
    { label: "California", color: caCol, get: pair(ca, "risk_season_mean_ratio") },
    { label: "Southeast", color: seCol, get: pair(se, "risk_season_mean_ratio") },
  ], `Fire-season risk relative to today, by warming level.${four && four.few_runs ? ` +4 °C rests on only ${four.n_models} climate models.` : ""}`);

  // 2. Southeast: whole year vs fire season
  const sy = pair(se, "risk_annual_mean_ratio")("GWL 2.0C");
  const seFree = ens(se, "risk_season_mean_ratio", "GWL 2.0C", "both", "tfree");
  const months = se.fire_season_months.length ? "today’s fire season (Feb–Apr, Oct–Nov)" : "today’s fire season";
  $("#f2-p").textContent = `At +2 °C, risk in ${months} is ${range(s2[0], s2[1], x2)}, but over the whole year it is ${range(sy[0], sy[1], x2)}: risk shifts into May–October.${seFree && agreeCount(seFree) < seFree.n_models ? ` With the temperature-free model, only ${agreeCount(seFree)} of the ${seFree.n_models} climate models’ futures give a fire-season increase at +2 °C.` : ""}`;
  dumbbells($("#f2-fig"), [
    { label: "Fire season", color: seCol, get: pair(se, "risk_season_mean_ratio") },
    { label: "Whole year", color: yrCol, get: pair(se, "risk_annual_mean_ratio") },
  ], `Southeast risk relative to ${se.summary.baseline}, by warming level.`);

  // 3. Emergence
  const v = (d, t) => [emerge(d, t, "tfree"), emerge(d, t, "tcons")];
  const ca1 = v(ca, 1), se1 = v(se, 1), ca2 = v(ca, 2), se2 = v(se, 2);
  $("#f3-p").textContent = `By 2090 under high emissions, risk rises beyond a typical year-to-year swing in ${range(ca1[0], ca1[1], pct)} of California’s grid cells and ${range(se1[0], se1[1], pct)} of the Southeast’s. At that threshold about half of individual years still look normal; with the stricter test of two swings, the shares are ${range(ca2[0], ca2[1], pct)} and ${range(se2[0], se2[1], pct)}.`;
  shareRows($("#f3-fig"), [
    { label: "California", sub: "one swing", v: ca1, color: caCol },
    { label: "California", sub: "two swings (stricter)", v: ca2, color: caCol },
    { label: "Southeast", sub: "one swing", v: se1, color: seCol },
    { label: "Southeast", sub: "two swings (stricter)", v: se2, color: seCol },
  ], "Share of grid cells where the change stands out by 2090, high emissions. Hollow dot: temperature-free model; solid dot: constrained.");

  // 4. Simultaneous extreme fire weather
  const sc = (d) => {
    const g = (ver) => d.summary.strain_change.find((r) => r.version === ver && r.window === "GWL 2.0C");
    const b = d.summary.strain_base;   // median baseline high days per year (same for both fire models by construction)
    return { free: g("tfree"), cons: g("tcons"), base: (b.tfree + b.tcons) / 2 };
  };
  const A = sc(ca), B = sc(se);
  const days = (x) => `${Math.round(x)}`;
  $("#f4-p").textContent = `Days per year when an unusually large share of a region’s fire threat is extreme at once rise from about ${days(A.base)} today to ${days(A.base + A.free.median)}–${days(A.base + A.cons.median)} in California at +2 °C, and from about ${days(B.base)} to ${days(B.base + B.free.median)}–${days(B.base + B.cons.median)} in the Southeast.`;
  const host = $("#f4-fig");
  const vnote = (d, name) => d.summary.strain_validated
    ? `${name}: validated against large fires burning at once, but only for ${d.region === "southeast" ? "Feb–Apr and Oct–Nov; in May–September the link is weak" : "the months tested"}.`
    : `${name}: not validated as firefighting strain; shown as fire-weather overlap only.`;
  host.replaceChildren(
    h("div", { class: "day-bars" },
      ...[["California", A, caCol], ["Southeast", B, seCol]].map(([name, X, col]) => {
        const mx = Math.max(A.base + A.cons.median, B.base + B.cons.median) * 1.08;
        const bar = (lab, val, style) => h("div", { class: "db-row" }, h("span", { class: "db-lab" }, lab),
          h("span", { class: "db-track" }, h("span", { class: "db-fill", style: `width:${(100 * val / mx).toFixed(1)}%;${style}` })), h("b", {}, days(val)));
        return h("div", { class: "db-group" }, h("p", { class: "db-name" }, name),
          bar("today", X.base, "background:var(--muted);opacity:.55"),
          bar("+2 °C, free", X.base + X.free.median, `background:${col};opacity:.55`),
          bar("+2 °C, constrained", X.base + X.cons.median, `background:${col}`));
      })),
    h("p", { class: "fig-note" }, `Medians of six climate models, days per year. ${vnote(ca, "California")} ${vnote(se, "Southeast")}`),
  );
}

/* ------------------------------------------------------------ detail sections */
function details(ca, se) {
  $("#bl-ca").textContent = ca.summary.baseline;
  $("#bl-se").textContent = se.summary.baseline;
  $("#n-ca").textContent = ca.cells.lat.length.toLocaleString("en-US");
  $("#n-se").textContent = se.cells.lat.length.toLocaleString("en-US");
  const NAME = { model: "Model", model_unseen_places: "Model, in places hidden during training", cell_history: "Benchmark: each place’s own fire history", regional_season: "Benchmark: the region’s seasonal cycle", erc_percentile: "Benchmark: a standard fire-danger index (ERC)" };
  const get = (d, f, sub) => (d.summary.validation.forecasts.find((r) => r.forecast === f && r.subset === sub) || {}).roc_auc;
  const rows = Object.keys(NAME).map((f) => h("tr", {}, h("th", { scope: "row" }, NAME[f]),
    h("td", {}, get(ca, f, "fire season")?.toFixed(3) ?? "–"), h("td", {}, get(se, f, "fire season")?.toFixed(3) ?? "–")));
  $("#acc-table").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Fire season, 2020–2024 (ROC-AUC)"), h("th", { scope: "col" }, "California"), h("th", { scope: "col" }, "Southeast"))),
    h("tbody", {}, ...rows));
  const yc = ca.summary.validation.years, ys = se.summary.validation.years;
  $("#acc-lead").textContent = `On years it never saw, the model ranks risky days and places better than each place’s own fire history in ${yc.beats_cell_history} of ${yc.n} years in California and ${ys.beats_cell_history} of ${ys.n} in the Southeast (${yc.first}–${yc.last}). In places it has never seen, California’s skill drops to about the level of that benchmark.`;

  // The replay player loads only when its section is opened.
  const acc = $("#d-accuracy");
  acc.addEventListener("toggle", () => { if (acc.open) import("./replay.js").then((m) => m.initReplay()); });
}

/* ------------------------------------------------------------ scroll effects */
function reveals() {
  const els = $$(".reveal");
  if (reduced() || !("IntersectionObserver" in window)) return;   // page stays complete and still
  const vh = innerHeight;
  // Only elements below the first screen start hidden, so the page is complete at rest.
  els.forEach((el) => { if (el.getBoundingClientRect().top > vh * 0.92) el.classList.add("pre"); });
  const io = new IntersectionObserver((ents) => ents.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.add("in"); e.target.classList.remove("pre");
    io.unobserve(e.target);
  }), { rootMargin: "0px 0px -12% 0px" });
  els.forEach((el) => io.observe(el));
  // The hero eases back and fades a little as the map rises over it.
  const hero = $(".hero-inner");
  let ticking = false;
  addEventListener("scroll", () => {
    if (ticking) return; ticking = true;
    requestAnimationFrame(() => {
      const p = Math.min(1, scrollY / (vh * 0.9));
      hero.style.transform = `translateY(${(p * 40).toFixed(1)}px) scale(${(1 - p * 0.04).toFixed(3)})`;
      hero.style.opacity = String(1 - p * 0.55);
      ticking = false;
    });
  }, { passive: true });
}

/* ------------------------------------------------------------ boot */
async function init() {
  reveals();
  let ca, se;
  try { [ca, se] = await Promise.all([getJSON(`${DATA}california.json`), getJSON(`${DATA}southeast.json`)]); }
  catch (e) { console.error(e); $("#f1-p").textContent = "The findings data could not be loaded."; return; }
  cards(ca);
  findings(ca, se);
  details(ca, se);
  const redraw = () => findings(ca, se);
  darkMQ.addEventListener("change", redraw);
  new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
void seriesColor;
