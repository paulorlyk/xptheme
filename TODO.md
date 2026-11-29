# TODO

## Open

- [ ] Luna: a Cinnamon extension (`xp-luna-for-mint/extension/`) for XP's window icon and left-aligned title, which Muffin can't draw. Works; still needs README install steps and a `test/screenshot.sh` check. May lag a frame in open/close animations.
- [ ] Classic: the same extension for XP Classic's caption: the window's 16px icon at the left (the caption gradient then starts past it: `classic.caption_span(icon=True)`) and the left-aligned title. Would remove *No caption icon* from DIFFERENCES.md.
- [ ] Desktop (both): third-party applets keep their own colours; perhaps an XP-layout start menu applet.
- [ ] Remove the keyboard label's `min-width: 1.5em` (both themes' `gen_cinnamon.py`) once [linuxmint/cinnamon#14184](https://github.com/linuxmint/cinnamon/issues/14184) is fixed.
- [ ] Remove `--no-borders` (both themes' `build.sh` and `gen_css.py` / `gen_decorations.py`, `build/borders`, both `test/compare.py`s' no-frame check, `docker-build.sh`, CLAUDE.md) once [linuxmint/muffin#902](https://github.com/linuxmint/muffin/issues/902) is closed and the fix is in the Muffin that Mint ships.
