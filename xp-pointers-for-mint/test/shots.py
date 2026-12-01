"""Check XP's pointer shadow against screenshots of a real Windows XP.

usage: shots.py [USER32] SCREENSHOT...   (USER32 defaults to build/user32.path's file)

The shadow is the one thing not in user32.dll, so its rule (compare.py's reference) was
measured on real XP screenshots: the arrow over white and over black, the hand over white,
taken unscaled (a VM shown 1:1). This finds the arrow or hand in each screenshot by its exact
pixels and checks every shadow pixel over a plain background, white (255 − opacity) or black
(unchanged): XP blends its black shadow exactly so. Pixels over anything else are skipped.
Screenshots of XP are Microsoft's artwork: keep them out of the repository.
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import load, reference  # noqa: E402

FINDABLE = {100: "arrow", 114: "hand"}


def find(img, ref):
    px = img.load()
    opaque = [(k, v[1:]) for k, v in ref.items() if v[0] == 255]
    (x0, y0), c0 = opaque[0]
    for y in range(img.height):
        for x in range(img.width):
            if px[x, y] == c0:
                ox, oy = x - x0, y - y0
                if all(0 <= ox + dx < img.width and 0 <= oy + dy < img.height
                       and px[ox + dx, oy + dy] == c for (dx, dy), c in opaque):
                    return ox, oy
    return None


def main(argv):
    if argv and argv[0].lower().endswith(".dll"):
        user32, shots = argv[0], argv[1:]
    else:
        user32, shots = (Path(__file__).resolve().parents[1] / "build/user32.path").read_text().strip(), argv
    curs = load(user32)
    failed = 0
    for shot in shots:
        img = Image.open(shot).convert("RGB")
        px = img.load()
        for gid, what in FINDABLE.items():
            ref = reference(curs[gid])
            at = find(img, ref)
            if at is None:
                continue
            ox, oy = at
            checked = wrong = 0
            for (dx, dy), (a, *_) in ref.items():
                if a == 255:
                    continue
                v = px[ox + dx, oy + dy]
                if v[0] != v[1] or v[1] != v[2]:
                    continue
                # a plain white background darkened by at most the shadow's 81, or plain black
                want = 255 - a if v[0] >= 255 - 81 else 0 if v[0] <= 81 else None
                if want is None:
                    continue
                checked += 1
                wrong += v[0] != want
            print(f"{Path(shot).name}: the {what} at {at}: {checked} shadow pixels, {wrong} wrong")
            failed += wrong or not checked
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
