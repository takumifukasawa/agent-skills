#!/usr/bin/env bash
# Create one git worktree + branch for one implementer task, from the main checkout.
#   bash wt-new.sh <name> [base-branch]
# Worktree: $WT_ROOT/<name> (default: ../<repo>-worktrees/<name>). Branch: $WT_BRANCH_PREFIX<name> (default: none).
# Prints "path=<worktree> branch=<branch> start_commit=<short sha>" for the implementer prompt.
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "usage: wt-new.sh <name> [base-branch]" >&2
  exit 64
fi
name=$1
main=$(git rev-parse --show-toplevel)
if [ "$(git -C "$main" rev-parse --git-common-dir)" != "$(git -C "$main" rev-parse --git-dir)" ]; then
  echo "wt-new: run this from the main checkout, not from a worktree" >&2
  exit 1
fi
base=${2:-$(git -C "$main" branch --show-current)}
if [ -z "$base" ]; then
  echo "wt-new: the main checkout is on a detached HEAD; pass the base branch: wt-new.sh <name> <base-branch>" >&2
  exit 1
fi
root=${WT_ROOT:-$(dirname "$main")/$(basename "$main")-worktrees}
path=$root/$name
branch=${WT_BRANCH_PREFIX:-}$name

if [ -e "$path" ]; then
  echo "wt-new: $path already exists (git worktree list)" >&2
  exit 1
fi
mkdir -p "$root"
git -C "$main" worktree add -q -b "$branch" "$path" "$base"
# Record where the branch was cut from (read by gh pr create and git-sync-from-base / git-finish-to-base).
git -C "$main" config "branch.$branch.gh-merge-base" "$base"
echo "path=$path branch=$branch start_commit=$(git -C "$path" rev-parse --short HEAD)"
