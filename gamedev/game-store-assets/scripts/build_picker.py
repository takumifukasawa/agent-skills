#!/usr/bin/env python3
"""Build the store-asset picker page (an Artifact the user ticks) from a JSON spec.

    python3 build_picker.py picker.json out.html
    python3 build_picker.py picker.json out.html --add icons/group.json   # more candidates, then build

The page shows candidate images and text options in groups; the user ticks what to use, reorders multi picks
(screenshots = upload order), leaves comments per group plus an overall instruction, and copies text with a button.
Every change is saved to the Artifact's db document `doc` (default "picks/current"), which Claude reads back with
ArtifactData (action "get"). Publish the result with the Artifact tool and capabilities {"db": {}}.

Spec (paths are relative to the spec file):

{
  "title": "My Game ストア画像",               # <title>: a short name
  "heading": "My Game ストア画像の選定",         # optional h1 (defaults to title)
  "eyebrow": "Google Play · ストア掲載用",
  "lead": "One or two sentences on how to choose.",
  "doc": "picks/current",
  "search": "One or two sentences on what this page is.",   # optional: <meta name="claude:search">
  "groups": [
    {"id": "shots", "type": "image", "pick": "screens", "mode": "multi", "max": 8,
     "title": "スクリーンショット候補", "sub": "1080×1920", "trayLabel": "スクリーンショット",
     "aspect": "9/16", "minCol": 160, "thumbWidth": 540,
     "noteKey": "shotsNote", "noteLabel": "スクショへのコメント（Claude への指示）",
     "items": [{"id": "stage1-03", "path": "shots/stage1-03.png", "label": "ステージ 1 · 中盤", "rec": true}, ...]},
    {"id": "feature", "type": "image", "pick": "feature", "mode": "single", "aspect": "1024/500", "minCol": 300, ...},
    {"id": "retakes", "type": "image", "pick": "feature", ...},     # same pick key = one choice across both grids
    {"id": "icon", "type": "image", "pick": "icon", "mode": "single", "aspect": "1/1", "minCol": 160, "thumbWidth": 512, ...},
    {"id": "short", "type": "text", "pick": "shortDesc", "limit": 80, "title": "簡単な説明",
     "items": [{"id": "A", "text": "English text to submit", "translation": "日本語訳"}]},
    {"id": "full", "type": "text", "pick": "fullDesc", "limit": 4000, "long": true, ...}
  ],
  "choices": [{"key": "titleText", "legend": "フィーチャーグラフィックの文字",
               "options": [{"value": "none", "label": "ゲーム画面だけ"}, {"value": "title", "label": "タイトルを入れる"}]}]
}

--add puts a group (a JSON file; its image paths are relative to that file) above the other groups with the same pick
key, takes "rec" off the older ones when the new group recommends something, and writes the spec back. Numbers the
user has already seen stay as they were.

Item numbers ("no") default to a per-group prefix + index (S01, F01, ...; set "prefix" on the group; a letter that is
taken moves on to a free one). The build prints number -> id -> file: name items to the user from that list, not by
counting. Images are embedded as JPEG data URIs (thumbWidth px wide, default 540; quality 82) - keep the page under ~12 MB.
"""
import argparse
import base64
import html as htmllib
import io
import json
import os
import string
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "picker", "picker.template.html")


def data_uri(path, width):
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def validate(spec):
    """Keys share one saved document: pick / choice / note keys must not collide, ids must be unique per pick."""
    keys, modes, ids = {"note": "overall note", "updatedAt": "save time"}, {}, {}
    def claim(k, what):
        if k in keys and not (what.startswith("pick ") and keys[k] == what):
            sys.exit(f"[build_picker] key '{k}' used twice ({keys[k]} / {what})")
        keys[k] = what
    for g in spec["groups"]:
        claim(g["pick"], "pick " + g["pick"])
        mode = g.get("mode", "single")
        if modes.setdefault(g["pick"], mode) != mode:
            sys.exit(f"[build_picker] groups sharing pick '{g['pick']}' must have the same mode")
        if g.get("noteKey"):
            claim(g["noteKey"], "note of group " + g["id"])
        for it in g["items"]:
            if it["id"] in ids.setdefault(g["pick"], set()):
                sys.exit(f"[build_picker] item id '{it['id']}' appears twice under pick '{g['pick']}'")
            ids[g["pick"]].add(it["id"])
    for c in spec.get("choices", []):
        claim(c["key"], "choice " + c["key"])


