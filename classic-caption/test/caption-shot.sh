#!/bin/bash
# Cinnamon on Xvfb with a built theme and the Classic Caption extension (classic-caption/):
# an inactive window, a focused one whose title is too long for its caption, a dialog and two
# windows too narrow for icon and title (windows.png), then the focused one maximized
# (maximized.png), then the extension switched off (disabled.png: Muffin's own title), then the
# titles emptied (plain-max.png, and unmaximized, plain.png: the theme's frames with nothing on
# the caption, what caption_compare.py diffs against). Last, with the extension back on, a window
# that draws its first frame 3s late (as Cinnamon Settings is slow to): slow-before.png, then
# slow-early.png during its stall (nothing of it may show yet: its frame is drawn with it) and
# slow-late.png once it has drawn. Then a window that started minimized, restored (minimized.png),
# and one opened on another workspace, once switched to (workspace.png). Each window but the dialog has an icon;
# the dialog has none (as XP's). The windows are GTK windows on a ButtonFace-free client colour.
# Also written: windows.json, maximized.json, plain.json, minimized.json, workspace.json (each window's frame and client rects,
# in screen pixels) and titles.json (each title's Pango extents in the extension's font, logical
# pixels), for caption_compare.py.
# With FROM=THEME-DIR|NAME (another built theme, or a GTK theme's name) Cinnamon and the windows
# start in that theme and are switched to THEME-DIR's, as Cinnamon's settings daemon switches it (XSETTINGS'
# Net/ThemeName), before anything is shot: every shot is then of a session after a theme change.
# usage: [SCALE=2] [LAYOUT=':minimize,maximize,close'] [FROM=THEME-DIR|NAME] [EVAL='js'] caption-shot.sh THEME-DIR OUT-DIR
# Needs: cinnamon xvfb imagemagick xdotool x11-utils wmctrl dbus python3-gi gir1.2-gtk-3.0 (xsettingsd with SCALE)
set -euo pipefail
THEME_DIR=$(realpath "$1") OUT=$(realpath -m "$2"); NAME=$(basename "$THEME_DIR")
HERE=$(dirname "$(realpath "$0")"); EXT=$(realpath "$HERE/../classic-caption@paulorlyk")
export SCALE=${SCALE:-1} LAYOUT=${LAYOUT:-:minimize,maximize,close} FROM=${FROM:-} NAME
mkdir -p "$OUT"
# a failed run must not leave an earlier run's shots to be compared
rm -f "$OUT"/{windows,maximized,disabled,plain,plain-max,slow-before,slow-early,slow-late,minimized,workspace}.png \
      "$OUT"/{windows,maximized,plain,titles,minimized,workspace}.json
HOMEDIR=$(mktemp -d)
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.local/share/cinnamon/extensions" "$HOMEDIR/.config/gtk-3.0"
ln -s "$THEME_DIR" "$HOMEDIR/.local/share/themes/$NAME"
if [ -d "${FROM:-}" ]; then ln -s "$(realpath "$FROM")" "$HOMEDIR/.local/share/themes/"; FROM=$(basename "$FROM"); fi
ln -s "$EXT" "$HOMEDIR/.local/share/cinnamon/extensions/"
printf '[Settings]\ngtk-theme-name=%s\n' "$NAME" > "$HOMEDIR/.config/gtk-3.0/settings.ini"
# a system bus (a dead one leaves its socket and pid file behind: ask it, and restart it if it doesn't answer)
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

