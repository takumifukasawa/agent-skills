#!/usr/bin/env python3
"""List CANDIDATES for private information in a git repo, for a person to judge: names no pattern knows about,
identifiers, business numbers and schedules.

scan.py only finds fixed patterns and the private terms you already listed. This finds what you did not think of:
words that look like names (product, company, game, person, place, asset), reverse-DNS app ids, ticket keys,
numbers next to business-metric words (CPI, retention, 売上 ...), and dates next to release / deadline words.
Confirmed private names go into the terms file and scan.py then checks every layer for them.

    uv run --with janome --with wordfreq python find_candidates.py [--history] [--known FILE] [--top N]
    ... find_candidates.py --range "TIP --not BASE" --ref REF --base BASE --names --strict --top 0   (a push gate)
    ... find_candidates.py --text FILE --names --strict --top 0                       (text about to be posted)

Run inside the repo. Works on macOS, Linux and Windows (janome and wordfreq are pure-Python pip packages;
uv fetches them into a throwaway environment).

Sources: tracked + untracked text files (minus gitignored), file names, ref names; with --history also every
added line in every commit, every file name ever added, and every commit message.

Japanese: morphological analysis (janome, IPADIC). Keeps 名詞-固有名詞 (人名 / 組織 / 地域 / 一般) and
dictionary-unknown nouns (coined product names usually are), plus katakana runs of 3+ characters.
Also 株式会社X / X株式会社 style company names. Without janome it falls back to katakana runs only and says so.
Latin script: words that are not common English (wordfreq zipf frequency below --common, default 3.5; falls back
to /usr/share/dict/words, then to nothing) and are Capitalized, CamelCase, or kebab/snake slugs with an uncommon
part (repo slugs). Asset file names (models, images, audio, scenes ...) are always listed: an asset name from a
past project is a typical leak even when its words are ordinary (e.g. a model named after a client's character).
All-lowercase and ALL-CAPS single words are listed only when no dictionary knows them at all, and only in prose
(documents, commit messages, ref and file names): in code nearly every identifier would match.
Not found: names that are ordinary words, and coined names in kanji or hiragana without 株式会社. Read for those.

Identifiers: reverse-DNS ids (com.example.game: bundle / package ids name the company and the product) and
ticket keys (PROJ-123: name the tracker project). Business numbers ("metric"): a number with %, a currency or a
decimal within a few characters of a KPI word -- a "generic" repo should not carry a product's CPI or retention.
Schedules: a date near release / launch / deadline words (unannounced plans).

--known FILE  terms already reviewed and judged fine to publish, one per line (case-insensitive). They are
              hidden, so each run shows only new candidates. Defaults to .public-check.known here, else (it is
              gitignored, so a linked worktree lacks it) the one in the main working tree. Keep it gitignored: it is review state, not repo content.

--range REVS  only what the commits REVS selects publish: added lines, names of added files, commit messages
              (Claude's own Co-Authored-By trailer is skipped). REVS is split on spaces, as in scan.py.
--ref NAME    with --range: a ref name that is published too (repeatable).
--text FILE   only the text of FILE.
--base COMMIT hide terms that the tree of COMMIT already contains as whole words (repeatable). For a push gate:
              what the reviewed base branch already publishes is not news. File names of the tree count too.
--names       leave out the "metric" and "schedule" lines: they are not names.
--timeout S   give up after S seconds and exit 3, so that a gate never hangs.
--strict      exit 2 when janome or wordfreq is missing or git fails, instead of falling back to a weaker check.

A general verb that is capitalized only because it starts a sentence or a commit subject ("Rename the file") is not
listed. The verbs are a fixed list: a frequency limit would hide company and product names as well.

Output: count, kind, term, first location. It is a candidate list, not a verdict: most hits are ordinary
technical words. Exit 0, also with candidates; 2 when --strict could not check; 3 on --timeout.
Kinds to read with care: "ja-guess" is an ordinary-looking word that the Japanese analysis took for a company or a
person (a frequent word missing from its dictionary, hiragana only, or in GENERAL_JA); real names can be among them.
"ticket-in-filename" looks like a ticket key but is part of a file name.
"""
import argparse
import collections
import os
import re
import subprocess
import sys
import tempfile
import threading

