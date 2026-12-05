#!/usr/bin/env python3
"""Git hook entry point for leak-audit: a fast check that runs on every push / commit, whether or not an agent
remembers to audit. Normally called through assets/leak-audit-hook.sh, which finds this file on each machine.

    python hook.py pre-push <remote> [<url>]   (git passes the pushed refs on stdin)
    python hook.py commit-msg <message-file>
    python hook.py pre-commit
    python hook.py pretool                     (an agent's PreToolUse hook passes its JSON on stdin)

pre-push is the gate that matters: cherry-pick, rebase and merges do not run pre-commit, and most leaks travel
in commit messages and branch names, which pre-commit never sees. It checks, for each pushed ref, the commits
the remote does not have yet (content, messages, file names) and the ref name. commit-msg and pre-commit give
earlier feedback on ordinary commits.

Each mode runs scan.py (generic rules + the private terms in .public-check.local) and, when installed, gitleaks
(vendor token formats). It exits non-zero on a hit, with what to change. A missing gitleaks or terms file is a
warning, never silent; LEAK_AUDIT_STRICT=1 turns a missing gitleaks into a failure.

pretool is the gate for text that never goes through git: issue / PR titles, bodies and comments posted with
`gh`. Claude Code and Codex both send a PreToolUse JSON ({"tool_name": "Bash", "tool_input": {"command": ...},
"cwd": ...}); for `gh issue|pr ... create|edit|comment|review|merge|close|reopen`, `gh release create|edit`,
`gh gist create` and `gh api` calls that send fields, it scans the published values (--title, --body, -f ...) and
every file they are read from (--body-file, -F, @file, the gist's files) -- only those words of the gh command,
not the rest of the shell line -- and answers with a "deny" decision listing the hits. Anything else passes silently. It scans in the command's cwd, so that repo's .public-check.local applies.

False positives: add a regex for the line to .leak-audit-allow (committed; public text only). Private terms
cannot be allowed that way.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ZERO = "0" * 40
STRICT = os.environ.get("LEAK_AUDIT_STRICT") == "1"

FIX = {
    "pre-push": "Nothing was pushed. Fix the commits above, then push again:\n"
                "  - content or message: `git rebase -i <base>` and edit / reword the commit "
                "(`git commit --amend` for the last one)\n"
                "  - branch name: `git branch -m <neutral-name>` and push that instead\n"
                "  - a false positive in public text: add a regex for the line to .leak-audit-allow",
    "commit-msg": "The commit was not made. Reword the message (your text is kept in .git/COMMIT_EDITMSG):\n"
                  "  git commit -e -F .git/COMMIT_EDITMSG",
    "pre-commit": "The commit was not made. Reword the lines above, or unstage the file "
                  "(`git restore --staged <file>`), then commit again.",
}


def scan(*args):
    return subprocess.run([sys.executable, os.path.join(HERE, "scan.py"), "--quiet", *args]).returncode


def gitleaks(*args):
    """0 clean, 1 leaks, 2 error / missing-and-strict."""
    if not shutil.which("gitleaks"):
        print("[leak-audit] warning: gitleaks is not installed, vendor token formats were NOT checked "
              "(brew install gitleaks / scoop install gitleaks)." + (" LEAK_AUDIT_STRICT=1: failing." if STRICT else ""),
              file=sys.stderr)
        return 2 if STRICT else 0
    r = subprocess.run(["gitleaks", "git", *args, "--redact", "--no-banner", "--exit-code", "99", "-v", "."],
                       capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode == 0:
        return 0
    if r.returncode == 99:
        print("\n[gitleaks] secrets found:\n" + r.stdout.strip(), flush=True)
        return 1
    print(f"[leak-audit] gitleaks failed (exit {r.returncode}), NOT checked: {r.stderr.strip()[-200:]}", file=sys.stderr)
    return 2 if STRICT else 0


def pre_push(remote):
    """0 clean, 1 hits, 2 a check could not run (strict)."""
    bad = 0
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        local_ref, local_sha, remote_ref, remote_sha = parts
        if local_sha == ZERO:
            continue  # deleting a remote ref publishes nothing
        # New branch: everything the remote does not have yet. Existing branch: what is new since its tip.
        revs = f"{local_sha} --not --remotes={remote}" if remote_sha == ZERO else f"{remote_sha}..{local_sha}"
        if remote_sha != ZERO and subprocess.run(["git", "cat-file", "-e", remote_sha],
                                                 capture_output=True).returncode != 0:
            revs = f"{local_sha} --not --remotes={remote}"  # force push over a tip we do not have
        print(f"[leak-audit] pre-push: {remote_ref} ({revs})", file=sys.stderr)
        bad |= 1 if scan("--range", revs, "--ref", remote_ref) != 0 else 0
        bad |= gitleaks(f"--log-opts={revs}")
    return bad


SHELL_OPS = {"&&", "||", ";", "|", "&", "(", ")", ";;", "|&"}
GH_ACTIONS = {
    "issue": {"create", "new", "edit", "comment", "close", "reopen"},
    "pr": {"create", "new", "edit", "comment", "review", "merge", "close", "reopen"},
    "release": {"create", "new", "edit"},
    "gist": {"create", "new"},
}
# Flags whose value is published text, per gh command group ("api" = gh api). -d is --draft (no value) on pr.
TEXT_FLAGS = {
    "issue": {"--title", "-t", "--body", "-b", "--comment", "-c"},
    "pr": {"--title", "-t", "--body", "-b", "--subject", "--head", "-H", "--comment", "-c"},
    "release": {"--title", "-t", "--notes", "-n"},
    "gist": {"--desc", "-d", "--filename", "-f"},
    "api": {"-f", "--raw-field", "-F", "--field"},
}
# Flags whose value is a file the published text is read from.
FILE_FLAGS = {
    "issue": {"--body-file", "-F"},
    "pr": {"--body-file", "-F"},
    "release": {"--notes-file", "-F"},
    "gist": set(),
    "api": {"--input"},
}
API_FIELD_FLAGS = {"-f", "--raw-field", "-F", "--field", "--input"}


def gh_segments(command):
    """The gh commands in a shell line that publish text, as (group, words after `gh <group> [<action>]`).
    Only words of the gh command itself are returned: whatever else the line runs (cd, ls -t <home path>, env
    vars) is not published."""
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        words = list(lex)
    except ValueError:
        words = command.split()
    segs, cur = [], []
    for w in words + [";"]:
        if w in SHELL_OPS or w.startswith("<<") or w in ("<", ">", ">>"):
            segs.append(cur)
            cur = []
        else:
            cur.append(w)
    out = []
    for seg in segs:
        if "gh" not in seg:
            continue
        rest = seg[seg.index("gh") + 1:]
        if len(rest) >= 2 and rest[0] in GH_ACTIONS and rest[1] in GH_ACTIONS[rest[0]]:
            out.append((rest[0], rest[2:]))
        elif rest[:1] == ["api"] and any(w.partition("=")[0] in API_FIELD_FLAGS for w in rest[1:]):
            out.append(("api", rest[1:]))
    return out


def read_published_file(f, cwd):
    if not f or f == "-":
        return "(text read from stdin: not scanned)"
    path = os.path.expanduser(f)
    path = path if os.path.isabs(path) else os.path.join(cwd, path)
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return f"(file not readable, not scanned: {f})"


def published_parts(command, cwd):
    """The text gh commands in this shell line publish: values of --title / --body / --notes / -f ..., files they
    read them from (--body-file X, -F X, -F key=@X, --input X), the branch they name, and the files a gist
    publishes. Paths and the rest of the shell line are not published, so they are not scanned."""
    out = []
    for group, words in gh_segments(command):
        text_flags, file_flags = TEXT_FLAGS[group], FILE_FLAGS[group]
        i = 0
        while i < len(words):
            w = words[i]
            flag, eq, val = w.partition("=") if w.startswith("--") else (w, "", "")
            if flag in text_flags or flag in file_flags:
                if not eq:
                    i += 1
                    val = words[i] if i < len(words) else ""
                if group == "api" and flag != "--input":
                    val = val.split("=", 1)[1] if "=" in val else val  # key=value: the value is published
                    out.append(read_published_file(val[1:], cwd) if val.startswith("@") else val)
                elif flag in file_flags:
                    out.append(read_published_file(val, cwd))
                else:
                    out.append(val)
            elif group == "gist" and not w.startswith("-"):
                out.append(read_published_file(w, cwd))  # gist create <file>...: the files are published
            elif group == "gist" and w == "-":
                out.append(read_published_file("-", cwd))
            i += 1
    return out


def pretool():
    """PreToolUse gate for gh posts. Prints a deny decision on hits; 0 always (a broken hook must not wedge)."""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if not isinstance(payload, dict):
            return 0
        tool_input = payload.get("tool_input")
        command = tool_input.get("command") if isinstance(tool_input, dict) else None
        if isinstance(command, list):
            command = shlex.join(str(w) for w in command)
        if payload.get("tool_name") not in ("Bash", "shell", None) or not isinstance(command, str):
            return 0
        cwd = payload.get("cwd") or os.getcwd()
        if not os.path.isdir(cwd):
            cwd = os.getcwd()
        parts = published_parts(command, cwd)
        if not parts:
            return 0
        found = scan_published("\n".join(parts), cwd)
    except Exception as e:  # noqa: BLE001 -- never wedge the agent; say why it was not checked
        print(f"[leak-audit] pretool hook error, not checked: {e}", file=sys.stderr)
        return 0
    if found.strip():
        reason = ("[leak-audit] Not posted: this text would be published on GitHub and contains:\n" + found[:3000] +
                  "\nReword it (neutral terms, placeholders, no machine identifiers / home paths / private links), "
                  "then run the command again. A false positive in public text: add a regex for the line to "
                  ".leak-audit-allow. Private terms cannot be allowed that way.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    return 0


def scan_published(text, cwd):
    """scan.py --text (+ gitleaks when installed) over text about to be published; the hits, or ''."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write(text)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "scan.py"), "--quiet", "--text", tmp.name],
                           capture_output=True, encoding="utf-8", errors="replace", cwd=cwd)
        found = r.stdout.strip() if r.returncode == 1 else ""
        if shutil.which("gitleaks"):
            g = subprocess.run(["gitleaks", "stdin", "--redact", "--no-banner", "--exit-code", "99"],
                               input=text, capture_output=True, encoding="utf-8", errors="replace")
            if g.returncode == 99:
                found += "\n[gitleaks] secrets found (redacted):\n" + g.stdout.strip()
    finally:
        os.unlink(tmp.name)
    return found


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "pretool":
        return pretool()
    if len(sys.argv) < 2 or sys.argv[1] not in FIX:
        print(__doc__, file=sys.stderr)
        return 2
    mode = sys.argv[1]
    if mode == "pre-push":
        rc = pre_push(sys.argv[2] if len(sys.argv) > 2 else "origin")
    elif mode == "commit-msg":
        rc = 1 if scan("--msg", sys.argv[2]) != 0 else 0
    else:
        rc = (1 if scan("--staged") != 0 else 0) | gitleaks("--pre-commit", "--staged")
    sys.stdout.flush()
    if rc & 1:
        print("\n[leak-audit] " + FIX[mode], file=sys.stderr)
    elif rc & 2:
        print("\n[leak-audit] Stopped because a check could not run and LEAK_AUDIT_STRICT=1 (see the warning above). "
              "Install the missing tool, or unset LEAK_AUDIT_STRICT to let it through with a warning.", file=sys.stderr)
    return 1 if rc else 0


if __name__ == "__main__":
    sys.exit(main())
