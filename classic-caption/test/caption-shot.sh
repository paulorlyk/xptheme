#!/bin/bash
# Cinnamon on Xvfb with a built theme and the Classic Caption extension (classic-caption/):
# an inactive window, a focused one whose title is too long for its caption, and a dialog
# (windows.png), then the focused one maximized (maximized.png), then the extension switched off
# (disabled.png: Muffin's own title). Each window but the dialog has
# an icon; the dialog has none (as XP's). The windows are GTK windows on a ButtonFace-free
# client colour, at the places muffin-shots.sh uses.
# usage: [SCALE=2] [LAYOUT=':minimize,maximize,close'] [EVAL='js'] caption-shot.sh THEME-DIR OUT-DIR
# Needs: cinnamon xvfb imagemagick xdotool x11-utils wmctrl dbus python3-gi gir1.2-gtk-3.0 (xsettingsd with SCALE)
set -euo pipefail
THEME_DIR=$(realpath "$1") OUT=$(realpath -m "$2"); NAME=$(basename "$THEME_DIR")
HERE=$(dirname "$(realpath "$0")"); EXT=$(realpath "$HERE/../classic-caption@paulorlyk")
export SCALE=${SCALE:-1} LAYOUT=${LAYOUT:-:minimize,maximize,close}
mkdir -p "$OUT"
HOMEDIR=$(mktemp -d)
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.local/share/cinnamon/extensions" "$HOMEDIR/.config/gtk-3.0"
ln -s "$THEME_DIR" "$HOMEDIR/.local/share/themes/$NAME"
ln -s "$EXT" "$HOMEDIR/.local/share/cinnamon/extensions/"
printf '[Settings]\ngtk-theme-name=%s\n' "$NAME" > "$HOMEDIR/.config/gtk-3.0/settings.ini"
# a system bus (a dead one leaves its socket and pid file behind: ask it, and restart it if it doesn't answer)
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

DISP=:93
Xvfb $DISP -screen 0 $((640 * SCALE))x$((400 * SCALE))x24 +extension GLX >/dev/null 2>&1 &
XVFB=$!
trap 'kill $XVFB 2>/dev/null; rm -rf "$HOMEDIR"' EXIT
for _ in $(seq 100); do xdpyinfo -display $DISP >/dev/null 2>&1 && break; sleep 0.05; done
export DISPLAY=$DISP HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=X-Cinnamon OUT \
       CINNAMON_2D=1   # software rendering by choice: Cinnamon 6.8 warns about drivers otherwise (6.6 ignores it)

cat > "$HOMEDIR/session.sh" <<'SESSION'
set -euo pipefail
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$1" 2>/dev/null; }
wait_js() {   # JS condition [what]: poll until true, up to 30s
  for _ in $(seq 600); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "caption-shot: timed out waiting for ${2:-$1}" >&2; return 1
}
until_ok() { local what=$1; shift; for _ in $(seq 400); do "$@" >/dev/null 2>&1 && return; sleep 0.05; done
  echo "caption-shot: timed out waiting for $what" >&2; exit 1; }
if [ "$SCALE" != 1 ]; then   # Muffin's window scale comes from XSETTINGS (GDK_SCALE doesn't reach it)
  printf "Gdk/WindowScalingFactor %s\nGdk/UnscaledDPI 98304\nXft/DPI %s\n" "$SCALE" $((98304 * SCALE)) > "$HOME/xsettingsd.conf"
  xsettingsd -c "$HOME/xsettingsd.conf" 2>/dev/null &
  until_ok xsettingsd xprop -root _XSETTINGS_SETTINGS
fi
gsettings set org.cinnamon.desktop.interface scaling-factor "$SCALE"
gsettings set org.cinnamon.desktop.wm.preferences button-layout "$LAYOUT"
gsettings set org.cinnamon.desktop.wm.preferences titlebar-font 'DejaVu Sans Bold 9'
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon enabled-extensions "['classic-caption@paulorlyk']"
xsetroot -solid '#004e98'
cinnamon --replace > "$HOME/cinnamon.log" 2>&1 &
wait_js 'imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension" || {
  gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval 'JSON.stringify([global.settings.get_strv("enabled-extensions"), imports.ui.extensionSystem.enabledExtensions, imports.ui.extensionSystem.runningExtensions, imports.ui.extension.extensions.map(e => e.uuid)])' >&2; tail -40 "$HOME/cinnamon.log" >&2; exit 1; }
S=$SCALE
win() {   # title x y w h [dialog-of]
  python3 - "$@" <<'PY' &
import gi, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk
title, x, y, w, h = sys.argv[1], *map(int, sys.argv[2:6])
win = Gtk.Window(title=title)
if len(sys.argv) > 6:
    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)   # a dialog: Muffin's DIALOG frame, no icon
else:
    # the window's own icons, 16 and 32px, as _NET_WM_ICON (Muffin's mini icon is the 16px one)
    from gi.repository import GdkPixbuf
    win.set_icon_list([GdkPixbuf.Pixbuf.new_from_file(f"/usr/share/icons/mate/{n}x{n}/apps/accessories-text-editor.png")
                       for n in (16, 32)])
win.set_default_size(w, h); win.move(x, y)
css = Gtk.CssProvider(); css.load_from_data(b"window { background: #00ff00; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
win.connect("destroy", Gtk.main_quit); win.show_all(); Gtk.main()
PY
  until_ok "$1" bash -c "wmctrl -l | grep -qF \" $1\""
}
win "untitled - Paint" 40 40 254 120
win "Dialog" 40 220 254 100 dialog
win "Untitled - Notepad, a title too long for its caption" 330 40 254 200
FOCUS=$(xdotool search --name '^Untitled - Notepad' | head -1)
until_ok "focus" bash -c "xdotool windowactivate $FOCUS; [ \"\$(xdotool getactivewindow)\" = $FOCUS ]"
wait_js 'global.get_window_actors().filter(a => a.meta_window.get_title() && !a.meta_window.is_override_redirect()).length >= 3' "the window actors"
xdotool mousemove $((620 * S)) $((390 * S))
# Cinnamon's start-up shroud gone (RUNNING) and the windows' map animations over
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING && [M.uiGroup, global.window_group, ...global.get_window_actors()].every(a => a.opacity == 255 && !a.get_transition("opacity"))' "the fades"
sleep 0.5
import -window root "$OUT/windows.png"
[ -z "${EVAL:-}" ] || eval_js "$EVAL" >&2   # EVAL='js': print a Cinnamon Eval result (debugging)
wmctrl -r "Untitled - Notepad" -b add,maximized_vert,maximized_horz
until_ok "maximize" bash -c "xprop -id $FOCUS _NET_WM_STATE | grep -q MAXIMIZED_HORZ"
sleep 0.5
import -window root "$OUT/maximized.png"
# switched off: Muffin's own (centred) title back, no icons left behind
gsettings set org.cinnamon enabled-extensions "[]"
wait_js '!imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension to stop"
sleep 0.5
import -window root "$OUT/disabled.png"
SESSION
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>&1 >/dev/null | grep -v -iE 'dbus-daemon|portal|xapp|gvfs|fuse|pw.conf|spi|realtime|^\s*$|glycin' >&2 || true
grep -iE "classic-caption|extension|JS ERROR|Gjs-|Cjs-|error" "$HOMEDIR/cinnamon.log" | grep -v dbus-daemon | head -20 >&2 || true
echo "screenshots in $OUT"