ASSET = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)\.(glb|gltf|fbx|obj|blend|usdz?|png|jpe?g|webp|gif|psd|tga|exr|hdr|"
                   r"ktx2|wav|mp3|ogg|m4a|mp4|mov|webm|prefab|unity|asset|mat|anim|controller|ttf|otf|atlas|spine)\b", re.I)
# Company names: the name part is a run without hiragana (particles end it) -- "株式会社サンプル商事の" -> サンプル商事.
_NAME = r"[ァ-ヴーA-Za-z0-9Ａ-Ｚａ-ｚ０-９一-龥々&＆・]{1,20}"
JA_ORG = re.compile(r"(?:株式会社|有限会社|合同会社|\(株\)|（株）)\s*" + _NAME + "|" + _NAME + r"(?:株式会社|有限会社|合同会社)")
RDNS = re.compile(r"\b(?:com|jp|net|org|io|dev|co|app|me)\.[a-z0-9_-]+\.[a-z0-9_-]+(?:\.[a-z0-9_-]+)*\b", re.I)
TICKET = re.compile(r"\b([A-Z][A-Z0-9]{1,9})-([1-9][0-9]{0,5})\b")
TICKET_NOT = {"UTF", "SHA", "ISO", "RFC", "CVE", "MD", "AES", "RSA", "PEP", "ES", "ECMA", "WCAG", "IEC", "CP", "UTC",
              "GMT", "TLS", "SSL", "HTTP", "IPV", "MP", "MPEG", "PS", "COVID", "F", "A", "B", "C", "X", "H", "S", "V"}
KPI = re.compile(r"(?<![A-Za-z])(CPI|CPA|CPM|CPC|CTR|CVR|IPM|eCPM|ROAS|ROI|LTV|ARPU|ARPPU|ARPDAU|DAU|MAU|WAU|"
                 r"D1|D7|D30|retention|revenue|budget|conversion|継続率|リテンション|売上|収益|利益|予算|単価|課金率|"
                 r"インストール数|DL数|ダウンロード数|CV率|広告費)(?![A-Za-z])", re.I)
