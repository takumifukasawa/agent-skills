/**
 * Shared by shoot.cjs and frames.cjs: find Playwright, launch Chromium (falling back to the newest
 * cached browser), and open the game with capture-only patches.
 *
 * Config fields read here: viewport, launchArgs, executablePath, css, routes, ready, url.
 */
const fs = require("fs");
const os = require("os");
const path = require("path");

const src = (f) => (typeof f === "function" ? f.toString() : f);

function loadPlaywright(fail) {
  try { return require(require.resolve("playwright", { paths: [process.cwd()] })); } catch {}
  try {
    const npx = path.join(os.homedir(), ".npm", "_npx");
    for (const h of fs.readdirSync(npx)) {
      const p = path.join(npx, h, "node_modules", "playwright");
      if (fs.existsSync(p)) return require(p);
    }
  } catch {}
  try { return require("playwright"); } catch {}
  fail(
    "Playwright not found. Install it once, e.g.:\n" +
      "  npx playwright install chromium   (fetches the browser)\n" +
      "  # and ensure the 'playwright' package is resolvable (npm i -D playwright, or run via npx)"
  );
}

function cachedChromium() {
  const roots = [path.join(os.homedir(), "Library", "Caches", "ms-playwright"), path.join(os.homedir(), ".cache", "ms-playwright")];
  const bins = [
    "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    "chrome-mac/Chromium.app/Contents/MacOS/Chromium",
    "chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    "chrome-linux/chrome",
    "chrome-linux64/chrome",
  ];
  for (const root of roots) {
    if (!fs.existsSync(root)) continue;
    const dirs = fs.readdirSync(root).filter((d) => /^chromium-\d+$/.test(d)).sort((a, b) => Number(b.split("-")[1]) - Number(a.split("-")[1]));
    for (const d of dirs) for (const b of bins) {
      const p = path.join(root, d, b);
      if (fs.existsSync(p)) return p;
    }
  }
  return null;
}

async function launch(cfg, fail) {
  const { chromium } = loadPlaywright(fail);
  const args = cfg.launchArgs || [];
  if (cfg.executablePath) return chromium.launch({ args, executablePath: cfg.executablePath });
  try {
    return await chromium.launch({ args });
  } catch (e) {
    const exe = cachedChromium();
    if (!exe) fail("Chromium launch failed and no cached browser found: " + e.message);
    return chromium.launch({ args, executablePath: exe });
  }
}

/**
 * Open cfg.url in a fresh page. `routes` ([{match, replace: [[from, to], ...]}]) patch the served
 * source for this capture only; a `from` that is not in the response is reported, because a patch
 * that silently does nothing looks like "this setting has no effect".
 */
async function openGame(browser, cfg, scale, fail, initScript) {
  const page = await browser.newPage({ viewport: cfg.viewport || { width: 420, height: 820 }, deviceScaleFactor: scale });
  const errors = [];
  const missed = new Map();
  page.on("pageerror", (e) => errors.push(String(e)));
  if (initScript) await page.addInitScript(initScript);
  for (const r of cfg.routes || []) {
    for (const [from] of r.replace) missed.set(r.match + " :: " + from, true);
  }
  if ((cfg.routes || []).length) {
    // One handler for all: a second page.route on the same URL would hide the first.
    const hits = (u) => cfg.routes.filter((r) => u.href.includes(r.match));
    await page.route((u) => hits(u).length > 0, async (route) => {
      const res = await route.fetch();
      let body = await res.text();
      for (const r of hits(new URL(route.request().url()))) {
        for (const [from, to] of r.replace) {
          if (body.includes(from)) missed.set(r.match + " :: " + from, false);
          body = body.split(from).join(to);
        }
      }
      await route.fulfill({ response: res, body });
    });
  }
  try {
    await page.goto(cfg.url, { waitUntil: "load", timeout: 20000 });
  } catch (e) {
    fail("could not open " + cfg.url + " — is the dev server running? (" + e.message + ")");
  }
  if (cfg.css) await page.addStyleTag({ content: cfg.css });
  if (cfg.ready) {
    await page
      .waitForFunction("(" + src(cfg.ready) + ")()", null, { timeout: 30000 })
      .catch(() => fail("ready condition never became true (check config.ready)"));
  }
  for (const [k, v] of missed) if (v) console.warn("[warn] route patch not applied (text not found): " + k);
  return { page, errors };
}

function loadConfig(p, usage, fail) {
  if (!p) fail(usage);
  const abs = path.resolve(p);
  if (!fs.existsSync(abs)) fail("config not found: " + abs);
  return abs.endsWith(".json") ? JSON.parse(fs.readFileSync(abs, "utf8")) : require(abs);
}

module.exports = { src, launch, openGame, loadConfig };
