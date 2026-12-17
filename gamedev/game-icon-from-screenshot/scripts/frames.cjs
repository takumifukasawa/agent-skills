#!/usr/bin/env node
/**
 * Shoot FULL frames of the running game at chosen moments, in several variants (camera angle,
 * pose, press point...), and save where the subject is in each. crops.py then cuts any number of
 * icon compositions out of them, so "a bit to the right", "a bit closer" needs no new shoot.
 *
 * Usage: node frames.cjs <config.(cjs|json)> [outDir]
 *
 * Config (fn fields are real functions in .cjs, arrow-fn source strings in .json; all run IN THE
 * PAGE and receive the variant's `params`):
 *   url, ready, css, routes, launchArgs, executablePath    as in shoot.cjs / browser.cjs
 *   viewport     {width,height} CSS px. A square viewport fits most icons (default 400x400).
 *   scale        deviceScaleFactor (default 4: a 400 px viewport gives 1600 px frames). A crop
 *                narrower than 512 real px gets upscaled, so keep this high. A game that caps its
 *                own pixel ratio needs that cap lifted with `routes`.
 *   settleMs     wait after `ready` before `act` (default 1000).
 *   act          fn(params): start the moment (press, drop, jump...). Keep it held: an autopilot
 *                that keeps moving the input never lets the effect build up.
 *   times        ms after `act` to shoot, e.g. [0, 250, 500, 750]. Default [0].
 *   anchor       fn(params) -> {x, y, size} in CSS px: the point crops are placed around and the
 *                length they are measured in. Anchor on what must stay put in the picture (the
 *                effect, the platform), not on a subject that moves between frames.
 *   variants     [{name, params?, url?, routes?}]; routes are added to the config's. Default: one.
 *
 * Writes <variant>-<n>.png and frames.json. Screenshots take time, so each frame's real time
 * after `act` is recorded too (atMs).
 */
const fs = require("fs");
const path = require("path");
const { src, launch, openGame, loadConfig } = require("./browser.cjs");

function fail(msg) {
  console.error("[frames] " + msg);
  process.exit(1);
}

(async () => {
  const cfg = loadConfig(process.argv[2], "usage: node frames.cjs <config.(cjs|json)> [outDir]", fail);
  const outDir = process.argv[3] || cfg.outDir || "icon-frames";
  if (!cfg.url && !(cfg.variants || []).every((v) => v.url)) fail("config.url is required");
  if (!cfg.anchor) fail("config.anchor (fn returning {x, y, size} in CSS px) is required");
  fs.mkdirSync(outDir, { recursive: true });
  const viewport = cfg.viewport || { width: 400, height: 400 };
  const scale = cfg.scale || 4;
  const times = cfg.times || [0];
  const call = (f, params) => "(" + src(f) + ")(" + JSON.stringify(params || {}) + ")";

  const browser = await launch(cfg, fail);
  const frames = [];
  for (const v of cfg.variants || [{ name: "frame" }]) {
    const { page, errors } = await openGame(
      browser,
      { ...cfg, viewport, url: v.url || cfg.url, routes: [...(cfg.routes || []), ...(v.routes || [])] },
      scale,
      fail
    );
    await page.waitForTimeout(cfg.settleMs ?? 1000);
    await page.evaluate("window.__t0 = performance.now()");
    if (cfg.act) await page.evaluate(call(cfg.act, v.params));
    for (let i = 0; i < times.length; i++) {
      const left = times[i] - (await page.evaluate("performance.now() - window.__t0"));
      if (left > 0) await page.waitForTimeout(left);
      const anchor = await page.evaluate(call(cfg.anchor, v.params));
      const atMs = Math.round(await page.evaluate("performance.now() - window.__t0"));
      if (!anchor || ![anchor.x, anchor.y, anchor.size].every(Number.isFinite)) fail("config.anchor did not return {x, y, size}");
      const file = v.name + "-" + (i + 1) + ".png";
      await page.screenshot({ path: path.join(outDir, file) });
      frames.push({ file, variant: v.name, n: i + 1, atMs, scale, viewport, anchor });
    }
    if (errors.length) console.log("[frames] " + v.name + ": page errors: " + errors.join(" | "));
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(outDir, "frames.json"), JSON.stringify(frames, null, 1));
  console.log("[frames] " + frames.length + " frames in " + outDir + " (" + frames.map((f) => f.file.replace(".png", "") + "@" + f.atMs + "ms").join(", ") + ")");
})().catch((e) => fail(e.stack || String(e)));
