#!/bin/bash
# Cinnamon as a nested Wayland compositor (in an Xvfb window) with a theme and the Classic Caption
# extension: one X11 window through Xwayland (Muffin frames it: the extension draws its caption)
# and one native Wayland GTK window (it draws its own client-side title bar: left alone).
# wayland.png, restored.png (the X11 window minimized and back: Xwayland gives it a new picture), then
# disabled.png (switched off: Muffin's own title); the first two with the windows' places (.json); with SCALE=2 the output is scaled (logical layout, scale-monitor-framebuffer), so
# Xwayland's protocol pixels differ from the stage's.
# XSCALE=2 also serves Gdk/WindowScalingFactor on Xwayland (as Cinnamon's settings daemon does on a HiDPI
# screen): X apps, and Muffin's frames, draw at 2x in X pixels, which the stage shows at 1:1.
# usage: [SCALE=2] [XSCALE=2] [GTK_LAYOUT=...] [EVAL='js'] wayland-shot.sh THEME-DIR OUT-DIR
# Needs: cinnamon xwayland xvfb imagemagick dbus x11-utils python3-gi gir1.2-gtk-3.0 (xsettingsd with XSCALE)
set -euo pipefail
THEME_DIR=$(realpath "$1") OUT=$(realpath -m "$2"); NAME=$(basename "$THEME_DIR")
HERE=$(dirname "$(realpath "$0")"); EXT=$(realpath "$HERE/../classic-caption@paulorlyk")
export SCALE=${SCALE:-1} XSCALE=${XSCALE:-1} THEME_DIR GTK_LAYOUT=${GTK_LAYOUT:-}
W=$((800 * SCALE)) H=$((600 * SCALE))   # Muffin's dummy monitor needs at least 640x480
mkdir -p "$OUT"; rm -f "$OUT"/{wayland,restored,disabled}.{png,json}
HOMEDIR=$(mktemp -d)
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.local/share/cinnamon/extensions" "$HOMEDIR/.config/gtk-3.0" "$HOMEDIR/run"
chmod 700 "$HOMEDIR/run"
ln -s "$THEME_DIR" "$HOMEDIR/.local/share/themes/$NAME"
ln -s "$EXT" "$HOMEDIR/.local/share/cinnamon/extensions/"
printf '[Settings]\ngtk-theme-name=%s\n' "$NAME" > "$HOMEDIR/.config/gtk-3.0/settings.ini"
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

DISP=:95
Xvfb $DISP -screen 0 $((W + 64))x$((H + 64))x24 +extension GLX >/dev/null 2>&1 &
XVFB=$!
trap 'kill $XVFB 2>/dev/null; rm -rf "$HOMEDIR"' EXIT
for _ in $(seq 100); do xdpyinfo -display $DISP >/dev/null 2>&1 && break; sleep 0.05; done
export DISPLAY=$DISP HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache XDG_RUNTIME_DIR=$HOMEDIR/run LIBGL_ALWAYS_SOFTWARE=1 \
       XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=X-Cinnamon CINNAMON_2D=1 OUT \
       MUFFIN_DEBUG_DUMMY_MODE_SPECS=${W}x${H} MUFFIN_DEBUG_DUMMY_MONITOR_SCALES=$SCALE

cat > "$HOMEDIR/session.sh" <<'SESSION'
set -euo pipefail
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$1" 2>/dev/null; }
wait_js() {
  for _ in $(seq 600); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "wayland-shot: timed out waiting for ${2:-$1}" >&2; return 1
}
js_str() { eval_js "$1" | sed -n "s/^(true, '\"\?\([^'\"]*\)\"\?')$/\1/p"; }
gsettings set org.cinnamon.desktop.wm.preferences button-layout ':minimize,maximize,close'
# native Wayland GTK apps read GNOME's keys, not settings.ini (GTK_LAYOUT: their decoration layout, e.g.
# 'icon:minimize,maximize,close')
gsettings set org.gnome.desktop.interface gtk-theme "$(basename "$THEME_DIR")"
gsettings set org.gnome.desktop.wm.preferences button-layout "${GTK_LAYOUT:-:minimize,maximize,close}"
gsettings set org.cinnamon.desktop.wm.preferences titlebar-font 'DejaVu Sans Bold 9'
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon enabled-extensions "['classic-caption@paulorlyk']"
[ "$SCALE" = 1 ] || gsettings set org.cinnamon.muffin experimental-features "['scale-monitor-framebuffer']"
cinnamon --wayland --nested > "$HOME/cinnamon.log" 2>&1 &
wait_js 'imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension" || {
  tail -40 "$HOME/cinnamon.log" >&2; exit 1; }