KPI_NUM = re.compile(r"[$¥￥]\s?\d[\d,.]*|\d[\d,.]*\s?(?:%|％|円|ドル|万|億|USD|JPY|k\b|M\b)|\d+\.\d+")
PLAN = re.compile(r"リリース|ローンチ|公開予定|発表|締め?切り?|納期|launch|release date|ship(?:ping)? date|deadline|due", re.I)
DATE = re.compile(r"\b20\d\d[-/.年]\s?\d{1,2}(?:[-/.月]\s?\d{1,2})?|\d{1,2}月\d{1,2}日|\bQ[1-4]\s?20\d\d|"
                  r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s\d{1,2}\b")
PROSE_EXT = {".md", ".mdx", ".txt", ".rst", ".adoc", ".org", ""}
HIRAGANA = re.compile(r"[ぁ-んー]+")
# Ordinary words that janome's dictionary lists as a company (kind "ja-guess", not "ja-proper-org").
GENERAL_JA = set("""
アクティブ アシスト アドバンス アルファ アワード アース オピニオン オーブン キーパー コンパイル スクエア スケーター スパーク ソード
タイアップ タック チェックポイント トラベラー ピラー フィード フレンドリー プレ プロトン マップ ユニバース ユニーク
""".split())
KATAKANA = re.compile(r"[ァ-ヴー]{3,}")
JA_CHUNK = re.compile(r"[ぁ-んァ-ヴー一-龥々〆ヵヶ]+[A-Za-z0-9ァ-ヴー一-龥]*")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*")
# hex with a digit (commit ids, hashes) and short numbered labels (T12, ETA25)
NOT_NAME = re.compile(r"^(?=.*\d)[0-9a-f]+$|^[a-z]{1,4}\d+$")
CAMEL = re.compile(r"^[A-Z]?[a-z]+(?:[A-Z][a-z0-9]+)+$|^[A-Z][a-z]+[A-Z][A-Za-z0-9]*$")
# Common tech vocabulary the system word list lacks. Extend per repo with --known, not here.
TECH = set("""
github gitlab git json yaml toml html css js ts jsx tsx api apis url urls uri cli gui ui ux sdk ide npm npx pnpm
yarn pip uv venv macos ios android linux windows wsl unix posix bash zsh sh powershell ssh https http dns tcp udp
utf ascii regex readme changelog todo fixme config configs repo repos webgl webgpu glsl hlsl shader shaders png
jpg jpeg webp svg gif mp4 mp3 wav ogg pdf csv tsv md mdx claude anthropic openai chatgpt gpt llm llms mcp oauth
jwt sql sqlite postgres mysql redis docker kubernetes k8s aws gcp azure vercel netlify cloudflare node nodejs deno
bun vite webpack rollup esbuild babel eslint prettier typescript javascript python ruby rust golang java kotlin
swift csharp cpp unity unreal godot threejs three pixi pixijs phaser react vue svelte angular nextjs nuxt tailwind
chromium chrome firefox safari playwright puppeteer selenium jest vitest pytest ffmpeg imagemagick exiftool
homebrew brew xcode gradle cmake makefile dockerfile localhost stdin stdout stderr async await enum struct
args kwargs init src lib dist tmp env dotenv cdn cors csp xss csrf ci cd gha png2 webm hevc aac opus utc iso
""".split())


# Verbs that open commit subjects and sentences. Only their capitalized form at the start of a sentence is skipped.
VERBS = set("""
accept adapt add adjust align allow annotate append apply archive assert assign attach audit avoid backfill backport
batch block bump bundle cache call cancel catch change check clamp clarify clean clear clone collapse collect combine
commit compare compile compress compute configure confirm consolidate convert copy correct create debounce debug
declare decouple decrease deduplicate default defer define delete deprecate derive describe detect disable disallow
discard display document downgrade drop dedupe edit embed emit enable enforce ensure escape exclude expand explain
export expose extend extract filter find fix flatten flush follow force format generate group guard handle hide hoist
ignore implement import improve include increase inherit initialize inline insert inspect install integrate introduce
invert invoke isolate keep launch limit link list load localize lock log lower make mark match measure memoize merge
migrate minify mock modernize move mute name normalize note omit open optimize order override package parse pass patch
pause pin polish port prefer preload prepare preserve prevent print prune publish pull push query quote raise read
rebase rebuild recompute record recreate reduce refactor refer refine reformat refresh refuse register reject release
reload remove rename render reorder reorganize replace report request require rerun reset resize resolve respect
restore restrict restructure retry return reuse revert review reword rewrite rework rollback rotate round run sanitize
save scan schedule scope select send separate serialize set shorten show shrink silence simplify skip sort specify
split stabilize start stop store streamline strip stub support suppress swap switch sync synchronize tag test throttle
tidy tighten toggle track translate trim tune tweak undo unify uninstall unlink unlock unpin unskip unwrap update
upgrade upload use validate verify warn wire wrap write
""".split())
# What may stand before a word that starts a sentence: nothing, a comment / list / quote mark, or the end of another.
SENTENCE_START = re.compile(r"(?:^\s*|[.!?:;]\s+|[。！？：「『（]\s*|(?:^|\s)(?:[-*+>#|]+|//+|/\*+|<!--|\d+[.)])\s+|[\"'`(\[]\s*)$")
CLAUDE_TRAILER = re.compile(r"^\s*Co-Authored-By: Claude [A-Za-z0-9 .()-]*<noreply@anthropic\.com>\s*$", re.I)
STRICT = False
# Kinds that say "this is a name". When a term is found both ways, they win over the weaker kinds.
FIRM = {"ja-org", "ja-proper-org", "ja-proper-person", "app-id", "ticket-key"}


class CannotCheck(Exception):
    pass


def git(*args, ok=(0,)):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, encoding="utf-8", errors="replace")
    if STRICT and r.returncode not in ok:
        raise CannotCheck(f"git {args[0]} failed: {r.stderr.strip()[-200:]}")
    return r.stdout


