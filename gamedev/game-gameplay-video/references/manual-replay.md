# Record a hand-played take, replay it headless

Contents: What to pin, from outside / Recording and replaying the input / Traps

When an autopilot can't look human enough, the user plays by hand (`manual` mode) — but
then every change to the ad (another size, other looks, another cut, a capture-only tweak
that doesn't touch gameplay) would mean playing again, and no two hand-played takes are
the same. The fix: **log the input of every frame while the user plays, then replay that
log headless** in a run that is frame-for-frame the same.

```
manual take (headed, the user plays)   ->  <take>.mp4 + <take>.timeline.json (input of every frame)
replay (headless, input from the log)  ->  the same take again, at any size / with other looks
```

This needs the run to be deterministic. Section 2 of SKILL.md does that **inside** the game
(seed + fixed step behind query params). This page does it **from outside**, in the
capture config's `ready`, so the game's files stay untouched. Worth it when the game has
no such switches yet, or when it uses engine pieces (physics, tweens) that keep their own
clocks.

## What to pin, from outside

Four things vary between two runs of the same input. Pin all four, or the replay drifts:

| what | how (example: Phaser 3 + Arcade) |
|---|---|
| **time** | wrap the loop's frame callback (`game.loop.raf.callback`) so every game frame is exactly one step, whatever the real frame took. Skip a frame while the game is ahead of real time (120 Hz screens) — never run two in one. Turn off delta smoothing (`game.loop.smoothStep = false`). |
| **randomness** | replace `Math.random` with a seeded PRNG (e.g. mulberry32) and **reseed it on every scene create** — the capture restarts the scene when it sets the render size, and a level change may restart it too. |
| **physics** | exactly one physics step per frame, of the same length (Arcade: before each frame set `world._elapsed = 0`, `world._frameTimeMS = STEP`, `world._frameTime = STEP / 1000`). |
| **tweens / timers** | anything driven by its own clock. Phaser's TweenManager steps by `Date.now()`, not by the loop's time — override its `getDelta` to return one step and advance its `time` by one step. |

Count frames from that scene create (`gf`). Then **same seed + same render size + same
input at the same `gf` = the same frames.**

Other engines: the same four, found where that engine keeps them (a Three.js game's own
`requestAnimationFrame` loop and `clock.getDelta()`, Rapier's `world.timestep`, a tween
library's `update(time)`).

## Recording and replaying the input

- Log the input as **game state, not as mouse events**: what the game's controller ended
  up with before each frame (drag target `x`/`y`, held or not, buttons bought / levels…),
  at full precision. Raw pointer events arrive between frames at real-time moments and
  don't replay to the same frame.
- Log changes only (`[gf, x, y, held, levels]` when anything differs from the last row),
  and hand them out through the capture's `timeline` sampler as a JSON string field
  (`input`). The take's `<name>.timeline.json` then *is* the recording; join every
  sample's `input` to get the path.
- Replay: the same config with the path passed in, `headless: true`, mode `auto`. Before
  each frame, set the controller to the latest logged row at or before `gf` (the
  controller must have a "driven from outside" switch so the real pointer is ignored).
  Upgrades: buy until the level matches the log.
- Prove it before trusting it: replay the same take two or three times and compare a
  per-frame fingerprint in the timeline (frame number, score / money, the player's
  position rounded to 1e-3, a hash of the enemies' positions). All frames equal = done.
  The first frame that differs tells you which clock you missed.

Layout of the configs (one shared builder, two thin entry files):

```js
// take.cjs — the user plays; the input is logged
function config(path) {
  return {
    url: "http://127.0.0.1:5173/?capture",           // same URL and tuning in both
    target: {width: 1600, height: 2000},             // same render size in both
    headless: !!path,
    audio: true,
    ready: lockstepReady({seed: 1, setupFrame: 2, path}),  // path = null -> record
    timeline: lockstepTimeline,                      // {gf, input, ...fingerprint}
    // setRenderSize / setDisplaySize / beforeRecord as usual
  };
}
module.exports = {...config(null), config};

// replay.cjs
const {config} = require("./take.cjs");
module.exports = config(lockstepPath(process.env.TAKE_TIMELINE)); // joins every sample's `input`
```

```bash
node ${CLAUDE_SKILL_DIR}/scripts/capture-video.cjs take.cjs 60 manual out take1
TAKE_TIMELINE=out/take1.timeline.json \
  node ${CLAUDE_SKILL_DIR}/scripts/capture-video.cjs replay.cjs 60 auto out take1-replay
```

Anything that moves the game (tuning, starting money, the seed, the render size if the
game scales gameplay by it) must be the same in the take and the replay. Looks-only
changes (hide a button, clean decals, colour grade) are free.

## Traps (each one cost a drifted replay)

- **Accumulating 1/60 from `performance.now()`.** `1000 / 60` added to a float clock gives
  deltas that differ in the last bits from take to take; the physics' step accumulator
  then takes an extra or a missing step now and then and the runs part. Use a step that
  is exact in binary (e.g. `17066 / 1024` ms, 0.004% short of 1/60 s) from a whole-number
  start, so every delta is the same number.
- **The first delta after taking over the clock.** Set the loop's `lastTime` to your fake
  clock's start, or the first frame gets a leftover real delta. Restart the fake clock
  from the same value on every scene create.
- **Tweens on wall-clock time** (Phaser's `Date.now()`): a growth animation ran on real
  time, so the take and its replay matched for the first seconds and parted after the
  first upgrade. Step tweens per frame.
- **Sound drawing from the gameplay PRNG.** When a sound plays depends on the browser
  (audio start, unlock), so pitch / variation randomness taken from the same `Math.random`
  shifts every gameplay draw after it. Give sound its own random source (a small change
  in the game).
- **Many button clicks in one frame.** Buying 30+ levels at once through the UI (each buy
  plays a click) overloaded the recorded audio — loud, then silent for the rest of the
  take. Preset a starting state on the model directly, without the buy sounds.
- **The hand-played window went to the background** (another window on top): the game's
  `visibilitychange` handler suspended its sound and the take lost it. In the capture
  only, stop `visibilitychange` in the capture phase and resume a suspended
  AudioContext on a timer; and keep the window in front until the take ends.
- **Window resized while playing** restarts the scene (and the frame count). Don't.
- **Recorded audio starts at the first sound.** The MediaRecorder on the audio tee writes
  nothing during the silence at the start, so the audio track is shorter than the video
  and everything sounds early. Pad it back: delay the audio by (video length − audio
  length), e.g. ffmpeg `adelay`, and check against an event in the timeline (the first
  hit / first score change).
