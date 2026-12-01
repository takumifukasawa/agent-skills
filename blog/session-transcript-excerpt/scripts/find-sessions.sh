#!/usr/bin/env bash
# List the Claude Code session logs of a project that mention a pattern, oldest first.
# usage: find-sessions.sh <pattern> [project-dir]   (project-dir defaults to the current directory)
# The logs live in $CLAUDE_CONFIG_DIR/projects/<project path with / and . turned into ->/*.jsonl
# (CLAUDE_CONFIG_DIR defaults to ~/.claude).
set -eu
pattern="${1:?usage: find-sessions.sh <pattern> [project-dir]}"
project="$(cd "${2:-.}" && pwd)"
dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects/$(printf '%s' "$project" | sed 's#[/.]#-#g')"
[ -d "$dir" ] || { echo "no session logs at $dir (set CLAUDE_CONFIG_DIR if your config lives elsewhere)" >&2; exit 1; }
for f in $(ls -tr "$dir"/*.jsonl); do
  grep -qF -- "$pattern" "$f" || continue
  first="$(jq -r 'select(.timestamp) | .timestamp' "$f" | head -1)"
  last="$(jq -r 'select(.timestamp) | .timestamp' "$f" | tail -1)"
  printf '%s\t%s .. %s\t%s hits\n' "$f" "$first" "$last" "$(grep -cF -- "$pattern" "$f")"
done
