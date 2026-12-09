---
name: capture-result
description: Capture the result of work that changes or creates something you see or hear — a screen, UI, rendering, shader, effect, animation, scene, sound — as an image, GIF, video or audio clip, and when a "before" exists, compare the two (side by side, pixel diff, flip GIF, side-by-side video, A/B audio with loudness and spectrum). Then look at it yourself, say what changed (including changes nobody intended), and show the user one file to open. Works for web / WebGL / canvas, game engines (Unity, Unreal), native apps and simulators. Use when finishing visual or audio work, or when the user says "見た目を確認したい", "スクショ撮って", "キャプチャして", "前後を比べて", "差分を見せて", "変更前と比べて", "どう変わったか見せて", "動画で見せて", "GIF にして", "音を比べて", "ビフォーアフター", "どこが変わったか印をつけて", "注釈をつけて", "変わったところを囲んで", "show me what it looks like now", "capture the result", "before/after", "compare screenshots", "visual diff", "annotate the changes". Not for making ad videos or store assets (game-gameplay-video, game-store-assets).
---

# capture-result — show what the work looks and sounds like, and what changed

A change to anything people see or hear is not done when the code compiles: someone has to look. This skill
captures the result, compares it with what was there before when that exists, looks at it, and hands the user one
file. Whether a change is "visual" is decided by what it does, not by file type: a `.js` render loop, a C# or C++
gameplay script, a material, a scene file or a sound bank can all change the picture or the sound.

Two cases, decided per thing you capture:

- **Changed something that existed** → capture before and after under the same conditions and compare.
- **Made something new** (a new screen, effect, sound) → there is no before: capture it and describe it.

Scripts (Python 3; Pillow for images, ffmpeg / ffprobe for video and audio):

- `scripts/baseline.py` — record the working tree as a "before" snapshot, check it out later into a worktree.
- `scripts/compose.py` — turn captures into the result folder, report and viewer. Run it as
  `uv run --with pillow python ${CLAUDE_SKILL_DIR}/scripts/compose.py ...` (no uv: `pip install pillow` first).

## 0. Project settings (optional)

If the repo has `.capture-result.json`, read it first; it saves guessing:

```json
{
  "capture": "npm run dev -- --port {port}; open /?seed=1&t=2.0 at 1280x720, wait for 'ready' in the console",
  "before": "worktree",
  "open": "none",
  "annotate": "auto"
}
```

