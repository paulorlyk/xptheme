#!/bin/bash
# GTK windows that draw their own frame on X11, in real Cinnamon with a theme: a dialog and a message
# box with a header bar, and apps with their own header bar, before and after their content
# (windows.png; windows.json: each one's place, by title).
#
# usage: [SCALE=2] shared/test/csd-shots.sh THEME-DIR OUT-DIR
# Needs: cinnamon xvfb imagemagick xdotool dbus python3-gi gir1.2-gtk-3.0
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
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.config/gtk-3.0" "$HOMEDIR/run"
chmod 700 "$HOMEDIR/run"
ln -s "$THEME_DIR" "$HOMEDIR/.local/share/themes/$NAME"
printf '[Settings]\ngtk-theme-name=%s\ngtk-decoration-layout=:minimize,maximize,close\n' "$NAME" > "$HOMEDIR/.config/gtk-3.0/settings.ini"
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

Xvfb -displayfd 3 -screen 0 ${W}x${H}x24 +extension GLX 3>"$HOMEDIR/display" >/dev/null 2>&1 &
XVFB=$!
for _ in $(seq 100); do [ -s "$HOMEDIR/display" ] && break; sleep 0.05; done
export DISPLAY=:$(cat "$HOMEDIR/display") HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache XDG_RUNTIME_DIR=$HOMEDIR/run LIBGL_ALWAYS_SOFTWARE=1 GDK_BACKEND=x11 \
       XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=X-Cinnamon CINNAMON_2D=1 OUT

cat > "$HOMEDIR/app.py" <<'APP'
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402
css = Gtk.CssProvider()
css.load_from_data(b".client { background: #00ff00; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)


def client(w, h):
    box = Gtk.EventBox()
    box.get_style_context().add_class("client")
    box.set_size_request(w, h)
    content = Gtk.Box()                  # an event box draws nothing outside itself
    content.pack_start(box, True, True, 0)
    return content


def header(title):
    return Gtk.HeaderBar(title=title, show_close_button=True)


bar = Gtk.Window(title="Header bar")
bar.set_titlebar(header("Header bar"))
bar.add(client(254, 80))
last = Gtk.Window(title="Bar last")                  # as gedit: the content first, an overlay
overlay = Gtk.Overlay(); overlay.add(client(120, 40)); last.add(overlay)
last.set_titlebar(header("Bar last"))
after = Gtk.Window(title="Bar after")                # any other content first
after.add(client(254, 80))
after.set_titlebar(header("Bar after"))
dialog = Gtk.Dialog(title="Dialog", transient_for=bar, resizable=False, use_header_bar=1)
dialog.get_content_area().add(client(200, 60))
Gtk.Settings.get_default().set_property("gtk-dialogs-use-header", True)
box = Gtk.MessageDialog(transient_for=last, text="Save changes?", buttons=Gtk.ButtonsType.OK_CANCEL, title="Message")
for w in (bar, last, after, dialog, box):
    w.show_all()
Gtk.main()
APP

cat > "$HOMEDIR/session.sh" <<'SESSION'
set -euo pipefail
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$1" 2>/dev/null; }
wait_js() {
  for _ in $(seq 400); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "csd-shots: timed out waiting for ${2:-$1}" >&2; tail -20 "$HOME/cinnamon.log" >&2; return 1
}
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon.desktop.background picture-options none   # a white desktop, to see the shadows on
gsettings set org.cinnamon.desktop.background primary-color '#ffffff'
cinnamon --replace > "$HOME/cinnamon.log" 2>&1 &
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING' Cinnamon
PLACES="['Header bar', 40, 40], ['Bar last', 360, 40], ['Dialog', 40, 240], ['Bar after', 360, 240], ['Message', 40, 420]"
GDK_SCALE=$SCALE python3 "$HOME/app.py" &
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
[ "$MOVED" = "(true, 'true')" ] || { echo "csd-shots: the windows can't be moved" >&2; exit 1; }
RECTS="(() => { let o = {}; for (let a of global.get_window_actors()) { let w = a.meta_window, f = w.get_frame_rect(); if (w.get_title()) o[w.get_title()] = [f.x / $SCALE, f.y / $SCALE, f.width / $SCALE, f.height / $SCALE, w.appears_focused]; } return o; })()"
xdotool mousemove $((700 * SCALE)) $((540 * SCALE))
eval_js "(() => { $WIN win('Dialog').activate(global.get_current_time()); return true; })()" >/dev/null
wait_js "$WIN win('Dialog').appears_focused" "the focus"
sleep 0.7
eval_js "JSON.stringify($RECTS)" | sed "s/^(true, '\"//; s/\"')\$//; s/\\\\\\\\\"/\"/g" > "$OUT/windows.json"
import -window root "$OUT/windows.png"
SESSION
set +e
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>"$OUT/session.log" >&2
rc=$?
set -e
[ "$rc" = 0 ] || { grep -vE "^dbus-daemon|Message:|SpiRegistry" "$OUT/session.log" | tail -20 >&2; echo "csd-shots: the session failed ($rc)" >&2; exit 1; }
