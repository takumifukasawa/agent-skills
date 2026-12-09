---
name: git-finish-to-base
description: Finish a branch into the branch it was cut from — its base, often not main (stacked branches, branches cut from develop or another feature). Establishes the base, syncs the base in first and runs the project's check, then either merges the branch into the base locally (--no-ff, in whichever worktree has the base checked out) or opens a pull request against the base. Asks before pushing a base or deleting the branch; merges the pull request only when told to go all the way ("merge まで", "全部やって"), which also closes the linked issue. Use when the user says "元のブランチにマージして", "切った元にマージして", "親ブランチに戻して", "main にマージして", "PR を作って", "元のブランチ向けに PR を作って", "親ブランチ宛てに PR", "draft で PR を作って", "このブランチを終わらせて", "コミットしてから PR を作って", "commit してマージして", "issue も閉じて", "issue を紐づけて PR", "commit して push して merge して issue も閉じて", "PR を作って merge まで", "全部やって", "merge the PR too", "merge this into its base", "merge back into the parent branch", "open a PR against the parent", "create a pull request", "finish this branch".
---

# git-finish-to-base — merge a branch into its base, or open a PR against it

Two ways to finish a branch, with the same first half: establish the base, bring it in, check, then either **merge locally** or **open a PR**. Doing the first half every time is what keeps the second half from surprising anyone: conflicts are resolved on the branch, not on the base, and the PR shows only the branch's own commits.

Script: `${CLAUDE_SKILL_DIR}/../git-sync-from-base/scripts/base-branch.sh` (it lives in the sibling skill `git-sync-from-base`, which this skill also follows for the sync step).

## 0. Which one

Decide from what the user said; ask only when it doesn't say.

- **Merge locally**: "マージして", "merge into …", a personal repository without PR review, a stacked branch going back into its parent.
- **PR**: "PR を作って", "pull request", a base that is protected, a repository where the project's `AGENTS.md` / `CLAUDE.md` / CONTRIBUTING says changes go through review.

- **PR, then merge it** (all the way): the user asked for the merge as well as the PR in this request — "PR を作って merge まで", "commit・push・merge・issue close まで", "全部やって" about finishing this branch, "merge the PR too". Only from the user's words this time: a PR is opened for review, and merging it without being told skips that. See §3b step 7.

If a local merge was asked for but the base is protected (`gh api repos/{owner}/{repo}/branches/<base> --jq .protected` → `true`), the merge could not be pushed: stop before merging, say so, and offer a PR instead.

## 1. Establish the base

```sh
git fetch
bash "${CLAUDE_SKILL_DIR}/../git-sync-from-base/scripts/base-branch.sh" [--base <name>]
```

Read the result as `git-sync-from-base` §1 says: on `candidates=` (exit 2) ask; on an inferred source (`nearest`, `reflog`, `default`) say which base and why in one line, and record it once confirmed (`--base <name> --record`). The PR's base and the merge target both come from here, so a wrong base here is a PR against the wrong branch.

Also stop when:
- `ahead=0`: the base already has everything; there is nothing to finish.

## 2. Sync and check

First the branch's uncommitted changes, if any: commit them or stop, as `git-sync-from-base` §6 says. Uncommitted edits are not part of what would be merged or pushed, so finishing without them would leave out work the user thinks is in.

If `behind > 0`, merge the base into the branch as `git-sync-from-base` §2 does (merge, not rebase; resolve only mechanical conflicts; regenerate lockfiles), including §3 when the base itself has landed. Then run the project's check on the branch. Don't finish a branch whose check fails: report it and stop.

## 2b. Linked issues

When the branch resolves an issue, let GitHub close it when the work lands, instead of closing it yourself: a closing keyword (`Closes #123`) in the PR body closes the issue when the PR is merged, and in a commit message when that commit reaches the default branch. The issue then closes at the moment the work is really in, decided by whoever merges or pushes.

1. **Find the issue**, only from evidence, never by guessing from the topic: the user's words; the branch name (`123-fix-foo`, `issue-123`, `fix/123`); `#123` in the branch's commits (`git log <base>..<branch>`); a branch made with `gh issue develop` (`gh issue develop --list <n>` shows it). Confirm each with `gh issue view <n> --json number,title,state,body`: it exists, is an issue (not a PR), and is open.
2. **Decide close or reference.** Read the issue against the diff. The branch does all the issue asks → `Closes #<n>`. Part of it, or a step toward it → `Refs #<n>`, which links without closing. Unsure → ask. An issue in another repository is `Closes owner/repo#<n>`.
3. **Where the keyword goes** depends on whether the base is the default branch (`gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`):
   - **Base is the default branch**: the PR body (§3b), or the merge commit message (§3a), which closes the issue when the base is pushed.
   - **Base is another branch** (a stacked parent, `develop`): GitHub closes nothing on that merge. Write `Refs #<n>`, and say in the report that the issue stays open until the work reaches the default branch, through the PR that carries it there. Don't close it by hand: the work is not in the default branch yet.
