#!/usr/bin/env bash
# Symlink the skills in this repo into one or more agent skill directories, so they are available in all of
# your projects on this machine.
#
# A "skill" is any directory containing a SKILL.md, at any depth (e.g. meta/skill-creator/SKILL.md). Skills
# are linked FLAT into the destination by their directory name — categories are for organizing this repo, not
# part of the installed name. Symlinks point at this checkout, so edits show up immediately (new sessions).
#
# Two kinds of destination:
#   DEST       gets every skill.
#   DEST_WORK  gets every skill except those marked for personal use only, i.e. whose SKILL.md frontmatter has
#                metadata:
#                  scope: personal
#              (skills that carry work into the user's personal accounts or publications: notes, blog posts).
#              Use it for a work profile.
# With neither set: DEST = $CLAUDE_CONFIG_DIR/skills, else ~/.claude/skills.
#
# Usage:
#   ./install.sh                                          # link into ${CLAUDE_CONFIG_DIR:-~/.claude}/skills/
#   DEST=/path ./install.sh                               # link into a custom destination
#   DEST="/one /two" DEST_WORK="/three" ./install.sh      # several destinations
#   ./install.sh --quiet                                  # only print changes and warnings (used by the git hooks)
#
# Keep the destinations in a gitignored .install.local.sh next to this script; it is sourced when neither DEST
# nor DEST_WORK is set in the environment. Example (Claude Code profiles and Codex profiles, which read
# $CODEX_HOME/skills; ~/.agents/skills is shared by every Codex profile):
#   DEST="$HOME/.claude-personal/skills $HOME/.codex-personal/skills"
#   DEST_WORK="$HOME/.claude/skills $HOME/.codex/skills"
#
# Each run also removes the links it owns that are no longer wanted: links into this checkout that are broken
# (a skill renamed or deleted) or that point at a skill this destination should not get. Other entries in the
# destination (your own skills, links elsewhere) are never touched.
set -euo pipefail

quiet=0
[ "${1:-}" = "--quiet" ] && quiet=1
say() { [ $quiet -eq 1 ] || echo "$@"; }

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

# Links from a linked worktree break as soon as the worktree is removed.
if git -C "$REPO_DIR" rev-parse --git-dir >/dev/null 2>&1 &&
  [ "$(cd "$REPO_DIR" && cd "$(git rev-parse --git-dir)" && pwd -P)" != "$(cd "$REPO_DIR" && cd "$(git rev-parse --git-common-dir)" && pwd -P)" ] &&
  [ -z "${INSTALL_FROM_WORKTREE:-}" ]; then
  echo "install.sh: this is a linked worktree; run it from the main checkout (or set INSTALL_FROM_WORKTREE=1)" >&2
  exit 1
fi

if [ -z "${DEST:-}" ] && [ -z "${DEST_WORK:-}" ] && [ -f "$REPO_DIR/.install.local.sh" ]; then
  # shellcheck disable=SC1091
  source "$REPO_DIR/.install.local.sh"
fi
if [ -z "${DEST:-}" ] && [ -z "${DEST_WORK:-}" ]; then
  DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
fi
read -ra ALL_DESTS <<< "${DEST:-}"
read -ra WORK_DESTS <<< "${DEST_WORK:-}"

# scope of a skill: "personal" when its frontmatter says so, else "any".
scope_of() {
  awk 'NR==1 && $0!="---" {exit} NR>1 && $0=="---" {exit}
       /^[[:space:]]+scope:[[:space:]]*personal[[:space:]]*$/ {print "personal"; found=1; exit}
       END {if (!found) print "any"}' "$1/SKILL.md"
}

# Collect skills: "name<TAB>dir<TAB>scope" lines; the first one wins on a duplicate name.
skills=""
seen=" "
while IFS= read -r skill_md; do
  dir="$(dirname "$skill_md")"
  name="$(basename "$dir")"
  case "$seen" in
    *" $name "*) echo "WARN: duplicate skill name '$name' ($dir) — skipped; rename one of them" >&2; continue ;;
  esac
  seen="$seen$name "
  skills="$skills$name	$dir	$(scope_of "$dir")
"
done < <(find "$REPO_DIR" -name .git -prune -o -name .claude -prune -o -name node_modules -prune -o -name SKILL.md -print | sort)

# Git Bash on Windows: `ln -s` makes a COPY unless native symlinks are allowed (Developer Mode or admin), and a
# copy neither follows edits nor can be told apart from a user's own skill. Make a directory junction instead:
# no rights needed, works across drives, and Git Bash's readlink / rm treat it as a symlink.
case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*)
    make_link() { # <target dir> <link path>
      [ -L "$2" ] && rm "$2"
      cmd //c mklink //J "$(cygpath -w "$2")" "$(cygpath -w "$1")" >/dev/null
    } ;;
  *) make_link() { ln -snf "$1" "$2"; } ;;
esac

removed=0
install_into() { # <dest> <work: 0|1>
  local d=$1 work=$2 name dir scope wanted=" " l t
  mkdir -p "$d"
  while IFS='	' read -r name dir scope; do
    [ -n "$name" ] || continue
    if [ "$work" -eq 1 ] && [ "$scope" = personal ]; then continue; fi
    wanted="$wanted$name "
    if [ -e "$d/$name" ] && [ ! -L "$d/$name" ]; then
      echo "WARN: $d/$name exists and is not a symlink — left alone" >&2
      continue
    fi
    if [ "$(readlink "$d/$name" 2>/dev/null)" != "$dir" ]; then
      make_link "$dir" "$d/$name"
      echo "linked: $name ($d)"
    fi
  done <<< "$skills"
  # Remove our own links that are broken or no longer wanted here.
  for l in "$d"/* "$d"/.[!.]*; do
    [ -L "$l" ] || continue
    t=$(readlink "$l")
    case "$t" in "$REPO_DIR"/*) ;; *) continue ;; esac
    case "$wanted" in *" $(basename "$l") "*) [ -e "$l" ] && continue ;; esac
    rm "$l"
    echo "removed: $(basename "$l") ($d)"
    removed=$((removed + 1))
  done
}

for d in ${ALL_DESTS[@]+"${ALL_DESTS[@]}"}; do install_into "$d" 0; done
for d in ${WORK_DESTS[@]+"${WORK_DESTS[@]}"}; do install_into "$d" 1; done

# This repo is public: turn on the pre-commit scan for private names / paths / secrets (AGENTS.md), and the
# hooks that re-run this script after a pull or a branch checkout.
if git -C "$REPO_DIR" rev-parse --git-dir >/dev/null 2>&1; then
  git -C "$REPO_DIR" config core.hooksPath .githooks
  [ -f "$REPO_DIR/.public-check.local" ] || echo "NOTE: create .public-check.local (private terms for scripts/check-public.sh; see AGENTS.md)"
fi

say "done. every skill: ${ALL_DESTS[*]:-(none)}; without scope: personal: ${WORK_DESTS[*]:-(none)}; $removed stale link(s) removed."
say "Start a new session (or /clear) for the agents to pick up new skills."