def is_opening_verb(word, before):
    """A general verb (or its -s / -ed / -ing form) at the start of a sentence."""
    w = word.lower()
    forms = {w, w[:-1], w[:-2], w[:-3], w[:-3] + "e"} if w.endswith("ing") else {w, w[:-1], w[:-2]}
    forms |= {f[:-1] for f in list(forms) if len(f) > 3 and f[-1:] == f[-2:-1]}  # dropped -> drop
    return bool(forms & VERBS) and bool(SENTENCE_START.search(before))


def make_common(threshold, words_path):
    """Return is_common(word), is_unlisted(word) (in no dictionary at all; never true without one), note."""
    try:
        from wordfreq import zipf_frequency
        return (lambda w: w in TECH or zipf_frequency(w, "en") >= threshold), \
            (lambda w: w not in TECH and zipf_frequency(w, "en") == 0), None
    except ImportError:
        pass
    words = load_words(words_path)
    if words:
        return (lambda w: w in TECH or w in words), (lambda w: w not in TECH and w not in words), \
            f"wordfreq not available: using {words_path} (noisier)"
    return (lambda w: w in TECH), (lambda w: False), \
        "no wordfreq and no word list: Latin-script candidates will be very noisy"


def make_common_ja(threshold=2.5):
    """Common Japanese words (wordfreq's list, looked up directly: its tokenizer would need MeCab)."""
    try:
        import math
        from wordfreq import get_frequency_dict
        d = get_frequency_dict("ja")
        return lambda w: d.get(w, 0) and math.log10(d[w]) + 9 >= threshold
    except Exception as e:
        if STRICT:
            raise CannotCheck(f"wordfreq's Japanese list is not available: {e}")
        return lambda w: False


