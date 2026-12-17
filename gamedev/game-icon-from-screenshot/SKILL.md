---
name: game-icon-from-screenshot
description: >-
  Generate a square PNG icon (app icon / store icon / favicon / thumbnail, default 512x512)
  by screenshotting a RUNNING web/canvas game in headless Chromium and cropping around a
  chosen element — so the icon is the real in-game render, not a hand-drawn approximation.
  Use when the user asks to "make/generate a game icon", "アイコン作って", "512x512 のアイコン",
  "app/store icon", "favicon", or specifically "screenshot the running game and crop it into an
  icon / 実際のゲーム画面をスクショしてアイコンにする". Works for Phaser/PixiJS/Three.js/plain-canvas
  games served locally (Vite/webpack dev server, or any localhost URL). Not for drawing an icon
  from scratch (that's freehand image work).
compatibility: >-
  Requires Playwright + Chromium (headless is fine here) and Pillow (Python).
  The game must already be running at a local dev-server URL and expose
  enough (a dev handle, DOM, or globals) for the `clip` fn to pose/measure
  the subject.
---

# Game icon from a screenshot of the running game

Produce a faithful square icon by capturing the actual running game. The reusable harness
lives in `scripts/`; you only supply the small GAME-SPECIFIC config (URL, ready condition,
and how to pose/crop the subject).

## When this beats drawing an icon by hand

Hand-drawn icons drift from the real game (wrong shapes/colors). Screenshotting the live
game guarantees the icon matches what players see. Prefer this whenever the game is (or can
be) running locally.

### Fallback: hand-compose from the game's real elements

Sometimes a faithful crop looks timid at 512px — the subject is small in the frame and
cropping tight enough to fill the tile clips it. When a screenshot crop won't make a bold,
frame-filling tile, **reconstruct the game's real element geometry in PIL** (same
shapes/colors/glow, pulled from the game config, scaled to fill the icon). That's different
from drawing from scratch — you copy the real look, just resized for the tile. Read
`references/hand-composed-icon.md` for the technique and the PIL alpha/AA/glow/trail
gotchas (notably: soft elements MUST go on a transparent layer + `alpha_composite`, or
`convert("RGB")` drops their alpha and they render as full-opacity blobs).

## Which script

- **One known composition** (you can say exactly what to crop): `scripts/shoot.cjs`, below.
- **Finding the composition** (the usual case when someone will choose the icon): shoot full frames
  once with `scripts/frames.cjs`, cut as many crops as you like with `scripts/crops.py`. See
  "Exploring compositions".

## Prerequisites

- The game is **running at a local URL** (e.g. `npm run dev` → `http://localhost:5173`). Start
  it first; the harness errors if the URL can't be opened.
- **Playwright + Chromium.** The harness auto-resolves `playwright` from the project
  `node_modules`, the npx cache (`~/.npm/_npx/*/node_modules/playwright`), or a global install.
  If missing: `npx playwright install chromium` (and make the `playwright` package resolvable,
  e.g. `npm i -D playwright` or run once via `npx playwright`).
- **Pillow** (Python) for the square/resize step — auto-installed on first run if absent.

## Steps

1. **Make sure the game is running** at a known URL. Add query params if the game needs them
   (e.g. a test-mode flag). Portrait game → use a portrait viewport.
2. **Write a config** (`icon.config.json` or `.cjs`) with the game-specific bits (schema below).
   The two functions run *in the page*: `ready` (when is the game initialized?) and `clip`
   (pose the subject / hide HUD, then return the crop rectangle in CSS px).
3. **Run the harness**:
   ```bash
   node ${CLAUDE_SKILL_DIR}/scripts/shoot.cjs icon.config.json public/icon-512.png 512
   ```
   (outPath and size may also come from the config.)
4. **Preview** the result (Read the PNG, or send it to the user) and iterate on the config
   (subject pose, crop tightness, viewport).
5. **Let the user choose among candidates** when there are several (poses, crops, with/without
   painted extras): use the picker page of the sibling skill `game-store-assets`
   (`scripts/build_picker.py`, published as an Artifact with `capabilities: {"db": {}}`). An
   icon-only picker is one `"single"` image group with `aspect: "1/1"` and `thumbWidth: 512`; to
   pick the icon together with the store images, add it as one more group in that skill's spec.
   `crops.py` writes that group (`group.json`): `build_picker.py picker.json picker.html --add
   icons/round1/group.json`. Later rounds go in the same way and appear above the earlier ones.
   The user ticks one, comments per group ("背景をもっと明るく"), and Claude reads the choice back with
   `ArtifactData`. See `game-store-assets/SKILL.md` → "Picker page".

