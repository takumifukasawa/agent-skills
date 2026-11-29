---
name: agent-switch-handoff
description: Hand work over to a different coding agent or machine (Claude Code ↔ Codex, or another PC) — first bring the project's docs up to date with the usual handoff skill, then write one paste-ready brief (where, branch and HEAD, progress, what is already verified, what isn't, next steps, how to run the checks, what not to do). Also the receiving side — check the brief against the real repository before resuming. Use when the user says "Codex に引き継ぎたい", "Claude に引き継ぎたい", "引き継ぎ文を作って", "キリのいいところでまとめて", "続きは codex でやる", "別の PC で続ける", "Codex から引き継いで", "引き継ぎを受けて再開して", "hand off to codex", "write a handoff brief", "pick up from codex".
---

# agent-switch-handoff — hand work to another agent, or pick it up

A handoff skill (`session-handoff` in an agent-harness project, `context-handoff` otherwise) makes the repository's docs ready for *the next session*. Switching agents needs one more thing: **the first message the other agent reads**. It has none of this conversation, may not know the project's conventions, and will otherwise redo what was already verified. This skill writes that message, and on the other side, checks it before trusting it.

## Handing over

1. **Reach a stopping point.** Bring the current task to a committable state (or say plainly that it is mid-way). Run the project's check and keep the result.
2. **Run the handoff skill** (`session-handoff` if the repo has `.harness/`, otherwise `context-handoff`), and commit the docs. Don't push unless the user asks — but if the receiver is on **another machine**, it can't see unpushed commits: ask whether to push, and if not, say in the brief how the work gets there (a bundle, a patch, a shared disk). The brief only points into the docs: every fact in it must already be in the repository, because the brief itself is pasted into a chat and lost.
3. **Collect the actual state:**
   ```sh
   git branch --show-current; git rev-parse --short HEAD; git status --short | wc -l
   git log --oneline <base>..HEAD | head -20
   git worktree list
   ```
   Plus the progress file if the project keeps one (a plan's checklist, `.harness/state/progress.json`, ...).
4. **Write the brief** with the template below. Show it in full in the reply, so the user can paste it, and also save it in a gitignored place if the project has one.

```markdown
Please take over the work on <repository>.

- Where: <worktree path relative to the repo> / branch <branch>, HEAD <short sha> (<pushed | not pushed>)
- Read first: <handoff doc> → <plan file> → <progress file, if any>
- Progress: <e.g. 6/11, now on N04>
- Verified: <what, and how — e.g. "undo of node moves: e2e test + checked on screen">
- Not verified / waiting for the user: <list>
- Next: <1–3 steps, in dependency order>
- Checks: `<the project's check command>` <+ any caveat, e.g. "this machine times out under load; I ran it with fewer workers, which is not proof">
- Don't: <the project's hard rules that bite here — no push, names that must not be written, ...>
```

Notes:
- The receiver is Codex: besides its global `$CODEX_HOME/AGENTS.md` (`~/.codex` unless set), Codex reads only the `AGENTS.md` files on the path from the repo root to its working directory. If the work touches a directory with its own `AGENTS.md` (or the project keeps rules elsewhere), list it under "Read first".
- The receiver is Claude Code: nested `CLAUDE.md`/`AGENTS.md` load when files in that directory are read, so listing them is optional.
- Write paths relative to the repository. Keep machine identifiers (home paths, device IDs, LAN addresses), secrets and private links out of the brief — it will be pasted somewhere else.

## Picking up

1. Check the brief against reality: `git -C <where> rev-parse --short HEAD`, `git status --short`. If HEAD moved or there are uncommitted changes the brief doesn't mention, tell the user before doing anything.
2. Run the catch-up skill (`session-catchup` or `context-catchup`) and read the files under "Read first". Where the brief and the docs disagree, the docs win; report the difference.
3. Don't redo what is listed as verified. Start from "Not verified" and "Next".
4. First reply: the state you received in three lines, then start on the first next step.
