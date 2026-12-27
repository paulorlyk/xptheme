"""Compare kvantum_shots.py's pictures with XP's controls. Each theme's test/kvantum_compare.py says
what every control should look like and calls `check`."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

BACK = (255, 0, 255)             # kvantum_shots.py's background


def blank(size):
    """An expected picture to paste parts on: bare background, checked too."""
    return Image.new("RGBA", size, BACK + (255,))


def on_back(img, size=None, at=(0, 0)):
    out = blank(size or img.size)
    img = img.convert("RGBA")
    out.alpha_composite(img, at)
    return out


def unchecked(img, box):
    img.paste((0, 0, 0, 0), box)
    return img


def _differ(shot, want, scale):
    """(largest, mean) difference per channel where `want` is opaque."""
    want = want.resize((want.width * scale, want.height * scale), Image.Resampling.NEAREST)
    mask = want.getchannel("A").point(lambda a: 255 if a else 0)
    d = ImageChops.difference(shot, want.convert("RGB"))
    s = [ImageStat.Stat(c, mask) for c in d.split()]
    return max(c.extrema[0][1] for c in s), max(c.mean[0] for c in s)


def _place(shot, part, scale):
    """Where `part` is in `shot`, looking on whole logical pixels: (differences, (x, y)), the best."""
    best = None
    for y in range(shot.height // scale - part.height + 1):
        for x in range(shot.width // scale - part.width + 1):
            box = (x * scale, y * scale, (x + part.width) * scale, (y + part.height) * scale)
            d = _differ(shot.crop(box), part, scale)
            if best is None or d < best[0]:
                best = d, (x, y)
    return best


def filters(run):
    """Whether this Qt draws SVG filters, so spin buttons at full width."""
    return (run[0], run[2]) >= (6, 7)


def check(folder, scale, wanted, parts=()):
    """`wanted`: {name: (size, places) -> (picture, largest, mean allowed)}, `places` being the shot's
    in places.json, or else the run: (Qt's major version, scale, minor version). `parts`: (name,
    picture, place or None, largest allowed), a piece that must be found in that shot; or a function
    of the run giving them."""
    folder, bad = Path(folder), 0
    places = json.loads((folder / "places.json").read_text())
    if callable(parts):
        parts = parts(places["run"])

    def report(name, got, largest, mean=255.0, note=""):
        ok = got[0] <= largest and got[1] <= mean
        print(f"{'ok  ' if ok else 'FAIL'} {name}: off by {got[0]} at most, {got[1]:.2f} on average{note}")
        return not ok
    shots = {p.stem: Image.open(p).convert("RGB") for p in folder.glob("*.png") if p.stem != "gallery"}
    tested = set(wanted) | {p[0] for p in parts}
    for name in sorted(set(shots) ^ tested):
        print(f"FAIL {name}: {'not compared' if name in shots else 'no picture'}")
        bad += 1
    for name, make in wanted.items():
        if name in shots:
            shot = shots[name]
            want, largest, mean = make((shot.width // scale, shot.height // scale), places.get(name, places["run"]))
            bad += report(name, _differ(shot, want, scale), largest, mean)
    for name, part, at, largest in parts:
        if name in shots:
            got, where = _place(shots[name], part, scale)
            bad += report(name, got, largest, note=f", at {where}")
            if at and at != where:
                print(f"FAIL {name}: found at {where}, not {at}")
                bad += 1
    sys.exit(1 if bad else 0)