DISP=:93
Xvfb $DISP -screen 0 $((640 * SCALE))x$((400 * SCALE))x24 +extension GLX >/dev/null 2>&1 &
XVFB=$!
trap 'kill $XVFB 2>/dev/null || true; rm -rf "$HOMEDIR" || true' EXIT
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
xsettings() {   # theme name: Muffin's window scale comes from XSETTINGS (GDK_SCALE doesn't reach it)
  { printf "Gdk/WindowScalingFactor %s\nGdk/UnscaledDPI 98304\nXft/DPI %s\n" "$SCALE" $((98304 * SCALE))
    [ -z "$1" ] || printf 'Net/ThemeName "%s"\n' "$1"; } > "$HOME/xsettingsd.conf"
}
if [ "$SCALE" != 1 ] || [ -n "$FROM" ]; then
  xsettings "$FROM"
  xsettingsd -c "$HOME/xsettingsd.conf" 2>/dev/null &
  XSD=$!
  # (on xsettingsd's own window: xprop exits 0 whether or not a property exists)
  until_ok xsettingsd bash -c 'xprop -name xsettingsd _XSETTINGS_SETTINGS 2>/dev/null | grep -q ='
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
S=$SCALE WINS=()
win() {   # title x y w h [dialog-of]; START=minimized starts it so
  python3 - "$@" <<'PY' &
import gi, os, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk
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
import signal
from gi.repository import GLib
try:
    gi.require_version("GLibUnix", "2.0"); from gi.repository import GLibUnix; on_signal = GLibUnix.signal_add
except (ValueError, ImportError):
    on_signal = GLib.unix_signal_add
on_signal(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: win.set_title("") or True)   # the plain shots
css = Gtk.CssProvider(); css.load_from_data(b"window { background: #00ff00; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
win.connect("destroy", Gtk.main_quit)
if os.environ.get("START") == "minimized":
    win.iconify()
win.show_all(); Gtk.main()
PY
  WINS+=($!)
  until_ok "$1" bash -c "wmctrl -l | grep -qF \" $1\""
}
win "untitled - Paint" 40 40 254 120
win "Dialog" 40 220 254 100 dialog
# narrow windows: 80 has room for the icon only; 48 in Luna keeps maximize at 2x, which 1x
# drops (Muffin decides in device pixels), with room for the icon only at 1x
win "Narrow 80" 330 300 80 20
win "Narrow 48" 430 300 48 20
win "Untitled - Notepad, a title too long for its caption" 330 40 254 200
FOCUS=$(xdotool search --name '^Untitled - Notepad' | head -1)
EXTENTS=$(xprop -id "$FOCUS" _NET_FRAME_EXTENTS)
until_ok "focus" bash -c "xdotool windowactivate $FOCUS; [ \"\$(xdotool getactivewindow)\" = $FOCUS ]"
wait_js 'global.get_window_actors().filter(a => a.meta_window.get_title() && !a.meta_window.is_override_redirect()).length >= 3' "the window actors"
xdotool mousemove $((630 * S)) $((300 * S))   # on bare desktop: no tooltip, no hover
if [ -n "$FROM" ]; then
  xsettings "$NAME"; kill -HUP $XSD
  wait_js "imports.gi.Gtk.Settings.get_default().gtk_theme_name == '$NAME'" "the theme switch"
  # Muffin re-lays out the frames after the switch: wait until the captions have the theme's height
  until_ok "the frames rethemed" bash -c '[ "$(xprop -id '"$FOCUS"' _NET_FRAME_EXTENTS)" != "$0" ]' "$EXTENTS"
fi
# Cinnamon's start-up shroud gone (RUNNING) and the windows' map animations over
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING && [M.uiGroup, global.window_group, ...global.get_window_actors()].every(a => a.opacity == 255 && !a.get_transition("opacity"))' "the fades"
# each window's frame and client rects (screen pixels), focus and frame type, by stable sequence
dump() {
  eval_js "(() => { let M = imports.gi.Meta; let out = global.get_window_actors().map(a => a.meta_window)
    .filter(w => [M.WindowType.NORMAL, M.WindowType.DIALOG].includes(w.get_window_type())).map(w => {
      let f = w.get_frame_rect(), c = w.frame_rect_to_client_rect(f);
      return { id: w.get_stable_sequence(), title: w.get_title(), frame: [f.x, f.y, f.width, f.height],
               client: [c.x, c.y, c.width, c.height], focused: w.appears_focused,
               dialog: w.get_frame_type() == M.FrameType.DIALOG,
               maximized: w.maximized_horizontally && w.maximized_vertically }; });
    imports.gi.GLib.file_set_contents('$OUT/' + '$1', JSON.stringify(out)); return true; })()" >/dev/null
}
# the titles' Pango extents in the extension's font (Cinnamon's titlebar-font over the theme's,
# its size divided by the window scale, a widget's layout at the screen's DPI, which GTK divides
# by the window scale unless GDK_SCALE is 1, as in Cinnamon's process): logical pixels
GDK_SCALE=1 python3 - "$OUT/titles.json" "$S" <<'PY'
import gi, json, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gio, Pango
font = Pango.FontDescription.from_string(Gio.Settings.new("org.cinnamon.desktop.wm.preferences").get_string("titlebar-font"))
font.set_size(max(int(font.get_size() / int(sys.argv[2])), 1))
out = {}
for t in ("untitled - Paint", "Dialog", "Narrow 80", "Narrow 48", "Untitled - Notepad, a title too long for its caption"):
    layout = Gtk.Label().create_pango_layout(t)
    layout.set_font_description(font)
    ink, log = layout.get_pixel_extents()
    out[t] = {"ink": [ink.x, ink.y, ink.width, ink.height], "logical": [log.x, log.y, log.width, log.height]}
