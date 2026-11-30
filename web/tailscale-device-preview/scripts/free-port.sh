#!/usr/bin/env bash
# Print the first TCP port in [from, to] that nothing is listening on (macOS / Linux, needs lsof).
# usage: free-port.sh [from=5175] [to=5199]
set -eu
from="${1:-5175}"; to="${2:-5199}"
for p in $(seq "$from" "$to"); do
  lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1 || { echo "$p"; exit 0; }
done
echo "no free port in $from-$to" >&2; exit 1