## Exploring compositions: shoot full frames, crop later

Most feedback on an icon is about framing ("a bit closer", "further right", "the top is cut off").
If each shot is saved already cropped, every such comment means another shoot, and a moving game
never gives the same frame twice. So save the whole frame and crop afterwards:

```bash
node ${CLAUDE_SKILL_DIR}/scripts/frames.cjs icon.frames.cjs icons/frames
python3 ${CLAUDE_SKILL_DIR}/scripts/crops.py icons/frames crops.json icons/round1
```

```cjs
// icon.frames.cjs -- substitute your own handle, setting names and pose
const camera = (deg) => [{ match: "GameConfig", replace: [["cameraAngle: 40,", `cameraAngle: ${deg},`]] }];
module.exports = {
  url: "http://localhost:5173/",
  launchArgs: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"], // WebGL; "--use-angle=metal" on a Mac
  css: "body > *:not(#app) { display: none !important; }",                 // DOM HUD; keep the canvas's parent
  ready: () => !!window.__game?.ready,
  settleMs: 2000,
  act: ({ side }) => window.__game.press(side, 0),   // start the moment and keep it going
  times: [0, 250, 500, 750],                          // ms after act
  anchor: () => window.__game.screenBox("platform"),  // {x, y, size} in CSS px
  variants: [
    { name: "low",  params: { side: 0 }, routes: camera(18) },
    { name: "high", params: { side: 0 }, routes: camera(32) },
  ],
};
```

```json
[{"name": "wide",  "size": 1.4, "dx": 0,   "dy": -0.2},
 {"name": "close", "size": 1.0, "dx": 0,   "dy": -0.2},
 {"name": "right", "size": 1.0, "dx": 0.2, "dy": -0.2}]
```

`size` / `dx` / `dy` are multiples of the anchor's size. `crops.py` writes the icons, a numbered
`sheet.png` (each also at 48 px) and `group.json` for the picker page. On a framing comment, edit
`crops.json` and run only `crops.py` again into a new folder. Shoot again only when the pose, the
moment or the camera has to change.

### The first round

Vary one thing per row so a comment points at a direction, and cover all three before asking:

| Axis | Try |
|---|---|
| Distance | subject about 1/4, 1/3 and 1/2 of the width. A crop of the normal play view tends to be too far |
| Camera | the game's own angle, one lower, one in between. A low angle shows height; a higher one shows the ground |
| Moment | just before, at the peak, just after. "Just after" often carries the motion best |

Then look at the sheet yourself and drop what fails these before showing anyone:

- **Does it show what this game does**, not only its main object? The character or piece alone could
  be any game of the genre. The thing that only happens here (the stack about to topple, the rope at
  full stretch) has to be readable.
- **Is it readable at 48 px?** Flat or gradual shapes vanish; a steep, stepped silhouette stays.
- **Does the subject have air around it**, on top above all? Home screens and store pages round or
  mask the corners: keep what matters inside the middle 80%.
- **Nothing is cut halfway** (a sign, a limb, a goal marker): whole, or out of the frame.

### Pitfalls

- **An effect that builds up needs a held input.** Frames from an autopilot looked flat because it
  kept moving the press point; pressing one fixed spot in `act` gave the full shape.
- **Anchor on what should stay put**, not on the subject that moves; else each frame is framed anew.
- **The camera setting seems to do nothing**: check the `route patch not applied` warning (the text
  in the served module differs), then whether the game re-fits the camera afterwards: an offset
  added to a far, narrow camera barely turns it. Patch the angle itself.
- **Hiding something by cropping is not always possible** (it sits right next to the subject).
  Move the subject in `act` before starting the moment.

## Config schema

