#!/bin/bash
# Build Windows XP's mouse pointers as two X cursor themes: build/XP-Pointers-for-Mint (with XP's
# pointer shadow, XP's default) and build/XP-Pointers-No-Shadow-for-Mint (without).
#
# usage: build.sh --user32 PATH   (or set $XP_USER32)
#   PATH is Windows XP's C:\WINDOWS\system32\user32.dll, which holds XP's default pointers
#   ("Windows default", the scheme of both Luna and Windows Classic). They are only read from
#   PATH; the resulting themes contain Microsoft's artwork: for personal use, don't publish them.
set -euo pipefail
cd "$(dirname "$0")"

USER32="${XP_USER32:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --user32) USER32="$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
[ -n "$USER32" ] || { echo "usage: build.sh --user32 /path/to/user32.dll" >&2; exit 2; }
[ -f "$USER32" ] || { echo "no such file: $USER32" >&2; exit 2; }

BUILD=build
THEMES=(XP-Pointers-for-Mint XP-Pointers-No-Shadow-for-Mint)

if [ ! -x "$BUILD/venv/bin/python" ]; then
  python3 -m venv "$BUILD/venv"
  "$BUILD/venv/bin/pip" install -q pillow
fi
PY="$BUILD/venv/bin/python -I"
INHERITS=$($PY -c 'import sys; sys.path.insert(0, "tools"); import gen_pointers; print(gen_pointers.INHERITS)')

for THEME in "${THEMES[@]}"; do
  OUT="$BUILD/$THEME"
  rm -rf "$OUT"
  mkdir -p "$OUT"
  case "$THEME" in
    *No-Shadow*) SHADOW=(--no-shadow) WHAT="without their shadow" ;;
    *) SHADOW=() WHAT="with their shadow" ;;
  esac
  $PY tools/gen_pointers.py "$OUT" --user32 "$(realpath "$USER32")" "${SHADOW[@]}"

  cat > "$OUT/index.theme" <<EOF
[Icon Theme]
Name=$THEME
Comment=Windows XP's mouse pointers $WHAT (drawn from user32.dll)
Inherits=$INHERITS
EOF

  cat > "$OUT/NOTICE" <<EOF
XP-Pointers, built from your own copy of Windows XP's user32.dll.

This pointer theme contains artwork extracted from user32.dll, which is Microsoft's
copyrighted work. It is for your personal use only: do not upload, share,
package or sell it. The MIT license of the XP-Luna build tool does not cover it.

Not affiliated with or endorsed by Microsoft. Microsoft, Windows and Windows XP
are trademarks of Microsoft Corporation.
EOF
  echo "built $OUT"
done
# the tests use the same file as their reference
realpath "$USER32" > "$BUILD/user32.path"
