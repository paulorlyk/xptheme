#!/bin/bash
# The Classic Caption extension in real Cinnamon at each scale (caption-shot.sh), compared with
# XP's places (caption_compare.py). THEME-DIR is a built XP-Luna-for-Mint or XP-Classic-for-Mint;
# the comparison runs in that theme's build/venv (Pillow) and reads its build records
# (msstyles.path or scheme.path, borders). Shots and logs go to OUT-DIR/<scale>x.
# usage: [SCALES='1 2 3'] caption.sh THEME-DIR [OUT-DIR]     (default OUT-DIR: build/test-caption)
set -uo pipefail
THEME=$(realpath "$1"); ROOT=$(dirname "$(dirname "$THEME")")
OUT=$(realpath -m "${2:-$ROOT/build/test-caption}")
HERE=$(dirname "$(realpath "$0")")
rc=0
for k in ${SCALES:-1 2 3}; do
  mkdir -p "$OUT/${k}x"
  if ! SCALE=$k "$HERE/caption-shot.sh" "$THEME" "$OUT/${k}x" >"$OUT/${k}x/shot.log" 2>&1 \
     || [ ! -f "$OUT/${k}x/plain.png" ]; then
    echo "FAIL ${k}x: caption-shot.sh didn't finish (see $OUT/${k}x/shot.log)"; rc=1; continue
  fi
  "$ROOT/build/venv/bin/python" -I "$HERE/caption_compare.py" "$THEME" "$OUT/${k}x" || rc=1
done
exit $rc
