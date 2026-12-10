---
name: summarize-answer
description: Summarize the assistant's own answer in about three lines, when the user asks for it — by default the answer just given; another one when the user points at it ("さっきの検算"), or the work so far when asked. Keeps the outcome, what the user has to decide or do, and the caveat that matters (failed, not verified, a risk); drops the process. Adds nothing and softens nothing. Use when the user says "3行で", "3行でまとめて", "要約して", "短くまとめて", "つまり？", "結論だけ", "一言で", "要点は？", "TL;DR", "summarize that", "in three lines", "what's the bottom line". Not for summarizing documents, files, web pages or meetings.
---

# summarize-answer — the answer in three lines

A long answer buries the two things the user needs: what happened, and what is waiting for them. This skill
rewrites an answer the assistant already gave into a few lines that keep exactly those, and nothing that was not
in it.

## 1. Which answer

- By default, the assistant's last answer before this request.
- The user points at another one ("さっきの検算", "PR の説明", "最初の案"): that one.
- "ここまで", "今日やったこと", "全体を": the work in this conversation so far, from its start or from where the
  user says.
- When the answer is no longer in context (the conversation was compacted), summarize from what is available and
  say in one clause that it is from the summary, not the full answer.

Don't run tools to redo or re-check the work. The point is to restate, fast.

## 2. What goes into the lines

Three lines unless the user gave a number ("1行で", "5行で"). Fill them in this order of priority, and stop when
the lines run out:

1. **The outcome**: what was done or found, as a fact. With the decisive number and what it is relative to
   ("3.2 % of pixels changed, all in the header").
2. **What waits for the user**: a question to answer, a decision, an action only they can take. If the answer
   asked something, it must survive: a summary that drops the open question loses the turn.
3. **The caveat that changes how to read 1**: failed, partly done, not verified, a risk, a side effect.

Leave out: the steps taken, tool names and commands unless the user needs to run them, explanations the user
already has, and lists that can be counted instead ("5 files" rather than the five names). Keep an identifier (a
PR number, a path, a commit) only when the user needs it to act.

## 3. Faithful, not new

- Add nothing that was not in the answer: no new advice, no new conclusion, no fresh guess.
- Keep the strength of every claim. "Not verified" stays not verified; "failed" does not become "mostly worked";
  "I recommend A" does not become "A is decided".
- If the answer cannot be honestly cut to the number of lines (several open questions of equal weight), use the
  lines for the open questions and add "詳細は上の回答" rather than dropping one.

## 4. Form

- Plain lines, no heading, no preamble ("要約すると…"), no closing offer.
- One point per line. A line readable in one glance: about 50-70 Japanese characters, or 15-25 English words.
- Bullets only when the user's environment renders them; otherwise plain lines.
- In the user's language, following the user's other instructions on terms and tone.

## Worked example

An answer of about 40 lines reported: a skill was written and registered; the two checks passed; an actual run was
not tried; and it ended by asking whether to commit, open a PR and merge. Three lines:

```
send-to-session スキルを作り、marketplace と README に登録した。validate と公開チェックは通過。
実際にほかのセッションへ送るテストはしていない。
commit → PR → merge → main 更新まで進めてよいか確認待ち。
```

Line 1 is the outcome, line 2 the caveat, line 3 what waits for the user. The 40 lines of rules, file names and
reasoning are gone; nothing new was added. Adapt the content, not the wording.
