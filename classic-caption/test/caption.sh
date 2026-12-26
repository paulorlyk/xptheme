#!/bin/bash
# The Classic Caption extension in real Cinnamon at each scale (caption-shot.sh), compared with
# XP's places (caption_compare.py). THEME-DIR is a built XP-Luna-for-Mint or XP-Classic-for-Mint;
# the comparison runs in that theme's build/venv (Pillow) and reads its build records
# (msstyles.path or scheme.path). Shots and logs go to OUT-DIR/<scale>x. A last pass,
# OUT-DIR/1x-switched, starts the session in the other XP theme (its build next to this one's,
# or $FROM) and switches to THEME-DIR before the shots (caption-shot.sh's FROM): the captions must
# follow a theme change. The two XP themes' frames are the same size, so Muffin keeps each
# window's frame and only moves the client: a theme with other frame sizes (Adwaita) resizes the
# frames, and didn't show the stale places.
# Then OUT-DIR/wayland: the X11 window of a Wayland session (wayland-shot.sh) must have its caption.
# usage: [SCALES='1 2 3'] caption.sh THEME-DIR [OUT-DIR]     (default OUT-DIR: build/test-caption)
set -uo pipefail
THEME=$(realpath "$1"); ROOT=$(dirname "$(dirname "$THEME")")
case "$(basename "$THEME")" in
  XP-Luna-for-Mint) OTHER=$ROOT/../xp-classic-for-mint/build/XP-Classic-for-Mint ;;
  *) OTHER=$ROOT/../xp-luna-for-mint/build/XP-Luna-for-Mint ;;
esac
FROM=${FROM:-$OTHER}
OUT=$(realpath -m "${2:-$ROOT/build/test-caption}")
HERE=$(dirname "$(realpath "$0")")
rc=0
for pass in ${SCALES:-1 2 3} switched wayland; do
  k=$pass from= dir=${pass}x
  if [ "$pass" = switched ]; then
    [ -d "$FROM" ] || { echo "SKIP the theme switch: no $FROM (build the other XP theme, or set FROM)"; continue; }
    k=1 from=$(realpath "$FROM") dir=1x-switched
    echo "1x, switched from $(basename "$from"):"
  fi
  shot=caption-shot.sh
  if [ "$pass" = wayland ]; then
    command -v Xwayland >/dev/null || { echo "SKIP Wayland: no Xwayland"; continue; }
    k=1 dir=wayland shot=wayland-shot.sh
  fi
  mkdir -p "$OUT/$dir"
  if ! SCALE=$k FROM=$from "$HERE/$shot" "$THEME" "$OUT/$dir" >"$OUT/$dir/shot.log" 2>&1; then
    echo "FAIL $dir: $shot didn't finish (see $OUT/$dir/shot.log)"; rc=1; continue
  fi
  "$ROOT/build/venv/bin/python" -I "$HERE/caption_compare.py" "$THEME" "$OUT/$dir" || rc=1
done
exit $rc
