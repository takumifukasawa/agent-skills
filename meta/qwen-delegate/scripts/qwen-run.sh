#!/usr/bin/env bash
# Hand one task to a separate Claude Code that talks to a local LLM (Ollama), and print its answer.
#
# Usage: qwen-run.sh [--edit] [--dir <folder>] [--idle <sec>] [--max <sec>] "<prompt>"
#   Read-only by default. --edit also lets it change files inside the folder.
#   It never gets Bash or MCP: the caller runs commands and checks.
#
# The endpoint and the model come from a settings file on this machine (in no repo):
#   ${QWEN_DELEGATE_SETTINGS:-~/.config/qwen-delegate/settings.json}
# The profile (CLAUDE.md, permissions.deny) is the caller's: CLAUDE_CONFIG_DIR is inherited.
# Runs on macOS, Linux and Git Bash on Windows; needs only claude, curl and perl.
#
# Exit codes: 2 = wrong usage or no settings file, 3 = the endpoint does not answer (nothing was sent),
#   4 = it stopped partway: endpoint gone, no output for --idle seconds (600), longer than --max (1800), or an error.
#   5 = another session on this machine is using it (nothing was sent).
#   130 = interrupted. After 4 or 130 with --edit, files may be half-changed: the caller looks at the diff before taking over.
set -euo pipefail

settings="${QWEN_DELEGATE_SETTINGS:-$HOME/.config/qwen-delegate/settings.json}"
tools="Read,Grep,Glob"
mode="default"
dir="$PWD"
idle=600 # a slow PC can be silent for over 4 minutes while it reads the prompt
max=1800

while [ $# -gt 0 ]; do
  case "$1" in
    --edit) tools="$tools,Edit,Write"; mode="acceptEdits"; shift ;;
    --dir) dir="${2:?--dir needs a folder}"; shift 2 ;;
    --idle) idle="${2:?--idle needs seconds}"; shift 2 ;;
    --max) max="${2:?--max needs seconds}"; shift 2 ;;
    --) shift; break ;;
    -*) echo "qwen-run.sh: unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
for n in "$idle" "$max"; do
  case "$n" in ''|*[!0-9]*) echo "qwen-run.sh: --idle and --max need whole seconds" >&2; exit 2 ;; esac
done
prompt="${1:-}"
[ -n "$prompt" ] || { echo "qwen-run.sh: no prompt" >&2; exit 2; }
[ -f "$settings" ] || { echo "qwen-run.sh: no settings file: $settings (see SKILL.md)" >&2; exit 2; }

# Without this value the task would go to the default endpoint, so stop instead.
url=$(sed -n 's/.*"ANTHROPIC_BASE_URL"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$settings" | head -n 1)
[ -n "$url" ] || { echo "qwen-run.sh: no ANTHROPIC_BASE_URL in $settings" >&2; exit 2; }
curl -sf -m 5 -o /dev/null "${url%/}/api/tags" || {
  echo "qwen-run.sh: Ollama does not answer at $url" >&2; exit 3; }

cd "$dir" || exit 2
work=$(mktemp -d)
pid=""
lock="${QWEN_DELEGATE_LOCK:-${XDG_CACHE_HOME:-$HOME/.cache}/qwen-delegate.lock}"
stop() {
  [ -n "$pid" ] || return 0
  kill "$pid" 2>/dev/null || true
  for _ in 1 2 3 4 5; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  kill -9 "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  pid=""
}
trap 'stop; rm -rf "$work"' EXIT
trap 'exit 130' INT TERM HUP

# One at a time: a second task makes both slower. The system drops a flock when its last holder ends, so nothing
# is left behind; claude inherits it, so a run whose script was killed still counts as busy.
mkdir -p "$(dirname "$lock")"
exec 9>>"$lock"
perl -e 'use Fcntl ":flock"; open(my $f, ">>&=", 9) or die "flock: $!"; exit(flock($f, LOCK_EX | LOCK_NB) ? 0 : 5)' || {
  echo "qwen-run.sh: busy with another task (lock $lock)" >&2; exit 5; }

fail() {
  stop
  echo "qwen-run.sh: stopped partway: $1" >&2
  [ "$mode" = default ] || echo "qwen-run.sh: files in $dir may be half-changed; check the diff" >&2
  exit 4
}

# The prompt goes through stdin: --tools would swallow a positional argument after it.
# The stream is only for seeing progress; the answer is taken from its last line.
printf '%s' "$prompt" > "$work/prompt"
claude \
  --settings "$settings" --strict-mcp-config --no-session-persistence \
  --permission-mode "$mode" --tools "$tools" \
  --output-format stream-json --verbose --include-partial-messages -p \
  < "$work/prompt" > "$work/out" 2> "$work/err" &
pid=$!

# Count model output and tool results only: claude's own retry notices also make the stream grow.
progress() { grep -cE '"type":"(content_block_delta|user)"' "$work/out" || true; }
seen=0; last=$SECONDS; probed=$SECONDS; misses=0; begun=$SECONDS; first=""; quiet=0
while kill -0 "$pid" 2>/dev/null; do
  sleep 1
  now=$(progress)
  [ "$now" = "$seen" ] || {
    [ -n "$first" ] || first=$((SECONDS - begun))
    [ $((SECONDS - last)) -le "$quiet" ] || quiet=$((SECONDS - last))
    seen=$now; last=$SECONDS
  }
  [ $((SECONDS - last)) -lt "$idle" ] || fail "no output for ${idle}s"
  [ $((SECONDS - begun)) -lt "$max" ] || fail "longer than ${max}s"
  if [ $((SECONDS - probed)) -ge 10 ]; then
    if curl -sf -m 5 -o /dev/null "${url%/}/api/tags"; then misses=0; else misses=$((misses + 1)); fi
    probed=$SECONDS
    [ "$misses" -lt 3 ] || fail "Ollama no longer answers at $url"
  fi
done
code=0; wait "$pid" || code=$?
pid=""

result=$(grep '"type":"result"' "$work/out" | tail -n 1 || true)
answer=$(printf '%s' "$result" | perl -0777 -ne '
  if (/"result":"((?:[^"\\]|\\.)*)"/s) { my $t = $1; my %c = (n=>"\n", t=>"\t", r=>"\r", b=>"\b", f=>"\f");
    $t =~ s{\\(?:u([0-9a-fA-F]{4})|(.))}{defined $1 ? do { my $u = chr hex $1; utf8::encode($u); $u } : $c{$2} // $2}ges; print $t }')
if [ "$code" -ne 0 ] || [ -z "$answer" ] || ! printf '%s' "$result" | grep -q '"is_error":false'; then
  tail -n 5 "$work/err" >&2
  [ -z "$answer" ] || printf '%s\n' "$answer" >&2
  fail "claude ended with an error or without an answer (exit $code)"
fi
printf '%s\n' "$answer"
echo "qwen-run.sh: first output after ${first:-?}s, longest silence ${quiet}s, total $((SECONDS - begun))s" >&2
