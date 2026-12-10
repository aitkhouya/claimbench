#!/usr/bin/env bash
# Render a terminal command (or a text file) to PNG: shot.sh <out.png> <title> -- <command...>
#                                                    shot.sh <out.png> <title> --file <path>
set -uo pipefail
out="$1"; title="$2"; shift 2
tmp=$(mktemp -d)
if [ "$1" = "--file" ]; then
  cp "$2" "$tmp/out.txt"; shown="cat $2"
else
  shift
  shown="$*"
  FORCE_COLOR=1 COLUMNS=${COLUMNS:-120} TERM=xterm-256color bash -c "$*" > "$tmp/out.txt" 2>&1
fi
A2H="${ANSI2HTML:-$(command -v ansi2html || true)}"
if [ -z "$A2H" ]; then echo "ansi2html not found; set ANSI2HTML" >&2; exit 1; fi
{ printf '\033[1;32m$ %s\033[0m\n' "$shown"; cat "$tmp/out.txt"; } | "$A2H" --scheme=dracula --title "$title" > "$tmp/page.html"
python3 - "$tmp/page.html" "$title" <<'PY'
import sys,re
p=sys.argv[1]; t=sys.argv[2]
h=open(p).read()
css="<style>body{margin:0;background:#1e1f29}.ansi2html-content{font:14px/1.35 'DejaVu Sans Mono',monospace;padding:18px 22px;white-space:pre-wrap}.bar{font:600 13px 'DejaVu Sans',sans-serif;color:#cfd2dc;background:#2b2d3a;padding:8px 22px;border-bottom:1px solid #444}</style>"
h=h.replace("</head>",css+"</head>",1)
h=re.sub(r"(<body[^>]*>)",r"\1<div class='bar'>● ● ●&nbsp;&nbsp; "+t.replace("&","&amp;").replace("<","&lt;")+"</div>",h,count=1)
open(p,"w").write(h)
PY
lines=$(wc -l < "$tmp/out.txt")
height=$(( (lines + 3) * 19 + 80 ))
[ $height -gt 4000 ] && height=4000
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --window-size=1200,$height \
  --screenshot="$out" "file://$tmp/page.html" >/dev/null 2>&1
rm -rf "$tmp"
echo "screenshot: $out"
