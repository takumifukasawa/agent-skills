#!/usr/bin/env python3
"""Scan a git repo for things that must not be published: secrets, personal paths, e-mail addresses, private
workspace links, sensitive file names, and your own private terms (company / product / host / people names).

Pure Python 3.8+ and git; runs the same on macOS, Linux and Windows. Run it inside the target repo:

    python scan.py [--terms FILE] [--max N] MODE

MODE (pick one; run several for a full audit):
  --tree          every file in the working tree (tracked + untracked, minus gitignored)
  --staged        lines added in the staged diff (what the next commit adds)
  --range REVS    lines added, commit messages and file names for the commits REVS selects: "A..B"
                  (@{u}..HEAD = unpushed), or several revision args in one string ("SHA --not --remotes=origin").
                  Ref names are checked only when given with --ref (a pre-push hook passes the refs it pushes).
  --history       the same over every commit reachable from any ref (branches, tags, stash, remotes), plus all
                  ref names. Run `git fetch --all --prune --tags` first: the remote may have commits your clone
                  has not seen.
  --msg FILE      a commit message file (the commit-msg hook passes it). Comment lines and everything below the
                  scissors line are ignored, as git does.
  --text FILE     any text about to be published outside git (an issue / PR body, a comment, a release note).
                  Works outside a repo too (then only the generic rules run, unless --terms is given). The
                  pre-tool hook (hook.py pretool) uses it on `gh issue|pr ... create|edit|comment|merge` commands.
  --github        what is already on GitHub for this repo (needs `gh`, authenticated): issue and PR titles,
                  bodies, comments, PR reviews and review comments, PR branch names. Location is
                  issue#N / pr#N.

--terms FILE  extra regexes, one per line, case-insensitive, '#' comments. Defaults to .public-check.local in the
              repo root when it exists. Keep it out of git (gitignore it): the list itself is the private information.
--max N       print at most N hits per rule (default 30)
--ref NAME    a ref name to check as well (repeatable)
--allow FILE  regexes of lines to accept despite a generic rule (false positives), one per line. Defaults to
              .leak-audit-allow in the repo root. It is committed with the repo, so it may only hold public text.
              Private terms are never allowed by it: if a private term must stay, remove it from the terms file.
--quiet       no INFO sections (for hooks)

Output: one block per rule with "location: text" lines. Location is file:line for --tree / --staged and
<commit>:file for history modes (COMMIT_MSG for messages, REF for ref names). Exit 1 if anything was found,
0 if clean, 2 on usage error. History modes also print INFO: author / committer identities and commits made in
the GitHub web UI (those take the account's primary e-mail) -- these never fail the scan.
"""
import argparse
import json
import os
import re
import subprocess
import sys

