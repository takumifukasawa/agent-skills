#!/usr/bin/env bash
# Hand one task to a separate Claude Code that talks to a local LLM (Ollama), and print its answer.
#
# Usage: qwen-run.sh [--edit] [--dir <folder>] "<prompt>"
#   Read-only by default. --edit also lets it change files inside the folder.
#   It never gets Bash or MCP: the caller runs commands and checks.
#
# The endpoint and the model come from a settings file on this machine (in no repo):
#   ${QWEN_DELEGATE_SETTINGS:-~/.config/qwen-delegate/settings.json}
# The profile (CLAUDE.md, permissions.deny) is the caller's: CLAUDE_CONFIG_DIR is inherited.
# Runs on macOS, Linux and Git Bash on Windows; needs only claude and curl.
#
# Exit codes: 2 = wrong usage or no settings file, 3 = the endpoint does not answer.
set -euo pipefail

settings="${QWEN_DELEGATE_SETTINGS:-$HOME/.config/qwen-delegate/settings.json}"
tools="Read,Grep,Glob"
mode="default"
dir="$PWD"

while [ $# -gt 0 ]; do
  case "$1" in
    --edit) tools="$tools,Edit,Write"; mode="acceptEdits"; shift ;;
    --dir) dir="${2:?--dir needs a folder}"; shift 2 ;;
    --) shift; break ;;
    -*) echo "qwen-run.sh: unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
prompt="${1:-}"
[ -n "$prompt" ] || { echo "qwen-run.sh: no prompt" >&2; exit 2; }
[ -f "$settings" ] || { echo "qwen-run.sh: no settings file: $settings (see SKILL.md)" >&2; exit 2; }

# Without this value the task would go to the default endpoint, so stop instead.
url=$(sed -n 's/.*"ANTHROPIC_BASE_URL"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$settings" | head -n 1)
[ -n "$url" ] || { echo "qwen-run.sh: no ANTHROPIC_BASE_URL in $settings" >&2; exit 2; }
curl -sf -m 5 -o /dev/null "${url%/}/api/tags" || {
  echo "qwen-run.sh: Ollama does not answer at $url" >&2; exit 3; }

cd "$dir"
# The prompt goes through stdin: --tools would swallow a positional argument after it.
printf '%s' "$prompt" | claude \
  --settings "$settings" --strict-mcp-config --no-session-persistence \
  --permission-mode "$mode" --tools "$tools" -p