XW=$(js_str 'imports.gi.GLib.getenv("DISPLAY")'); WL=$(js_str 'imports.gi.GLib.getenv("WAYLAND_DISPLAY")')
echo "Xwayland $XW, Wayland $WL, scale $(js_str 'global.ui_scale')" >&2
if [ "$XSCALE" != 1 ]; then
  printf "Gdk/WindowScalingFactor %s\nGdk/UnscaledDPI 98304\nXft/DPI %s\n" "$XSCALE" $((98304 * XSCALE)) > "$HOME/xsettingsd.conf"
  DISPLAY=$XW xsettingsd -c "$HOME/xsettingsd.conf" 2>/dev/null &
  for _ in $(seq 100); do DISPLAY=$XW xprop -name xsettingsd _XSETTINGS_SETTINGS 2>/dev/null | grep -q = && break; sleep 0.05; done
  sleep 1   # Cinnamon's GDK picks the settings up from an event
fi
win() {   # backend title x y
  env -u DISPLAY -u WAYLAND_DISPLAY GDK_BACKEND=$1 DISPLAY=$XW WAYLAND_DISPLAY=$WL python3 - "$2" "$3" "$4" <<'PY' &
import gi, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, Gdk, GdkPixbuf
title, x, y = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
win = Gtk.Window(title=title)
win.set_icon_list([GdkPixbuf.Pixbuf.new_from_file(f"/usr/share/icons/mate/{n}x{n}/apps/accessories-text-editor.png")
                   for n in (16, 32)])
win.set_default_size(254, 120); win.move(x, y)
css = Gtk.CssProvider(); css.load_from_data(b"window { background: #00ff00; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
win.connect("destroy", Gtk.main_quit); win.show_all(); Gtk.main()
PY
}
win x11 "Untitled - Notepad (X11)" 40 40
win wayland "Untitled - Paint (Wayland)" 330 40
wait_js 'global.get_window_actors().filter(a => a.meta_window.get_title()).length >= 2' "the windows"
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING && global.get_window_actors().every(a => a.opacity == 255 && !a.get_transition("opacity"))' "the fades"
sleep 1
eval_js 'JSON.stringify(global.get_window_actors().map(a => { let w = a.meta_window, f = w.get_frame_rect(); return [w.get_title(), w.get_client_type(), w.get_frame_type(), [f.x, f.y, f.width, f.height], a.get_children().map(c => c.constructor.name + (c.visible ? "" : "(hidden)"))]; }))' >&2
[ -z "${EVAL:-}" ] || eval_js "$EVAL" >&2
shoot() {
  eval_js 'JSON.stringify(global.get_window_actors().map(a => { let w = a.meta_window, f = w.get_frame_rect(); return { title: w.get_title(), frame: [f.x, f.y, f.width, f.height], focused: w.appears_focused }; }))' \
    | python3 -c 'import ast, sys; print(ast.literal_eval(sys.stdin.read().replace("(true,", "(True,"))[1][1:-1].replace("\\\"", "\""))' > "$OUT/$1.json"
  import -window root "$OUT/$1.png"
}
shoot wayland
X11='global.get_window_actors().map(a => a.meta_window).find(w => /X11/.test(w.get_title()))'
eval_js "$X11.minimize()" >/dev/null; sleep 1
eval_js "$X11.unminimize(global.get_current_time())" >/dev/null; sleep 1
shoot restored
# switched off: Muffin's own title, to compare with
gsettings set org.cinnamon enabled-extensions "[]"
wait_js '!imports.ui.extensionSystem.runningExtensions.includes("classic-caption@paulorlyk")' "the extension to stop"
sleep 1
import -window root "$OUT/disabled.png"
SESSION
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>&1 >/dev/null | grep -v -iE 'dbus-daemon|portal|xapp|gvfs|fuse|pw.conf|spi|realtime|^\s*$|glycin|DPMS' >&2 || true
grep -iE "classic-caption|JS ERROR|Gjs-CRITICAL|Cjs-CRITICAL" "$HOMEDIR/cinnamon.log" | head -20 >&2 || true
[ -s "$OUT/disabled.png" ] || { echo "wayland-shot: the session failed" >&2; exit 1; }
echo "screenshots in $OUT"
