#!/bin/bash
# The Cinnamon desktop theme: real Cinnamon on Xvfb (test/cinnamon-shot.sh) in each state, at 1x
# and 2x (and the normal state at 3x), compared with XP Classic's parts drawn by tools/classic.py
# (test/cinnamon_compare.py; at 2x/3x its pixels repeated). Tests whatever build/ holds: run it on
# both XP's scheme and test/synthetic.theme.
# Shots go to build/test-cinnamon/. Needs: cinnamon xvfb imagemagick xdotool dbus.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=build/test-cinnamon; mkdir -p "$OUT"
fail=0
# JOBS shots at once, each its own Xvfb and Cinnamon (default: one per 4 cores); reports in order
JOBS=${JOBS:-$(( ($(nproc) + 3) / 4 ))}
# the system bus, up before the shots (each would restart a dead one: at once, they'd race)
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }
queue=()
flush() {   # [all]: print the finished reports at the head of the queue (all: every job has ended)
  while [ ${#queue[@]} -gt 0 ] && { [ -e "${queue[0]}.done" ] || [ "${1:-}" = all ]; }; do
    cat "${queue[0]}.report"; [ ! -e "${queue[0]}.failed" ] || fail=1
    [ -e "${queue[0]}.done" ] || { echo "FAIL ${queue[0]##*/}: its job ended early"; fail=1; }
    rm -f "${queue[0]}.report" "${queue[0]}.failed" "${queue[0]}.done"; queue=("${queue[@]:1}")
  done
}
run() {   # scale state [name: the shot's, for a state run again with other settings]
  local f="$OUT/${3:-$2}@$1"
  while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do wait -n; flush; done
  rm -f "$f.report" "$f.failed" "$f.done"; queue+=("$f")
  { echo "== ${3:-$2} at ${1}x"
    if SCALE=$1 test/cinnamon-shot.sh "$f.png" "$2" >/dev/null 2>"$f.log"; then
      build/venv/bin/python -I test/cinnamon_compare.py "$f.png" "$2" "$1" || touch "$f.failed"
    else echo "FAIL shot (see $f.log)"; touch "$f.failed"; fi
    touch "$f.done"; } > "$f.report" 2>&1 &
  flush
}
# Cinnamon 6.8 has no audio device chooser (6.6's audioDeviceSelection.js)
AUDIO=$([ -f /usr/share/cinnamon/js/ui/audioDeviceSelection.js ] && echo audio-chooser)
for scale in 1 2; do
  for state in ${STATES:-normal hover-start hover-launcher crowded drag menu-open attention dialog run-dialog end-session password-dialog restart-osd alt-tab panel-menu tooltip notification volume-osd badge progress calendar menu-slider workspace-osd resize-popup menu-checks sound-devices sound-player $AUDIO calendar-events alt-tab-icons alt-tab-thumbnails alt-tab-icons-preview alt-tab-preview alt-tab-coverflow alt-tab-timeline crowded-alt-tab}; do run $scale $state; done
done
[ -n "${STATES:-}" ] || run 3 normal
# Cinnamon 6.6 sizing the switcher's list for 64px icons while its items keep 96px ones (it picks
# the icon size before the list is styled): 15 windows on a screen this wide, at 2x, hits that here
case " ${STATES:-crowded-alt-tab} " in *" crowded-alt-tab "*) SCREEN=1960x1080 WINDOWS=15 run 2 crowded-alt-tab crowded-alt-tab-15 ;; esac
wait; flush all
[ $fail = 0 ] && echo "all ok" || echo "FAILED"
exit $fail
