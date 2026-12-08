---
name: parallel-worktree-task
description: The orchestrator's loop for running implementer subagents in parallel, one git worktree each — create the worktree, brief the implementer (work only there, set the worktree up, never git stash), then merge its branch back with guards (refuse on a dirty main checkout, keep the worktree on a conflict, never chain merge and remove), and only then remove the worktree and branch. Bundled scripts wt-new.sh / wt-merge.sh. Use when the user says "worktree で並列に実装させて", "実装役ごとに worktree を切って", "実装役のブランチをマージして", "worktree を片付けて", "マージが競合した", "run implementers in parallel worktrees", "merge the implementer's branch", "clean up the worktree".
---

# parallel-worktree-task — one implementer, one worktree, merged back safely

An orchestrator session hands each task to a fresh implementer subagent working in its own git worktree, then merges the branches back one by one. Done by hand, every round is a long one-liner (create, brief, merge, remove, mark done) and the same accidents recur: the implementer edits the main checkout instead of its worktree, a merge stops on a conflict while the same line already deleted the branch, the orchestrator stashes changes that were really the user's. This skill is the loop with those guards built in.

The opposite direction — bringing each branch's base into the parallel branches — is [git-sync-from-base](../git-sync-from-base/SKILL.md); finishing an ordinary branch (merge into its base, or a PR) is [git-finish-to-base](../git-finish-to-base/SKILL.md).

Scripts (run from the main checkout): `${CLAUDE_SKILL_DIR}/scripts/wt-new.sh`, `${CLAUDE_SKILL_DIR}/scripts/wt-merge.sh`. If the project uses a worktree manager CLI instead of plain `git worktree`, create and remove with that tool and keep the guards of §4 (check them by hand, or adapt the script's `git worktree remove` line).

## 1. Before a parallel batch

- List the files each task will touch. Two tasks that restructure the same module or the same test file will conflict on every merge; run them one after the other, or merge the long one first.
- Check the machine's load (`uptime`; load average well above the core count). Heavy checks running in several worktrees at once time out and look like real failures; lower the batch size instead.

## 2. Create

```sh
bash "${CLAUDE_SKILL_DIR}/scripts/wt-new.sh" <name> [base-branch]   # base defaults to the current branch; recorded in branch.<name>.gh-merge-base
# -> path=<worktree> branch=<branch> start_commit=<sha>
```

Location `$WT_ROOT/<name>` (default `../<repo>-worktrees/<name>`), branch `$WT_BRANCH_PREFIX<name>`. Record `start_commit`: the implementer's checks run against it.

## 3. Brief the implementer

Keep the shared rules in one file the project keeps (gitignored is fine, but not a temp dir that a reboot clears) and send only the task-specific part. What every brief needs:

- **Work only in `<path>`**: prefix every shell command with `cd <path> &&` and confirm `git rev-parse --show-toplevel` before editing or committing. A subagent starts in the session's directory (the main checkout); commands without the `cd` land there.
- **Setup once**: dependencies installed in the worktree; gitignored generated or tool files copied from the main checkout; build caches the worktree's own. Do not symlink a build output directory shared by branches (a Cargo `target`, a bundler cache keyed by path): builds from different branches overwrite each other and checks fail for no code reason. Put the project's steps in a setup script and name it in the brief.
- **Never `git stash`**: the stash list is shared by every worktree; a `pop` can apply someone else's old entry. Set work aside with a WIP commit.
- Commit on the worktree branch only; do not merge, push or switch branches. No machine identifiers (device ids, team ids, LAN IPs) or session links in code, commits or the brief.
- Run the project's check against `start_commit` in the foreground, paste the output into a report file, return a short status (done / blocked / failed, commit, questions). Questions go in the return value, not mid-task.

## 4. Merge back

After judging the result yourself (the check output, `git log <start_commit>..<branch>`, not the implementer's summary):

```sh
WT_COAUTHOR="<name> <email>" WT_POST_MERGE="<reinstall deps, optional>" \
  bash "${CLAUDE_SKILL_DIR}/scripts/wt-merge.sh" [--copy <report path>] <worktree-path> "<one-line title>"
```

The script:
- **refuses** when the main checkout has uncommitted changes (they may be the user's or another agent's: ask before moving them; never `checkout` / `reset` / `stash` them away), when the worktree has uncommitted changes or untracked files (the implementer did not finish; the worktree is removed with `--force`, so they would be lost), when there is nothing to merge, or when a merge is already open;
- copies `--copy` files (gitignored reports) from the worktree first;
- merges with `--no-ff`;
- **only when the merge commit exists and no MERGE_HEAD is left**: reports changed lockfiles, runs `WT_POST_MERGE`, removes the worktree, deletes the merged branch (`git branch -d`, which refuses an unmerged one).

Exit codes: 0 merged and cleaned up / 2 conflict, worktree and branch kept / 1 refused, nothing merged (also when git itself would not start the merge, e.g. an untracked file in the main checkout is in the way) / 3 merged but `WT_POST_MERGE` failed, worktree kept: fix it, then `--finish`. After 0, run the project's check on the merged result and record the merge wherever the plan's progress lives.

## 5. Conflicts (exit 2)

| Conflicted file | What to do |
|---|---|
| Append-style docs (plans, progress logs, debt lists, indexes) | Resolve yourself: keep both sides' additions; two deletions of different entries → apply both |
| Lockfiles | Don't hand-merge: resolve the manifest, take one side of the lockfile, regenerate it with the package manager |
| Code and tests | The orchestrator doesn't resolve them. `git merge --abort`, then brief a new implementer: "in `<path>`, merge `<current branch>` into `<branch>`, keep both sides' behaviour, make the check pass". Then run wt-merge.sh again |

After resolving and committing: `grep -n '^<<<<<<<\|^>>>>>>>' <files>` must be empty, then `bash "${CLAUDE_SKILL_DIR}/scripts/wt-merge.sh" --finish <worktree-path>`.

## 6. When something is off

- A polluted worktree (stash popped into it, wrong base): don't repair it; remove it with `--force` and create a new one.
- Leftovers: `git worktree list`, `git worktree prune`, `git branch --list '<prefix>*'`.
- Project-specific setup, check commands, worktree location and merge rules belong in the project's `AGENTS.md` / `CLAUDE.md` or a project-local skill; follow those over the defaults here.
