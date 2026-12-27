#!/bin/bash
# Dialogs and windows that draw their own frame on X11 (../shared/test/csd-shots.sh), compared with
# XP's (../shared/test/csd_compare.py).
# usage: [SCALES="1 2 3"] test/csd.sh   (shots: build/test-csd/<scale>x)
# Needs: cinnamon xvfb imagemagick xdotool dbus python3-gi gir1.2-gtk-3.0
set -uo pipefail
cd "$(dirname "$0")/.."
T=build/XP-Classic-for-Mint
[ -d $T ] || { echo "build the theme first: ./build.sh --scheme PATH" >&2; exit 2; }
fail=0
for s in ${SCALES:-1 2 3}; do
  echo "== ${s}x"
  if SCALE=$s ../shared/test/csd-shots.sh $T "build/test-csd/${s}x"; then
    build/venv/bin/python -I ../shared/test/csd_compare.py $T "build/test-csd/${s}x" "$s" || fail=1
  else
    echo "FAIL shots (see build/test-csd/${s}x/session.log)"; fail=1
  fi
done
[ $fail = 0 ] && echo "all ok" || echo "FAILED"
exit $fail
