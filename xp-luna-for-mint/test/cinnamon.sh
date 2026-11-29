#!/bin/bash
# The Cinnamon desktop theme: real Cinnamon on Xvfb (test/cinnamon-shot.sh) in each panel state,
# at 1x and 2x (and the normal state at 3x), compared with XP's taskbar drawn from luna.msstyles
# (test/cinnamon_compare.py; at 2x/3x XP's pixels repeated).
# Shots go to build/test-cinnamon/. Needs: cinnamon xvfb imagemagick xdotool dbus.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=build/test-cinnamon; mkdir -p "$OUT"
fail=0
run() {   # scale state
  echo "== $2 at ${1}x"
  SCALE=$1 test/cinnamon-shot.sh "$OUT/$2@$1.png" "$2" >/dev/null 2>"$OUT/$2@$1.log" || { echo "FAIL shot (see $OUT/$2@$1.log)"; fail=1; return; }
  build/venv/bin/python -I test/cinnamon_compare.py "$OUT/$2@$1.png" "$2" "$1" || fail=1
}
for scale in 1 2; do
  for state in ${STATES:-normal hover-start hover-launcher crowded menu-open attention dialog run-dialog end-session password-dialog restart-osd alt-tab panel-menu tooltip notification volume-osd badge calendar menu-slider workspace-osd resize-popup menu-checks sound-devices sound-player audio-chooser calendar-events alt-tab-icons alt-tab-thumbnails alt-tab-icons-preview alt-tab-preview alt-tab-coverflow alt-tab-timeline}; do run $scale $state; done
done
[ -n "${STATES:-}" ] || run 3 normal
[ $fail = 0 ] && echo "all ok" || echo "FAILED"
exit $fail
