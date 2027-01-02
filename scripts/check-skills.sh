#!/usr/bin/env bash
# Checks every SKILL.md against the mechanical limits in Anthropic's skill authoring best practices
# (platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices, read 2027-01-03).
#
#   scripts/check-skills.sh [dir]    dir holds <category>/<skill>/SKILL.md or <skill>/SKILL.md (default: this repo)
#
# The pre-commit hook runs it. Exit 1 when something is wrong; each line says what to change.
set -u
cd "${1:-$(dirname "$0")/..}" || exit 2
bad=0; n=0
ng() { echo "[check-skills] $1: $2"; bad=1; }
chars() { printf '%s' "$1" | LC_ALL=C tr -d '\200-\277' | wc -c | tr -d ' '; }   # UTF-8 characters in any locale

while IFS= read -r f; do
  n=$((n + 1)); dir="$(basename "$(dirname "$f")")"
  front="$(awk 'NR==1{ if ($0!="---") exit; next } $0=="---"{exit} {print}' "$f")"
  name="$(printf '%s\n' "$front" | sed -n 's/^name: *//p' | head -1)"
  # the value, plus the indented lines of a block scalar (description: >-)
  desc="$(printf '%s\n' "$front" | awk '/^description:/{on=1; sub(/^description: */,""); print; next} on&&/^[^ ]/{exit} on{sub(/^ +/,""); print}')"
  first="$(printf '%s\n' "$desc" | head -1)"
  [ "$name" = "$dir" ] || ng "$f" "name ($name) must match the directory ($dir)"
  printf '%s' "$name" | grep -qE '^[a-z0-9-]{1,64}$' || ng "$f" "name must be 1-64 characters of a-z, 0-9 and -"
  case "$name" in *claude*|*anthropic*) ng "$f" "name must not contain claude or anthropic" ;; esac
  case "$first" in
    '>'*|'|'*) desc="$(printf '%s\n' "$desc" | sed 1d)" ;;
    \"*|\'*) ;;
    *) if printf '%s' "$desc" | grep -qE ': |:$| #|^[][{}&*!%@`,?-]'; then
         ng "$f" "description is not valid YAML without quotes (': ', ' #' or a special first character): reword it, e.g. ' - ' for ': '"
       fi ;;
  esac
  [ -n "$desc" ] || ng "$f" "description is missing"
  c="$(chars "$desc")"; [ "$c" -le 1024 ] || ng "$f" "description has $c characters; the limit is 1024"
  t="$(printf '%s' "$desc" | grep -oE '<[^ <>][^<>]*>' | head -1)"; [ -z "$t" ] || ng "$f" "description contains a tag ($t): write an example value instead"
  l="$(wc -l <"$f" | tr -d ' ')"; [ "$l" -lt 500 ] || ng "$f" "$l lines; keep it under 500 and move details to references/"
  while IFS= read -r r; do
    [ "$(wc -l <"$r" | tr -d ' ')" -le 100 ] || head -20 "$r" | grep -qE '^(#+ *)?(Contents|目次)' ||
      ng "$r" "over 100 lines without a table of contents: add a 'Contents: ...' (目次: …) line under the title"
  done < <(find "$(dirname "$f")" -name '*.md' ! -name 'SKILL.md' ! -name 'README*')
done < <(find . -name SKILL.md -not -path './.git/*' | sort)
[ "$n" -gt 0 ] || { echo "[check-skills] no SKILL.md found"; exit 2; }
[ "$bad" = 0 ] && echo "[check-skills] ok ($n skills)"
exit "$bad"
