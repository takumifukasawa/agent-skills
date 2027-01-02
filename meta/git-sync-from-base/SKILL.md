---
name: git-sync-from-base
description: Bring a branch up to date with the branch it was cut from — its base, which is often not main (stacked branches, a feature branch cut from another feature or a release branch). Finds the base (the user's word, the gh-merge-base setting, the open PR's base, else the nearest branch; asks when two are equally near), merges it in, handles a base that was squash-merged and deleted, and can do every parallel worktree in turn, parents before children, ending with one table. Never pushes, never deletes branches or worktrees. Use when the user says "元のブランチを取り込んで", "切った元を取り込んで", "親ブランチに追従して", "main を取り込んで", "develop を取り込んで", "コミットしてから main を取り込んで", "各ブランチに main をマージして", "worktree を最新にして", "親がマージされたので追従して", "sync with the base branch", "merge the parent branch in", "update my branch from main", "update my worktrees".
---

# git-sync-from-base — merge the base branch into a branch

A branch's base is the branch it was cut from: main for most, but a stacked branch's base is its parent feature, and some teams cut from `develop` or `release/x`. git does not record it, and syncing with the wrong one (main instead of the parent) pulls in unrelated work or skips the parent's changes. So the first step is always to establish the base, then merge it in conservatively.

Script: `${CLAUDE_SKILL_DIR}/scripts/base-branch.sh` (also used by `git-finish-to-base`).

## 1. Establish the base

`git fetch` first. Then:

```sh
bash "${CLAUDE_SKILL_DIR}/scripts/base-branch.sh" [--branch <b>] [--base <name>]
```

It prints `base=`, `source=`, `fork_point=`, `ahead=`, `behind=`, looking in this order: the name the user gave (`--base`) → `git config branch.<b>.gh-merge-base` (recorded earlier; `gh pr create` reads the same key) → the base of the branch's open PR → the nearest branch (fewest commits of `<b>` since the fork point; branches created after `<b>` are skipped, since a child or a younger sibling is never the base) → the remote's default branch.

- **Exit 2, `candidates=`**: several branches are equally near (siblings cut from the same parent look alike). Don't pick one; show the candidates with the `candidate=` lines (`at_fork_point=yes` means that branch has not moved since `<b>` was cut from it, often the parent) and ask.
- **`source=nearest` / `reflog` / `default`**: an inference. Say which base you will use and why in one line before merging. When the user confirms, or names another, record it so the next run does not guess: run again with `--base <name> --record`.
- **`base_gone=<x>`**: the recorded base no longer exists. Usually it was merged and deleted: see §3.
- If the local base is behind its remote (`git rev-list --count <base>..origin/<base>`), say so and ask before fast-forwarding it; merging a stale base spreads old code.

## 2. Merge

In the branch's worktree (never switch the branch of a worktree another session is using):

1. If the worktree has uncommitted changes, handle them as §6 says before merging: commit them, or stop.
2. `git merge --no-edit <base>`. Merge, don't rebase: you can't tell whether the branch was pushed or whether another branch builds on its commits, and a rebase rewrites both.
3. On conflict:
   - Resolve it yourself only when both sides' intent is obvious and mechanical: import lists, two additions to the same table or index, append-only docs (changelogs, handoff notes). Then commit the merge.
   - When choosing a side needs a judgement (logic, behaviour, a renamed API), `git merge --abort` and report the files and why. A wrong resolution that passes the tests is worse than an aborted merge.
   - Lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `Cargo.lock`, ...): don't hand-merge; resolve the manifest, then regenerate the lockfile with the package manager.
4. Run the project's check in that worktree: whatever the project calls "done" (`AGENTS.md` / `CLAUDE.md` / README; e.g. `npm test`, `make check`). Install dependencies first if the worktree has none. If it fails, keep the merge and report it, with one line on whether the base's change broke it or the combination with the branch did.

## 3. The base was merged into its own base (stacked branches)

When the parent branch has landed (`base_gone=`, or `gh pr view <parent> --json state,baseRefName,headRefOid` says `MERGED`), the branch should now follow the parent's base (the grandparent, often main). How depends on how the parent landed:

