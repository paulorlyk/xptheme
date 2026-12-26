#!/bin/bash
# The pointer themes in a real X server: every name XP-Pointers and XP-Pointers-No-Shadow serve,
# at 1×, 2× and 3×, plus the pointers GTK picks itself over a text field and a link, read back
# from X and compared exactly with XP's pointers drawn from user32.dll (compare.py).
# Needs: xvfb xsettingsd python3-gi gir1.2-gtk-3.0 libxfixes3
#
# usage: test/pointers.sh [OUT-DIR]   ($SCALES, default "1 2 3")
#   Tests both themes in build/ (build.sh doesn't run). Each is installed into an
#   isolated HOME's ~/.icons, as a user would, and chosen through XSETTINGS
#   (Gtk/CursorThemeName and Gtk/CursorThemeSize 24 × the scale, as Cinnamon's settings
#   daemon serves them).
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$(realpath -m "${1:-build/test-pointers}")"
THEMES=(XP-Pointers-for-Mint XP-Pointers-No-Shadow-for-Mint)
for t in "${THEMES[@]}"; do [ -d "build/$t" ] || { echo "no build/$t: run build.sh first" >&2; exit 2; }; done
USER32="$(cat build/user32.path)"
NAMES=$(build/venv/bin/python -I -c '
import sys; sys.path.insert(0, "tools"); import gen_pointers
print(" ".join(n for ns in gen_pointers.POINTERS.values() for n in ns))')

mkdir -p "$OUT"
for t in "${THEMES[@]}"; do rm -f "$OUT/$t"-*.{conf,json,log}; done
export HOME="$(mktemp -d)"
trap 'rm -rf "$HOME"' EXIT
mkdir -p "$HOME/.icons"
for t in "${THEMES[@]}"; do cp -r "build/$t" "$HOME/.icons/"; done

FAILED=0
for THEME in "${THEMES[@]}"; do
  DUMPS=()
  for s in ${SCALES:-1 2 3}; do
    C="$OUT/$THEME-$s"
    printf 'Gdk/WindowScalingFactor %s\nGdk/UnscaledDPI 98304\nGtk/CursorThemeName "%s"\nGtk/CursorThemeSize %s\n' \
      "$s" "$THEME" $((24 * s)) > "$C.conf"
    xvfb-run -a -s "-screen 0 1024x768x24" bash -c '
      xsettingsd -c "$1" 2>/dev/null &
      for i in $(seq 100); do xprop -name xsettingsd _XSETTINGS_SETTINGS 2>/dev/null | grep -q = && break; sleep 0.05; done
      python3 test/capture.py "$2" ${@:3}
      kill %1' _ "$C.conf" "$C.json" $NAMES 2>"$C.log"
    DUMPS+=("$C.json")
  done
  echo "$THEME:"
  case "$THEME" in *No-Shadow*) NS=--no-shadow ;; *) NS= ;; esac
  build/venv/bin/python -I test/compare.py $NS "$USER32" "${DUMPS[@]}" || FAILED=1
done
exit $FAILED
