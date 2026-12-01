#!/usr/bin/env bash
# Turn Claude Code session logs (*.jsonl) into one readable Markdown transcript: only what the user typed
# and the text Claude wrote back. Tool calls and results, slash-command wrappers (lines starting with "<"),
# subagent turns and compaction summaries are dropped. Several logs are concatenated in the order given.
# usage: transcript.sh <session.jsonl>... > transcript.md
set -eu
[ $# -gt 0 ] || { echo "usage: transcript.sh <session.jsonl>..." >&2; exit 1; }
for f in "$@"; do
  jq -r 'select(.isSidechain!=true and .isCompactSummary!=true) |
   if .type=="user" then
     (.message.content | if type=="string" then . else ([.[]?|select(.type=="text")|.text]|join("\n")) end) as $t
     | select($t!="" and ($t|startswith("<")|not) and ($t|startswith("This session is being continued")|not))
     | "### 👤 user　\(.timestamp)\n\n\($t)\n"
   elif .type=="assistant" then
     ([.message.content[]?|select(.type=="text")|.text]|join("\n")) as $t | select($t!="")
     | "#### 🤖 Claude　\(.timestamp)\n\n\($t)\n"
   else empty end' "$f"
done
