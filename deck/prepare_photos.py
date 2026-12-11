"""Crop, grade and darken the credited photos for the SANGAM deck; the grade is baked into the JPEG (no CSS filters)."""
from pathlib import Path
from PIL import Image, ImageEnhance
HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "assets" / "raw", HERE / "assets"

def crop_to(im, w, h, fx=0.5, fy=0.5):
    r = w / h
    if im.width / im.height > r:
        nw = int(im.height * r); x = int((im.width - nw) * fx); im = im.crop((x, 0, x + nw, im.height))
    else:
        nh = int(im.width / r); y = int((im.height - nh) * fy); im = im.crop((0, y, im.width, y + nh))
    return im.resize((w, h), Image.LANCZOS)

def grade(im, bright=0.62, sat=0.85, ramp=None, ramp_max=0.92, ground=(13, 14, 16)):
    im = ImageEnhance.Color(im).enhance(sat); im = ImageEnhance.Brightness(im).enhance(bright)
    if ramp:
        W, H = im.size; mask = Image.new("L", (W, H)); px = mask.load()
        for x in range(W):
            for y in range(0, H, 1):
                pass
        # build a 1-D ramp then stretch (fast)
        if ramp in ("left", "right"):
            line = Image.new("L", (W, 1)); lp = line.load()
            for x in range(W):
                t = x / (W - 1); t = 1 - t if ramp == "left" else t
                lp[x, 0] = int(255 * ramp_max * max(0.0, min(1.0, (t - 0.25) / 0.75)) ** 1.3)
            mask = line.resize((W, H))
        else:  # bottom
            line = Image.new("L", (1, H)); lp = line.load()
            for y in range(H):
                t = y / (H - 1)
                lp[0, y] = int(255 * ramp_max * max(0.0, min(1.0, (t - 0.35) / 0.65)) ** 1.2)
            mask = line.resize((W, H))
        im = Image.composite(Image.new("RGB", (W, H), ground), im, mask)
    return im

jobs = [
    ("cover", "nehru.jpg", (1920, 1080), 0.5, 0.55, dict(bright=0.62, sat=0.85, ramp="left", ramp_max=0.94)),
    ("street", "lamington_cd.jpg", (860, 1080), 0.62, 0.5, dict(bright=0.7, sat=0.85, ramp="bottom", ramp_max=0.8)),
    ("lab", "complab2.jpg", (900, 1080), 0.5, 0.5, dict(bright=0.85, sat=0.9)),
    ("rack", "wmservers.jpg", (1920, 1080), 0.5, 0.5, dict(bright=0.55, sat=0.9, ramp="left", ramp_max=0.95)),
]
for name, raw, (w, h), fx, fy, g in jobs:
    im = Image.open(RAW / raw).convert("RGB")
    im = grade(crop_to(im, w, h, fx, fy), **g)
    im.save(OUT / f"{name}.jpg", quality=82, optimize=True, progressive=True)
    print(name, im.size, round((OUT / f"{name}.jpg").stat().st_size / 1024), "KB")
