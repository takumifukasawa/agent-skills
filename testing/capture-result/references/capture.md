# Capturing, per environment

Pick the route that gives the same conditions twice (SKILL.md step 3). Lossless formats (PNG, WAV) for anything you
will compare; encode for viewing afterwards. Each route below names what holds the conditions equal.

## Web pages, WebGL, canvas

**Stills** — Playwright (Python or Node) is the most repeatable:

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")          # the installed Chrome; no browser download needed
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    pg.goto(url)                                     # put seed / fixed time in the URL if the app supports it
    pg.wait_for_load_state("networkidle")
    pg.evaluate("document.fonts.ready.then(() => true)")
    pg.screenshot(path="after.png", animations="disabled")   # or clip={"x":..,"y":..,"width":..,"height":..}
```

- `animations="disabled"` stops CSS animations and transitions; it does not stop a canvas render loop. For WebGL /
  canvas, let the app expose a deterministic hook (fixed seed, a fixed time step, `?t=2.0` to render one frame at
  that time) and capture after it signals ready.
- For a WebGL canvas alone, `canvas.toDataURL()` needs `preserveDrawingBuffer: true` or a call right after a frame
  is drawn; a page screenshot avoids that.
- A browser already driven by a browser-automation tool (e.g. a Chrome extension) works too: set the same window
  size both times and note it.

**Motion** — for games and render loops use the recorder in the game-gameplay-video skill
(`canvas.captureStream` + MediaRecorder, seeded, fixed step, replayed input): it gives the same frames twice.
Playwright's `record_video_dir` is fine for UI transitions but is not frame-exact; compare it by eye, not by pixels.
For a short GIF of the result, record video and let compose.py build the comparison; make a GIF from it with
ffmpeg (`palettegen` / `paletteuse`) only if the user wants one to paste somewhere.

**Sound (WebAudio)** — game-gameplay-video tees everything going to the AudioContext's speakers into the
recording (`audio: true`). Without it: connect the master gain to `ctx.createMediaStreamDestination()` as well and
record that stream with MediaRecorder. Trigger the same sounds in the same order and length both times.

## Unity

- Stills from the editor: the verify-in-unity skill (Unity MCP `Unity_Camera_Capture`, play mode, driving UI by
  buttons). In code, `ScreenCapture.CaptureScreenshot(path)` in play mode, or render a camera into a
  `RenderTexture` and save it for an exact resolution.
- Motion and sound: the Unity Recorder package (movie + audio). Check it is installed in the project; it is not
  part of every project.
- Same conditions: the same scene, camera, Game view resolution, a fixed `Random.InitState` seed and
  `Time.captureFramerate` for a fixed step.
- The before: a second checkout means a full re-import, and one project cannot be open twice. Prefer
  `capture-first`.

## Unreal Engine

Not verified here; check the documentation of the engine version in use before relying on these:

- Stills: the `HighResShot` console command (e.g. `HighResShot 1920x1080`); files land under the project's
  `Saved/Screenshots/`.
- Motion: Movie Render Queue (or Sequencer's movie render) with a fixed frame rate; audio through its audio output.
- Same conditions: a fixed camera (a Level Sequence), fixed frame rate, fixed random seeds where the project has
  them. Prefer `capture-first` for the before, as with Unity.

## Simulators, devices, native windows

- iOS Simulator: `xcrun simctl io booted screenshot after.png`; video `xcrun simctl io booted recordVideo out.mp4`.
- Android: `adb exec-out screencap -p > after.png`; video `adb shell screenrecord /sdcard/out.mp4` then `adb pull`.
- macOS window: `screencapture -l <window id> after.png` (`-v` records video); the window id comes from the app's
  scripting or a window-list tool. It needs the Screen Recording permission for the terminal.
- Same conditions: the same device / simulator model, orientation, appearance (dark mode), text size and locale.

## Sound outside a browser

Record the app's output, not the microphone: an engine's own recorder, or a loopback audio device. Trim both sides
to the same start (the first non-silent sample) before composing; compose.py reports silences, which shows an
offset at a glance.
