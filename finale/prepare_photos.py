"""Petrol duotone grade for the SANGAM finale deck photos (grade baked into the JPEG, no CSS filters)."""
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "deck" / "assets" / "raw"
OUT = HERE / "assets"
GROUND = (12, 31, 43)          # --river
MID = (52, 92, 108)
LIGHT = (214, 226, 226)


def crop_to(im, w, h, fx=0.5, fy=0.5):
    r = w / h
    if im.width / im.height > r:
        nw = int(im.height * r); x = int((im.width - nw) * fx); im = im.crop((x, 0, x + nw, im.height))
    else:
        nh = int(im.width / r); y = int((im.height - nh) * fy); im = im.crop((0, y, im.width, y + nh))
    return im.resize((w, h), Image.LANCZOS)


def ramp_mask(W, H, side, start, power, peak):
    if side in ("left", "right"):
        line = Image.new("L", (W, 1)); lp = line.load()
        for x in range(W):
            t = x / (W - 1); t = 1 - t if side == "left" else t
            lp[x, 0] = int(255 * peak * max(0.0, min(1.0, (t - start) / (1 - start))) ** power)
        return line.resize((W, H))
    line = Image.new("L", (1, H)); lp = line.load()
    for y in range(H):
        t = y / (H - 1); t = 1 - t if side == "top" else t
        lp[0, y] = int(255 * peak * max(0.0, min(1.0, (t - start) / (1 - start))) ** power)
    return line.resize((W, H))


def duotone(im, contrast=1.15, ramps=()):
    g = ImageOps.grayscale(im)
    g = ImageEnhance.Contrast(g).enhance(contrast)
    im = ImageOps.colorize(g, black=GROUND, mid=MID, white=LIGHT)
    for side, start, power, peak in ramps:
        m = ramp_mask(im.width, im.height, side, start, power, peak)
        im = Image.composite(Image.new("RGB", im.size, GROUND), im, m)
    return im


jobs = [
    # name, raw, size, fx, fy, contrast, ramps
    ("street", "lamington_cd.jpg", (1920, 1080), 0.55, 0.5, 1.2, [("left", 0.0, 0.75, 0.93), ("bottom", 0.25, 1.1, 0.85)]),
    ("lab", "complab2.jpg", (960, 1080), 0.5, 0.5, 1.1, [("bottom", 0.6, 1.5, 0.55)]),
    ("rack", "wmservers.jpg", (1920, 1080), 0.5, 0.5, 1.2, [("left", 0.0, 0.6, 0.9), ("top", 0.0, 1.0, 0.5)]),
    ("cover", "nehru.jpg", (1920, 1080), 0.5, 0.5, 1.15, [("left", 0.05, 0.9, 0.98), ("bottom", 0.4, 1.2, 0.85)]),
]
for name, raw, (w, h), fx, fy, c, ramps in jobs:
    im = Image.open(RAW / raw).convert("RGB")
    im = duotone(crop_to(im, w, h, fx, fy), c, ramps)
    im.save(OUT / f"{name}.jpg", quality=84, optimize=True, progressive=True)
    print(name, im.size, round((OUT / f"{name}.jpg").stat().st_size / 1024), "KB")