4. A commit on the branch may already say `Fixes #<n>`: that closes the issue whenever the commit reaches the default branch, by any route. Mention it in the report if that was not meant.

## 3a. Merge locally

1. Find where the base is checked out: `git worktree list --porcelain` (a `branch refs/heads/<base>` line). git refuses to check out one branch in two places, so:
   - checked out in a worktree: merge there. If that worktree has uncommitted changes, stop: they may be the user's or another session's; never stash or reset them away.
   - checked out nowhere: `git worktree add <tmp> <base>`, merge there, remove `<tmp>` afterwards.
   - never switch some other worktree's branch to the base to make room.
2. If the local base is behind its remote, ask before fast-forwarding it (`git merge --ff-only origin/<base>` in that worktree).
3. `git -C <base worktree> merge --no-ff <branch> -m "Merge <branch> into <base>"`, with the line from §2b as a second `-m` (`-m "Closes #123"`) when there is one. Because §2 already brought the base in, this should not conflict; if it does, `git merge --abort` and report: the base moved since §2.
4. Run the check again in the base's worktree.
5. Then ask, as two separate questions:
   - **push the base?** Others see it at once, and on a shared base it cannot be quietly undone. If the merge commit says `Closes #<n>`, say that pushing closes that issue.
   - **delete the branch?** `git branch -d <branch>` (refuses an unmerged branch) and, if it had a worktree, `git worktree remove <path>`. Not while another session may be working in that worktree. Branches cut from this one keep working, but their base is now gone: they follow `git-sync-from-base` §3 next time.

## 3b. Open a pull request

1. If a PR for the branch is already open (`gh pr view --json url,baseRefName,state`), don't create another: report its URL. If its base differs from the one established in §1, say so; changing it (`gh pr edit --base <base>`) needs the user's OK.
2. Push the branch: `git push -u origin <branch>`. The request for a PR covers pushing this branch, not any other.
3. Write the title and body the way the project does: its PR template (`.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/`), `AGENTS.md` / `CLAUDE.md`, or the last few merged PRs (`gh pr list --state merged -L 5`). Say what changed and why, how it was checked, and what was not checked. Add the line from §2b (`Closes #123` / `Refs #123`) where the template puts it, else at the end of the summary.
4. `gh pr create --base <base> --head <branch> --title "…" --body-file -` (`--draft` when asked). Passing `--base` explicitly matters: without it and without `gh-merge-base`, gh uses the default branch.
5. For a stacked PR, say in the body which PR it builds on, so reviewers read them in order.
6. Report the URL. Unless the user asked to go all the way, stop here and don't merge it. Watching it for CI and review comments is `/steward`'s job, if the user wants that.
7. **All the way** (§0): merge the PR yourself, once it may be merged:
   - Not when the project requires review (`AGENTS.md` / `CLAUDE.md` / CONTRIBUTING, a CODEOWNERS file covering the change, or `gh pr view --json reviewDecision` → `REVIEW_REQUIRED`): say so and stop at the PR.
   - CI: if the repository runs checks, wait for them (`gh pr checks --watch`); on a failure, stop and report it. A required check that never starts is a reason to stop, not to bypass.
   - `gh pr merge <n>` with the method the repository uses (the last merged PRs, or what the repository allows; `--merge` if unsure). Never `--admin`.
   - After it lands: the `Closes #<n>` issues close by themselves; confirm with `gh issue view <n> --json state`. Bring the local base up to date where it is checked out (`git -C <base worktree> pull --ff-only`, only if that worktree is clean), and ask about deleting the branch as in §3a step 5.

## 4. Report

One short block: branch → base (and how the base was established), what ran (sync merge, check), the result (merge commit / PR URL), each linked issue and what will happen to it (closes on merge / on push / stays open until the default branch, and why; closed, when §3b step 7 merged it), and what is left to the user (push the base, delete the branch, review the PR).

## Project-specific settings

A project's `AGENTS.md` / `CLAUDE.md` may fix the base ("PRs go to `develop`"), forbid local merges, or name the check and the PR format; follow those over the defaults above.

## Related

- `git-sync-from-base`: the other direction, and the base-finding script.
- `parallel-worktree-task`: merging implementer subagents' worktrees back during orchestrated work (its `wt-merge.sh` adds the guards for that loop).
- `/ship` (built in, typed by the user): commit, push, PR, and watching it, in one go.