- `capture`: how this project is launched and captured (command, URL or scene, size, how to make it deterministic).
- `before`: `worktree` (default in git repos), `capture-first` (engines, slow builds: capture before starting
  work), or `ask` (temporarily revert in place, with the user's yes each time).
- `open`: `none` (default: only print the path) or `main` (open the main file with the OS viewer every time). Never
  ask "shall I open it?" each time, and do not open things unasked: the user picks this once here.
- `annotate`: `auto` (default), `on` or `off` — whether image comparisons get the changed places marked (step 4).

## 1. Decide what to capture

- **What**: the screens / states / scenes / sounds the work touched. A shared style, shader or mixer setting can
  change places nobody edited: capture one or two of those too, and say which.
- **Kind**: a still for layout and color; motion (video, or a short GIF) for animation, transitions, effects that
  change over time; audio for sound. A video of a game also gets its sound compared.
- **Before or not**: did this exist before the work started? If yes, get the before (step 2). If not, skip it.

## 2. Get the "before"

The before must be the state **before this work**, not HEAD: HEAD may already contain the work (committed during the
session) and lacks the user's own uncommitted changes, which would then show up as differences that are not yours.

1. **Best: a snapshot taken before the work.** When this skill is used at the start of visual work, or you know
   you are about to change how something looks or sounds, run `python baseline.py record` first. It stores the
   whole working tree (tracked + untracked, not ignored) under `refs/capture-result/default` without touching the
   working tree, the index or the stash.
2. **After the fact, in git**: `python baseline.py worktree <dir>` checks that snapshot out; with no snapshot,
   `--rev <rev>` (HEAD if the work is all uncommitted and the user had no other changes, else the commit before
   the work, or `git merge-base main HEAD` for a branch). Say which one you used.
   - Ignored files are not in the worktree: install dependencies and copy local config the way the project does
     (the same setup as a parallel worktree). Launch it on a free port and confirm that what you capture really
     comes from that worktree, not from a server another checkout already runs (see the dev-preview skill).
   - Remove the worktree afterwards (`baseline.py remove <dir>`) and stop only what you started.
3. **Game engines, slow builds, no git** (Unity, Unreal, Perforce / Plastic): a second checkout means a full
   re-import and the editor cannot open the same project twice, so a worktree is rarely practical. Either capture
   the before at the start (`capture-first`), or revert the change in place, capture, and re-apply it — only with
   the user's yes, since the user's own edits can be caught in it. Never stash or reset the user's changes silently.
4. **No way to get it**: say so, capture the after only, and describe it as new.

## 3. Capture under identical conditions

Differences you did not cause make the comparison worthless. Hold these equal between before and after:

- window / viewport size and device pixel ratio; the same URL, route, scene, camera, game state and input;
- randomness and time: a fixed seed, a fixed time step or a fixed timestamp, animations paused at the same time
  (or the same recorded input replayed); fonts, textures and audio loaded before capturing;
- content that changes on its own (clocks, dates, avatars, ads): fix it, or leave its region out with `--ignore`;
- for audio: the same input sequence and duration; compose.py converts both sides to 48 kHz stereo itself.

How to capture per environment (browser stills, motion, WebAudio, Unity, Unreal, simulators, native windows):
read `references/capture.md`.

## 4. Compose

```bash
uv run --with pillow python ${CLAUDE_SKILL_DIR}/scripts/compose.py --label "<what changed>" \
  --shot main after.png before.png            # a comparison
  --shot effect after.mp4 before.mp4          # motion (its audio is compared too)
  --shot sfx after.wav before.wav             # sound
  --shot new-screen screen.png                # something new: no before
```

The first `--shot` is the main one. Output goes to `<repo>/.capture-result/<time>_<label>/` (added to
`.git/info/exclude`, so it never gets committed; outside a repo, `$TMPDIR/capture-result/<folder>/`), and the same
files are copied into `.capture-result/latest/` — a plain folder overwritten each time, so the newest result always
has the same path. The script prints JSON with `main`, `viewer` and the report.

**Annotations** (images with a before only): the side-by-side again as `<name>_annotated.png`, with the changed
places boxed and numbered on both sides and one line of text per change. It becomes the main file; the clean
side-by-side is always made too. Whether to annotate is decided without asking the user each time:

1. The user's words this time, if any ("印をつけて", "注釈つけて" → on; "注釈なしで", "そのままで" → off).
2. Else `annotate` in `.capture-result.json`: `on` / `off` fix it for the project.
3. Else `auto`: pass `--annotate auto` and let the change decide. compose.py annotates when the change sits in a
   few places of an otherwise unchanged picture (a moved button, a new badge, a stray shift: easy to miss on a
   clean pair), and leaves it clean when the change covers most of the frame (a shader, a color grade, a redesign:
   a box would frame everything) or is scattered all over (noise or a global change). It writes the choice and
   the reason to `annotate_auto` in the report; say the reason in one clause when you report.

When the image is annotated, write the notes: look at the annotated image and `regions` in the report, then
compose again with one `--note` per change you will report, `--note main "1=見出しが 8px 下に移動"`. Regions
come from pixels, so edit them:

- a moved element is two regions (where it left, where it arrived): join them, `--note main "2+3=..."`;
- a change the diff splits or misses (a subtle color shift under the threshold): give your own box,
  `--note main "100,200,300,80=..."`;
- speckle or a region not worth a word: leave it out. With notes, only what got a note is drawn, numbered in the
  order given.

Write the notes in the user's language, short, and mark changes nobody asked for as such ("意図しない変化"). Use
the same numbers in the report text. Video and audio get no drawn annotations: say it in text, or compose two
frames from the videos as an image shot and annotate that.

What it makes, per shot: image → `side-by-side.png`, `diff.png` (changed pixels in red), `flip.gif`, changed
percent and bounding box; video → `compare.mp4` (before | after), `frames.png` (four frames of each);
audio → `ab.wav` (before, 0.5 s silence, after: one file to listen to), `waveform.png`, `spectrum.png` (before on
top), loudness (LUFS), true peak, clipping risk, silences. `index.html` shows everything; opened once, it reloads
itself when a newer result lands in `latest/` (checked in Chrome on `file://`).

## 5. Look at it yourself

Open the images with your image-reading tool before reporting: `side-by-side.png` and `diff.png`, `frames.png` for
motion, `spectrum.png` and the numbers for sound. Then say:

- what changed, in the user's terms ("the glow is smaller and softer; the HUD is unchanged");
- **anything that changed that the task did not ask for** — a shifted header, a darker background, a louder
  sound — with where it is (the bounding box helps). This is the part only a capture catches;
- for something new: what is on screen and whether it matches the request;
- for sound: you cannot hear it. Report the numbers (loudness delta, peak, clipping, where the spectrum changed)
  and leave how it sounds to the user. If the two sides were captured at different lengths or offsets, say so;
- when nothing changed (0 % and identical numbers), say that plainly: it is a result, not a failure.

## 6. Report

A few lines, then one path to open:

```
Captured at 1280x720, seed 1; before = the snapshot from the start of the session.
- Glow radius smaller (3.2 % of pixels changed, all in the center). UI and layout unchanged.
Compare: /…/repo/.capture-result/latest/main_side-by-side.png
More (diff, flip, video, audio): /…/repo/.capture-result/latest/index.html
```

- Give the absolute path of the **one main file** (motion → `compare.mp4`, sound only → `ab.wav`, annotated →
  `<name>_annotated.png`, with the clean side-by-side's path on the next line), then the
  viewer. Do not list every file.
- Open it only when `.capture-result.json` says `"open": "main"` (or the user asked this time): `--open` does it.
- Sharing beyond this machine (an artifact page, a PR, a chat) only when the user asks: captures show whatever is
  on screen, private data included. The GitHub CLI cannot attach images to a PR or issue; point to the file for
  the user to drag in.
- Stop the servers / editors you started and remove the before worktree.

## Gotchas

- **Audio formats must match before comparing.** Worked example: the same 440 Hz tone, once mono 44.1 kHz and
  once stereo 48 kHz at 0.6x volume. The loudness gap was right either way (-4.4 LU, which is what 0.6x is), but
  the two spectrograms drew the tone at different heights (the frequency axis follows the sample rate, and stereo
  is split per channel) — it looked like a pitch change — and joining the two into one A/B file failed outright.
  compose.py converts both to 48 kHz stereo and draws one combined, labeled, log-frequency spectrum, so the only
  difference left is the change.
- **Sizes that differ** are padded (magenta), never scaled: scaling smears every edge into a "difference". A
  different size usually means the conditions were not equal (window, DPR, zoom): fix that and capture again.
- **Pixel noise**: GPU and video encoding make tiny differences. `--threshold` (default 8 of 255) hides them; if
  the diff is speckled all over with no real change, capture lossless (PNG, not JPEG frames) before raising it.
- **A dev server watching the repo** may react to new files in `.capture-result/`. If capturing causes reloads,
  pass `--out-root` outside the repo.
- **Regressions you did not suspect** are only caught if something captures that screen. For screens that must
  not change, suggest screenshot tests in the project's test runner (they compare against stored images on every
  run) instead of relying on this skill.

## Related skills

- **dev-preview** — launching the right build on a free port, and making sure it is this checkout.
- **game-gameplay-video** — deterministic recording of web games (seed, fixed step, replayed input, WebAudio).
- **verify-in-unity** — driving the Unity editor and `Unity_Camera_Capture`.
- **game-store-assets / game-icon-from-screenshot / game-gameplay-video** — when the capture is the product
  (store images, icons, ads) rather than a check of the work.