RULES = [
    ("home path", r"/(Users|home)/[A-Za-z0-9._-]+/"),
    ("home path", r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+\\"),
    ("e-mail", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z]{2,}"),
    ("private workspace link", r"[a-z0-9-]+\.slack\.com/archives|claude\.ai/(artifact/|chat/|code/session)|"
     r"docs\.google\.com/|drive\.google\.com/|notion\.so/|atlassian\.net/|[a-z0-9-]+\.zoom\.us/j/"),
    # Token prefixes must not follow a letter or digit: a hyphenated file name whose first word ends in "sk"
    # ("task", "desk") followed by a long name would otherwise match the "sk-" key pattern.
    ("secret", r"(?<![A-Za-z0-9])(?:sk-[A-Za-z0-9_-]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}|ghp_[A-Za-z0-9]{20,}|"
     r"gh[ousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|"
     r"AIza[0-9A-Za-z_-]{35})|BEGIN [A-Z ]*PRIVATE KEY|hooks\.slack\.com/services/"),
    ("credential assignment", r"""(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)["']?\s*[:=]\s*["'][^"'\s]{8,}"""),
    # A database / queue URL with a password in it, whatever the host (gitleaks has no rule for it). Not reported: a
    # variable or a masked value (${DB_PASS}, {pw}, <pw>, %s, ***), a stock placeholder, and user == password (local defaults).
    ("credential in URL", r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb|rediss?|amqps?|mssql|sqlserver)(?:\+[a-z0-9]+)?://"
     r"(?P<dbuser>[^\s:/@\"'<>{}$%*]*):(?!(?P=dbuser)@|(?:pass|password|passwd|pw|pwd|secret|xxx+|changeme|example|your[-_]?password|%s)@)"
     r"[^\s/@\"'<>{}$*]+@"),
    ("ad / analytics ID", r"ca-app-pub-\d{16}|(?-i:\b(G-[A-Z0-9]{10}|UA-\d{4,10}-\d{1,4}|GTM-[A-Z0-9]{6,8}|AW-\d{9,11})\b)|"
     r"fbq\(\s*['\"]init['\"]\s*,\s*['\"]\d{15,16}"),
    ("cloud project", r"[a-z0-9-]+\.(firebaseio\.com|firebaseapp\.com|appspot\.com)|\"project_id\"\s*:\s*\"[^\"]+\"|"
     r"storage\.googleapis\.com/[a-z0-9._-]+|[a-z0-9.-]+\.s3[.-]([a-z0-9-]+\.)?amazonaws\.com"),
    ("chat ID", r"<@[UW][A-Z0-9]{8,}>|<#C[A-Z0-9]{8,}|(?-i:\b[CDGUW]0[A-Z0-9]{8,10}\b)"),
    ("provenance trailer", r"cherry picked from commit [0-9a-f]{7,}"),
    ("package registry", r'"resolved":\s*"https?://[^"]+|^\s*(registry|index-url|extra-index-url)\s*=\s*https?://'),
    ("internal host", r"https?://[a-z0-9.-]+\.(internal|local|lan|corp|intra)(:[0-9]+)?(/|$)"),
]
# Private addresses written bare (a LAN host, a Tailscale / VPN node), with or without a scheme: 10/8, 172.16/12,
# 192.168/16, 100.64/10 (CGNAT, Tailscale), 169.254/16 (link-local) and IPv6 ULA fc00::/7. Checked one address at a
# time, so an allowed address does not hide another one on the same line. Not reported: ranges (a.b.c.0/NN, x::/NN),
# .0 / .255, and the emulators' host aliases. Public addresses cannot be told apart by shape: put your own servers in
# the terms file. Loopback, 0.0.0.0 and the documentation ranges are never private, so they never hit.
IP_RULE = "private IP address"
IPV4 = re.compile(r"(?<![\w.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?!\w|\.\d)(/\d{1,2}(?!\d))?")
ULA = re.compile(r"(?<![\w:])f[cd][0-9a-f]{2}:[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){1,6}(?![\w:])(/\d{1,3})?", re.I)
IP_KNOWN = {"10.0.2.2", "10.0.3.2"}  # Android emulator / Genymotion: the host machine, the same on every PC


def private_ips(text):
    """(start, end, address) for each private address in text."""
    out = []
    for m in IPV4.finditer(text):
        o = [int(x) for x in m.groups()[:4]]
        if max(o) > 255 or o[3] in (0, 255) or m.group(5) or m.group(0) in IP_KNOWN:
            continue
        a, b = o[0], o[1]
        if a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168) or \
                (a == 100 and 64 <= b <= 127) or (a == 169 and b == 254):
            out.append((m.start(), m.end(), m.group(0)))
    for m in ULA.finditer(text):
        if not m.group(1):
            out.append((m.start(), m.end(), m.group(0)))
    return out
# Placeholders and well-known example values: not reported by the generic rules (never applied to private terms).
ALLOW = re.compile(
    r"noreply@|@example\.(com|org|net)|@users\.noreply\.github\.com|/Users/<|/home/<|/Users/\.\.\.|/Users/me/|"
    r"/home/user/|/Users/you/|\\Users\\me\\|\\Users\\<|registry\.npmjs\.org|registry\.yarnpkg\.com|pypi\.org/|"
    r"files\.pythonhosted\.org|password[^=:]*[:=]\s*[\"'](\$\{|<|xxx|\*\*\*|changeme|your)", re.I)
