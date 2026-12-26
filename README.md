# XP-Luna for Cinnamon

Windows XP's Luna Blue look for Cinnamon 6: XP's window borders and caption buttons, Luna's controls in GTK 3 apps (buttons, check boxes, scroll bars, tabs, menus, fields and more), and XP's taskbar and start menu on Cinnamon's panel. GTK 4/libadwaita and GTK 2 apps keep the base theme's look (Adwaita by default).

Everything is drawn from Windows XP's own theme file, `luna.msstyles`, which you supply from an XP install (`C:\WINDOWS\Resources\Themes\Luna\luna.msstyles`). This repository contains no Microsoft files: see [Legal](#legal).

## Build

Two themes, built separately: **XP-Luna-for-Mint** (XP's Luna Blue) from Windows XP's `luna.msstyles`, and **XP-Classic-for-Mint** (XP's *Windows Classic style*, see [XP-Classic](#xp-classic)) from XP's `Windows Classic.theme` (`C:\WINDOWS\Resources\Themes`). Build either or both. A third build, **XP-Pointers-for-Mint** and **XP-Pointers-No-Shadow-for-Mint**, is XP's mouse pointers for either theme, with and without XP's pointer shadow, from Windows XP's `user32.dll` (`C:\WINDOWS\system32\user32.dll`): see [Mouse pointers](#mouse-pointers).

With Python 3 (each build makes its own venv with Pillow):

```sh
xp-luna-for-mint/build.sh --msstyles /path/to/luna.msstyles                  # → xp-luna-for-mint/build/XP-Luna-for-Mint
xp-classic-for-mint/build.sh --scheme "/path/to/Windows Classic.theme"       # → xp-classic-for-mint/build/XP-Classic-for-Mint
xp-pointers-for-mint/build.sh --user32 /path/to/user32.dll                  # → xp-pointers-for-mint/build/XP-Pointers{,-No-Shadow}-for-Mint
```

Or with Docker (BuildKit), one or both in one run:

```sh
./docker-build.sh --msstyles /path/to/luna.msstyles                          # → dist/XP-Luna-for-Mint
./docker-build.sh --scheme "/path/to/Windows Classic.theme"                  # → dist/XP-Classic-for-Mint
./docker-build.sh --user32 /path/to/user32.dll                               # → dist/XP-Pointers{,-No-Shadow}-for-Mint
./docker-build.sh --msstyles /path/to/luna.msstyles --scheme "/path/to/Windows Classic.theme"
```

Docker leaves no image or container, and your XP files are only bind-mounted, so no layer stores them. Its build cache keeps the built themes; `docker builder prune` clears it.

Options (both themes):
- `XP_MSSTYLES=PATH` instead of `--msstyles`, `XP_SCHEME=PATH` instead of `--scheme`, `XP_USER32=PATH` instead of `--user32`.
- `--base NAME` (or `$XP_BASE`): the theme for everything the XP themes don't style. Default Adwaita, built into GTK. `build.sh` also takes a theme folder; Docker only GTK's built-in themes.

## Install

```sh
rm -rf ~/.local/share/themes/XP-Luna-for-Mint
cp -r dist/XP-Luna-for-Mint ~/.local/share/themes/    # or xp-luna-for-mint/build/XP-Luna-for-Mint
```

Choose it in *System Settings → Themes*, under both *Applications* (apps and window borders) and *Desktop* (the panel and popups).

For the closest match to XP:
- **Button layout:** `gsettings set org.cinnamon.desktop.wm.preferences button-layout ':minimize,maximize,close'` (with the [caption extension](#caption-icon-and-title), `'menu:minimize,maximize,close'`).
- **Scroll bars:** *Themes → Settings → Use overlay scroll bars* off.
- **Title font:** `gsettings set org.cinnamon.desktop.wm.preferences titlebar-font 'Trebuchet MS Bold 10'` (Microsoft's core fonts: `ttf-mscorefonts-installer`).

### Caption icon and title

Cinnamon's window manager (Muffin) draws no icon in a title bar and always centres the title; XP puts the window's icon at the left with the title beside it. An optional Cinnamon extension, *Classic Caption*, draws them that way. It takes the colours and font from the window theme and works with any theme; with XP-Luna and XP-Classic the icon and title are at XP's exact places:

```sh
cp -r classic-caption/classic-caption@paulorlyk ~/.local/share/cinnamon/extensions/
```

Tested with Cinnamon 6.6 and 6.8, on X11 and in the Wayland session. On Wayland it changes only X11 apps (through Xwayland), whose title bars Cinnamon draws (see [Wayland](#wayland)). Enable it in *System Settings → Extensions*. With the XP themes, set the button layout to `'menu:minimize,maximize,close'`: Muffin's window-menu button then lies, invisible, under the icon, so clicking the icon opens the window menu, as on XP (other themes draw that button, and the icon follows it). Dialogs get no icon, as on XP. Disabling the extension brings back Muffin's centred title.

Apps with their own header bar (gedit) draw their icon themselves, only if the layout also has `icon`, which Muffin ignores:

```sh
gsettings set org.cinnamon.desktop.wm.preferences button-layout 'icon,menu:minimize,maximize,close'
```

### Wayland

On Wayland, Cinnamon frames only X11 apps; native apps draw their own title bars. The themes give GTK 3 apps the same XP caption and frame there. The app's icon, and the title at the left next to it, need `menu` in GNOME's button layout (Cinnamon's own setting doesn't reach these apps); without it, and in dialogs, the title is centred:

```sh
gsettings set org.gnome.desktop.wm.preferences button-layout 'menu:minimize,maximize,close'
```

Native apps also take their fonts from GNOME's settings, not Cinnamon's, so their text can differ from X11 apps'. To copy Cinnamon's (again after changing them there):

```sh
for k in gtk-theme icon-theme font-name text-scaling-factor cursor-theme cursor-size; do
  gsettings set org.gnome.desktop.interface $k "$(gsettings get org.cinnamon.desktop.interface $k)"
done
x=org.cinnamon.settings-daemon.plugins.xsettings
gsettings set org.gnome.desktop.interface font-antialiasing "$(gsettings get $x antialiasing)"
gsettings set org.gnome.desktop.interface font-hinting "$(gsettings get $x hinting)"
gsettings set org.gnome.desktop.interface font-rgba-order "$(gsettings get $x rgba-order)"
```

Apps with their own header bar (Firefox's tabs, gedit) look as they do on X11, without XP's frame; only their dialogs have it. GTK 4, Qt and Electron apps draw their own look. An app that can also run on X11 gets Cinnamon's title bar that way: start a GTK app with `GDK_BACKEND=x11`, a Qt app with `QT_QPA_PLATFORM=xcb`.

### Mouse pointers

XP-Pointers-for-Mint is XP's default pointer scheme (the one Luna and Windows Classic both use) with XP's pointer shadow; XP-Pointers-No-Shadow-for-Mint is the same without it (XP's *Enable pointer shadow* off). Both have every pointer at 1×, 2× and 3×, so pointers stay sharp on HiDPI screens. It works with any theme:

```sh
rm -rf ~/.icons/XP-Pointers-for-Mint ~/.icons/XP-Pointers-No-Shadow-for-Mint
cp -r dist/XP-Pointers-*for-Mint ~/.icons/            # or xp-pointers-for-mint/build/XP-Pointers-*for-Mint
```

Choose one in *System Settings → Themes → Mouse Pointer* (the preview is XP's arrow, with or without its shadow), and keep the pointer size at 24 (the default; Cinnamon doubles it on a 2× screen). Pointers XP doesn't have get XP's nearest: grab (draggable things) the hand, copy and zoom the arrow, and so on. X can't invert the screen as XP's text and crosshair pointers do, so those are black with a white outline.

### The taskbar

The desktop theme gives Cinnamon's panel XP's taskbar: the green start button (with the Cinnamon logo, not the Windows flag), Quick Launch, the window buttons and the blue notification area. The start menu has XP's colours in Cinnamon's layout. Dialogs and the Alt-Tab switcher are grey boxes in XP's raised edge, and the log-out dialog looks like XP's *Turn off computer*. Applet menus are XP's raised popups, the calendar among them, and tooltips, notifications and the OSDs are XP's yellow balloons.

A theme can't change panel or applet settings, so set these by hand:

1. **Panel:** right-click it → *Panel settings*: *Panel height* **30**, at the bottom (*Move* in the same menu). Under *Panel appearance*, on the *Left Zone* and *Right Zone* tabs: *Colored icon size* **16px**, *Font size* left to the theme.
2. **Applets** (right-click the panel → *Applets*; *Panel edit mode* to drag them):
   - replace the *Grouped window list* with the plain *Window list*;
   - left zone, in order: *Menu*, *Panel launchers* (optional), *Window list*, and nothing else;
   - right zone: the *System tray* and status applets, the *Calendar* (clock) last.
3. **Start button:** right-click it → *Configure... → Appearance*:
   - *Panel*: *Use a custom icon and label* **on**, *Icon* **cinnamon-symbolic**, *Icon size* **18**, *Text* empty;
   - *Options*: *Position of the system buttons* **Alongside the search bar** (with the search bar at the bottom, XP's *Log Off* and *Turn Off* places). Leave the *Sidebar* on.
4. **Window list:** *Configure...*: *Window button width* **150** (the theme adds 10px, for XP's 160).
5. **Clock** (optional, XP's "3:12 PM"): *System Settings → Date & Time*, *Use 24h clock* off.

Steps 1 and 5 from a terminal (`1` is the panel's id, see `gsettings get org.cinnamon panels-enabled`):

```sh
gsettings set org.cinnamon panels-height '["1:30"]'
gsettings set org.cinnamon panel-zone-icon-sizes '[{"panelId": 1, "left": 16, "center": 0, "right": 16}]'
gsettings set org.cinnamon.desktop.interface clock-use-24h false
```

## XP-Classic

`xp-classic-for-mint/` builds XP-Classic-for-Mint, XP's *Windows Classic style*, for the same windows, widgets and desktop: the grey taskbar with its raised buttons and sunken tray, the start menu, dialogs, menus and balloons in Classic's colours. Classic has no bitmaps; its colours come from XP's `Windows Classic.theme` (see [Build](#build)).

Install it as XP-Luna (`XP-Classic-for-Mint` in place of `XP-Luna-for-Mint`), and set up the panel as for XP-Luna's taskbar (above) with two differences: *Panel height* **28** (XP Classic's taskbar), and the start button's *Icon size* **16** (XP Classic's flag; in the menu applet's *Configure...*, as before). Cinnamon resets an icon size of 16, the setting's minimum, to its default 32 whenever it upgrades the applet's settings (after a Cinnamon update): set it again if the start button's logo grows. In a terminal: `gsettings set org.cinnamon panels-height '["1:28"]'`. For XP's text, set the desktop font to Tahoma 8 if you have it (*System Settings → Fonts*). Its glyphs are drawn by the build, from no Microsoft fonts or bitmaps; `test/synthetic.theme` is a fake scheme for the tests.

## Tests

Each theme's `test/` compares it with XP's parts, drawn from `luna.msstyles` (Luna) or from the scheme's colours (Classic), in real Muffin, GTK and Cinnamon on Xvfb. The tests check whatever the last build left in `build/`:

```sh
cd xp-luna-for-mint        # or xp-classic-for-mint
test/widgets.sh            # GTK widgets
test/screenshot.sh         # window borders in real Muffin
test/hidpi.sh              # window borders at 1×, 2× and 3×
test/wayland.sh            # the title bars GTK apps draw themselves on Wayland
test/cinnamon.sh           # the panel and its popups in real Cinnamon, at 1× and 2×; STATES="..." for some, JOBS=N shots at once
```

The pointers (needs `xvfb xsettingsd python3-gi gir1.2-gtk-3.0`):

```sh
xp-pointers-for-mint/test/pointers.sh                          # every pointer of both themes, as X shows it, at 1×, 2× and 3×
xp-pointers-for-mint/build/venv/bin/python -I xp-pointers-for-mint/test/shots.py SCREENSHOT...   # the shadow against your own unscaled real-XP screenshots
```

They need (Debian/Mint): `xvfb xwayland imagemagick x11-utils xdotool wmctrl xsettingsd muffin cinnamon cinnamon-settings-daemon libglib2.0-bin python3-gi python3-gi-cairo gir1.2-gtk-3.0`. The sound and calendar states of `test/cinnamon.sh` also need `pulseaudio pulseaudio-utils evolution-data-server gir1.2-ecal-2.0 gir1.2-edataserver-1.2 gir1.2-ical-3.0`: they run a fake sound server, a fake media player and a local calendar, nothing of yours. Classic's tests also run with `test/synthetic.theme`, its fake scheme, so they work without XP's file.

How the themes differ from XP is in `DIFFERENCES.md`, what is still to do in `TODO.md`. `shared/` holds the code both themes use.

## AI use

This project was developed with an AI coding assistant: much of the code, tests and documentation were written by it, under the author's direction. The look is not AI-generated: every bitmap and colour is read from the Windows XP files you supply, and the tests compare the result pixel by pixel against XP's own parts.

## Legal

**Not affiliated with Microsoft.** This is an independent project, not made, endorsed or supported by Microsoft. Microsoft, Windows and Windows XP are trademarks of Microsoft Corporation; "Luna" is Windows XP's name for its visual style. They are used only to describe what the theme imitates.

**This repository** contains only original code and documentation, under the MIT license (`LICENSE`): no Microsoft files, bitmaps or extracted artwork, and it downloads none. All artwork and colours come from your `luna.msstyles`. XP-Pointers' artwork comes from your `user32.dll`. The exceptions written into the code are Windows XP's default tooltip colours, the pointer shadow's offset and blur (measured from screenshots), a few tiny hand-drawn glyphs (a 7×7 check mark and small bullets), and the balloon tips' corner and tail shapes, measured from screenshots. The tests also use a few XP colour values.

**The built theme** contains Microsoft's copyrighted artwork, read from the `luna.msstyles` you supply. So does the built pointer theme, read from your `user32.dll`; everything below applies to it too. Use only one from a copy of Windows XP you are licensed to use. The MIT license covers the build tool, not the built theme, and every built theme carries a `NOTICE` saying so.

The built theme (`xp-luna-for-mint/build/XP-Luna-for-Mint`, `dist/XP-Luna-for-Mint`, or any copy) is for your own personal use only. Nothing in this project gives you the right to redistribute Microsoft's artwork. Do not:
- upload it to theme sites (Cinnamon Spices, gnome-look/Pling), file hosts or chat;
- include it in packages, repositories, distributions, or container or VM images;
- commit it, `luna.msstyles` or `user32.dll`, to any repository, public or private;
- sell it or bundle it with anything.

You may share the build tool under the MIT license, so others can build their own copy from their own `luna.msstyles`.

**XP-Classic** contains no Microsoft artwork, only colour and size values read from your `Windows Classic.theme` and glyphs drawn by the build. The same non-affiliation applies. Check with someone qualified before you distribute a built copy.

You are responsible for how you use the tool and what you build with it. This section is not legal advice.