| field | required | meaning |
|---|---|---|
| `url` | yes | Running game URL (include any query string). |
| `viewport` | yes | `{width,height}` in CSS px. Portrait for a portrait game. |
| `deviceScaleFactor` | no (3) | Higher = crisper source screenshot. |
| `ready` | no | Arrow-fn **source string**, run in-page, truthy when the game is initialized. |
| `clip` | yes | Arrow-fn **source string**, run in-page. May pose the subject and hide HUD; **must return** `{x,y,width,height}` in CSS px. |
| `out` | no | Output PNG path (arg 2 overrides). |
| `size` | no (512) | Final square size (arg 3 overrides). |
| `pad` | no (`#000000`) | Pad color if the crop isn't square. Use the game's bg color. |
| `launchArgs`, `executablePath` | no | Chromium flags (WebGL) and binary. Falls back to the newest cached Chromium. |
| `css` | no | CSS injected after load; the simplest way to hide a DOM HUD. |
| `routes` | no | `[{match, replace: [[from, to], ...]}]`: capture-only patches of the served source (camera angle, pixel-ratio cap). The game's files are not touched; a patch whose text is not found is reported. |

### `window.canvasCssRect(canvas, gx, gy, halfInternalPx)` helper (injected)

Games render in an internal coordinate space that differs from CSS px (DPR / letterboxing).
The harness injects `window.canvasCssRect(...)` so your `clip` fn can crop around an element
whose position is in the game's internal coords: pass the internal `(gx,gy)` and a half-size
in internal px; it returns a square CSS-px rect ready to use as the clip.

## Example config (Phaser, portrait game)

One worked example, from one specific game (a ball-through-a-ring game): expose
the game in dev (`window.__game`), pose the subject "just before" a key moment,
hide the HUD, and crop a square around it. The harness doesn't know about any
of this — substitute your own scene/object names and pose logic.

```json
{
  "url": "http://localhost:5173/",
  "viewport": { "width": 420, "height": 820 },
  "deviceScaleFactor": 3,
  "pad": "#0a0a1c",
  "out": "public/icon-512.png",
  "size": 512,
  "ready": "() => { const s = window.__game?.scene?.scenes?.[0]; return !!(s && s.ring && s.ball); }",
  "clip": "() => { const s = window.__game.scene.scenes[0]; const r = s.ring; s.ball.setPosition(r.x, r.y - r.holeRadius*0.95); for (const k of ['hintText','scoreText','bestText']) s[k]?.setVisible(false); return window.canvasCssRect(s.game.canvas, r.x, r.y - r.holeRadius*0.5, r.holeRadius + 130); }"
}
```

- `window.__game` here is a dev-only handle the game exposes (e.g. `if (import.meta.env.DEV) window.__game = game`). Any way to reach the scene/objects works.
- The `clip` fn does three things: **pose** (`setPosition`), **hide HUD** (`setVisible(false)`),
  and **return the crop** via `canvasCssRect`. Cropping a mid-screen element naturally excludes
  a top/bottom HUD anyway.

## Tips

- **Pose the "just before" moment**, not mid-overlap — e.g. a ball just above a gate reads as
  "about to score" and looks more dynamic than dead-center overlap.
- **Hide HUD/score/hint text** so the icon is clean; or crop tightly enough to exclude it.
- **Tighten/loosen the crop** by changing the half-size passed to `canvasCssRect` (or the
  returned rect). Leave a little margin around the subject.
- **Non-square crops** are letterboxed to a square on `pad` (use the game bg color) before
  resizing, so the subject stays centered and uncropped.
- **Ready condition matters**: a full page reload after code edits may need a moment; the
  harness waits on `ready` (up to 20s) before posing.

## Reusable vs game-specific (the split this skill encodes)

- **Reusable (this skill provides)**: `frames.cjs` / `crops.py` (timed full frames per variant, any
  number of crops, sheet, picker group), Playwright resolution/launch, viewport + DPR, the
  `canvasCssRect` coord-mapping helper, `clip` screenshot, square-pad + resize to NxN, temp
  cleanup, error messages.
- **Game-specific (you supply in the config)**: the URL/query, the `ready` predicate, and the
  `clip` function (how to reach the scene, pose the subject, hide HUD, choose the crop).

## Limitations

- The game must be reachable at a local URL and expose enough (a dev handle, DOM, or globals)
  for the `clip` fn to pose/measure the subject. If it exposes nothing, you can still crop a
  static region by returning a fixed rect from `clip` (no posing).
- Real-time/physics games: pose the subject deterministically inside `clip` (set positions,
  pause if possible) rather than trying to time a live frame.
