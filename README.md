# XP-Luna for Cinnamon

Windows XP's Luna Blue look for Cinnamon 6: XP's window borders and caption buttons, Luna's controls in GTK 3 apps (buttons, check boxes, scroll bars, tabs, menus, fields and more), and XP's taskbar and start menu on Cinnamon's panel. GTK 4/libadwaita and GTK 2 apps keep the base theme's look (Adwaita by default).

Everything is drawn from Windows XP's own theme file, `luna.msstyles`, which you supply from an XP install (`C:\WINDOWS\Resources\Themes\Luna\luna.msstyles`). This repository contains no Microsoft files: see [Legal](#legal).

## Build

With Python 3 (the build makes its own venv with Pillow):

```sh
xp-luna-for-mint/build.sh --msstyles /path/to/luna.msstyles    # → xp-luna-for-mint/build/XP-Luna-for-Mint
```

Or with Docker (BuildKit):

```sh
./docker-build.sh --msstyles /path/to/luna.msstyles            # → dist/XP-Luna-for-Mint
```

Docker leaves no image or container, and `luna.msstyles` is only bind-mounted, so no layer stores it. Its build cache keeps the built theme; `docker builder prune` clears it.

Options:
- `XP_MSSTYLES=PATH` instead of `--msstyles`.
- `--base NAME` (or `$XP_BASE`): the theme for everything XP-Luna doesn't style. Default Adwaita, built into GTK. `build.sh` also takes a theme folder; Docker only GTK's built-in themes.

## Install

```sh
rm -rf ~/.local/share/themes/XP-Luna-for-Mint
cp -r dist/XP-Luna-for-Mint ~/.local/share/themes/    # or xp-luna-for-mint/build/XP-Luna-for-Mint
```

Choose it in *System Settings → Themes*, under both *Applications* (apps and window borders) and *Desktop* (the panel and popups).

For the closest match to XP:
- **Button layout:** `gsettings set org.cinnamon.desktop.wm.preferences button-layout ':minimize,maximize,close'`
- **Scroll bars:** *Themes → Settings → Use overlay scroll bars* off.
- **Title font:** `gsettings set org.cinnamon.desktop.wm.preferences titlebar-font 'Trebuchet MS Bold 10'` (Microsoft's core fonts: `ttf-mscorefonts-installer`).

### The taskbar

The desktop theme gives Cinnamon's panel XP's taskbar: the green start button (with the Cinnamon logo, not the Windows flag), Quick Launch, the window buttons and the blue notification area. The start menu has XP's colours in Cinnamon's layout. Dialogs and the Alt-Tab switcher look like XP windows, and the log-out dialog like XP's *Turn off computer*. Applet menus are XP's raised popups, and tooltips, notifications, the calendar and the OSDs are XP's yellow balloons.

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

`xp-classic-for-mint/` builds XP-Classic-for-Mint, XP's *Windows Classic style*, for the same windows and widgets (GTK only, no desktop theme). Classic has no bitmaps; its colours come from XP's `Windows Classic.theme` (`C:\WINDOWS\Resources\Themes`):

```sh
xp-classic-for-mint/build.sh --scheme "/path/to/Windows Classic.theme"    # → xp-classic-for-mint/build/XP-Classic-for-Mint
./docker-build.sh --scheme "/path/to/Windows Classic.theme"               # → dist/XP-Classic-for-Mint
```

Install it as XP-Luna. For XP's text, set the desktop font to Tahoma 8 if you have it (*System Settings → Fonts*). Its glyphs are drawn by the build, from no Microsoft fonts or bitmaps; `test/synthetic.theme` is a fake scheme for the tests.

What is still unverified or different from XP is in `TODO.md`. `shared/` holds the code both themes use.

## Legal

**Not affiliated with Microsoft.** This is an independent project, not made, endorsed or supported by Microsoft. Microsoft, Windows and Windows XP are trademarks of Microsoft Corporation; "Luna" is Windows XP's name for its visual style. They are used only to describe what the theme imitates.

**This repository** contains only original code and documentation, under the MIT license (`LICENSE`): no Microsoft files, bitmaps or extracted artwork, and it downloads none. All artwork and colours come from your `luna.msstyles`. The exceptions written into the code are Windows XP's default tooltip colours, a few tiny hand-drawn glyphs (a 7×7 check mark and small bullets), and the balloon tips' corner and tail shapes, measured from screenshots. The tests also use a few XP colour values.

**The built theme** contains Microsoft's copyrighted artwork, read from the `luna.msstyles` you supply. Use only one from a copy of Windows XP you are licensed to use. The MIT license covers the build tool, not the built theme, and every built theme carries a `NOTICE` saying so.

The built theme (`xp-luna-for-mint/build/XP-Luna-for-Mint`, `dist/XP-Luna-for-Mint`, or any copy) is for your own personal use only. Nothing in this project gives you the right to redistribute Microsoft's artwork. Do not:
- upload it to theme sites (Cinnamon Spices, gnome-look/Pling), file hosts or chat;
- include it in packages, repositories, distributions, or container or VM images;
- commit it, or `luna.msstyles`, to any repository, public or private;
- sell it or bundle it with anything.

You may share the build tool under the MIT license, so others can build their own copy from their own `luna.msstyles`.

**XP-Classic** contains no Microsoft artwork, only colour and size values read from your `Windows Classic.theme` and glyphs drawn by the build. The same non-affiliation applies. Check with someone qualified before you distribute a built copy.

You are responsible for how you use the tool and what you build with it. This section is not legal advice.
