# TODO

## Open

- [ ] Caption extension (`classic-caption/`): compare `classic-caption/test/caption-shot.sh`'s shots with XP's places in a test (it only takes them now).
- [ ] Classic: with the caption extension, XP's gradient starts past the icon's square (`classic.caption_span(icon=True)`), but the theme can't tell whether the extension runs (Muffin's style path is fixed); the extension could add that one rule.
- [ ] Desktop (both): third-party applets keep their own colours; perhaps an XP-layout start menu applet.
- [ ] Remove the keyboard label's `min-width: 1.5em` (both themes' `gen_cinnamon.py`) once [linuxmint/cinnamon#14184](https://github.com/linuxmint/cinnamon/issues/14184) is fixed.
- [ ] Remove `--no-borders` (both themes' `build.sh` and `gen_css.py` / `gen_decorations.py`, `build/borders`, both `test/compare.py`s' no-frame check, `docker-build.sh`, CLAUDE.md) once [linuxmint/muffin#902](https://github.com/linuxmint/muffin/issues/902) is closed and the fix is in the Muffin that Mint ships.
