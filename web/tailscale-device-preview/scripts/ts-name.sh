#!/usr/bin/env bash
# Print the path of the tailscale CLI and this machine's MagicDNS name (without the trailing dot).
# usage: ts-name.sh   -> "<cli path>\t<name>.<tailnet>.ts.net"
set -eu
ts="$(command -v tailscale || true)"
[ -n "$ts" ] || ts=/Applications/Tailscale.app/Contents/MacOS/Tailscale   # macOS app without the CLI on PATH
[ -x "$ts" ] || { echo "tailscale CLI not found" >&2; exit 1; }
name="$("$ts" status --self --json | jq -r '.Self.DNSName' | sed 's/\.$//')"
printf '%s\t%s\n' "$ts" "$name"
