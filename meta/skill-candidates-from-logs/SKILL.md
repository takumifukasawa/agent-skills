---
name: skill-candidates-from-logs
description: Find what is worth turning into a skill or a script by counting what past sessions of this project did over and over — read the saved Claude Code transcripts, count Bash commands, skills and subagents, find the lines every subagent prompt repeats, then propose candidates with the evidence (how often, sample commands) and build the chosen ones. Covers many sessions, unlike retrospective-codify (the current session only). Use when the user says "よく使う処理をスキルにしたい", "切り出せる処理を探して", "セッションのログから繰り返しを探して", "何をスキル化すべき？", "repeated commands across sessions", "what should I turn into a skill", "mine my session logs".
---

# skill-candidates-from-logs — let the transcripts say what repeats

Memory of "what we keep doing" is biased toward the last session. The transcripts are not: Claude Code saves every session of a project as JSONL, with every tool call. Counting them shows the loops that cost the most turns, and the boilerplate pasted into every subagent prompt.

## 1. Count

```sh
python3 -I "${CLAUDE_SKILL_DIR}/scripts/mine-transcripts.py" [--dir <transcripts dir>] [--top 60]
```

- Default directory: `<config dir>/projects/<project path, every non-alphanumeric char replaced by "-">/`, `<config dir>` = `$CLAUDE_CONFIG_DIR`, else `~/.claude`. Users keep several profiles: if nothing is found, list `<config dir>/projects/` (and any `~/.claude-*/projects/`) and ask which one, or pass `--dir`.
- It reads the sessions and the subagents' own transcripts (`<session>/subagents/*.jsonl`). It prints: tool counts, skills invoked, subagent types, the first three words of every Bash command — main sessions and subagents in separate tables, since what implementers repeat is often the best candidate (heredoc bodies and quoted strings folded, `cd` skipped), and lines repeated across subagent prompts (task ids, shas and paths folded).
- Then look closer at the top patterns: `--pattern NAME=REGEX` (repeatable) counts and samples the full commands matching REGEX, e.g. `--pattern 'merge=git merge --no-ff' --pattern 'rm=worktree rm'`.
- Codex sessions (`$CODEX_HOME`, else `~/.codex`) use another format; the script does not read them. Say so if the user works with both.

The output quotes real commands and prompts (paths, names, sometimes identifiers). Read it locally; never paste it raw into a commit, an issue or a public skill.

## 2. Read the numbers

What makes a good candidate:
- **A chain that repeats with small variations**: the same 3-6 commands run in sequence with only a name or id changed (create → setup → merge → remove). A script with arguments beats a skill that describes the chain.
- **Guard logic redone each time**: checks the agent keeps writing inline (`git status --porcelain` before a merge, `test -x <binary> || install`, waiting for a log line then killing the process). Those belong in the script, so they can't be forgotten.
- **Prompt boilerplate**: lines that appear in tens of subagent prompts. Move them into one shared file and a template; the prompt keeps only the task-specific fields.
- **Known traps**: cross-check the project's learnings / postmortem notes. A pattern that has its own "we broke X by doing Y" entry is a candidate even at a lower count.

Not candidates: plain `git log` / `git status` / `grep` (reading, not a procedure); one-off investigations; steps a command or an existing skill already covers (check the installed skills and the project's scripts first).

## 3. Propose, then build

1. Show the user a short list: per candidate, the evidence (counts, one sample), what it would become (script, skill, both, or a shared prompt file), and where (project-local or a shared skills repo). Mention what you left out and why.
2. Let the user choose. For a shared / public skills repo, rewrite in neutral terms: no project, product, person or host names, no home paths (the repo's own rules and genericity check apply).
3. Build: scripts first (they carry the guards), then a SKILL.md that says when to use them and what each exit code means. Test the scripts against a throwaway repository or fakes for the external tools rather than the real project state.
4. Make the project point to it (its agent rules / docs index), so the next session uses the script instead of rebuilding the one-liner.

Related: [retrospective-codify](../retrospective-codify/SKILL.md) (codify the current session's trial and error), [skill-creator](../skill-creator/SKILL.md) (conventions for writing the skill).
