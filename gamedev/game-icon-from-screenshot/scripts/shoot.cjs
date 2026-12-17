#!/usr/bin/env node
/**
 * Capture a square icon from a RUNNING web/canvas game by screenshotting it in
 * headless Chromium (Playwright) and cropping around a chosen element.
 *
 * Usage:
 *   node shoot.cjs <config.(json|cjs)> [outPath] [size]
 *
 * The config supplies the GAME-SPECIFIC bits; this script is the reusable
 * harness (Playwright resolution/launch, screenshot+clip, square resize).
 *
 * Config fields:
 *   url            (string)  URL of the running game (include any query, e.g. ?debug=1).
 *   viewport       ({width,height})  browser viewport in CSS px. Portrait for a portrait game.
 *   deviceScaleFactor (number, default 3)  higher = crisper source screenshot.
 *   ready          (string)  arrow-fn SOURCE, evaluated in-page, returns truthy when the
 *                            game is initialized. e.g. "() => !!window.__game?.scene"
 *   clip           (string)  arrow-fn SOURCE, evaluated in-page. May pose the subject and
 *                            hide HUD, and MUST return a crop rect {x,y,width,height} in CSS px.
 *                            Use canvasCssRect() (below) to map game-internal coords -> CSS.
 *   out            (string, default arg2 or "icon.png")  output PNG path.
 *   size           (number, default arg3 or 512)  final square size in px.
 *   pad            (string, default "#000000")  pad color if the crop isn't square.
 *   launchArgs / executablePath / css / routes   see browser.cjs (WebGL flags, HUD hiding,
 *                            capture-only source patches such as a camera angle).
 *
 * In a .cjs config the fn fields may be real functions (self-contained: they run in the page).
 * To explore several compositions, use frames.cjs + crops.py instead: no re-shoot per crop.
 *
 * A helper is injected into the page as `window.canvasCssRect(canvas, gx, gy, halfInternalPx)`:
 * it maps a game-INTERNAL point (gx,gy) + a half-size (in internal px) to a square CSS-px rect,
 * so your clip fn can crop around an element whose coords are in the game's internal space.
 */
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

function fail(msg) {
  console.error("[shoot] " + msg);
  process.exit(1);
}

const { src, launch, openGame, loadConfig } = require("./browser.cjs");

const INJECT = `
window.canvasCssRect = function (canvas, gx, gy, halfInternalPx) {
  const r = canvas.getBoundingClientRect();
  const sx = r.width / canvas.width;   // css px per internal px
  const sy = r.height / canvas.height;
  const cx = r.left + gx * sx;
  const cy = r.top + gy * sy;
  const half = halfInternalPx * sx;
  return { x: Math.round(cx - half), y: Math.round(cy - half), width: Math.round(half * 2), height: Math.round(half * 2) };
};
`;

(async () => {
  const cfg = loadConfig(process.argv[2], "usage: node shoot.cjs <config.(json|cjs)> [outPath] [size]", fail);
  const out = process.argv[3] || cfg.out || "icon.png";
  const size = parseInt(process.argv[4] || cfg.size || 512, 10);
  const pad = cfg.pad || "#000000";
  if (!cfg.url) fail("config.url is required");
  if (!cfg.clip) fail("config.clip (arrow-fn source returning a CSS clip rect) is required");

  const browser = await launch(cfg, fail);
  const { page, errors } = await openGame(browser, cfg, cfg.deviceScaleFactor || 3, fail, INJECT);
  await page.waitForTimeout(200);

  const clip = await page.evaluate("(" + src(cfg.clip) + ")()");
  if (!clip || typeof clip.width !== "number") {
    fail("config.clip did not return a {x,y,width,height} rect");
  }
  await page.waitForTimeout(120);

  const raw = path.join(require("os").tmpdir(), "shoot_raw_" + process.pid + ".png");
  await page.screenshot({ path: raw, clip });
  await browser.close();

  // Square + resize via Pillow (installed on demand if missing).
  const py = path.join(__dirname, "resize_square.py");
  try {
    execFileSync("python3", [py, raw, out, String(size), pad], { stdio: "inherit" });
  } catch {
    execFileSync("python3", ["-m", "pip", "install", "--quiet", "Pillow"], { stdio: "inherit" });
    execFileSync("python3", [py, raw, out, String(size), pad], { stdio: "inherit" });
  }
  try { fs.unlinkSync(raw); } catch {}

  console.log("[shoot] wrote " + out + " (" + size + "x" + size + "), clip=" + JSON.stringify(clip));
  if (errors.length) console.log("[shoot] page errors: " + errors.length + " (check the game)");
})();
