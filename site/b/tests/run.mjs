// Version B browser test: node site/b/tests/run.mjs [baseURL]
// Needs Playwright + Chromium (preinstalled here: /opt/node-tools, /opt/pw-browsers).
// Serve the site/ folder first, e.g.  npx http-server site -p 8765
import { chromium } from "/opt/node-tools/node_modules/playwright/index.mjs";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const BASE = (process.argv[2] || "http://127.0.0.1:8765") + "/b/";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const SHOTS = path.join(HERE, "..", "screenshots");
const DATA = path.join(HERE, "..", "..", "data");
const VIEWPORTS = { desktop: { width: 1400, height: 950 }, phone: { width: 390, height: 844 } };
const REGIONS = ["california", "southeast"];
const VIEWS = ["change", "decade", "emergence", "novelty"];

let failures = 0, passes = 0;
const ok = (cond, msg) => { if (cond) passes++; else { failures++; console.log("  FAIL", msg); } };

const browser = await chromium.launch();
async function page(vp, scheme = "light", motion = "no-preference") {
  const ctx = await browser.newContext({ viewport: VIEWPORTS[vp], colorScheme: scheme, reducedMotion: motion, deviceScaleFactor: vp === "phone" ? 2 : 1 });
  const p = await ctx.newPage();
  p.errors = [];
  p.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") p.errors.push(`${m.type()}: ${m.text()}`); });
  p.on("pageerror", (e) => p.errors.push(`pageerror: ${e.message}`));
  p.on("requestfailed", (r) => p.errors.push(`requestfailed: ${r.url()}`));
  return p;
}
const text = (p, sel) => p.$eval(sel, (e) => e.innerText).catch(() => "");
async function painted(p, sel) {
  return p.$eval(sel, (c) => {
    const x = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
    const set = new Set(); let n = 0;
    for (let i = 0; i < x.length; i += 4 * 97) { set.add(`${x[i]},${x[i + 1]},${x[i + 2]}`); n++; }
    return set.size;
  });
}
const noOverflow = (p) => p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);

const regionData = Object.fromEntries(REGIONS.map((r) => [r, JSON.parse(readFileSync(path.join(DATA, `${r}.json`)))]));

