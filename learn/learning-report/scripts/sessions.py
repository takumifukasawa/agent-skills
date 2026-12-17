#!/usr/bin/env python3
"""Read Claude Code session logs (*.jsonl) for a learning report.

The logs live in <config dir>/projects/<project path with / and . turned into ->/*.jsonl. <config dir> is
$CLAUDE_CONFIG_DIR, else ~/.claude; every ~/.claude* dir is also searched, since a machine may keep several profiles.
They are deleted after cleanupPeriodDays (30 by default).

usage:
  sessions.py list [project-dir]          logs of the project, newest first: path, first..last time, turns, first prompt
  sessions.py transcript <log.jsonl>...   Markdown: what the user typed and the text Claude wrote (tools dropped)
  sessions.py questions <log.jsonl>...    user turns that look like questions, each with the start of the reply
  sessions.py media <log.jsonl>...        image / video / audio paths mentioned in the logs, and whether they still exist

The newest log of the project is usually the current session. Use the log even for the current session: after the
context was compacted, earlier questions survive only there.
"""
import glob
import json
import os
import re
import sys
from pathlib import Path

MEDIA = r"[^\s\"'`()<>\[\]]+\.(?:png|jpe?g|gif|webp|svg|exr|mp4|webm|mov|m4v|wav|mp3|ogg|flac)"
QUESTION = re.compile(
    r"[?？]|なぜ|なんで|どうして|どういう|どうやって|どうすれば|とは|って何|ってなに|違い|どこ|どれ|教えて|わからない|分からない|"
    r"知りたい|意味|仕組み|\b(?:what|why|how|where|which|explain)\b", re.I)


def project_dirs(project):
    # Claude Code names the folder after the path with every character other than a letter or digit turned into "-"
    # (older versions only turned / and . into "-"; both spellings are tried).
    path = str(Path(project).resolve())
    encs = {re.sub(r"[^A-Za-z0-9]", "-", path), re.sub(r"[/.]", "-", path)}
    roots = []
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        roots.append(Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser())
    roots += [Path(p) for p in sorted(glob.glob(str(Path.home() / ".claude*"))) if Path(p).is_dir()]
    seen, out = set(), []
    for r in roots:
        for enc in encs:
            d = (r / "projects" / enc).resolve()
            if d.is_dir() and d not in seen:
                seen.add(d)
                out.append(d)
    return out


def records(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def user_text(rec):
    c = rec.get("message", {}).get("content")
    if isinstance(c, str):
        t = c
    elif isinstance(c, list):
        t = "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    else:
        return ""
    t = t.strip()
    if not t or t.startswith("<") or t.startswith("This session is being continued") or t.startswith("Base directory for this skill"):
        return ""
    return t


def answer_text(rec):
    """The user's reply to the agent's multiple-choice question (AskUserQuestion) arrives as a tool result."""
    c = rec.get("message", {}).get("content")
    if not isinstance(c, list):
        return ""
    for x in c:
        if isinstance(x, dict) and x.get("type") == "tool_result":
            v = x.get("content")
            if isinstance(v, list):
                v = "\n".join(y.get("text", "") for y in v if isinstance(y, dict))
            if isinstance(v, str) and v.startswith("The user answered:"):
                return "(answer) " + v
    return ""


def assistant_text(rec):
    c = rec.get("message", {}).get("content")
    if not isinstance(c, list):
        return ""
    return "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text").strip()


def turns(paths):
    for p in paths:
        for rec in records(p):
            if rec.get("isSidechain") or rec.get("isCompactSummary"):
                continue
            if rec.get("type") == "user":
                t = user_text(rec) or answer_text(rec)
                if t:
                    yield "user", rec.get("timestamp", ""), t
            elif rec.get("type") == "assistant":
                t = assistant_text(rec)
                if t:
                    yield "assistant", rec.get("timestamp", ""), t


def cmd_list(args):
    project = args[0] if args else os.getcwd()
    dirs = project_dirs(project)
    if not dirs:
        sys.exit(f"no session logs for {project} under $CLAUDE_CONFIG_DIR or ~/.claude*")
    logs = sorted((f for d in dirs for f in d.glob("*.jsonl")), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in logs:
        ts = [r.get("timestamp") for r in records(f) if r.get("timestamp")]
        us = [t for k, _, t in turns([f]) if k == "user"]
        first = us[0].replace("\n", " ")[:80] if us else ""
        print(f"{f}\t{ts[0] if ts else '?'} .. {ts[-1] if ts else '?'}\t{len(us)} user turns\t{first}")


def cmd_transcript(paths):
    for kind, ts, t in turns(paths):
        head = "### user" if kind == "user" else "#### Claude"
        print(f"{head}  {ts}\n\n{t}\n")


def cmd_questions(paths):
    pending = None
    for kind, ts, t in turns(paths):
        if kind == "user":
            if pending:
                print(pending + "\n")
            pending = f"## {ts}\n\n> " + t.replace("\n", "\n> ") if QUESTION.search(t) else None
        elif pending:
            print(pending + "\n\nreply: " + t[:400].replace("\n", " ") + "\n")
            pending = None
    if pending:
        print(pending + "\n")


def cmd_media(paths):
    found = {}
    for p in paths:
        for m in re.findall(MEDIA, Path(p).read_text(encoding="utf-8", errors="replace"), re.I):
            m = m.replace("\\/", "/")
            found.setdefault(m, 0)
            found[m] += 1
    for m, n in sorted(found.items()):
        path = Path(os.path.expanduser(m))
        state = "exists" if path.is_absolute() and path.exists() else ("missing" if path.is_absolute() else "relative")
        print(f"{state}\t{n}x\t{m}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "list":
        cmd_list(args)
    elif cmd in ("transcript", "questions", "media"):
        if not args:
            sys.exit(f"usage: sessions.py {cmd} <log.jsonl>...")
        {"transcript": cmd_transcript, "questions": cmd_questions, "media": cmd_media}[cmd](args)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
