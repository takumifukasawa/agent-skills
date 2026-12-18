#!/usr/bin/env bash
# Find style values written directly in UI code instead of through design tokens.
#
#   find-raw-styles.sh [--allow <path>]... [--no-radius] [--no-shadow] <dir-or-file>...
#
#   --allow <path>   skip this file or directory (the token file itself, generated files, fixtures). Repeatable.
#   --no-radius      do not flag arbitrary radii (rounded-[...]).
#   --no-shadow      do not flag arbitrary shadows (shadow-[...]).
#
# Flags, in .ts .tsx .js .jsx .vue .svelte .astro .html .css .scss files:
#   - hex colors (#fff, #1a2b3c, #1a2b3c80)
#   - color functions: rgb() rgba() hsl() hsla() oklch() oklab()
#   - Tailwind palette colors used directly: bg-white, text-black, border-gray-200, ring-blue-500/50 ...
#   - Tailwind arbitrary colors: bg-[#...], text-[rgb(...)], border-[color:...]
#   - Tailwind arbitrary radii and shadows: rounded-[4px], rounded-t-[6px], shadow-[0_1px_...]
# Sizes (text-[13px], h-[34px]) are not flagged: they are not theme values.
#
# Prints file:line: text for each hit and exits 1 if there is any, so a project can run it as a check.
# A false hit (a hex in a URL fragment, a color in a test fixture) is fixed by --allow on that path,
# not by loosening the patterns.
set -u

allow=()
radius=1
shadow=1
paths=()
while [ $# -gt 0 ]; do
  case "$1" in
    --allow) allow+=("$2"); shift 2 ;;
    --no-radius) radius=0; shift ;;
    --no-shadow) shadow=0; shift ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) paths+=("$1"); shift ;;
  esac
done
[ ${#paths[@]} -gt 0 ] || { echo "usage: $0 [--allow <path>]... <dir-or-file>..." >&2; exit 2; }

palette='slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose'
utils='bg|text|border|border-[trblxy]|ring|ring-offset|outline|fill|stroke|from|via|to|divide|accent|caret|decoration|placeholder|shadow'
pat="(^|[^&0-9A-Za-z_/])#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})([^0-9A-Za-z_-]|$)"
pat+="|(^|[^A-Za-z-])(rgba?|hsla?|oklch|oklab)\("
pat+="|(^|[^A-Za-z-])(${utils})-(white|black|(${palette})-[0-9]{2,3})([^0-9A-Za-z-]|$)"
pat+="|(^|[^A-Za-z-])(${utils})-\[(#|rgb|hsl|oklch|oklab|color:)"
[ $radius = 1 ] && pat+="|(^|[^A-Za-z-])rounded(-[a-z]{1,2})?-\["
[ $shadow = 1 ] && pat+="|(^|[^A-Za-z-])shadow-\[[^]]*[0-9]"

hits=$(grep -rnE "$pat" "${paths[@]}" \
  --include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' --include='*.mjs' \
  --include='*.vue' --include='*.svelte' --include='*.astro' --include='*.html' \
  --include='*.css' --include='*.scss' \
  --exclude-dir=node_modules --exclude-dir=dist --exclude-dir=out --exclude-dir=build 2>/dev/null)

for a in "${allow[@]+"${allow[@]}"}"; do
  a=${a%/}
  hits=$(printf '%s\n' "$hits" | grep -vE "^(\./)?${a//./\\.}(/|:)" || true)
done
hits=$(printf '%s\n' "$hits" | sed '/^$/d')

if [ -n "$hits" ]; then
  printf '%s\n' "$hits"
  n=$(printf '%s\n' "$hits" | wc -l | tr -d ' ')
  echo "" >&2
  echo "$n line(s) write a color, radius or shadow directly. Use the design tokens (the project's design-system doc lists them); if a token is missing, add it to the token file instead of writing the value here." >&2
  exit 1
fi
echo "no raw style values."
