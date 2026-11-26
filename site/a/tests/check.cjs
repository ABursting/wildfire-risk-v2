/* Smoke test for site version A.
   Usage: node site/a/tests/check.cjs  (needs Playwright + Chromium; starts and stops its own static server on site/) */
const http = require("http");
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "../..");           // site/
const SHOTS = path.resolve(__dirname, "../screenshots");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".geojson": "application/json", ".svg": "image/svg+xml", ".gif": "image/gif", ".png": "image/png" };

function serve() {
  const srv = http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split("?")[0]);
    if (p.endsWith("/")) p += "index.html";
    const f = path.join(ROOT, p);
    if (!f.startsWith(ROOT) || !fs.existsSync(f)) { res.writeHead(404); res.end("not found"); return; }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream" });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise((ok) => srv.listen(0, "127.0.0.1", () => ok(srv)));
}

const results = [];
const log = (ok, msg) => { results.push({ ok, msg }); console.log(`${ok ? "PASS" : "FAIL"}  ${msg}`); };

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const srv = await serve();
  const base = `http://127.0.0.1:${srv.address().port}/a/`;
  const browser = await chromium.launch();
  try {
    for (const vp of [{ name: "desktop", width: 1400, height: 950 }, { name: "phone", width: 390, height: 844 }]) {
      for (const scheme of ["light", "dark"]) {
        const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, colorScheme: scheme, deviceScaleFactor: vp.name === "phone" ? 2 : 1 });
        const page = await ctx.newPage();
        const errors = [];
        page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
        page.on("pageerror", (e) => errors.push(String(e)));
        page.on("requestfailed", (r) => errors.push(`request failed: ${r.url()}`));
        const tag = `${vp.name}-${scheme}`;

        // ---------------- map explorer
        await page.goto(base, { waitUntil: "networkidle" });
        await page.waitForFunction(() => !document.querySelector("#map-frame").classList.contains("loading"));
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        log(overflow <= 0, `${tag}: no horizontal page scroll (overflow ${overflow}px)`);
        log(await page.isVisible("#standing-notice"), `${tag}: standing notice visible`);
        // let the autoplaying decade animation run a few frames, then check it advanced
        await page.waitForTimeout(4200);
        const dec = await page.$eval("#decade-big", (e) => e.textContent);
        log(dec !== "1990s", `${tag}: decade animation advanced (now ${dec})`);
        if (scheme === "light") await page.screenshot({ path: `${SHOTS}/${vp.name}-decade-playing.png` });
        await page.click("#play"); // pause
        for (const region of ["california", "southeast"]) {
          await page.click(`#ctl-region button[data-v="${region}"]`);
          await page.waitForFunction(() => !document.querySelector("#map-frame").classList.contains("loading"));
          await page.waitForTimeout(300);
          for (const view of ["decade", "change", "emergence", "novelty"]) {
            await page.click(`#ctl-view button[data-v="${view}"]`);
            await page.waitForTimeout(600);
            const legendTxt = await page.$eval("#legend", (e) => e.textContent);
            log(legendTxt.length > 20, `${tag}: ${region}/${view} legend rendered`);
            if (view === "change") {
              await page.click(`#ctl-gwl button[data-v="GWL 4.0C|both"]`);
              await page.waitForTimeout(500);
              const notes = await page.$eval("#notes", (e) => e.textContent);
              log(/only 3 model runs/.test(notes), `${tag}: ${region} +4 °C note shown`);
              if (region === "southeast") log(/Today's fire season only/.test(notes), `${tag}: Southeast fire-season note shown`);
            }
            if (view === "emergence") {
              const notes = await page.$eval("#notes", (e) => e.textContent);
              log(/stricter test/.test(notes) && /%/.test(notes), `${tag}: ${region} stricter-emergence share shown`);
            }
            // click the centre of the map to open the place panel
            await page.$eval("#map", (c) => c.scrollIntoView({ block: "center" }));
            const box = await page.$eval("#map", (c) => { const r = c.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height * 0.6 }; });
            if (view === "decade") {
              await page.mouse.click(box.x, box.y);
              await page.waitForTimeout(900);
              const hasChart = await page.$("#place-chart svg");
              log(!!hasChart, `${tag}: ${region} place panel chart drawn`);
            }
            if (scheme === "light" || view === "decade") {
              await page.evaluate(() => window.scrollTo(0, 0));
              await page.screenshot({ path: `${SHOTS}/${vp.name}-${scheme}-${region}-${view}.png`, fullPage: vp.name === "phone" && view === "decade" });
            }
          }
          const strainNote = await page.$eval("#strain-note", (e) => e.textContent);
          log(/validated|Validated/.test(strainNote), `${tag}: ${region} strain validation note shown`);
        }
        // keyboard: focus map, arrow, enter
        await page.focus("#map");
        await page.keyboard.press("ArrowRight");
        await page.keyboard.press("Enter");
        await page.waitForTimeout(300);
        log(!!(await page.$("#place-chart svg")), `${tag}: keyboard cell selection works`);
        await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 60)); } window.scrollTo(0, 0); });
        await page.waitForTimeout(800);
        await page.screenshot({ path: `${SHOTS}/${vp.name}-${scheme}-explorer-full.png`, fullPage: true });

        // ---------------- replays
        await page.goto(base + "replays.html", { waitUntil: "networkidle" });
        await page.waitForTimeout(3000);
        const day = await page.$eval("#scrub", (e) => +e.value);
        log(day > 3, `${tag}: replay autoplay advanced to day ${day}`);
        await page.screenshot({ path: `${SHOTS}/${vp.name}-${scheme}-replay-playing.png` });
        for (let k = 0; k < 4; k++) {
          await page.click(`#tabs .season-tab[data-k="${k}"]`);
          await page.waitForTimeout(400);
          await page.click("#play").catch(() => {});
          await page.$eval("#scrub", (e) => { e.value = Math.floor(e.max * 0.55); e.dispatchEvent(new Event("input")); });
          await page.waitForTimeout(300);
          const title = await page.$eval("#season-title", (e) => e.textContent);
          log(title.length > 10, `${tag}: replay season ${k} (${title})`);
          await page.evaluate(() => window.scrollTo(0, 0));
          if (scheme === "light" || k === 1) await page.screenshot({ path: `${SHOTS}/${vp.name}-${scheme}-replay-${k}.png` });
        }
        const rOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        log(rOverflow <= 0, `${tag}: replays no horizontal scroll`);

        // ---------------- prose pages
        for (const p of ["methods.html", "ai.html"]) {
          await page.goto(base + p, { waitUntil: "networkidle" });
          await page.waitForTimeout(300);
          const o = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
          log(o <= 0, `${tag}: ${p} loads, no horizontal scroll`);
          if (scheme === "light" || vp.name === "desktop") await page.screenshot({ path: `${SHOTS}/${vp.name}-${scheme}-${p.replace(".html", "")}.png` });
        }
        log(errors.length === 0, `${tag}: zero console errors${errors.length ? ": " + errors.join(" | ") : ""}`);
        await ctx.close();
      }
    }
    // ---------------- reduced motion: no autoplay
    const ctx = await browser.newContext({ viewport: { width: 1400, height: 950 }, reducedMotion: "reduce" });
    const page = await ctx.newPage();
    await page.goto(base, { waitUntil: "networkidle" });
    await page.waitForTimeout(2500);
    log((await page.$eval("#decade-big", (e) => e.textContent)) === "1990s", "reduced motion: decade animation does not autoplay");
    await page.click("#play");
    await page.waitForTimeout(3500);
    log((await page.$eval("#decade-big", (e) => e.textContent)) !== "1990s", "reduced motion: play still works on request");
    await page.goto(base + "replays.html", { waitUntil: "networkidle" });
    await page.waitForTimeout(1500);
    log((await page.$eval("#scrub", (e) => +e.value)) === 0, "reduced motion: replay does not autoplay");
    await ctx.close();
  } finally {
    await browser.close();
    srv.close();
  }
  const fails = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - fails}/${results.length} checks passed`);
  process.exit(fails ? 1 : 0);
})();
