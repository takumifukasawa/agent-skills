---
name: sync-branches-from-main
description: Bring the latest main (or another base branch) into every feature branch you are working on in parallel — each git worktree in turn — and report one table of what happened per branch (merged, conflict aborted, skipped because of uncommitted changes, already contained in main). Never pushes, never deletes branches or worktrees. Use when the user says "main を取り込んで", "各ブランチに main をマージして", "worktree を最新にして", "ブランチを main に追従させて", "main の修正を全部のブランチに入れて", "sync branches with main", "merge main into all my branches", "update my worktrees from main".
---

# sync-branches-from-main — merge the base branch into parallel branches

Agents (and people) often keep several feature branches alive at once, one git worktree each. Every fix that lands on main then has to reach all of them, and doing it by hand means a dozen near-identical merges, some of which conflict and some of which shouldn't be touched at all (another session is mid-edit). This skill does them one by one, conservatively, and ends with one table.

The base branch is `main` unless the user names another (`develop`, `release/x`); read "main" below as "the base branch".

## 1. List the branches

First `git fetch`. The branches are merged with the local `main`; if it is behind `origin/main` (`git rev-list --count main..origin/main`), say so and ask before fast-forwarding it — otherwise you spread an old main to every branch.

```sh
git worktree list --porcelain | sed -n 's/^worktree //p' | while IFS= read -r w; do
  b=$(git -C "$w" branch --show-current)
  [ -n "$b" ] || continue
  printf '%s\t%s\tdirty=%s\tbehind=%s\tahead=%s\n' "$b" "$w" \
    "$(git -C "$w" status --porcelain | wc -l | tr -d ' ')" \
    "$(git rev-list --count "$b"..main)" "$(git rev-list --count main.."$b")"
done
```

- If the user named branches, take only those. Otherwise take every branch with `behind > 0`, except main itself.
- `ahead=0` means main already contains the branch: do not merge into it. Report it as a clean-up candidate and leave deleting it to the user — it may also be a branch just created from main with no commits yet, so say which one it looks like (`git log -1 --format=%cr <branch>`, does the worktree have work in progress).
- `dirty > 0`: skip it and report it. Don't stash or commit someone's half-done work — another session may be editing that worktree right now, and a stash it doesn't know about looks like lost work.
- Branches without a worktree: if the user asked for them, check them out in a temporary worktree (`git worktree add <tmp> <branch>`), merge there, and remove that temporary worktree afterwards. Never switch the branch of a worktree someone else is using.
- Note main's HEAD and what is new on it (`git log --oneline <old-base>..main`). If the user stated where the branches forked, check it with `git merge-base --is-ancestor <fork> <branch>`.

## 2. Merge one branch at a time

In each worktree:

1. `git merge --no-edit main`. Merge, don't rebase: you can't tell whether the branch was pushed or whether another session builds on its commits, and a rebase rewrites both.
2. On conflict:
   - Resolve it yourself only when both sides' intent is obvious and mechanical: import lists, two additions to the same table or index, append-only docs (changelogs, handoff notes). Then commit the merge.
   - When choosing a side needs a judgement (logic, behaviour, a renamed API), `git merge --abort` and report the files and why. A wrong resolution that passes the tests is worse than an aborted merge.
   - Lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `Cargo.lock`, ...): don't hand-merge; resolve the manifest, then regenerate the lockfile with the package manager.
3. Run the project's check in that worktree — whatever the project calls "done" (`AGENTS.md`/`CLAUDE.md`/README; e.g. `npm test`, `make check`). Install dependencies first if the worktree has none. If it fails, keep the merge and report it, with one line on whether main's change broke it or the combination with the branch did.
4. One branch at a time. Running several heavy checks at once on one machine produces time-outs that look like real failures.

## 3. Report

| Branch | Result | Check | Note |
|---|---|---|---|
| feature-a | merged (`abc1234`) | pass | |
| feature-b | conflict, aborted | — | `src/x.ts`: both sides change the retry logic; needs a decision |
| feature-c | skipped | — | 4 uncommitted changes |
| feature-d | already in main | — | clean-up candidate |

End by saying that nothing was pushed, and list the clean-up candidates (deleting their worktrees and branches is the user's call).

## Project-specific settings

A project can name its worktree location, check command and any merge rules in its `AGENTS.md`/`CLAUDE.md`; follow those over the defaults above.