- **Merge commit**: the parent's commits are in the grandparent as they are. Merge the grandparent in as in §2, then record it: `--base <grandparent> --record`.
- **Squash or rebase merge**: the grandparent holds a copy of the parent's changes under different commits, so a plain merge applies them twice and conflicts wherever the grandparent touched those lines since. Two ways; ask which:
  - `git rebase --onto <grandparent> <old parent tip> <b>` (old parent tip: `headRefOid` above, or the `fork_point`). Clean history, but it rewrites `<b>`: if `<b>` was pushed it needs a force push, and branches cut from `<b>` must follow.
  - `git merge <grandparent>` and resolve each conflict toward the grandparent's version of the parent's lines. No rewrite, but more conflicts.
- If `<b>` has an open PR whose base was the parent, its base must change too: GitHub retargets it by itself when the parent branch is deleted on merge; otherwise `gh pr edit <b> --base <grandparent>`, which changes what others see, so ask first.

## 4. Several branches at once

When the user asks for every worktree (or names several branches):

```sh
git worktree list --porcelain | sed -n 's/^branch refs\/heads\///p'
```

- Establish each branch's own base with the script; collect the ambiguous ones and ask about them together, once.
- Order: parents before children. If branch A is the base of branch B, sync A first, or B gets the old A.
- Skip a branch that is behind nothing (`behind=0`). Report a branch whose base already contains it (`ahead=0`, and it has commits) as a clean-up candidate; deleting it is the user's call. A branch just cut with no commits also shows `ahead=0`: tell which it looks like (`git log -1 --format=%cr <b>`, work in progress in its worktree).
- Branches without a worktree: if the user asked for them, check them out in a temporary worktree (`git worktree add <tmp> <b>`), merge there, remove that temporary worktree afterwards.
- One branch at a time. Several heavy checks at once on one machine produce time-outs that look like real failures.

## 5. Report

| Branch | Base (source) | Result | Check | Note |
|---|---|---|---|---|
| feature-a | main (gh-merge-base) | merged (`abc1234`) | pass | |
| feature-a2 | feature-a (pr) | merged (`def5678`) | pass | synced after feature-a |
| feature-b | main (nearest) | conflict, aborted | — | `src/x.ts`: both sides change the retry logic; needs a decision |
| feature-c | ? | not run | — | base unclear: feature-a or feature-d |
| feature-d | main | skipped | — | 4 uncommitted changes |

End by saying that nothing was pushed, and list the clean-up candidates.

## 6. Uncommitted changes

Merging into a tree with uncommitted edits mixes the merge with them, and a `merge --abort` cannot separate the two again. So before a merge (or a finish, in `git-finish-to-base`), the tree is clean: commit the changes first, or stop. Decide from the situation; ask only when it does not say:

- **The user asked to commit first** ("コミットしてから", "commit してから", "全部 commit して", "commit して PR"): commit, then continue.
- **They are this session's own edits for this branch's work**, at a point where they work (they build, or the check passes), and nothing else is in the tree: commit them, then continue, and list the commits in the report. Finishing or syncing the branch is what the user asked for, and the work is part of the branch.
- **Anything else**: files this session did not edit, a session that cannot tell who made them (a fresh one, another session's worktree), or own edits left half-done. Stop, show `git status --short`, and ask once: commit them and continue, or leave them and stop. Never stash, reset or discard them: another session may be editing them, and a stash it doesn't know about looks like lost work. In a run over several worktrees (§4), skip that one and put it in the table.

Committing:
- Stage by path, not `git add -A`. Leave out what looks machine-local (backups such as `*.bak*`, logs, `.env` and other secrets, editor files, build or capture output) and name what you left out.
- Unrelated changes go in separate commits. Write messages in the project's style (`git log --oneline -10`), and follow its rules for commits (`AGENTS.md` / `CLAUDE.md`).
- Leave the hooks on; never `--no-verify`. If a hook fails, fix the cause and commit again.

## Project-specific settings

A project can name its base branches, worktree location, check command and merge rules in its `AGENTS.md` / `CLAUDE.md` (e.g. "feature branches come from `develop`"); follow those over the defaults above.

## Related

- `git-finish-to-base`: the other direction: merge the branch into its base, or open a PR against it.
- `parallel-worktree-task`: creating implementer worktrees (its `wt-new.sh` records the base in `gh-merge-base`) and merging them back.