# File names that should almost never be published, whatever their content.
FILE_RE = re.compile(
    r"(^|/)(\.env(\.[a-z]+)?|id_(rsa|dsa|ecdsa|ed25519)|[^/]*\.(pem|key|p12|pfx|keystore|jks|mobileprovision)|"
    r"credentials\.json|service-account[^/]*\.json|\.netrc|\.npmrc|\.pypirc|google-services\.json|"
    r"GoogleService-Info\.plist)$", re.I)
FILE_ALLOW = re.compile(r"\.env\.(example|sample|template)$", re.I)
SKIP_FILES = {"scan.py", "find_candidates.py", ".public-check.local", ".public-check.known"}


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, encoding="utf-8", errors="replace")
    return r.stdout


MEDIA_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".heic", ".gif", ".pdf", ".psd", ".ai", ".svg",
             ".mp4", ".mov", ".m4a", ".mp3", ".wav", ".docx", ".xlsx", ".pptx"}
META_KEYS = re.compile(rb"(GPSLatitude|GPSLongitude|Author|Artist|Creator(Tool)?|Copyright|Software|Producer|"
                       rb"OwnerName|CameraOwnerName|dc:creator|xmp:CreatorTool|LastModifiedBy|/Users/|C:\\Users\\)"
                       rb"[\x00\s:=>\"'(]{0,4}[\x20-\x7e]{0,80}")


def media_metadata(path):
    """Printable metadata snippets (EXIF / XMP / PNG text / PDF info) in a media file, without extra libraries.
    Rough by design: it looks for well-known keys in the head and tail of the file, where metadata lives."""
    try:
        with open(path, "rb") as f:
            head = f.read(512_000)
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 128_000))
            tail = f.read()
    except OSError:
        return []
    out = []
    for m in META_KEYS.finditer(head + b"\n" + tail):
        snip = re.sub(rb"[\x00-\x20]+", b" ", m.group(0)).decode("ascii", "replace").strip()
        if len(snip) > len(m.group(1)) + 1 and snip not in out:
            out.append(snip)
    return out[:6]


def text_file_lines(path):
    try:
        with open(path, "rb") as f:
            data = f.read(5_000_000)
    except OSError:
        return []
    if b"\0" in data[:8000]:
        return []
    return data.decode("utf-8", "replace").splitlines()


