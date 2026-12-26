#!/bin/bash
# Windows that draw their own frame, as GTK 3 apps do on Wayland, in a nested Wayland session of
# Cinnamon (../shared/test/wayland-shots.sh), compared with XP's (../shared/test/wayland_compare.py).
# usage: [SCALES="1 2 3"] test/wayland.sh   (shots: build/test-wayland/<scale>x)
# (2x and 3x: GTK's frame on X11, which it draws the same.)
# Needs: cinnamon xvfb imagemagick xdotool dbus x11-utils python3-gi gir1.2-gtk-3.0
set -uo pipefail
cd "$(dirname "$0")/.."
T=build/XP-Classic-for-Mint
[ -d $T ] || { echo "build the theme first: ./build.sh --scheme PATH" >&2; exit 2; }
fail=0
for s in ${SCALES:-1 2 3}; do
  echo "== ${s}x"
  if SCALE=$s ../shared/test/wayland-shots.sh $T "build/test-wayland/${s}x"; then
    build/venv/bin/python -I ../shared/test/wayland_compare.py $T "build/test-wayland/${s}x" "$s" || fail=1
  else
    echo "FAIL shots (see build/test-wayland/${s}x/session.log)"; fail=1
  fi
done
[ $fail = 0 ] && echo "all ok" || echo "FAILED"
exit $fail
