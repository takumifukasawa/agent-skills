#!/usr/bin/env python3
"""Record the working tree as a "before" state, and check it out later to capture what things looked like then.

    python baseline.py record [--name N]          snapshot the working tree now (tracked + untracked, not ignored)
    python baseline.py list                       recorded baselines
    python baseline.py worktree DIR [--name N | --rev REV]
                                                  check a baseline (or any revision) out into a new worktree
    python baseline.py remove DIR                 remove such a worktree
    python baseline.py clean [--name N]           delete recorded baselines

record does not touch the working tree, the index or the stash: it builds a tree with a temporary index (a copy of
the real one, then `git add -A`), wraps it in a commit whose parent is HEAD, and keeps it under
refs/capture-result/<name>. Unlike HEAD, that snapshot includes the user's uncommitted changes, so the before/after
difference is only the work done after it. Refs under refs/capture-result/ are not pushed by a plain `git push`.

Ignored files (node_modules, build output, .env, an engine's Library/ or DerivedDataCache/) are not in the snapshot:
a worktree made from it needs the project's own setup before it runs.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

PREFIX = "refs/capture-result/"


def git(*args, env=None, check=True):
    r = subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace",
                       env={**os.environ, **(env or {})})
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def record(name):
    head = git("rev-parse", "--verify", "-q", "HEAD", check=False)
    index = git("rev-parse", "--git-path", "index")
    fd, tmp = tempfile.mkstemp(prefix="capture-result-index-")
    os.close(fd)
    try:
        if os.path.exists(index):
            shutil.copyfile(index, tmp)  # start from the real index: only changed files get hashed again
        else:
            os.unlink(tmp)
        env = {"GIT_INDEX_FILE": tmp}
        git("add", "-A", env=env)
        tree = git("write-tree", env=env)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    args = ["commit-tree", tree, "-m", f"capture-result baseline {name}"] + (["-p", head] if head else [])
    commit = git(*args, env={"GIT_AUTHOR_NAME": "capture-result", "GIT_AUTHOR_EMAIL": "capture-result@localhost",
                             "GIT_COMMITTER_NAME": "capture-result",
                             "GIT_COMMITTER_EMAIL": "capture-result@localhost"})
    git("update-ref", PREFIX + name, commit)
    dirty = not head or git("rev-parse", head + "^{tree}") != tree
    print(f"baseline '{name}' = {commit[:12]}" + (" (includes uncommitted changes)" if dirty else " (same as HEAD)"))


def resolve(name, rev):
    if rev:
        return git("rev-parse", "--verify", rev + "^{commit}")
    c = git("rev-parse", "--verify", "-q", PREFIX + name, check=False)
    if not c:
        sys.exit(f"no baseline '{name}': run `baseline.py record` first, or pass --rev")
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("record")
    p.add_argument("--name", default="default")
    sub.add_parser("list")
    p = sub.add_parser("worktree")
    p.add_argument("dir")
    p.add_argument("--name", default="default")
    p.add_argument("--rev")
    p = sub.add_parser("remove")
    p.add_argument("dir")
    p = sub.add_parser("clean")
    p.add_argument("--name")
    a = ap.parse_args()
    if not git("rev-parse", "--show-toplevel", check=False):
        sys.exit("not inside a git repo: capture the before state first instead (see SKILL.md)")
    if a.cmd == "record":
        record(a.name)
    elif a.cmd == "list":
        out = git("for-each-ref", "--format=%(refname:strip=2) %(objectname:short) %(creatordate:iso)", PREFIX)
        print(out or "(no baselines)")
    elif a.cmd == "worktree":
        commit = resolve(a.name, a.rev)
        git("worktree", "add", "--detach", a.dir, commit)
        print(f"worktree {os.path.abspath(a.dir)} at {commit[:12]}. Ignored files are not there: run the "
              f"project's setup (install dependencies, copy local config) before starting it.")
    elif a.cmd == "remove":
        git("worktree", "remove", "--force", a.dir)
        print(f"removed {a.dir}")
    elif a.cmd == "clean":
        refs = [PREFIX + a.name] if a.name else git("for-each-ref", "--format=%(refname)", PREFIX).split()
        for r in refs:
            git("update-ref", "-d", r, check=False)
        print(f"deleted {len(refs)} baseline(s)")


if __name__ == "__main__":
    main()
