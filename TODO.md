# TODO

## Open

- [ ] Desktop (both): third-party applets keep their own colours; perhaps an XP-layout start menu applet.
  The desktop theme styles only Cinnamon's own applets; applets from Cinnamon Spices use their own classes and colours, which can be unreadable on the light XP menus (white on white). Cinnamon's menu applet also can't be rearranged by a theme (St's boxes are fixed), so the start menu is a compromise; a separate applet could draw XP's real layout (name beside the picture, pinned and recent programs, All Programs cascade).
- [ ] Remove the keyboard label's `min-width: 1.5em` (both themes' `gen_cinnamon.py`) once [linuxmint/cinnamon#14184](https://github.com/linuxmint/cinnamon/issues/14184) is fixed.
  A workaround for a Cinnamon bug: on a crowded panel the keyboard layout indicator's label is squeezed to "...".
- [ ] Remove `--no-borders` (both themes' `build.sh` and `gen_css.py` / `gen_decorations.py`, `build/borders`, both `test/compare.py`s' no-frame check, `docker-build.sh`, the docs) once [linuxmint/muffin#902](https://github.com/linuxmint/muffin/issues/902) is closed and the fix is in the Muffin that Mint ships.
  A workaround for a Muffin bug: Electron apps (Slack) hidden to the tray come back one border further left each time; dropping the side and bottom frame hides it. Muffin fixed it upstream (`e2cb1fa6`, after 6.8.6).
