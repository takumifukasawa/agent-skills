#!/usr/bin/env bash
# Find the branch a branch was cut from (its "base"). git does not record it, so look in this order:
#   1. --base <name>                      (the user said it)
#   2. git config branch.<b>.gh-merge-base (recorded earlier; also what `gh pr create` reads)
#   3. the base of the branch's open pull request (gh)
#   4. the nearest branch: the fewest commits of <b> since the fork point. A branch created after <b> (reflog's
#      first entry) is skipped; without both times, a branch that contains <b> and has moved on is skipped.
#      A tie is not guessed: the reflog's "Created from <x>" may settle it, otherwise exit 2 with the candidates.
#   5. the remote's default branch, when no other branch shares history with <b>.
#
#   bash base-branch.sh [--branch <b>] [--base <name>] [--record] [--no-gh]
#
# Prints key=value lines: branch, base, source (explicit|gh-merge-base|pr|nearest|reflog|default), fork_point,
# ahead (commits of <b> not in base), behind (commits of base not in <b>), and when it applies:
#   base_gone=<name>   gh-merge-base names a branch that no longer exists (often: it was merged and deleted)
#   candidates=<a> <b> (exit 2) several branches are equally near; ask which one
# --record writes the result to branch.<b>.gh-merge-base. Exit 0 found / 1 error / 2 ambiguous.
set -euo pipefail

branch="" base_arg="" record=0 use_gh=1
while [ $# -gt 0 ]; do
  case "$1" in
    --branch) branch=$2; shift 2 ;;
    --base) base_arg=$2; shift 2 ;;
    --record) record=1; shift ;;
    --no-gh) use_gh=0; shift ;;
    *) echo "usage: base-branch.sh [--branch <b>] [--base <name>] [--record] [--no-gh]" >&2; exit 64 ;;
  esac
done

git rev-parse --git-dir >/dev/null 2>&1 || { echo "base-branch: not a git repository" >&2; exit 1; }
[ -n "$branch" ] || branch=$(git branch --show-current)
[ -n "$branch" ] || { echo "base-branch: detached HEAD; pass --branch <b>" >&2; exit 1; }
git show-ref --verify -q "refs/heads/$branch" || { echo "base-branch: no local branch $branch" >&2; exit 1; }
remote=$(git config "branch.$branch.remote" 2>/dev/null || true)
[ -n "$remote" ] && [ "$remote" != "." ] || remote=origin

# A branch name as a usable ref: the local branch if there is one, else <remote>/<name>.
resolve() {
  local n=${1#refs/heads/}
  n=${n#"$remote/"}
  if git show-ref --verify -q "refs/heads/$n"; then echo "$n"
  elif git show-ref --verify -q "refs/remotes/$remote/$n"; then echo "$remote/$n"
  fi
}

# When a local branch was created: the time of its first reflog entry (empty if the reflog has expired).
made() { git reflog show --date=unix --format=%gd "$1" 2>/dev/null | tail -1 | sed -n 's/.*@{\([0-9]*\)}$/\1/p'; }

finish() { # <base> <source>
  local b=$1 src=$2 fp
  fp=$(git merge-base "$branch" "$b" 2>/dev/null || true)
  echo "branch=$branch"
  echo "base=$b"
  echo "source=$src"
  echo "fork_point=${fp:0:12}"
  echo "ahead=$(git rev-list --count "$b..$branch")"
  echo "behind=$(git rev-list --count "$branch..$b")"
  if [ "$record" = 1 ]; then
    git config "branch.$branch.gh-merge-base" "${b#"$remote/"}"
    echo "recorded=branch.$branch.gh-merge-base"
  fi
  exit 0
}

# 1. explicit
if [ -n "$base_arg" ]; then
  r=$(resolve "$base_arg")
  [ -n "$r" ] || { echo "base-branch: no branch $base_arg (local or $remote/)" >&2; exit 1; }
  finish "$r" explicit
fi

# 2. recorded
cfg=$(git config "branch.$branch.gh-merge-base" 2>/dev/null || true)
if [ -n "$cfg" ]; then
  r=$(resolve "$cfg")
  if [ -n "$r" ]; then record=0; finish "$r" gh-merge-base; fi
  echo "base_gone=$cfg"
fi

# 3. open pull request
if [ "$use_gh" = 1 ] && command -v gh >/dev/null 2>&1; then
  pr_base=$(gh pr view "$branch" --json baseRefName,state -q 'select(.state=="OPEN") | .baseRefName' 2>/dev/null || true)
  if [ -n "$pr_base" ]; then
    r=$(resolve "$pr_base")
    [ -n "$r" ] && finish "$r" pr
  fi
fi

# 4. nearest branch
tip=$(git rev-parse "refs/heads/$branch")
created=$(made "refs/heads/$branch")
best="" ties=""
while IFS= read -r ref; do
  case "$ref" in
    "refs/heads/$branch" | "refs/remotes/$remote/$branch" | refs/remotes/*/HEAD) continue ;;
  esac
  name=${ref#refs/heads/}
  case "$ref" in
    refs/remotes/*)
      short=${ref#refs/remotes/}
      git show-ref --verify -q "refs/heads/${short#*/}" && continue   # a local branch of that name exists
      name=$short ;;
  esac
  ctip=$(git rev-parse "$ref")
  # A branch created after <b> is not its base (a child, or a younger sibling). When the reflog does not give
  # both times (remote branches, expired reflogs), fall back to the graph: skip a branch that contains <b> and
  # has moved on, since that is usually a child.
  c=""; [ "${ref#refs/heads/}" != "$ref" ] && c=$(made "$ref")
  if [ -n "$c" ] && [ -n "$created" ]; then
    [ "$c" -gt "$created" ] && continue
  elif [ "$ctip" != "$tip" ] && git merge-base --is-ancestor "$tip" "$ctip"; then
    continue
  fi
  fp=$(git merge-base "$tip" "$ctip" 2>/dev/null) || continue
  d=$(git rev-list --count "$fp..$tip")
  if [ -z "$best" ] || [ "$d" -lt "$best" ]; then best=$d; ties=$name
  elif [ "$d" -eq "$best" ]; then ties="$ties $name"
  fi
done < <(git for-each-ref --format='%(refname)' refs/heads "refs/remotes/$remote")

if [ -n "$ties" ]; then
  set -- $ties
  [ $# -eq 1 ] && finish "$1" nearest
  # Several equally near: the reflog's first entry may name the start point ("Created from HEAD" names nothing).
  hint=$(git reflog show --format=%gs "refs/heads/$branch" 2>/dev/null | tail -1 | sed -n 's/^branch: Created from //p')
  if [ -n "$hint" ] && [ "$hint" != HEAD ]; then
    h=$(resolve "$hint")
    for t in $ties; do [ "$t" = "$h" ] && finish "$h" reflog; done
  fi
  echo "branch=$branch"
  echo "candidates=$ties"
  for t in $ties; do
    echo "candidate=$t tip=$(git log -1 --format='%h %cr' "$t") at_fork_point=$([ "$(git rev-parse "$t")" = "$(git merge-base "$tip" "$t")" ] && echo yes || echo no)"
  done
  exit 2
fi

# 5. default branch
def=$(git symbolic-ref -q --short "refs/remotes/$remote/HEAD" 2>/dev/null || true)
if [ -n "$def" ]; then
  r=$(resolve "$def")
  [ -n "$r" ] && finish "$r" default
fi
echo "base-branch: no branch shares history with $branch, and $remote has no default branch" >&2
exit 1