def load_words(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return {w.strip().lower() for w in f if w.strip()}
    except OSError:
        return set()


def default_known():
    main = git("worktree", "list", "--porcelain").split("\n", 1)[0][len("worktree "):]
    for d in (".", main):
        path = os.path.join(d, ".public-check.known")
        if d and os.path.exists(path):
            return path
    return None


def sources(history):
    """Yield (location, text)."""
    files = git("ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    for path in files:
        yield "FILENAME", path
        try:
            with open(path, "rb") as f:
                data = f.read(2_000_000)
        except OSError:
            continue
        if b"\0" in data[:8000]:
            continue  # binary
        for i, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            yield f"{path}:{i}", line
    for ref in git("for-each-ref", "--format=%(refname)").splitlines():
        yield "REF", ref
    if not history:
        return
    commit, path = "", ""
    for line in git("log", "--all", "-p", "-U0", "--no-color", "--no-ext-diff", "--format=commit %H").splitlines():
        if line.startswith("commit ") and len(line) == 47:
            commit = line[7:17]
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+") and path:
            yield f"{commit}:{path}", line[1:]
    for path in git("log", "--all", "--name-only", "--format=", "--diff-filter=A").splitlines():
        if path:
            yield "FILENAME(history)", path
    for block in git("log", "--all", "--format=%h%x09%B%x1e").split("\x1e"):
        block = block.strip("\n")
        if not block:
            continue
        sha, _, body = block.partition("\t")
        for line in body.splitlines():
            if line.strip():
                yield f"{sha}:COMMIT_MSG", line


def range_sources(revs, refs):
    """What pushing these commits publishes. --cc adds what a merge commit itself wrote (lines new to all parents)."""
    revs = revs.split()
    commit, path, width = "", "", 1
    for line in git("log", *revs, "-p", "--cc", "-U0", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
                    "--format=commit %H").split("\n"):
        if line.startswith("commit ") and len(line) == 47:
            commit, path = line[7:17], ""
        elif line.startswith("diff --"):
            path, width = "", 1
        elif line.startswith("+++ ") and not path:
            path = line[6:].rstrip("\t") if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            width = len(line) - len(line.lstrip("@")) - 1
        elif path and line.startswith("+" * width):
            yield f"{commit}:{path}", line[width:]
    for path in git("log", *revs, "--name-only", "--format=", "--diff-filter=ACR").split("\n"):
        if path:
            yield "FILENAME(new)", path
    for block in git("log", *revs, "--format=%h%x09%B%x1e").split("\x1e"):
        sha, _, body = block.strip("\n").partition("\t")
        for line in body.splitlines():
            if line.strip() and not CLAUDE_TRAILER.match(line):
                yield f"{sha}:COMMIT_MSG", line
    for ref in refs:
        yield "REF", ref


def text_sources(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f.read().splitlines(), 1):
            yield f"TEXT:{i}", line


def base_texts(commit):
    """(path, text) of every text file in the commit's tree, in one pass; then one (None, path) per file name."""
    files = []
    for entry in git("ls-tree", "-r", "-z", "--full-tree", commit).split("\0"):
        meta, _, path = entry.partition("\t")
        if path:
            yield None, path
            if meta.startswith("100"):  # not a symlink or a submodule
                files.append((meta.split()[2], path))
    with tempfile.TemporaryFile() as ids:
        ids.write("".join(sha + "\n" for sha, _ in files).encode())
        ids.seek(0)
        with subprocess.Popen(["git", "cat-file", "--batch"], stdin=ids, stdout=subprocess.PIPE) as p:
            for _, path in files:
                head = p.stdout.readline().split()
                if len(head) != 3 or head[1] != b"blob":
                    raise CannotCheck(f"git cat-file failed on {commit}")
                data = p.stdout.read(int(head[2]) + 1)[:-1]
                if b"\0" not in data[:8000]:
                    yield path, data.decode("utf-8", "replace")


class WholeWords:
    """Finds which of many terms occur as whole words, reading each text once however many terms there are."""
    RUN = re.compile(r"[a-z0-9]+")

    def __init__(self, terms):
        self.by_run = {}  # first run of letters and digits -> [(term, where that run starts in it)]
        for t in terms:
            m = self.RUN.search(t)
            if m:
                self.by_run.setdefault(m.group(), []).append((t, m.start()))

    def find(self, low):
        found = set()
        for m in self.RUN.finditer(low):
            for t, offset in self.by_run.get(m.group(), ()):
                a = m.start() - offset
                b = a + len(t)
                if (t not in found and a >= 0 and low.startswith(t, a) and not (offset and a and self.RUN.match(low[a - 1]))
                        and not self.RUN.match(low[b:b + 1])):
                    found.add(t)
        for t in found:
            run = self.RUN.search(t).group()
            self.by_run[run] = [e for e in self.by_run[run] if e[0] != t]
        return found


def make_ja_tokenizer(well_known):
    try:
        from janome.tokenizer import Tokenizer
    except ImportError:
        return None
    t = Tokenizer()

    def tokens(text):
        for tok in t.tokenize(text):
            pos = tok.part_of_speech.split(",")
            if pos[0] != "名詞" or len(tok.surface) < 2:
                continue
            if pos[1] == "固有名詞" and pos[2] in ("組織", "人名") and (
                    HIRAGANA.fullmatch(tok.surface) or tok.surface in GENERAL_JA
                    or getattr(tok, "node_type", "") == "UNKNOWN" and well_known(tok.surface)):
                yield tok.surface, "ja-guess"
            elif pos[1] == "固有名詞":
                yield tok.surface, "ja-proper-" + {"人名": "person", "組織": "org", "地域": "place"}.get(pos[2], "noun")
            elif getattr(tok, "node_type", "") == "UNKNOWN" and not tok.surface.isascii():
                yield tok.surface, "ja-unknown"

    return tokens


def give_up(seconds):
    print(f"[leak-audit] could not check for names: not finished after {seconds:g} seconds", file=sys.stderr, flush=True)
    os._exit(3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--history", action="store_true", help="also scan every commit, file name and commit message")
    ap.add_argument("--range", metavar="REVS", help="only what these commits publish")
    ap.add_argument("--ref", action="append", default=[], help="with --range: a published ref name")
    ap.add_argument("--text", metavar="FILE", help="only this file's text")
    ap.add_argument("--base", action="append", default=[], metavar="COMMIT", help="hide terms this commit's tree has")
    ap.add_argument("--names", action="store_true", help="leave out metric and schedule lines")
    ap.add_argument("--strict", action="store_true", help="exit 2 when a dictionary is missing or git fails")
    ap.add_argument("--timeout", type=float, metavar="SECONDS", help="give up after this long and exit 3")
    ap.add_argument("--known", help="reviewed public terms to hide (default .public-check.known if present)")
    ap.add_argument("--common", type=float, default=3.5, help="wordfreq zipf threshold for 'common English word'")
    ap.add_argument("--words", default="/usr/share/dict/words", help="word list used when wordfreq is missing")
    ap.add_argument("--min", type=int, default=1, help="hide candidates seen fewer times than this")
    ap.add_argument("--top", type=int, default=300, help="print at most this many candidates (0: all)")
    a = ap.parse_args()
    if sum(map(bool, (a.history, a.range, a.text))) > 1:
        ap.error("--history, --range and --text exclude each other")
    global STRICT
    STRICT = a.strict
    if a.timeout:
        t = threading.Timer(a.timeout, give_up, [a.timeout])
        t.daemon = True
        t.start()
    for name in ("known", "text"):
        if getattr(a, name):
            setattr(a, name, os.path.abspath(getattr(a, name)))

    root = git("rev-parse", "--show-toplevel").strip()
    if root:
        os.chdir(root)
    elif not a.text:
        sys.exit("not inside a git repo")
    known_path = a.known or default_known()
    known = load_words(known_path) if known_path else set()
    common, unlisted, note = make_common(a.common, a.words)
    common_ja = make_common_ja()
    if note and STRICT:
        raise CannotCheck("wordfreq is not available")
    if note:
        print(f"[note] {note}. Run with: uv run --with janome --with wordfreq python find_candidates.py", file=sys.stderr)
    ja = make_ja_tokenizer(make_common_ja(3.0))
    if ja is None and STRICT:
        raise CannotCheck("janome is not available")
    if ja is None:
        print("[note] janome not available: Japanese uses katakana runs only. "
              "Run with: uv run --with janome --with wordfreq python find_candidates.py", file=sys.stderr)

    count = collections.Counter()
    kind = {}
    first = {}
    skip = {".public-check.local", ".public-check.known", "find_candidates.py", "scan.py"}
    if a.known:
        skip.add(os.path.basename(a.known))

    def add(term, k, loc):
        key = term.lower()
        if key in known:
            return
        count[key] += 1
        if key not in kind or (k in FIRM and kind[key] not in FIRM):
            kind[key] = k
        first.setdefault(key, (term, loc))

    def extract(loc, text, add):
        head = loc.split(":")
        fname = head[1] if len(head) > 1 and re.fullmatch(r"[0-9a-f]{10}", head[0]) else head[0]
        if os.path.basename(fname) in skip or (loc.startswith("FILENAME") and os.path.basename(text) in skip):
            return
        prose = (loc.startswith(("FILENAME", "REF", "TEXT")) or loc.endswith("COMMIT_MSG")
                 or os.path.splitext(fname)[1].lower() in PROSE_EXT)
        # files without an extension are often scripts, where "unlisted" would list every variable
        plain = prose and (os.path.splitext(fname)[1] != "" or loc.startswith(("FILENAME", "REF", "TEXT"))
                           or loc.endswith("COMMIT_MSG"))
        names = [m.span() for m in ASSET.finditer(text)]
        for m in ASSET.finditer(text):
            add(m.group(0).split("/")[-1], "asset", loc)
        for m in JA_ORG.finditer(text):
            add(m.group(0), "ja-org", loc)
        for m in RDNS.finditer(text):
            add(m.group(0), "app-id", loc)
        for m in TICKET.finditer(text):
            if m.group(1) not in TICKET_NOT:
                in_name = loc.startswith("FILENAME") or any(a <= m.start() and m.end() <= b for a, b in names)
                add(m.group(0), "ticket-in-filename" if in_name else "ticket-key", loc)
        for m in KPI.finditer("" if a.names else text):  # one candidate per line, however many KPI words it has
            if KPI_NUM.search(text[max(0, m.start() - 20): m.end() + 30]):
                add(text.strip()[:70], "metric", loc)
                break
        if not a.names and PLAN.search(text) and DATE.search(text):
            add(text.strip()[:70], "schedule", loc)
        if ja and not text.isascii():
            for chunk in JA_CHUNK.findall(text):
                for term, k in ja(chunk):
                    # tagged proper nouns stay even when frequent (company names are); unknown words that are
                    # just common loanwords (リポジトリ, アセット) go.
                    if k.startswith("ja-proper") or k == "ja-guess" or not common_ja(term):
                        add(term, k, loc)
        elif not text.isascii():
            for term in KATAKANA.findall(text):
                if not common_ja(term):
                    add(term, "ja-katakana", loc)
        for m in WORD.finditer(text):
            w = m.group(0)
            if len(w) < 3:
                continue
            parts = [p for p in re.split(r"[-_]", w) if p]
            if len(parts) > 1:
                # slugs: interesting when a part is unknown (repo / asset / project slugs)
                unknown = [p for p in parts if not common(p.lower()) and not p.isdigit() and len(p) >= 2]
                # In prose, refs and file names every slug is listed: abbreviations ("xx-") look like common
                # words to a frequency list, and project slugs leak mostly there. In code, only uncommon ones.
                if (unknown or prose) and not w.isupper():
                    add(w, "slug", loc)
                continue
            lw = w.lower()
            if common(lw):
                continue
            if w.isupper() or w.islower():
                if plain and unlisted(lw) and not NOT_NAME.match(lw):
                    add(w, "unlisted", loc)
                continue
            if CAMEL.match(w):
                sub = [s.lower() for s in re.findall(r"[A-Z]?[a-z0-9]+", w)]
                if any(not common(s) and len(s) >= 3 for s in sub):
                    add(w, "camel", loc)
            elif w[0].isupper() and not is_opening_verb(w, text[:m.start()]):
                add(w, "capitalized", loc)

    src = range_sources(a.range, a.ref) if a.range else text_sources(a.text) if a.text else sources(a.history)
    for loc, text in src:
        extract(loc, text, add)

    for commit in a.base:
        if not count:
            break
        seen = set()
        # Latin terms: any whole-word use counts, whatever the file. Others: the same term must come out of the line.
        words = WholeWords(k for k in count if k.isascii())
        other = {k for k in count if not k.isascii()}
        for path, text in base_texts(commit):
            seen |= words.find(text.lower())
            other -= seen
            if not other or text.isascii():
                continue
            here = [k for k in other if k in text.lower()]
            for line in text.split("\n") if here else ():  # the analysis is slow: only lines that can matter
                low = line.lower()
                if any(k in low and k not in seen for k in here):
                    extract(path or "FILENAME", line, lambda term, kind_, loc_: seen.add(term.lower()))
        for key in seen & set(count):
            del count[key]

    rows = [(c, kind[k], first[k][0], first[k][1]) for k, c in count.items() if c >= a.min]
    rows.sort(key=lambda r: (-r[0], r[2].lower()))
    print(f"# {len(rows)} candidates ({'range' if a.range else 'text' if a.text else 'tree+history' if a.history else 'tree'}); known hidden: {len(known)}")
    print("# count\tkind\tterm\tfirst seen")
    for c, k, term, loc in rows[: a.top or None]:
        print(f"{c}\t{k}\t{term}\t{loc[:120]}")
    if a.top and len(rows) > a.top:
        print(f"# ... {len(rows) - a.top} more (raise --top, or add reviewed terms to the known file)")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except CannotCheck as e:
        print(f"[leak-audit] could not check for names: {e}", file=sys.stderr)
        sys.exit(2)
