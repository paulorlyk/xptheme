#!/bin/bash
# Render a built theme with Cinnamon's window manager (muffin) on a virtual X server and save
# screenshots: a focused and an unfocused window (windows.png), the pointer over the focused
# window at X,Y (hover.png; with --press, the button held down there: pressed.png, released
# off it so nothing is clicked), and the focused window maximised (maximized.png).
# Shared by the themes' test/screenshot.sh.
# Muffin draws the frames inside Cinnamon, with no panel, no window effects and a plain desktop:
# the standalone muffin binary can't be used since 6.8, whose restacking leaves its default
# plugin's desktop above every window (sync_actor_stacking lowers only its own groups).
# Needs: cinnamon xvfb imagemagick x11-utils xdotool wmctrl dbus (and xsettingsd with $SCALE)
#
# usage: muffin-shots.sh THEME-DIR OUT-DIR CLIENT-COLOUR X Y [--press]
#   The focused window (titled Calculator) is an xmessage 254x200 at +40+40 in CLIENT-COLOUR,
#   the unfocused one 254x120 at +330+40. The title font is $TITLE_FONT (Cinnamon's
#   titlebar-font; default DejaVu Sans Bold 9). With $SCALE (2 or 3) Muffin draws at that
#   window scale (Gdk/WindowScalingFactor, served by xsettingsd), and the screen and the windows'
#   places and sizes are that many times larger.
set -euo pipefail
THEME_DIR="$(realpath "$1")" OUT="$(realpath -m "$2")" CLIENT="$3" PX="$4" PY="$5" PRESS="${6:-}"
THEME="$(basename "$THEME_DIR")"
mkdir -p "$OUT"

# Isolated HOME so the test never touches the real user's settings or themes.
export HOME="$(mktemp -d)"
export XDG_DATA_HOME="$HOME/.local/share" XDG_CONFIG_HOME="$HOME/.config"
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$HOME"' EXIT
mkdir -p "$XDG_DATA_HOME/themes" && cp -r "$THEME_DIR" "$XDG_DATA_HOME/themes/"
mkdir -p "$XDG_CONFIG_HOME/gtk-3.0"
printf '[Settings]\ngtk-theme-name=%s\n' "$THEME" > "$XDG_CONFIG_HOME/gtk-3.0/settings.ini"

# a system bus (a dead one leaves its socket and pid file behind: ask it, and restart it if it doesn't answer)
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

export DISPLAY=:97
SCALE="${SCALE:-1}"
Xvfb $DISPLAY -screen 0 $((640 * SCALE))x$((400 * SCALE))x24 +extension GLX -nolisten tcp 2>/dev/null &
for _ in $(seq 100); do xdpyinfo >/dev/null 2>&1 && break; sleep 0.05; done
export LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=X-Cinnamon XDG_CACHE_HOME="$HOME/.cache" \
       CINNAMON_2D=1   # software rendering by choice: Cinnamon 6.8 warns about drivers otherwise

dbus-run-session -- bash -s "$OUT" "$THEME" "$CLIENT" "$PX" "$PY" "$PRESS" "${TITLE_FONT:-DejaVu Sans Bold 9}" "$SCALE" <<'INNER'
set -euo pipefail
OUT="$1" THEME="$2" CLIENT="$3" PX="$4" PY="$5" PRESS="$6" TITLE_FONT="$7" S="$8"
until_ok() {   # what command...: run it until it succeeds, up to 20s (no fixed sleeps: each step waits for X)
  local what=$1; shift
  for _ in $(seq 400); do "$@" >/dev/null 2>&1 && return; sleep 0.05; done
  echo "muffin-shots: timed out waiting for $what" >&2; exit 1
}
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$1" 2>/dev/null; }
wait_js() {   # JS condition what: poll Cinnamon until true, up to 30s
  for _ in $(seq 600); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "muffin-shots: timed out waiting for $2" >&2; tail -20 "$OUT/cinnamon.log" >&2; exit 1
}
settle() { sleep 0.3; }   # Muffin's repaint after a change X can't report
gsettings set org.cinnamon.desktop.interface gtk-theme "$THEME"
gsettings set org.cinnamon.desktop.wm.preferences button-layout ':minimize,maximize,close'
gsettings set org.cinnamon.desktop.wm.preferences titlebar-font "$TITLE_FONT"
gsettings set org.cinnamon.desktop.interface scaling-factor "$S"
gsettings set org.cinnamon panels-enabled '[]'             # the whole screen is the windows' (maximized.png)
gsettings set org.cinnamon desktop-effects false           # windows appear at once, at full size
gsettings set org.cinnamon startup-animation false
gsettings set org.cinnamon development-tools true          # org.Cinnamon.Eval, to wait for Cinnamon
gsettings set org.cinnamon.desktop.background picture-options none
gsettings set org.cinnamon.desktop.background color-shading-type solid
gsettings set org.cinnamon.desktop.background primary-color '#004e98'
xsetroot -solid '#004e98'

if [ "$S" != 1 ]; then
  printf 'Gdk/WindowScalingFactor %s\nGdk/UnscaledDPI 98304\n' "$S" > "$OUT/xsettingsd.conf"
  xsettingsd -c "$OUT/xsettingsd.conf" 2>/dev/null &
  # (on xsettingsd's own window: xprop exits 0 whether or not a property exists)
  until_ok xsettingsd bash -c 'xprop -name xsettingsd _XSETTINGS_SETTINGS 2>/dev/null | grep -q ='
fi
cinnamon --replace > "$OUT/cinnamon.log" 2>&1 &
# Cinnamon's start-up shroud gone (RUNNING): it dims the screen until then
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING && M.uiGroup.opacity == 255 && !M.uiGroup.get_transition("opacity")' "Cinnamon"
until_ok muffin wmctrl -m

managed() { wmctrl -l | grep -q " $1\$"; }
xmessage -bg "$CLIENT" -title Calculator -geometry $((254 * S))x$((200 * S))+$((40 * S))+$((40 * S)) "focused" &
until_ok "the focused window" managed Calculator
xmessage -bg "$CLIENT" -title "Inactive window" -geometry $((254 * S))x$((120 * S))+$((330 * S))+$((40 * S)) "unfocused" &
until_ok "the unfocused window" managed "Inactive window"
FOCUS=$(xdotool search --name '^Calculator$' | head -1)
until_ok "focus" bash -c "xdotool windowactivate $FOCUS; [ \"\$(xdotool getactivewindow)\" = $FOCUS ]"
wait_js 'global.get_window_actors().every(a => a.opacity == 255 && !a.get_transition("opacity"))' "the windows shown"
settle
import -window root "$OUT/windows.png"

xdotool mousemove "$PX" "$PY"
settle
import -window root "$OUT/hover.png"
if [ -n "$PRESS" ]; then
  xdotool mousedown 1
  settle
  import -window root "$OUT/pressed.png"
  xdotool mousemove $((600 * S)) $((380 * S))
  settle
  xdotool mouseup 1
  settle
fi
xdotool mousemove $((600 * S)) $((380 * S))

wmctrl -r Calculator -b add,maximized_vert,maximized_horz
until_ok "maximize" bash -c "xprop -id $FOCUS _NET_WM_STATE | grep -q MAXIMIZED_HORZ"
settle
import -window root "$OUT/maximized.png"
INNER

grep -iE "css|theme|warn|error" "$OUT/cinnamon.log" | grep -viE "xkb|monitor config|glycin|_NET_ACTIVE" | head -20 || true
echo "screenshots in $OUT"