def set_prefixes(groups):
    """Give every image group its own prefix, so a number means one item on the page."""
    taken = {}
    for g in groups:
        if g.get("prefix"):
            if g["prefix"] in taken:
                sys.exit(f"[build_picker] prefix '{g['prefix']}' used by groups '{taken[g['prefix']]}' and '{g['id']}'")
            taken[g["prefix"]] = g["id"]
    for g in groups:
        if g["type"] == "image" and "prefix" not in g:
            free = [c for c in g["id"][:1].upper() + string.ascii_uppercase if c not in taken]
            if not free:
                sys.exit("[build_picker] no free prefix letter: set \"prefix\" on the groups")
            g["prefix"] = free[0]
            taken[free[0]] = g["id"]


def add_group(spec, spec_path, group_path):
    """Insert a group above the ones with its pick key; its image paths become relative to the spec."""
    group = json.load(open(group_path, encoding="utf-8"))
    if any(g["id"] == group["id"] for g in spec["groups"]):
        sys.exit(f"[build_picker] group id '{group['id']}' is already in the spec")
    set_prefixes(spec["groups"])  # fix the numbers already shown before the new group takes a letter
    src, dst = os.path.dirname(os.path.abspath(group_path)), os.path.dirname(os.path.abspath(spec_path))
    for it in group["items"]:
        if "path" in it:
            it["path"] = os.path.relpath(os.path.join(src, it["path"]), dst)
    same = [i for i, g in enumerate(spec["groups"]) if g["pick"] == group["pick"]]
    if any(it.get("rec") for it in group["items"]):
        for i in same:
            for it in spec["groups"][i]["items"]:
                it.pop("rec", None)
    spec["groups"].insert(same[0] if same else len(spec["groups"]), group)
    set_prefixes(spec["groups"])


def main():
    ap = argparse.ArgumentParser(usage="build_picker.py <spec.json> <out.html> [--add group.json]")
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--add", metavar="group.json")
    args = ap.parse_args()
    spec_path, out = args.spec, args.out
    base = os.path.dirname(os.path.abspath(spec_path))
    spec = json.load(open(spec_path, encoding="utf-8"))
    if args.add:
        add_group(spec, spec_path, args.add)
    validate(spec)
    set_prefixes(spec["groups"])
    if args.add:
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=1)
    for g in spec["groups"]:
        g.setdefault("mode", "single")
        prefix = g.get("prefix", "")
        for i, it in enumerate(g["items"]):
            it.setdefault("no", f"{prefix}{i + 1:02d}" if prefix else it["id"])
            if g["type"] == "image":
                path = os.path.join(base, it.pop("path"))
                it.setdefault("file", os.path.basename(path))
                it.setdefault("label", it["file"])
                it["src"] = data_uri(path, g.get("thumbWidth", 540))
    html = open(TEMPLATE, encoding="utf-8").read()
    html = html.replace("/*TITLE*/", htmllib.escape(spec.get("title", "Store assets")))
    search = spec.pop("search", "")
    tag = f'\n<meta name="claude:search" content="{htmllib.escape(search, quote=True)}">' if search else ""
    html = html.replace("<!--SEARCH-->", tag)
    html = html.replace("/*SPEC*/{}", json.dumps(spec, ensure_ascii=False).replace("</", "<\\/"))
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    mb = len(html.encode()) / 1e6
    for g in spec["groups"]:
        for it in g["items"]:
            print(f"  {it['no']}  {it['id']}  {it.get('file', '')}" + ("  (rec)" if it.get("rec") else ""))
    print(f"[build_picker] {out} ({mb:.1f} MB)" + ("  WARNING: over 12 MB, lower thumbWidth" if mb > 12 else ""))


if __name__ == "__main__":
    main()
