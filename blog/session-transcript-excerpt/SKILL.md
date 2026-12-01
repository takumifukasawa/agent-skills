---
name: session-transcript-excerpt
description: Pull the conversation out of past Claude Code sessions (the local *.jsonl logs) and turn the part about one topic into a quotable excerpt — for a making-of / behind-the-scenes post, a write-up of how something was built with AI, or a record of a design discussion. Finds the sessions, converts them to Markdown, selects the turns that are about the topic, quotes Claude verbatim (never summarized), and checks the quotes and the text for leaks before handing it over. Use when the user says "セッションのログからやり取りを抜き出して", "作り方の記事を書きたい", "making を作って", "Claude とのやり取りを記事に載せたい", "制作過程をまとめて", "会話ログを書き出して", "export the conversation", "extract the dialogue from my sessions", "write a making-of from the chat".
compatibility: Claude Code session logs on this machine (they are deleted after cleanupPeriodDays, 30 by default), jq.
metadata:
  scope: personal
---

# session-transcript-excerpt — session logs → a quoted excerpt

Showing how a piece of work was made with AI is more honest with the actual exchange than with a retelling. A retelling drifts: the agent's summary of what it said is smoother and more decisive than what it actually said. This skill keeps the real words and only chooses which ones to show.

## 0. Before starting

- **Logs expire.** Claude Code deletes session logs older than `cleanupPeriodDays` (30 days by default) in `settings.json`. If the user plans to do this for every project, suggest raising it (e.g. `3650`) now. Logs already deleted can't be recovered here; ask whether the user exported the conversation another way (a copied or downloaded transcript) and use that instead.
- Ask where the excerpt goes and in what form (a blog draft, a notes file, a callout format the site renders). Write drafts unpublished. Publishing is the user's call.
- Some work has no conversation worth showing (the user wrote it all). Then say so instead of padding an article.

## 1. Find the sessions

```bash
${CLAUDE_SKILL_DIR}/scripts/find-sessions.sh '<pattern>' [project-dir]
```
Use a pattern only that work's sessions contain: its directory (`src/feature-x`), its old working name too if it was renamed, or a distinctive term. The script prints each log with its first and last timestamp and hit count, oldest first. Drop the current session and sessions where the pattern only appears in passing. If logs are under a non-default config dir, set `CLAUDE_CONFIG_DIR`.

## 2. Convert to Markdown

```bash
${CLAUDE_SKILL_DIR}/scripts/transcript.sh <log1.jsonl> <log2.jsonl> ... > <scratch>/transcript.md
```
Keeps only what the user typed and the text Claude wrote. Tool calls and results, slash-command wrappers, subagent turns and compaction summaries are dropped. Keep this file outside the repository (scratchpad). It contains everything, including things that must not be published.

## 3. Select

Agree the rule with the user once, then apply it the same way to every turn:

- Keep the turns about **the work itself** (what it looks like, how it works, how it behaves, what was tried). Drop turns about process, tooling, checks, commits and environment.
- Keep rejected proposals about the work. They show the path taken.
- For each kept user turn, follow it with the key sentences of Claude's reply, **quoted verbatim** (cut with `…`, never paraphrase). A reply that only manages the process is left out.
- The user's own words may be normalized for register or typos if they ask (keep the meaning). Claude's are never rewritten.
- Keep chronological order, one column. Don't add headings, labels, timestamps or connecting commentary. They read as part of the record but nobody said them.
- List every dropped user turn, one line each, in your report (not in the excerpt), so the user can bring any back.

## 4. Verify

- **Quotes are real**: for each Claude excerpt, `grep -F` a distinctive fragment of it in `transcript.md`; any miss means it was rewritten, so fix it.
- **Nothing private**: grep the excerpt for absolute home paths, e-mail addresses, URLs (especially `claude.ai` session / artifact links), hostnames and IPs, machine names, tokens, and names of other projects, people or companies. Zero hits, or the user explicitly keeps one. Commit trailers such as `Claude-Session:` lines are not copied. For a wider sweep use a dedicated leak scan (e.g. the `leak-audit` skill).
- Render it where it will be published (local preview) and let the user read it there.

## Report

Where the draft is, how many turns were kept, the dropped turns (one line each), and the verification results.

## Worked example (adapt, don't copy)

A personal site publishes one "making" post per generative sketch, under the sketch's own URL in the blog. The sessions were found with the sketch's directory and its working name before the rename (`lab/wip`). The site renders `> [!me]` / `> [!claude]` callouts as chat bubbles, so each kept turn became:

```markdown
> [!me]
> (the user's words, normalized to polite form at their request)

> [!claude]
> (Claude's reply, quoted, cut with …)
```

The draft went into the writing vault with `publish: false`. The site's build fails if a making post is published before its sketch, so the user flips it after the sketch is live.