json.dump(out, open(sys.argv[1], "w"))
PY
# made too narrow for its title and wide again: the whole title is back
paint_width() {
  eval_js "(() => { let w = global.get_window_actors().map(a => a.meta_window).find(w => w.get_title() == 'untitled - Paint');
    let f = w.get_frame_rect(); w.move_resize_frame(true, f.x, f.y, f.width + $1, f.height); return true; })()" >/dev/null
  sleep 0.5
}
paint_width $((-84 * S)); import -window root "$OUT/narrowed.png"
paint_width $((84 * S))
dump windows.json
import -window root "$OUT/windows.png"
[ -z "${EVAL:-}" ] || eval_js "$EVAL" >&2   # EVAL='js': print a Cinnamon Eval result (debugging)
wmctrl -r "Untitled - Notepad" -b add,maximized_vert,maximized_horz
until_ok "maximize" bash -c "xprop -id $FOCUS _NET_WM_STATE | grep -q MAXIMIZED_HORZ"
sleep 0.5
dump maximized.json
import -window root "$OUT/maximized.png"
# switched off: Muffin's own (centred) title back, no icons left behind
gsettings set org.cinnamon enabled-extensions "[]"
wait_js '!imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension to stop"
sleep 0.5
import -window root "$OUT/disabled.png"
# no titles: the theme's own frames (each window's GTK sets its title empty on SIGUSR1)
kill -USR1 "${WINS[@]}"
until_ok "the titles emptied" bash -c "! xprop -id $FOCUS _NET_WM_NAME | grep -q Notepad"
sleep 0.5
import -window root "$OUT/plain-max.png"
wmctrl -i -r $FOCUS -b remove,maximized_vert,maximized_horz
until_ok "unmaximize" bash -c "! xprop -id $FOCUS _NET_WM_STATE | grep -q MAXIMIZED_HORZ"
sleep 0.5
dump plain.json
import -window root "$OUT/plain.png"
gsettings set org.cinnamon enabled-extensions "['classic-caption@paulorlyk']"
wait_js 'imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension again"
sleep 0.5
import -window root "$OUT/slow-before.png"
python3 - <<'PY' &
import gi, time; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk
win = Gtk.Window(title="Slow window"); win.set_default_size(300, 150); win.move(150, 150)
stalled = []
def draw(w, cr):
    if not stalled:
        stalled.append(1); time.sleep(3)
win.connect("draw", draw); win.connect("destroy", Gtk.main_quit); win.show_all(); Gtk.main()
PY
until_ok "the slow window" bash -c "wmctrl -l | grep -qF ' Slow window'"
sleep 1
import -window root "$OUT/slow-early.png"
sleep 3
import -window root "$OUT/slow-late.png"
START=minimized win "Started minimized" 40 40 254 120
# (moved as it is created, before it is ever shown: GTK can't ask for a workspace)
eval_js '(() => { let id = global.display.connect("window-created", (d, w) => {
  d.disconnect(id); w.change_workspace_by_index(1, false); }); return true; })()' >/dev/null
win "Opened elsewhere" 40 40 254 120
sleep 0.5
xdotool windowactivate "$(xdotool search --name '^Started minimized' | head -1)"
sleep 1.5
dump minimized.json
import -window root "$OUT/minimized.png"
eval_js 'imports.ui.main.animations_enabled = true' >/dev/null   # (off with software rendering)
wmctrl -s 1
sleep 1.5
dump workspace.json
import -window root "$OUT/workspace.png"
SESSION
set +e
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>&1 >/dev/null | grep -v -iE 'dbus-daemon|portal|xapp|gvfs|fuse|pw.conf|spi|realtime|^\s*$|glycin' >&2
rc=${PIPESTATUS[0]}
set -e
grep -iE "classic-caption|extension|JS ERROR|Gjs-|Cjs-|error" "$HOMEDIR/cinnamon.log" | grep -v dbus-daemon | head -20 >&2 || true
[ "$rc" = 0 ] || { echo "caption-shot: the session failed ($rc)" >&2; exit 1; }
echo "screenshots in $OUT"
