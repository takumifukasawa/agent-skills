#!/usr/bin/env bash
# Merge one implementer's worktree branch into the current branch of the main checkout; only after the
# merge commit exists, remove the worktree and delete the (now merged) branch.
#   bash wt-merge.sh [--copy <relpath>]... <worktree-path> "<merge title>"
#   bash wt-merge.sh --finish <worktree-path>        # clean up after you resolved a conflict and committed
# --copy: gitignored files the implementer left in the worktree (a report, say), copied into the main
#   checkout at the same relative path before the merge.
# Exit 0 = merged and cleaned up; 2 = conflict (worktree and branch kept); 1 = refused, nothing merged;
#      3 = merged, but WT_POST_MERGE failed (worktree and branch kept).
# Env: WT_COAUTHOR="Name <email>" adds a Co-Authored-By trailer to the merge commit.
#      WT_POST_MERGE="<command>" runs in the main checkout after the merge, before the clean-up (e.g. reinstall deps);
#      if it fails the worktree is kept (exit 3).
set -euo pipefail

finish=0
copies=()
while [ $# -gt 0 ]; do
  case $1 in
    --finish) finish=1; shift ;;
    --copy)
      [ $# -ge 2 ] || { echo 'wt-merge: --copy needs a path' >&2; exit 64; }
      copies+=("$2"); shift 2 ;;
    *) break ;;
  esac
done
if [ $# -lt 1 ] || { [ $finish -eq 0 ] && [ $# -lt 2 ]; }; then
  echo 'usage: wt-merge.sh [--copy <relpath>]... <worktree-path> "<merge title>" | wt-merge.sh --finish <worktree-path>' >&2
  exit 64
fi
path=$(cd "$1" && pwd -P)
title=${2:-}

main=$(git rev-parse --show-toplevel)
cd "$main"
if [ "$(git rev-parse --git-common-dir)" != "$(git rev-parse --git-dir)" ]; then
  echo "wt-merge: run this from the main checkout, not from a worktree" >&2
  exit 1
fi
common_of() { (cd "$1" && cd "$(git rev-parse --git-common-dir)" && pwd -P); }
branch=$(git -C "$path" branch --show-current)
if [ -z "$branch" ] || [ "$path" = "$(cd "$main" && pwd -P)" ] || [ "$(common_of "$path")" != "$(common_of "$main")" ]; then
  echo "wt-merge: $path is not a worktree of this repository on a branch" >&2
  exit 1
fi

# Uncommitted work in the worktree, untracked files included (gitignored ones are not listed): the worktree is
# removed with --force, so anything listed here would be lost.
require_clean_worktree() {
  local wtdirty
  wtdirty=$(git -C "$path" status --porcelain)
  if [ -n "$wtdirty" ]; then
    echo "$wtdirty" >&2
    echo "wt-merge: the worktree has uncommitted or untracked files; the implementer did not finish committing. $1" >&2
    exit 1
  fi
}

lockfiles='package-lock.json pnpm-lock.yaml yarn.lock bun.lockb Cargo.lock go.sum poetry.lock uv.lock Gemfile.lock composer.lock'
cleanup() {
  local before=$1 changed=""
  for f in $lockfiles; do
    git diff --quiet "$before" HEAD -- "$f" 2>/dev/null || changed="$changed $f"
  done
  [ -z "$changed" ] || echo "wt-merge: dependency lockfiles changed:$changed (reinstall in the main checkout)"
  if [ -n "${WT_POST_MERGE:-}" ]; then
    sh -c "$WT_POST_MERGE" || {
      echo "wt-merge: WT_POST_MERGE failed; the merge is done, the worktree is kept. Fix it, then: wt-merge.sh --finish $path" >&2
      exit 3
    }
  fi
  git worktree remove --force "$path"
  git branch -d -q "$branch"
  echo "wt-merge: removed worktree $path and branch $branch"
  git log --oneline -1
  echo "wt-merge: next: run the project's check on the merged result"
}

if [ $finish -eq 1 ]; then
  if git rev-parse -q --verify MERGE_HEAD >/dev/null; then
    echo "wt-merge: a merge is still open (MERGE_HEAD). Resolve, git add, git commit, then --finish again." >&2
    exit 2
  fi
  git merge-base --is-ancestor "$branch" HEAD || {
    echo "wt-merge: $branch is not merged into HEAD yet; nothing to finish" >&2
    exit 1
  }
  require_clean_worktree "Commit or remove them in the worktree, then --finish again."
  # The merge commit is the first merge on the path from the branch tip to HEAD (commits may follow it).
  m=$(git rev-list --merges --ancestry-path --reverse "$branch..HEAD" | head -1)
  cleanup "$(git rev-parse "${m:-HEAD}^1")"
  exit 0
fi

if git rev-parse -q --verify MERGE_HEAD >/dev/null; then
  echo "wt-merge: a merge is already open (MERGE_HEAD). Finish or abort it first." >&2
  exit 1
fi
dirty=$(git status --porcelain --untracked-files=no)
if [ -n "$dirty" ]; then
  echo "$dirty" >&2
  echo "wt-merge: the main checkout has uncommitted changes. They may belong to the user or another agent: ask before moving them; never checkout/reset them away." >&2
  exit 1
fi
require_clean_worktree "Not merging."
if [ "$(git rev-list --count "HEAD..$branch")" -eq 0 ]; then
  echo "wt-merge: $branch has no commits that HEAD lacks; nothing to merge" >&2
  exit 1
fi

for c in ${copies[@]+"${copies[@]}"}; do
  if [ -e "$path/$c" ] && [ ! -e "$main/$c" ]; then
    mkdir -p "$(dirname "$main/$c")"
    cp -R "$path/$c" "$main/$c"
  fi
done

before=$(git rev-parse HEAD)
msg="Merge $branch: $title"
[ -z "${WT_COAUTHOR:-}" ] || msg=$(printf '%s\n\nCo-Authored-By: %s' "$msg" "$WT_COAUTHOR")
set +e
git merge --no-ff -q "$branch" -m "$msg" 2>&1 | tail -20
rc=${PIPESTATUS[0]}
set -e
if ! git rev-parse -q --verify MERGE_HEAD >/dev/null && [ "$(git rev-parse HEAD)" = "$before" ]; then
  # git refused before starting (e.g. an untracked file in the main checkout would be overwritten): nothing to resolve.
  echo "wt-merge: git did not start the merge (exit $rc; see its message above). Nothing was merged; fix that and run wt-merge.sh again." >&2
  exit 1
fi
if [ "$rc" -ne 0 ] || git rev-parse -q --verify MERGE_HEAD >/dev/null; then
  echo "wt-merge: merge stopped (exit $rc). Conflicted files:" >&2
  git diff --name-only --diff-filter=U >&2
  echo "wt-merge: worktree $path and branch $branch are kept. Resolve, commit, then: wt-merge.sh --finish $path" >&2
  exit 2
fi
cleanup "$before"
