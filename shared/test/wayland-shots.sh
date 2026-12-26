#!/bin/bash
# GTK windows that draw their own frame, in a nested Wayland session of Cinnamon with a theme:
# an active and an inactive window, a dialog, a message box and two apps with their own header bar
# (windows.png), a hovered and a pressed close button (hover.png, pressed.png) and a maximized
# window (maximized.png, maximized-inactive.png). windows.json: each one's place, by title.
# With SCALE, windows.png only, from GTK drawing its own frame on X11 (GTK_CSD): Muffin's nested
# sessions aren't drawn any larger.
#
# usage: [SCALE=2] shared/test/wayland-shots.sh THEME-DIR OUT-DIR
# Needs: cinnamon xvfb imagemagick xdotool dbus x11-utils python3-gi gir1.2-gtk-3.0
set -euo pipefail
THEME_DIR=$(realpath "$1") OUT=$(realpath -m "$2"); NAME=$(basename "$THEME_DIR")
export SCALE=${SCALE:-1} THEME_DIR
W=$((800 * SCALE)) H=$((600 * SCALE))
mkdir -p "$OUT"; rm -f "$OUT"/*.{png,json}
HOMEDIR=$(mktemp -d)
cleanup() {   # the session's last programs can still be writing
  [ -z "${XVFB:-}" ] || kill "$XVFB" 2>/dev/null || true
  for _ in $(seq 20); do rm -rf "$HOMEDIR" 2>/dev/null && break; sleep 0.1; done
}
trap cleanup EXIT
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/run"
chmod 700 "$HOMEDIR/run"
ln -s "$THEME_DIR" "$HOMEDIR/.local/share/themes/$NAME"
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

Xvfb -displayfd 3 -screen 0 ${W}x${H}x24 +extension GLX 3>"$HOMEDIR/display" >/dev/null 2>&1 &
XVFB=$!
for _ in $(seq 100); do [ -s "$HOMEDIR/display" ] && break; sleep 0.05; done
export DISPLAY=:$(cat "$HOMEDIR/display") HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache XDG_RUNTIME_DIR=$HOMEDIR/run LIBGL_ALWAYS_SOFTWARE=1 \
       XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=X-Cinnamon CINNAMON_2D=1 OUT \
       MUFFIN_DEBUG_DUMMY_MODE_SPECS=${W}x${H} MUFFIN_DEBUG_DUMMY_MONITOR_SCALES=1

cat > "$HOMEDIR/app.py" <<'APP'
import json
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402
css = Gtk.CssProvider()
css.load_from_data(b""".client { background: #00ff00; }
.restyled, .restyled headerbar, .restyled .vertical { background-color: #ff00ff; background-image: none; }
.restyled headerbar { min-height: 36px; padding-top: 0; padding-bottom: 0; box-shadow: none; }""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)


def client(w, h):
    box = Gtk.EventBox()
    box.get_style_context().add_class("client")
    box.set_size_request(w, h)
    content = Gtk.Box()                  # an event box draws nothing outside itself
    content.pack_start(box, True, True, 0)
    return content


# (first, before the setting that gives message boxes a title bar of their own)
main = Gtk.Window(title="Active")
main.add(client(254, 120))
other = Gtk.Window(title="Inactive")
other.add(client(254, 120))
dialog = Gtk.Dialog(title="Dialog", transient_for=main, resizable=False)
dialog.get_content_area().add(client(200, 60))
bar = Gtk.Window(title="Header bar")
header = Gtk.HeaderBar(title="Header bar", show_close_button=True)
header.pack_start(Gtk.Button(label="Open"))
bar.set_titlebar(header)
bar.add(client(254, 80))
last = Gtk.Window(title="Bar last")                  # as gedit: the content first, an overlay
overlay = Gtk.Overlay(); overlay.add(client(120, 40)); last.add(overlay)
last.set_titlebar(Gtk.HeaderBar(title="Bar last", show_close_button=True))
restyled = Gtk.Window(title="Restyled by the app, as GIMP does, with an icon")
icon = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 32, 32); icon.fill(0x00ffffff); restyled.set_icon(icon)
restyled.get_style_context().add_class("restyled")
restyled.add(client(254, 30))
restyled.set_default_size(254, 60)
wins = [main, other] if len(sys.argv) > 1 else [main, other, dialog, bar, last, restyled]
for w in wins:
    w.show_all()
if len(sys.argv) > 1:        # SCALE
    Gtk.main()
    sys.exit()
Gtk.Settings.get_default().set_property("gtk-dialogs-use-header", True)
box = Gtk.MessageDialog(transient_for=other, text="Save changes?", buttons=Gtk.ButtonsType.OK_CANCEL, title="Message")
box.show_all()
Gtk.main()
APP

cat > "$HOMEDIR/session.sh" <<'SESSION'
set -euo pipefail
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$1" 2>/dev/null; }
wait_js() {
  for _ in $(seq 400); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "wayland-shots: timed out waiting for ${2:-$1}" >&2; tail -20 "$HOME/cinnamon.log" >&2; return 1
}
# native Wayland GTK apps read GNOME's keys
gsettings set org.gnome.desktop.interface gtk-theme "$(basename "$THEME_DIR")"
gsettings set org.gnome.desktop.wm.preferences button-layout 'menu:minimize,maximize,close'
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon.desktop.background picture-options none   # a white desktop, to see the shadows on
gsettings set org.cinnamon.desktop.background primary-color '#ffffff'
if [ "$SCALE" = 1 ]; then cinnamon --wayland --nested > "$HOME/cinnamon.log" 2>&1 &
else
  mkdir -p "$XDG_CONFIG_HOME/gtk-3.0"
  printf '[Settings]\ngtk-theme-name=%s\ngtk-decoration-layout=:minimize,maximize,close\n' "$(basename "$THEME_DIR")" > "$XDG_CONFIG_HOME/gtk-3.0/settings.ini"
  XDG_SESSION_TYPE=x11 cinnamon --replace > "$HOME/cinnamon.log" 2>&1 &
fi
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING' Cinnamon
WL=$(eval_js 'imports.gi.GLib.getenv("WAYLAND_DISPLAY")' | grep -o 'wayland-[0-9]*' || true)
PLACES="['Active', 40, 40], ['Inactive', 360, 40]"
if [ "$SCALE" = 1 ]; then
  PLACES="$PLACES, ['Dialog', 40, 230], ['Header bar', 360, 230], ['Message', 40, 380], ['Bar last', 360, 390], ['Restyled by the app, as GIMP does, with an icon', 360, 500]"
  env -u DISPLAY GDK_BACKEND=wayland WAYLAND_DISPLAY=$WL python3 "$HOME/app.py" &
else GDK_BACKEND=x11 GTK_CSD=1 GDK_SCALE=$SCALE python3 "$HOME/app.py" scale & fi
WIN='let win = t => global.get_window_actors().map(a => a.meta_window).find(w => w.get_title() == t);'
STILL='global.get_window_actors().every(a => a.opacity == 255 && !a.get_transition("opacity") && !a.get_transition("scale-x"))'
wait_js "$WIN [$PLACES].every(([t]) => win(t))" "the windows"
wait_js "$STILL" "the fades"
# (Muffin places a window with its first frame, over a move that came before)
MOVED=false
for _ in $(seq 60); do
  MOVED=$(eval_js "(() => { $WIN let ok = true; for (let [t, x, y] of [$PLACES]) {
    x *= $SCALE; y *= $SCALE; let f = win(t).get_frame_rect(); if (f.x != x || f.y != y) { ok = false; win(t).move_frame(true, x, y); } } return ok; })()")
  sleep 0.1; [ "$MOVED" = "(true, 'true')" ] && break
done
[ "$MOVED" = "(true, 'true')" ] || { echo "wayland-shots: the windows can't be moved" >&2; exit 1; }
RECTS="(() => { let o = {}; for (let a of global.get_window_actors()) { let w = a.meta_window, f = w.get_frame_rect(); if (w.get_title()) o[w.get_title()] = [f.x / $SCALE, f.y / $SCALE, f.width / $SCALE, f.height / $SCALE, w.appears_focused]; } return o; })()"
shoot() { sleep 0.7; eval_js "JSON.stringify($RECTS)" | sed "s/^(true, '\"//; s/\"')\$//; s/\\\\\\\\\"/\"/g" > "$OUT/$1.json"; import -window root "$OUT/$1.png"; }
S=$SCALE
# focus "Title": no window manager outside gives the nested session the keyboard focus, and Muffin drops
# a request that comes before it has it
focus() {
  for _ in $(seq 40); do
    for id in $(xdotool search --onlyvisible --name '.*' 2>/dev/null); do xdotool windowfocus "$id" 2>/dev/null || true; done
    eval_js "(() => { $WIN win('$1').activate(global.get_current_time()); return true; })()" >/dev/null
    sleep 0.2
    [ "$(eval_js "$WIN win('$1').appears_focused")" = "(true, 'true')" ] && return
  done
  echo "wayland-shots: $1 never got the focus" >&2; return 1
}
xdotool mousemove $((700 * S)) $((540 * S)); focus Active; shoot windows
[ "$SCALE" = 1 ] || exit 0
# over the active window's close button (its frame ends 3px right of the client)
read -r X Y < <(python3 -c 'import json, sys; x, y, w, h, _ = json.load(open(sys.argv[1]))["Active"]; print(x + w - 12, y + 11)' "$OUT/windows.json")
xdotool mousemove $((X * S - 3)) $((Y * S)); sleep 0.2; xdotool mousemove $((X * S)) $((Y * S)); shoot hover
xdotool mousedown 1; shoot pressed
xdotool mousemove $((700 * S)) $((540 * S)); sleep 0.2; xdotool mouseup 1
eval_js "(() => { $WIN win('Active').maximize(3); return true; })()" >/dev/null
wait_js "$WIN win('Active').get_maximized() == 3 && $STILL" "the maximized window"; shoot maximized
# another window takes the focus from under it
eval_js "(() => { $WIN win('Header bar').make_above(); return true; })()" >/dev/null; focus 'Header bar'; shoot maximized-inactive
SESSION
set +e
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>"$OUT/session.log" >&2
rc=$?
set -e
[ "$rc" = 0 ] || { grep -vE "^dbus-daemon|Message:|SpiRegistry" "$OUT/session.log" | tail -20 >&2; echo "wayland-shots: the session failed ($rc)" >&2; exit 1; }
