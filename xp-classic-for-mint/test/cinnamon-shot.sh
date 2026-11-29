#!/bin/bash
# Cinnamon on Xvfb with build/XP-Classic-for-Mint's desktop theme on XP Classic's 28px panel (a 16px start icon), in one
# state: ../shared/test/cinnamon-shot.sh, which lists the states.
# usage: [SCALE=2] test/cinnamon-shot.sh OUT.png [STATE]
set -euo pipefail
OUT=$(realpath -m "$1"); shift
cd "$(dirname "$0")/.."
THEME_DIR="$PWD/build/XP-Classic-for-Mint" PANEL_H=28 MENU_ICON=16 exec ../shared/test/cinnamon-shot.sh "$OUT" "$@"
