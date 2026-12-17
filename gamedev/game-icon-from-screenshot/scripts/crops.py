#!/usr/bin/env python3
"""Cut icon compositions out of the full frames frames.cjs shot: every frame x every crop.

    python3 crops.py <framesDir> <crops.json> <outDir> [--only 'side-*'] [--size 512]

crops.json: a list. Lengths are multiples of the anchor's size, measured from the anchor point.
  [{"name": "base",  "size": 1.25, "dx": 0.14, "dy": -0.34, "label": "基準"},
   {"name": "close", "size": 1.0,  "dx": 0.24, "dy": -0.33, "label": "右へ · 寄り"}]
  size: side of the square (smaller = closer)   dx > 0: the crop moves right   dy < 0: it moves up
  frames (optional): glob of frame names this crop is for

Writes to outDir:
  <frame>-<crop>.png   the icons
  sheet.png            numbered, each also at 48 px: an icon is mostly seen that small
  group.json           a picker group (game-store-assets: build_picker.py <spec> <out> --add group.json)
A crop that runs past the frame is moved back inside, and said so. One whose source is narrower than
the output is upscaled, and said so too.
"""
import argparse
import fnmatch
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for f in ("/System/Library/Fonts/Helvetica.ttc", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(items, out, cols=5, big=200, small=48):
    pad, head = 14, 22
    cw, ch = big + small + pad * 2, big + head + pad
    rows = -(-len(items) // cols)
    im = Image.new("RGB", (cw * min(cols, len(items)) + pad, ch * rows + pad), "#18181c")
    d = ImageDraw.Draw(im)
    for i, (name, path) in enumerate(items):
        x, y = pad + (i % cols) * cw, pad + (i // cols) * ch
        src = Image.open(path)
        d.text((x, y), f"{i + 1:02d} {name}", fill="#ffe27a", font=font(14))
        im.paste(src.resize((big, big), Image.LANCZOS), (x, y + head))
        im.paste(src.resize((small, small), Image.LANCZOS), (x + big + 6, y + head))
    im.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("crops")
    ap.add_argument("out")
    ap.add_argument("--only", default="*", help="glob of frame names")
    ap.add_argument("--size", type=int, default=512)
    a = ap.parse_args()
    frames = [f for f in json.load(open(os.path.join(a.frames, "frames.json"), encoding="utf-8"))
              if fnmatch.fnmatch(f["file"][:-4], a.only)]
    crops = json.load(open(a.crops, encoding="utf-8"))
    os.makedirs(a.out, exist_ok=True)
    made, items = [], []
    for f in frames:
        stem = f["file"][:-4]
        im = Image.open(os.path.join(a.frames, f["file"])).convert("RGB")
        k, an = f["scale"], f["anchor"]
        for c in crops:
            if not fnmatch.fnmatch(stem, c.get("frames", "*")):
                continue
            name = f"{stem}-{c['name']}"
            side = c["size"] * an["size"] * k
            if side > min(im.size):
                print(f"[crops] {name}: larger than the frame, cut to fit")
                side = min(im.size)
            x = (an["x"] + c.get("dx", 0) * an["size"]) * k - side / 2
            y = (an["y"] + c.get("dy", 0) * an["size"]) * k - side / 2
            nx, ny = min(max(x, 0), im.width - side), min(max(y, 0), im.height - side)
            if abs(nx - x) > 1 or abs(ny - y) > 1:
                print(f"[crops] {name}: past the frame's edge, moved by {nx - x:+.0f}, {ny - y:+.0f} px")
            if side < a.size:
                print(f"[crops] {name}: upscaled from {side:.0f} px (raise `scale` in the frames config)")
            path = os.path.join(a.out, name + ".png")
            im.crop(tuple(round(v) for v in (nx, ny, nx + side, ny + side))).resize((a.size, a.size), Image.LANCZOS).save(path)
            made.append((name, path))
            items.append({"id": name, "path": name + ".png", "label": f"{c.get('label', c['name'])} · {stem}"})
    if not made:
        sys.exit("[crops] nothing matched")
    sheet(made, os.path.join(a.out, "sheet.png"))
    group = {"id": os.path.basename(os.path.abspath(a.out)), "type": "image", "pick": "icon", "mode": "single",
             "title": "アイコン候補", "sub": f"{a.size}×{a.size}", "trayLabel": "アイコン", "aspect": "1/1", "minCol": 150,
             "thumbWidth": 512, "items": items}
    with open(os.path.join(a.out, "group.json"), "w", encoding="utf-8") as fp:
        json.dump(group, fp, ensure_ascii=False, indent=1)
    print(f"[crops] {len(made)} icons, sheet.png and group.json in {a.out}")


if __name__ == "__main__":
    main()