def gh_out(*args):
    r = subprocess.run(["gh", *args], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {r.stderr.strip()[-300:]}")
    return r.stdout


def gh_json(*args):
    return json.loads(gh_out(*args) or "[]")


def gh_json_lines(*args):
    """`gh api --paginate --jq '.[] | {...}'`: one JSON object per line, whatever the number of pages (a jq
    filter that builds an array prints one array per page, which is not one JSON document)."""
    return [json.loads(l) for l in gh_out(*args).splitlines() if l.strip()]


def github_lines():
    """Issue / PR titles, bodies, comments and PR branch names, plus PR reviews and review comments, as scan
    lines."""
    out = []

    def add(loc, text):
        for t in (text or "").splitlines():
            if t.strip():
                out.append((loc, "", t))

    for kind in ("issue", "pr"):
        fields = "number,title,body,comments" + (",headRefName,reviews" if kind == "pr" else "")
        for it in gh_json(kind, "list", "--state", "all", "--limit", "5000", "--json", fields):
            loc = f"{kind}#{it['number']}"
            add(loc + ":title", it.get("title"))
            add(loc + ":body", it.get("body"))
            if it.get("headRefName"):
                add(loc + ":branch", it["headRefName"])
            for c in it.get("comments") or []:
                add(loc + ":comment", c.get("body"))
            for r in it.get("reviews") or []:
                add(loc + ":review", r.get("body"))
    for c in gh_json_lines("api", "--paginate", "repos/{owner}/{repo}/pulls/comments?per_page=100",
                           "--jq", ".[] | {pr: (.pull_request_url | split(\"/\") | last), body}"):
        add(f"pr#{c['pr']}:review-comment", c.get("body"))
    return out


def collect(mode, rng, msg=None, refs=()):
    """Return (lines as (location, file, text), file names, revs or None)."""
    lines, files = [], []
    if mode == "msg":
        with open(msg, encoding="utf-8", errors="replace") as f:
            for i, t in enumerate(f.read().splitlines(), 1):
                if t.startswith("# ------------------------ >8"):
                    break
                if t.strip() and not t.startswith("#"):
                    lines.append((f"COMMIT_MSG:{i}", "", t))
        return lines, files, None
    if mode == "text":
        for i, t in enumerate(text_file_lines(msg), 1):
            lines.append((f"TEXT:{i}", "", t))
        return lines, files, None
    if mode == "github":
        return github_lines(), files, None
    if mode == "tree":
        files = git("ls-files", "--cached", "--others", "--exclude-standard").splitlines()
        for p in files:
            for i, t in enumerate(text_file_lines(p), 1):
                lines.append((f"{p}:{i}", p, t))
        return lines, files, None
    if mode == "staged":
        path, n = "", 0
        for l in git("diff", "--cached", "-U0", "--no-color", "--no-ext-diff", "--diff-filter=ACMR").splitlines():
            if l.startswith("+++ "):
                path = l[6:] if l.startswith("+++ b/") else ""
            elif l.startswith("@@"):
                m = re.search(r"\+(\d+)", l)
                n = int(m.group(1)) if m else 0
            elif l.startswith("+") and path:
                lines.append((f"{path}:{n}", path, l[1:]))
                n += 1
        files = git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()
        return lines, files, None
    revs = rng.split() if mode == "range" else ["--all"]
    commit, path = "", ""
    for l in git("log", *revs, "-p", "-U0", "--no-color", "--no-ext-diff", "--format=commit %H").splitlines():
        if l.startswith("commit ") and len(l) == 47:
            commit = l[7:17]
        elif l.startswith("+++ "):
            path = l[6:] if l.startswith("+++ b/") else ""
        elif l.startswith("+") and path:
            lines.append((f"{commit}:{path}", path, l[1:]))
    for block in git("log", *revs, "--format=%h%x09%B%x1e").split("\x1e"):
        sha, _, body = block.strip("\n").partition("\t")
        for t in body.splitlines():
            if t.strip():
                lines.append((f"{sha}:COMMIT_MSG", "", t))
    # Ref names are published too (branch / tag names often carry a repo or project name).
    for ref in (git("for-each-ref", "--format=%(refname)").splitlines() if mode == "history" else refs):
        lines.append(("REF", "", ref))
    files = sorted(set(git("log", *revs, "--name-only", "--format=", "--diff-filter=A").split("\n")) - {""})
    return lines, files, revs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--tree", action="store_const", const="tree", dest="mode")
    g.add_argument("--staged", action="store_const", const="staged", dest="mode")
    g.add_argument("--history", action="store_const", const="history", dest="mode")
    g.add_argument("--range", metavar="REVS")
    g.add_argument("--msg", metavar="FILE")
    g.add_argument("--text", metavar="FILE")
    g.add_argument("--github", action="store_const", const="github", dest="mode")
    ap.add_argument("--terms")
    ap.add_argument("--max", type=int, default=30)
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--allow")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    mode = "range" if a.range else "msg" if a.msg else "text" if a.text else a.mode
    if a.text:
        a.msg = os.path.abspath(a.text)
    if a.msg:
        a.msg = os.path.abspath(a.msg)
    if a.allow:
        a.allow = os.path.abspath(a.allow)

    if a.terms:
        a.terms = os.path.abspath(a.terms)
    root = git("rev-parse", "--show-toplevel").strip()
    if root:
        os.chdir(root)
    elif mode != "text":
        print("not inside a git repo", file=sys.stderr)
        return 2
    terms = a.terms or (".public-check.local" if os.path.exists(".public-check.local") else None)
    rules = [(n, re.compile(r, re.I | re.M), False) for n, r in RULES]
    if terms:
        if not os.path.exists(terms):
            print(f"terms file not found: {terms}", file=sys.stderr)
            return 2
        with open(terms, encoding="utf-8") as f:
            for t in f:
                t = t.strip()
                if t and not t.startswith("#"):
                    rules.append(("private term", re.compile(t, re.I), True))

    allow_path = a.allow or (".leak-audit-allow" if os.path.exists(".leak-audit-allow") else None)
    allow = []
    if allow_path:
        with open(allow_path, encoding="utf-8") as f:
            allow = [re.compile(t.strip(), re.I) for t in f if t.strip() and not t.startswith("#")]

    try:
        lines, files, revs = collect(mode, a.range, a.msg, a.ref)
    except (RuntimeError, OSError, ValueError) as e:
        print(f"could not collect: {e}", file=sys.stderr)
        return 2
    skip = SKIP_FILES | ({os.path.basename(terms)} if terms else set())
    lines = [x for x in lines if os.path.basename(x[1]) not in skip]

    hits = False

    def report(name, pattern, found):
        nonlocal hits
        if not found:
            return
        hits = True
        print(f"\n[{name}] {len(found)} hit(s)" + ("" if a.quiet else f"  /{pattern}/"))
        for s in found[: a.max]:
            print("  " + s[:220])
        if len(found) > a.max:
            print(f"  ... {len(found) - a.max} more (raise --max)")

    for name, rx, private in rules:
        found = [f"{loc}:{t}" for loc, _, t in lines if rx.search(t)
                 and (private or not (ALLOW.search(t) or any(x.search(t) for x in allow)))]
        report(name, rx.pattern, found)

    def ip_found(t):
        spans = [m.span() for x in allow for m in x.finditer(t)]
        return [ip for st, en, ip in private_ips(t) if not any(s <= st and en <= e for s, e in spans)]
    found = []
    for loc, _, t in lines:
        bad = ip_found(t)
        if bad:
            found.append(f"{loc}: [{', '.join(bad)}] {t}")
    report(IP_RULE, "10/8 172.16/12 192.168/16 100.64/10 169.254/16 fc00::/7", found)
    report("sensitive file name", FILE_RE.pattern,
           [p for p in files if FILE_RE.search(p) and not FILE_ALLOW.search(p)])

    if mode == "tree" and not a.quiet:
        meta = [(p, media_metadata(p)) for p in files if os.path.splitext(p)[1].lower() in MEDIA_EXT]
        meta = [(p, m) for p, m in meta if m]
        if meta:
            print("\n[INFO] metadata embedded in media files (author / GPS / software / paths) -- check each:")
            for p, m in meta[: a.max]:
                print(f"  {p}: " + " | ".join(m)[:200])

    if revs and not a.quiet:
        tz = {}
        for l in git("log", *revs, "--format=%ai").splitlines():
            tz[l[-5:]] = tz.get(l[-5:], 0) + 1
        print("\n[INFO] commit time zones (every commit publishes its timestamp and UTC offset):")
        print("  " + ", ".join(f"{k} x{v}" for k, v in sorted(tz.items(), key=lambda x: -x[1])))
        print("\n[INFO] author / committer identities published in these commits:")
        ids = {}
        for l in git("log", *revs, "--format=%an <%ae>%n%cn <%ce>").splitlines():
            ids[l] = ids.get(l, 0) + 1
        for ident, n in sorted(ids.items(), key=lambda x: -x[1]):
            print(f"  {n:5d} {ident}")
        web = git("log", *revs, "--committer=noreply@github.com", "--format=%h %an <%ae>  %s").splitlines()
        if web:
            print("\n[INFO] commits made in the GitHub web UI (author = account primary e-mail):")
            for l in web[: a.max]:
                print("  " + l)

    if not terms:
        print("\n[note] no private-terms file: only generic patterns ran. "
              "Company / product / people names need --terms FILE (find_candidates.py helps build it).", file=sys.stderr)
    if not (a.quiet and not hits):
        print(f"\n[leak-audit] {'hits found' if hits else 'clean'} ({mode})")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
