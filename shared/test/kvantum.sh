#!/bin/bash
# The Kvantum theme in real Qt 5 and Qt 6 controls, compared with XP's. Run from a theme's folder.
# usage: [SCALES="1 2 3"] [QTS="5 6"] kvantum.sh THEME-DIR   (shots: build/test-kvantum/qt<n>-<scale>x)
set -uo pipefail
T=$1 OUT=build/test-kvantum fail=0
[ -d "$T/Kvantum" ] || { echo "build the theme first: ./build.sh" >&2; exit 2; }
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-$(mktemp -d)}
runs=()
for q in ${QTS:-5 6}; do for s in ${SCALES:-1 2 3}; do
  d=$OUT/qt$q-${s}x; rm -rf "$d"; mkdir -p "$d"
  { QT_SCALE_FACTOR=$s python3 ../shared/test/kvantum_shots.py "$q" "$T" "$d" &&
    build/venv/bin/python -I test/kvantum_compare.py "$d" "$s"; echo $? > "$d/status"; } > "$d/log" 2>&1 &
  runs+=("$d")
done; done
wait
for d in "${runs[@]}"; do
  echo "== ${d##*/}"
  grep -v 'This plugin does not support' "$d/log"
  [ "$(cat "$d/status")" = 0 ] || fail=1
done
[ $fail = 0 ] && echo "all ok" || echo "FAILED"
exit $fail
