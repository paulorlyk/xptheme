#!/bin/bash
# Cinnamon on Xvfb with build/XP-Luna-for-Mint's desktop theme on XP's 30px panel, in one state:
# ../shared/test/cinnamon-shot.sh, which lists the states.
# usage: [SCALE=2] test/cinnamon-shot.sh OUT.png [STATE]
set -euo pipefail
OUT=$(realpath -m "$1"); shift
cd "$(dirname "$0")/.."
THEME_DIR="$PWD/build/XP-Luna-for-Mint" PANEL_H=30 exec ../shared/test/cinnamon-shot.sh "$OUT" "$@"
