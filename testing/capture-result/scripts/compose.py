#!/usr/bin/env python3
"""Turn captures (image / video / audio) into one result folder: the files to look at, a comparison when there is
a "before", numbers in report.json, and a viewer page. Run it with Pillow available:

    uv run --with pillow python compose.py --label bloom --shot main after.png before.png
    uv run --with pillow python compose.py --label title-screen --shot title new.png          (nothing to compare)
    uv run --with pillow python compose.py --label jump --shot jump after.mp4 before.mp4 --shot sfx after.wav before.wav

--shot NAME AFTER [BEFORE]   repeatable; the first shot is the main one. The kind comes from the file (ffprobe for
                             anything that is not an image): image, video (its audio is compared too) or audio.
--ignore X,Y,W,H             image regions left out of the pixel comparison (a clock, a random avatar); repeatable.
--threshold N                a pixel counts as changed when a channel differs by more than N (0-255, default 8).
--out-root DIR               default: <repo>/.capture-result (added to .git/info/exclude), outside a repo
                             $TMPDIR/capture-result/<folder name>.
--open                       open the main file with the OS viewer when done.

Output: <out-root>/<time>_<label>/ and the same files copied into <out-root>/latest/ (a plain folder, so the path
of the newest result never changes). latest/index.html reloads itself when a newer result is written there.
Needs ffmpeg / ffprobe for video and audio, Pillow for images and frame sheets.
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SR, LAYOUT = 48000, "stereo"  # both sides of an audio comparison are converted to this before anything is measured


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        sys.exit(f"{cmd[0]} failed: {r.stderr.strip()[-800:]}")
    return r


def ffmpeg(*args):
    return run(["ffmpeg", "-hide_banner", "-y", "-v", "error", *args])


def probe(path):
    if os.path.splitext(path)[1].lower() in IMAGE_EXT:
        return {"kind": "image"}
    if not shutil.which("ffprobe"):
        sys.exit("ffprobe not found: install ffmpeg to compose video or audio")
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    types = {s.get("codec_type") for s in info.get("streams", [])}
    dur = float(info.get("format", {}).get("duration") or 0)
    if "video" in types and dur > 0 and not path.lower().endswith((".png", ".jpg")):
        return {"kind": "video", "audio": "audio" in types, "duration": dur}
    if "audio" in types:
        return {"kind": "audio", "duration": dur}
    return {"kind": "image"}


# ---------- images ----------

def load_pair(after, before):
    from PIL import Image
    a, b = Image.open(after).convert("RGB"), Image.open(before).convert("RGB")
    note = None
    if a.size != b.size:  # pad, never scale: scaling would hide or invent differences
        note = f"sizes differ: before {b.size[0]}x{b.size[1]}, after {a.size[0]}x{a.size[1]} (padded, not scaled)"
        w, h = max(a.width, b.width), max(a.height, b.height)
        a2, b2 = Image.new("RGB", (w, h), (255, 0, 255)), Image.new("RGB", (w, h), (255, 0, 255))
        a2.paste(a), b2.paste(b)
        a, b = a2, b2
    return a, b, note


def labeled_pair(left, right, labels=("before", "after"), gap=16):
    from PIL import Image, ImageDraw, ImageFont
    bar = 36
    out = Image.new("RGB", (left.width + right.width + gap, max(left.height, right.height) + bar), (24, 24, 24))
    out.paste(left, (0, bar)), out.paste(right, (left.width + gap, bar))
    d = ImageDraw.Draw(out)
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()
    d.text((8, 6), labels[0], fill=(230, 230, 230), font=font)
    d.text((left.width + gap + 8, 6), labels[1], fill=(230, 230, 230), font=font)
    return out


def compare_images(after, before, out, name, ignore, threshold):
    from PIL import Image, ImageChops
    a, b, note = load_pair(after, before)
    a.save(os.path.join(out, f"{name}_after.png")), b.save(os.path.join(out, f"{name}_before.png"))
    diff = ImageChops.difference(a, b).convert("RGB")
    r, g, bl = diff.split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > threshold else 0)
    for x, y, w, h in ignore:
        mask.paste(0, (x, y, x + w, y + h))
    hist = mask.histogram()
    changed = hist[255] / (a.width * a.height) * 100
    bbox = mask.getbbox()
    shown = Image.blend(a.convert("L").convert("RGB"), Image.new("RGB", a.size, (0, 0, 0)), 0.55)
    shown.paste(Image.new("RGB", a.size, (255, 40, 40)), mask=mask)
    shown.save(os.path.join(out, f"{name}_diff.png"))
    labeled_pair(b, a).save(os.path.join(out, f"{name}_side-by-side.png"))
    scale = min(1.0, 1280 / a.width)
    fa, fb = (im.resize((int(im.width * scale), int(im.height * scale))) if scale < 1 else im for im in (a, b))
    lb, la = labeled_pair(fb, fb.copy(), ("before", "")), labeled_pair(fa, fa.copy(), ("after", ""))
    w = fb.width
    lb.crop((0, 0, w, lb.height)).save(os.path.join(out, f"{name}_flip.gif"), save_all=True, duration=700, loop=0,
                                       append_images=[la.crop((0, 0, w, la.height))])
    rep = {"kind": "image", "changed_percent": round(changed, 3), "threshold": threshold,
           "changed_bbox": list(bbox) if bbox else None, "size": list(a.size), "ignored": ignore}
    if note:
        rep["note"] = note
    return f"{name}_side-by-side.png", rep


def single_image(after, out, name):
    from PIL import Image
    im = Image.open(after)
    im.convert("RGB").save(os.path.join(out, f"{name}.png"))
    return f"{name}.png", {"kind": "image", "size": list(im.size)}


# ---------- video ----------

def frame_sheet(videos, labels, dest, count=4):
    """Evenly spaced frames of each video, one row per video: what an agent can look at instead of playing it."""
    from PIL import Image, ImageDraw
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for vi, (v, dur) in enumerate(videos):
            frames = []
            for i in range(count):
                t = dur * (i + 0.5) / count
                f = os.path.join(tmp, f"{vi}_{i}.png")
                ffmpeg("-ss", f"{t:.3f}", "-i", v, "-frames:v", "1", "-vf", "scale=480:-2", f)
                frames.append(Image.open(f).convert("RGB"))
            row = Image.new("RGB", (sum(f.width for f in frames) + 8 * (count - 1), frames[0].height), (24, 24, 24))
            x = 0
            for f in frames:
                row.paste(f, (x, 0))
                x += f.width + 8
            rows.append(row)
        if len(rows) == 2:
            # side by side would be too wide: stack the rows instead
            sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows) + 52), (24, 24, 24))
            d = ImageDraw.Draw(sheet)
            y = 0
            for r, lab in zip(rows, labels):
                d.text((6, y + 4), lab, fill=(230, 230, 230))
                sheet.paste(r, (0, y + 22))
                y += r.height + 30
        else:
            sheet = rows[0]
        sheet.save(dest)


def compare_videos(after, before, out, name, ia, ib):
    dest = f"{name}_compare.mp4"
    ffmpeg("-i", before, "-i", after, "-filter_complex",
           "[0:v]scale=-2:720,setsar=1,fps=30[l];[1:v]scale=-2:720,setsar=1,fps=30[r];[l][r]hstack=inputs=2[v]",
           "-map", "[v]", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", os.path.join(out, dest))
    shutil.copyfile(before, os.path.join(out, f"{name}_before" + os.path.splitext(before)[1]))
    shutil.copyfile(after, os.path.join(out, f"{name}_after" + os.path.splitext(after)[1]))
    frame_sheet([(before, ib["duration"]), (after, ia["duration"])], ("before", "after"),
                os.path.join(out, f"{name}_frames.png"))
    rep = {"kind": "video", "duration_before": round(ib["duration"], 3), "duration_after": round(ia["duration"], 3)}
    if ia.get("audio") and ib.get("audio"):
        _, rep["audio"] = compare_audio(after, before, out, f"{name}_audio")
    return dest, rep


def single_video(after, out, name, ia):
    dest = f"{name}" + os.path.splitext(after)[1]
    shutil.copyfile(after, os.path.join(out, dest))
    frame_sheet([(after, ia["duration"])], ("after",), os.path.join(out, f"{name}_frames.png"))
    rep = {"kind": "video", "duration": round(ia["duration"], 3)}
    if ia.get("audio"):
        _, rep["audio"] = single_audio(after, out, f"{name}_audio")
    return dest, rep


# ---------- audio ----------

def norm_audio(src, dest):
    ffmpeg("-i", src, "-vn", "-af", f"aresample={SR},aformat=channel_layouts={LAYOUT}", "-c:a", "pcm_s16le", dest)


def audio_stats(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        "ebur128=peak=true,silencedetect=noise=-50dB:d=0.3", "-f", "null", "-"],
                       capture_output=True, encoding="utf-8", errors="replace")
    err = r.stderr
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else ""

    def num(label):
        m = re.search(label + r":\s+(-?[\d.]+|-inf)", summary)
        return None if not m or m.group(1) == "-inf" else float(m.group(1))

    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    silence = [[round(max(s, 0), 3), round(e, 3) if e is not None else None]
               for s, e in zip(starts, ends + [None] * (len(starts) - len(ends)))]
    peak = num("Peak")
    return {"integrated_lufs": num("I"), "loudness_range_lu": num("LRA"), "true_peak_dbfs": peak,
            "clipping_risk": peak is not None and peak > -1.0, "silence": silence}


def audio_pictures(paths, labels, out, name):
    from_inputs = []
    for p in paths:
        from_inputs += ["-i", p]
    n = len(paths)
    waves = ";".join(f"[{i}:a]showwavespic=s=1200x160:split_channels=0:colors=0x66ccff[w{i}]" for i in range(n))
    specs = ";".join(f"[{i}:a]showspectrumpic=s=1000x260:mode=combined:fscale=log:legend=1[s{i}]" for i in range(n))
    if n == 2:
        ffmpeg(*from_inputs, "-filter_complex", waves + ";[w0][w1]vstack=inputs=2", "-frames:v", "1",
               os.path.join(out, f"{name}_waveform.png"))
        ffmpeg(*from_inputs, "-filter_complex", specs + ";[s0][s1]vstack=inputs=2", "-frames:v", "1",
               os.path.join(out, f"{name}_spectrum.png"))
    else:
        ffmpeg(*from_inputs, "-filter_complex", waves.replace("[w0]", ""), "-frames:v", "1",
               os.path.join(out, f"{name}_waveform.png"))
        ffmpeg(*from_inputs, "-filter_complex", specs.replace("[s0]", ""), "-frames:v", "1",
               os.path.join(out, f"{name}_spectrum.png"))


def compare_audio(after, before, out, name):
    b, a = os.path.join(out, f"{name}_before.wav"), os.path.join(out, f"{name}_after.wav")
    norm_audio(before, b), norm_audio(after, a)
    dest = f"{name}_ab.wav"
    ffmpeg("-i", b, "-f", "lavfi", "-t", "0.5", "-i", f"anullsrc=r={SR}:cl={LAYOUT}", "-i", a,
           "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1", "-c:a", "pcm_s16le", os.path.join(out, dest))
    audio_pictures([b, a], ("before", "after"), out, name)
    sb, sa = audio_stats(b), audio_stats(a)
    delta = (round(sa["integrated_lufs"] - sb["integrated_lufs"], 2)
             if sa["integrated_lufs"] is not None and sb["integrated_lufs"] is not None else None)
    return dest, {"kind": "audio", "format": f"{SR} Hz {LAYOUT} (both sides converted before measuring)",
                  "before": sb, "after": sa, "loudness_delta_lu": delta,
                  "ab_order": "before, 0.5 s silence, after"}


def single_audio(after, out, name):
    a = os.path.join(out, f"{name}.wav")
    norm_audio(after, a)
    audio_pictures([a], ("after",), out, name)
    return f"{name}.wav", {"kind": "audio", "format": f"{SR} Hz {LAYOUT}", "stats": audio_stats(a)}


# ---------- output ----------

VIEWER = """<!doctype html><meta charset="utf-8"><title>capture-result: {title}</title>
<style>body{{background:#181818;color:#ddd;font:14px system-ui;margin:16px}}h2{{margin:24px 0 8px}}
img,video{{max-width:100%;border:1px solid #333}}.row{{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-start}}
.slider{{position:relative;display:inline-block}}.slider img{{display:block}}
.slider .top{{position:absolute;top:0;left:0;clip-path:inset(0 50% 0 0)}}pre{{background:#111;padding:8px;overflow:auto}}
</style><h1>{title}</h1><p>{when}</p>{body}<h2>report.json</h2><pre>{report}</pre>
<script>
// Reload only when a newer result is written here (latest/ is overwritten in place). file:// pages cannot fetch(),
// so stamp.js is loaded as a script; it calls __stamp(value).
var first = null;
window.__stamp = function (v) {{ if (first === null) first = v; else if (v !== first) location.reload(); }};
function poll() {{ var s = document.createElement('script'); s.src = 'stamp.js?' + Date.now();
  s.onload = s.onerror = function () {{ s.remove(); }}; document.head.appendChild(s); }}
poll(); setInterval(poll, 3000);
</script>
"""


def viewer_section(name, main, rep, files):
    e = html.escape
    parts = [f"<h2>{e(name)}</h2>"]
    has = lambda f: f in files  # noqa: E731
    if rep["kind"] == "image" and has(f"{name}_before.png"):
        parts.append(f'<p>changed {rep["changed_percent"]}% {e(rep.get("note", ""))}</p>'
                     f'<p>drag: before | after</p><div class="slider" id="s-{e(name)}">'
                     f'<img src="{e(name)}_after.png"><img class="top" src="{e(name)}_before.png"></div>'
                     f'<script>(function(){{var s=document.getElementById("s-{e(name)}");'
                     f's.addEventListener("mousemove",function(ev){{var r=s.getBoundingClientRect();'
                     f'var p=Math.max(0,Math.min(100,(ev.clientX-r.left)/r.width*100));'
                     f's.querySelector(".top").style.clipPath="inset(0 "+(100-p)+"% 0 0)";}});}})();</script>'
                     f'<div class="row"><img src="{e(name)}_diff.png" width="49%"><img src="{e(name)}_flip.gif" '
                     f'width="49%"></div>')
    elif rep["kind"] == "image":
        parts.append(f'<img src="{e(main)}">')
    elif rep["kind"] == "video":
        parts.append(f'<video src="{e(main)}" controls loop muted></video><img src="{e(name)}_frames.png">')
    for suffix in ("_audio", ""):
        n = name + suffix
        for f in (f"{n}_ab.wav", f"{n}.wav"):
            if has(f):
                parts.append(f'<p>{e(f)}</p><audio src="{e(f)}" controls></audio>')
        for f in (f"{n}_waveform.png", f"{n}_spectrum.png"):
            if has(f):
                parts.append(f'<img src="{e(f)}">')
    return "\n".join(parts)


def out_root(arg):
    if arg:
        return os.path.abspath(arg), None
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, encoding="utf-8").stdout.strip()
    if not top:
        return os.path.join(tempfile.gettempdir(), "capture-result", os.path.basename(os.getcwd())), None
    exclude = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"], capture_output=True,
                             encoding="utf-8", cwd=top).stdout.strip()
    return os.path.join(top, ".capture-result"), os.path.join(top, exclude)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", required=True)
    ap.add_argument("--shot", nargs="+", action="append", required=True, metavar="NAME AFTER [BEFORE]")
    ap.add_argument("--ignore", action="append", default=[])
    ap.add_argument("--threshold", type=int, default=8)
    ap.add_argument("--out-root")
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    ignore = [tuple(int(v) for v in s.split(",")) for s in a.ignore]
    root, exclude = out_root(a.out_root)
    if exclude:
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        lines = open(exclude, encoding="utf-8").read().splitlines() if os.path.exists(exclude) else []
        if "/.capture-result/" not in lines:
            with open(exclude, "a", encoding="utf-8") as f:
                f.write("\n/.capture-result/\n")
    now = datetime.datetime.now()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", a.label).strip("-") or "result"
    out = os.path.join(root, f"{now:%Y%m%d-%H%M%S}_{slug}")
    os.makedirs(out)

    report, sections, main_file = {"label": a.label, "time": now.isoformat(timespec="seconds"), "shots": {}}, [], None
    for shot in a.shot:
        if len(shot) not in (2, 3):
            sys.exit("--shot takes NAME AFTER [BEFORE]")
        name, after, before = shot[0], shot[1], (shot[2] if len(shot) == 3 else None)
        name = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
        ia = probe(after)
        ib = probe(before) if before else None
        if ib and ib["kind"] != ia["kind"]:
            sys.exit(f"{name}: before is {ib['kind']}, after is {ia['kind']}")
        if ia["kind"] == "image":
            m, rep = compare_images(after, before, out, name, ignore, a.threshold) if before else \
                single_image(after, out, name)
        elif ia["kind"] == "video":
            m, rep = compare_videos(after, before, out, name, ia, ib) if before else single_video(after, out, name, ia)
        else:
            m, rep = compare_audio(after, before, out, name) if before else single_audio(after, out, name)
        rep["main"] = m
        rep["compared"] = bool(before)
        report["shots"][name] = rep
        main_file = main_file or m
        files = set(os.listdir(out))
        sections.append(viewer_section(name, m, rep, files))
    report["main"] = main_file

    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "stamp.js"), "w", encoding="utf-8") as f:
        f.write(f"__stamp({json.dumps(os.path.basename(out))});\n")
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(VIEWER.format(title=html.escape(a.label), when=report["time"], body="\n".join(sections),
                              report=html.escape(json.dumps(report, indent=2, ensure_ascii=False))))

    latest = os.path.join(root, "latest")
    os.makedirs(latest, exist_ok=True)
    for old in os.listdir(latest):  # a plain folder overwritten in place: an open viewer keeps the same path
        p = os.path.join(latest, old)
        if old != "stamp.js":
            shutil.rmtree(p) if os.path.isdir(p) else os.unlink(p)
    for f in os.listdir(out):
        if f != "stamp.js":
            shutil.copy2(os.path.join(out, f), os.path.join(latest, f))
    shutil.copy2(os.path.join(out, "stamp.js"), os.path.join(latest, "stamp.js"))  # last: the viewer reloads on it

    main_path = os.path.join(latest, main_file)
    print(json.dumps({"main": main_path, "viewer": os.path.join(latest, "index.html"), "folder": out,
                      "report": report}, indent=2, ensure_ascii=False))
    if a.open:
        opener = "open" if sys.platform == "darwin" else "xdg-open" if shutil.which("xdg-open") else None
        if sys.platform.startswith("win"):
            os.startfile(main_path)  # noqa: S606
        elif opener:
            subprocess.Popen([opener, main_path])


if __name__ == "__main__":
    main()