for (const vp of Object.keys(VIEWPORTS)) {
  console.log(`== ${vp}`);
  // ---- every view x region (deep links), light; dark for change view
  for (const region of REGIONS) {
    for (const view of VIEWS) {
      for (const scheme of view === "change" ? ["light", "dark"] : ["light"]) {
        const p = await page(vp, scheme);
        const extra = view === "change" ? "&window=GWL%204.0C" : view === "decade" ? "&decade=9" : "";
        await p.goto(`${BASE}?region=${region}&view=${view}${extra}&cell=40`);
        await p.waitForTimeout(1300);
        const tag = `${vp} ${region} ${view} ${scheme}`;
        ok((await painted(p, "#map")) > 12, `${tag}: map painted`);
        const notice = await text(p, ".notice");
        ok(notice.includes("Research model, not an official fire-danger forecast"), `${tag}: standing notice`);
        const legend = await text(p, "#legend");
        if (view === "change") {
          ok(legend.includes("fewer than 5 of 6 climate models agree"), `${tag}: agreement mark label`);
          ok(legend.includes("At +4 °C: rests on only 3 model runs"), `${tag}: +4 °C note`);
        }
        if (view === "decade") {
          ok(legend.includes("10-year mean"), `${tag}: decade frames labelled as 10-year means`);
          ok((await text(p, "#stamp-big")) === "2080s", `${tag}: current decade label`);
        }
        if (view === "emergence") ok(legend.includes("With the stricter test (two swings)"), `${tag}: stricter-emergence share`);
        if (region === "southeast" && (view === "change" || view === "decade")) ok(legend.includes("Today’s fire season only"), `${tag}: Southeast fire-season note`);
        const strain = await text(p, "#strain");
        ok(region === "california" ? strain.includes("Not validated as firefighting strain") : strain.includes("Validated for Feb–Apr and Oct–Nov"), `${tag}: strain validation note`);
        ok((await p.$$("#place svg")).length === 1, `${tag}: place chart`);
        ok(await noOverflow(p), `${tag}: no horizontal overflow`);
        // numbers shown come from the data: the +2 °C glance median
        const r = regionData[region].summary.ensemble.find((x) => x.version === "tfree" && x.window === "GWL 2.0C" && x.quantity === "risk_season_mean_ratio");
        ok((await text(p, "#glance")).includes(`×${r.median.toFixed(2)}`), `${tag}: glance number matches data`);
        if ((view === "change" && scheme === "light") || view === "decade" || (vp === "desktop" && scheme === "light")) {
          await p.screenshot({ path: path.join(SHOTS, `${vp}-${region}-${view}${scheme === "dark" ? "-dark" : ""}.png`), fullPage: vp === "phone" });
        }
        if (view === "change" && scheme === "dark" && region === "california") await p.screenshot({ path: path.join(SHOTS, `${vp}-${region}-change-dark.png`) });
        ok(p.errors.length === 0, `${tag}: console clean ${p.errors.join(" | ")}`);
        await p.context().close();
      }
    }
  }

  // ---- decade animation: autoplay, frame labels never show in-between years
  {
    const p = await page(vp);
    await p.goto(BASE);
    const seen = new Set();
    for (let i = 0; i < 40; i++) { seen.add(await text(p, "#stamp-big")); await p.waitForTimeout(110); }
    const labels = [...seen].filter(Boolean);
    ok(labels.length >= 2, `${vp}: decade animation advanced (${labels.join(", ")})`);
    ok(labels.every((l) => /^\d{3}0s$/.test(l)), `${vp}: only decade labels shown during animation (${labels.join(", ")})`);
    await p.screenshot({ path: path.join(SHOTS, `${vp}-decade-playing.png`) });
    await p.click("#play"); // pause
    const v1 = await p.$eval("#decade", (e) => e.value); await p.waitForTimeout(800);
    ok(v1 === (await p.$eval("#decade", (e) => e.value)), `${vp}: pause holds the frame`);
    // pick a cell by click, then by keyboard
    const box = await (await p.$("#map")).boundingBox();
    await p.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.5);
    await p.waitForTimeout(300);
    await p.focus("#map"); await p.keyboard.press("ArrowRight"); await p.waitForTimeout(200);
    ok(/\d+\.\d+° N/.test(await text(p, "#place-h")), `${vp}: place panel shows a picked cell`);
    // switch region + view with real clicks
    await p.click("label[for=r-se]"); await p.waitForTimeout(600);
    await p.click("label[for=v-change]"); await p.waitForTimeout(600);
    ok((await text(p, "#legend")).includes("Dots:"), `${vp}: clicking controls switches view`);
    ok(p.errors.length === 0, `${vp}: decade + interaction console clean ${p.errors.join(" | ")}`);
    await p.context().close();
  }

  // ---- reduced motion: no autoplay
  {
    const p = await page(vp, "light", "reduce");
    await p.goto(BASE); await p.waitForTimeout(2500);
    ok((await p.$eval("#decade", (e) => e.value)) === "10", `${vp}: reduced motion disables autoplay`);
    await p.context().close();
  }

  // ---- replays: all four seasons, play one
  {
    const p = await page(vp);
    for (const id of ["california-2015", "california-2020", "southeast-2015", "southeast-2016"]) {
      await p.goto(`${BASE}replays.html?season=${id}`); await p.waitForTimeout(900);
      ok((await painted(p, "#rp-map")) > 12, `${vp} replay ${id}: painted`);
      ok((await text(p, "#season-caption")).startsWith("Fire season: model expected"), `${vp} replay ${id}: caption`);
      ok((await text(p, "#rp-legend")).includes("not a probability"), `${vp} replay ${id}: raw-score note`);
      if (id === "california-2020" || id === "southeast-2016") {
        await p.click("#rp-play"); await p.waitForTimeout(3500);
        const d = +(await p.$eval("#rp-scrub", (e) => e.value));
        ok(d > 20, `${vp} replay ${id}: playback advanced (${d} days)`);
        ok(/\d+ large fires? discovered so far/.test(await text(p, "#rp-count")), `${vp} replay ${id}: fire counter`);
        await p.screenshot({ path: path.join(SHOTS, `${vp}-replay-${id}.png`), fullPage: vp === "phone" });
        await p.click("#rp-play");
      }
      ok(await noOverflow(p), `${vp} replay ${id}: no horizontal overflow`);
    }
    ok(p.errors.length === 0, `${vp} replays console clean ${p.errors.join(" | ")}`);
    await p.context().close();
  }

  // ---- text pages
  for (const pg of ["methods.html", "ai.html"]) {
    const p = await page(vp);
    await p.goto(BASE + pg); await p.waitForTimeout(500);
    ok((await p.$$("h2")).length >= 3, `${vp} ${pg}: content`);
    ok(await noOverflow(p), `${vp} ${pg}: no horizontal overflow`);
    if (vp === "phone" || pg === "methods.html") await p.screenshot({ path: path.join(SHOTS, `${vp}-${pg.replace(".html", "")}.png`), fullPage: true });
    ok(p.errors.length === 0, `${vp} ${pg}: console clean ${p.errors.join(" | ")}`);
    await p.context().close();
  }
}

await browser.close();
console.log(`\n${passes} passed, ${failures} failed`);
process.exit(failures ? 1 : 0);
