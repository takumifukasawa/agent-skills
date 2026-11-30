#!/usr/bin/env python3
"""Count what past Claude Code sessions of one project did over and over.

    python3 -I mine-transcripts.py [--dir <transcripts dir>] [--top 60] [--samples 3] [--pattern NAME=REGEX ...]

Transcripts: <config dir>/projects/<project path with every non-alphanumeric char as "-">/*.jsonl, where
<config dir> is $CLAUDE_CONFIG_DIR, else ~/.claude. Subagents' own transcripts are read too
(<session>/subagents/*.jsonl); their Bash commands are counted in a separate table. Pass --dir when the project was opened from another path
or another profile. Only reads; prints to stdout. The output quotes real commands and prompts (paths, names):
read it locally, never paste it raw into anything published.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

SELF_MARK = "mine-transcripts"


def default_dir():
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return os.path.join(config, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))


def tool_uses(path):
    with open(path, errors="ignore") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message")
            if not isinstance(m, dict) or not isinstance(m.get("content"), list):
                continue
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    yield b.get("name", ""), b.get("input") or {}


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\n|$)", re.S)
# Double-quoted strings may span lines (commit messages); single quotes stay on one line, so a stray
# apostrophe ("don't") can't swallow the rest of the command.
QUOTED = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'[^'\n]*'", re.S)


def command_heads(cmd, words=3):
    # Heredoc bodies and quoted strings are data (scripts, commit messages), not commands: fold them first.
    cmd = HEREDOC.sub(lambda m: "<<" + m.group(2) + m.group(3), cmd)
    cmd = QUOTED.sub("Q", cmd)
    # One entry per simple command in a chain; `cd` only moves, so it is not counted.
    for part in re.split(r"&&|\|\||;|\n", cmd):
        p = part.strip()
        if not p or p.startswith("cd ") or p.startswith("#"):
            continue
        yield " ".join(p.split()[:words])


def normalize_prompt_line(line):
    line = re.sub(r"\b[A-Z]{1,4}-?\d+\b", "<ID>", line.strip())  # task ids
    line = re.sub(r"\b[0-9a-f]{7,40}\b", "<SHA>", line)
    line = re.sub(r"(~|/)[\w./-]+", "<PATH>", line)
    return line[:160]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=default_dir())
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--pattern", action="append", default=[], help="NAME=REGEX: count and sample Bash commands matching REGEX")
    a = ap.parse_args()

    sessions = glob.glob(os.path.join(a.dir, "*.jsonl"))
    subagents = glob.glob(os.path.join(a.dir, "*", "subagents", "*.jsonl"))
    files = sorted(sessions + subagents, key=os.path.getmtime)
    sub_set = set(subagents)
    if not files:
        sys.exit(f"no transcripts in {a.dir} (pass --dir; see the docstring for the layout)")

    tools, skills, agents, heads, sub_heads, prompt_lines = (collections.Counter() for _ in range(6))
    pats = [p.split("=", 1) for p in a.pattern]
    hits = collections.defaultdict(list)
    for path in files:
        for name, inp in tool_uses(path):
            if name == "Bash":
                cmd = inp.get("command", "")
                if SELF_MARK in cmd:
                    continue
                (sub_heads if path in sub_set else heads).update(command_heads(cmd))
                for pname, rx in pats:
                    if re.search(rx, cmd):
                        hits[pname].append(cmd)
            elif name == "Skill":
                skills[inp.get("skill", "")] += 1
            elif name in ("Agent", "Task"):
                agents[inp.get("subagent_type") or "(default)"] += 1
                for line in set(inp.get("prompt", "").splitlines()):
                    n = normalize_prompt_line(line)
                    if len(n) > 25:
                        prompt_lines[n] += 1
            else:
                tools[name] += 1

    print(f"# {len(sessions)} session and {len(subagents)} subagent transcripts in {a.dir}\n")
    print("## Tools (other than Bash / Skill / Agent)")
    for k, v in tools.most_common(15):
        print(f"{v:6} {k}")
    print("\n## Skills invoked")
    for k, v in skills.most_common(20):
        print(f"{v:6} {k}")
    print("\n## Subagents spawned")
    for k, v in agents.most_common(10):
        print(f"{v:6} {k}")
    print(f"\n## Bash in the main sessions: first 3 words of each command (top {a.top})")
    for k, v in heads.most_common(a.top):
        print(f"{v:6} {k}")
    print(f"\n## Bash in subagents: first 3 words of each command (top {a.top})")
    for k, v in sub_heads.most_common(a.top):
        print(f"{v:6} {k}")
    print("\n## Lines repeated across subagent prompts (boilerplate; ids, shas and paths folded)")
    for k, v in prompt_lines.most_common(30):
        if v > 1:
            print(f"{v:6} {k}")
    for pname, cmds in hits.items():
        print(f"\n## Pattern {pname}: {len(cmds)} commands; samples")
        step = max(1, len(cmds) // a.samples)
        for c in cmds[::step][: a.samples]:
            print("---")
            print(c[:1200])


if __name__ == "__main__":
    main()
