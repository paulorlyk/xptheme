#!/bin/bash
# Build XP-Luna-for-Mint and/or XP-Classic-for-Mint with Docker (build.Dockerfile) into dist/.
#
# usage: docker-build.sh [--msstyles PATH] [--scheme PATH] [--user32 PATH] [--base NAME]
#                        (or set $XP_MSSTYLES, $XP_SCHEME, $XP_USER32, $XP_BASE;
#                        see the themes' build.sh)
#   --msstyles: your Windows XP luna.msstyles; builds XP-Luna-for-Mint.
#   --scheme: your Windows XP "Windows Classic.theme"; builds XP-Classic-for-Mint.
#   --user32: your Windows XP user32.dll; builds the pointer themes XP-Pointers-for-Mint and
#   XP-Pointers-No-Shadow-for-Mint.
#   Give any of them. Each file is bind-mounted into its theme's build step only, never copied
#   into a layer. --base takes a theme name only: the build has just GTK's built-in themes
#   (Adwaita, Adwaita-dark, HighContrast, HighContrastInverse). The pointer themes have no base.
# Result: dist/XP-Luna-for-Mint, dist/XP-Classic-for-Mint and/or dist/XP-Pointers-for-Mint and
# dist/XP-Pointers-No-Shadow-for-Mint, next to this script. dist/ is replaced once every build
# has succeeded, so it holds only what this run built. The themes are exported straight from
# the build (BuildKit's local output), so no image or container is left behind; only the build
# cache keeps them (`docker builder prune` clears that). XP-Luna and XP-Pointers contain
# Microsoft's artwork: for personal use, don't publish them. XP-Classic holds only colour and
# size values from your scheme (README.md).
set -euo pipefail
CALLER="$PWD"
cd "$(dirname "$0")"

usage() {
  echo "usage: docker-build.sh [--msstyles /path/to/luna.msstyles] [--scheme '/path/to/Windows Classic.theme'] [--user32 /path/to/user32.dll] [--base NAME]"
}

MSSTYLES="${XP_MSSTYLES:-}"
SCHEME="${XP_SCHEME:-}"
USER32="${XP_USER32:-}"
BASE="${XP_BASE:-Adwaita}"
while [ $# -gt 0 ]; do
  case "$1" in
    --msstyles|--scheme|--user32|--base)
      [ -n "${2:-}" ] || { echo "$1 needs a value" >&2; usage >&2; exit 2; } ;;
  esac
  case "$1" in
    --msstyles) MSSTYLES="$2"; shift 2 ;;
    --scheme) SCHEME="$2"; shift 2 ;;
    --user32) USER32="$2"; shift 2 ;;
    --base) BASE="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$MSSTYLES$SCHEME$USER32" ] || { usage >&2; exit 2; }
case "$BASE" in
  Adwaita|Adwaita-dark|HighContrast|HighContrastInverse) ;;
  *) echo "unknown base theme: $BASE (Adwaita, Adwaita-dark, HighContrast or HighContrastInverse)" >&2; exit 2 ;;
esac
# relative paths are the caller's
for v in MSSTYLES SCHEME USER32; do
  f="${!v}"
  [ -n "$f" ] || continue
  [[ "$f" = /* ]] || f="$CALLER/$f"
  [ -f "$f" ] || { echo "no such file: $f" >&2; exit 2; }
  printf -v "$v" %s "$f"
done

DIST=dist
CTX="$(mktemp -d)"
trap 'rm -rf "$CTX" ${STAGE:+"$STAGE"}' EXIT
# beside dist/, so the final move is a rename
STAGE="$(mktemp -d "$PWD/.dist.XXXXXX")"

# build TARGET CONTEXT-NAME FILE NAME-IN-CONTEXT
build() {
  local target="$1" name="$2" file="$3" as="$4"
  # The named build context is a folder holding just that file, so nothing else next to it is
  # sent to the builder.
  mkdir "$CTX/$name"
  cp "$file" "$CTX/$name/$as"
  DOCKER_BUILDKIT=1 docker build \
    --progress plain \
    -f build.Dockerfile \
    --target "$target" \
    --build-context "$name=$CTX/$name" \
    --build-arg "XP_BASE=$BASE" \
    --output "type=local,dest=$STAGE" \
    .
}

[ -z "$MSSTYLES" ] || build export-luna msstyles "$MSSTYLES" luna.msstyles
[ -z "$SCHEME" ] || build export-classic scheme "$SCHEME" scheme.theme
[ -z "$USER32" ] || build export-pointers user32 "$USER32" user32.dll

rm -rf "${DIST:?}"
mv "$STAGE" "$DIST"
for d in "$DIST"/*/; do echo "built ${d%/}"; done
