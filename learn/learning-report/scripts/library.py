#!/usr/bin/env python3
"""A local document library: Markdown + assets are the model, HTML built from a shared theme is the view.

Layout of a library root:
  docs/<YYYY-MM-DD>-<slug>/index.md   one document (front matter + Markdown); its media under assets/
  theme/                              page.html, index.html, style.css: copied from the skill on init, owned by
                                      the user afterwards. Edit them and run `build` to restyle every document.
  site/                               generated; safe to delete. site/index.html lists every document.

The root is found from $LEARNING_REPORT_DIR, else from ${XDG_CONFIG_HOME:-~/.config}/learning-report/config.json
({"root": "..."}), which `init` writes. It is shared by every agent profile on the machine.

usage:
  library.py where                         print the root (exit 1 if none is set up)
  library.py init <dir>                    create a library at <dir> and remember it
  library.py new <slug> --title T [--kind K] [--date YYYY-MM-DD]
                                           create docs/<date>-<slug>/ from the template; print its index.md path
  library.py list [--json]                 every document: date, kind, title, tags, path
  library.py build                         render every document and the index into site/
  library.py theme-reset                   overwrite theme/ with the skill's default theme (asks nothing; back up first)

build needs the `markdown` package: run as `uv run --with markdown python library.py build`.
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "learning-report" / "config.json"
VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def root():
    env = os.environ.get("LEARNING_REPORT_DIR")
    if env:
        return Path(env).expanduser()
    if CONFIG.is_file():
        r = json.loads(CONFIG.read_text()).get("root")
        if r:
            return Path(r).expanduser()
    die(f"no library set up: set LEARNING_REPORT_DIR or run `library.py init <dir>` (config: {CONFIG})")


def front_matter(text):
    """Simple YAML subset: `key: value` and `key: [a, b]`. Returns (meta, body)."""
    meta = {}
    if not text.startswith("---\n"):
        return meta, text
    end = text.find("\n---", 4)
    if end < 0:
        return meta, text
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            v = v.strip("'\"")
        meta[k] = v
    return meta, text[end + 4:].lstrip("\n")


def docs(r):
    out = []
    for md in sorted((r / "docs").glob("*/index.md")):
        meta, body = front_matter(md.read_text(encoding="utf-8"))
        folder = md.parent.name
        tags = []
        for k in ("tools", "topics", "tags"):
            v = meta.get(k, [])
            tags += v if isinstance(v, list) else [v]
        out.append({
            "id": folder,
            "title": meta.get("title") or folder,
            "date": str(meta.get("date") or folder[:10]),
            "kind": meta.get("kind", "note"),
            "project": meta.get("project", ""),
            "summary": meta.get("summary", ""),
            "cover": meta.get("cover", ""),
            "tags": sorted(set(t for t in tags if t)),
            "path": str(md),
            "_meta": meta,
            "_body": body,
        })
    out.sort(key=lambda d: (d["date"], d["id"]), reverse=True)
    return out


def cmd_init(args):
    if not args:
        die("usage: library.py init <dir>")
    r = Path(args[0]).expanduser().resolve()
    (r / "docs").mkdir(parents=True, exist_ok=True)
    if not (r / "theme").exists():
        shutil.copytree(SKILL_DIR / "assets" / "theme", r / "theme")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({"root": str(r)}, indent=2) + "\n")
    print(r)


def opt(args, name, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            die(f"{name} needs a value")
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return default


def cmd_new(args):
    title = opt(args, "--title")
    kind = opt(args, "--kind", "learning-report")
    date = opt(args, "--date", dt.date.today().isoformat())
    if not args or not title:
        die("usage: library.py new <slug> --title T [--kind K] [--date YYYY-MM-DD]")
    slug = re.sub(r"[^a-z0-9-]+", "-", args[0].lower()).strip("-")
    if not slug:
        die("the slug needs ASCII letters or digits (e.g. noise-displacement)")
    d = root() / "docs" / f"{date}-{slug}"
    if d.exists():
        die(f"already exists: {d}")
    (d / "assets").mkdir(parents=True)
    tpl = (SKILL_DIR / "assets" / "template.md").read_text(encoding="utf-8")
    tpl = tpl.replace("{{title}}", title).replace("{{date}}", date).replace("{{kind}}", kind)
    (d / "index.md").write_text(tpl, encoding="utf-8")
    print(d / "index.md")


def cmd_list(args):
    ds = docs(root())
    if "--json" in args:
        print(json.dumps([{k: v for k, v in d.items() if not k.startswith("_")} for d in ds], ensure_ascii=False, indent=2))
        return
    for d in ds:
        print(f"{d['date']}\t{d['kind']}\t{d['title']}\t{','.join(d['tags'])}\t{d['path']}")


def rewrite_urls(h, prefix):
    """Point relative src/href/poster at the document folder (the model), so media are not copied into site/."""
    def fix(m):
        attr, q, url = m.group(1), m.group(2), m.group(3)
        if re.match(r"^([a-z][a-z0-9+.-]*:|#|/)", url, re.I):
            return m.group(0)
        return f"{attr}={q}{prefix}{url}{q}"
    return re.sub(r'\b(src|href|poster)=(["\'])(.*?)\2', fix, h)


def figures(h):
    """A paragraph holding only one image becomes a figure; an image whose src is a video becomes <video>."""
    def media(src, alt):
        if src.lower().endswith(VIDEO_EXT):
            return f'<video src="{src}" controls loop muted playsinline preload="metadata"></video>'
        return f'<img src="{src}" alt="{alt}" loading="lazy">'

    def fig(m):
        attrs = m.group(1)
        src = re.search(r'src="([^"]*)"', attrs)
        alt = re.search(r'alt="([^"]*)"', attrs)
        src, alt = (src.group(1) if src else ""), (alt.group(1) if alt else "")
        cap = f"<figcaption>{alt}</figcaption>" if alt else ""
        return f"<figure>{media(src, alt)}{cap}</figure>"

    h = re.sub(r"<p>\s*<img([^>]*)/?>\s*</p>", fig, h)
    return re.sub(r'<img([^>]*src="[^"]*(?:' + "|".join(re.escape(e) for e in VIDEO_EXT) + r')"[^>]*)/?>',
                  lambda m: media(re.search(r'src="([^"]*)"', m.group(1)).group(1), ""), h, flags=re.I)


def fill(tpl, values):
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), ""), tpl)


def cmd_build(args):
    try:
        import markdown
    except ImportError:
        die("needs the markdown package: uv run --with markdown python library.py build")
    r = root()
    theme = r / "theme"
    if not theme.exists():
        shutil.copytree(SKILL_DIR / "assets" / "theme", theme)
    site = r / "site"
    site.mkdir(exist_ok=True)
    # everything in the theme except the two templates (style.css, fonts/, images/, scripts) goes next to the pages
    for f in theme.iterdir():
        if f.is_dir():
            shutil.copytree(f, site / f.name, dirs_exist_ok=True)
        elif f.name not in ("page.html", "index.html"):
            shutil.copy2(f, site / f.name)
    page_tpl = (theme / "page.html").read_text(encoding="utf-8")
    index_tpl = (theme / "index.html").read_text(encoding="utf-8")
    ds = docs(r)
    for d in ds:
        md = markdown.Markdown(extensions=["extra", "toc", "sane_lists"], extension_configs={"toc": {"toc_depth": "2-3"}})
        body = md.convert(d["_body"])
        body = rewrite_urls(figures(body), f"../docs/{d['id']}/")
        tags = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in d["tags"])
        out = fill(page_tpl, {
            "title": html.escape(d["title"]), "date": d["date"], "kind": html.escape(d["kind"]),
            "project": html.escape(d["project"]), "summary": html.escape(d["summary"]), "tags": tags,
            "toc": md.toc, "body": body, "source": f"../docs/{d['id']}/index.md",
        })
        (site / f"{d['id']}.html").write_text(out, encoding="utf-8")
    entries = []
    for d in ds:
        e = {k: v for k, v in d.items() if not k.startswith("_") and k != "path"}
        e["href"] = f"{d['id']}.html"
        e["cover"] = f"../docs/{d['id']}/{d['cover']}" if d["cover"] else ""
        entries.append(e)
    data = json.dumps(entries, ensure_ascii=False).replace("</", "<\\/")
    (site / "index.html").write_text(fill(index_tpl, {"docs_json": data, "count": str(len(ds))}), encoding="utf-8")
    print(site / "index.html")


def cmd_theme_reset(args):
    r = root()
    if (r / "theme").exists():
        shutil.rmtree(r / "theme")
    shutil.copytree(SKILL_DIR / "assets" / "theme", r / "theme")
    print(r / "theme")


def main():
    if len(sys.argv) < 2:
        die(__doc__, 2)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "where":
        print(root())
    elif cmd == "init":
        cmd_init(args)
    elif cmd == "new":
        cmd_new(args)
    elif cmd == "list":
        cmd_list(args)
    elif cmd == "build":
        cmd_build(args)
    elif cmd == "theme-reset":
        cmd_theme_reset(args)
    else:
        die(__doc__, 2)


if __name__ == "__main__":
    main()
