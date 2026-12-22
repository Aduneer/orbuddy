"""December: a Santa hat for the orb (`hat`), and snow in the app (`snow`, snow.js).

hat(r) draws it for an orb of radius r: an RGBA image and where its corner sits from the
orb's centre. The desktop pet lays it over the orb, the pages get the same one as /hat.png.
    python xmas.py out.png
"""
import io
import math
import random
from datetime import date
from functools import lru_cache

X0, Y0, X1, Y1 = -1.16, -1.64, 1.36, -0.40      # what the picture covers, in orb radii from its centre


def season(today=None):
    """From the 1st of December to the 6th of January; the rest of the year neither shows, whatever the switches say."""
    t = today or date.today()
    return t.month == 12 or t.month == 1 and t.day <= 6


def _curve(*p, n=40):
    """Points on a cubic Bezier."""
    (a, b, c, d) = p
    return [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
            for t in (k / n for k in range(n + 1))]


@lru_cache(maxsize=8)
def hat(r):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    k = 4 if r < 200 else 2                      # drawn larger, then scaled down: smooth edges
    s, w, h = r * k, math.ceil((X1 - X0) * r), math.ceil((Y1 - Y0) * r)
    size = (w * k, h * k)
    at = lambda x, y: ((x - X0) * s, (y - Y0) * s)
    line = lambda pts: [at(*p) for p in pts]

    # The cloth: up from the brim, over, and down to the pompom.
    left = _curve((-0.74, -0.70), (-0.66, -1.20), (-0.30, -1.62), (0.18, -1.56))
    over = _curve((0.18, -1.56), (0.62, -1.52), (0.96, -1.30), (1.12, -0.98))
    under = _curve((1.12, -0.98), (0.92, -1.12), (0.78, -1.14), (0.62, -1.10))
    right = _curve((0.62, -1.10), (0.70, -0.98), (0.72, -0.88), (0.70, -0.74))
    cloth = Image.new("L", size, 0)
    ImageDraw.Draw(cloth).polygon(line(left + over + under + right), fill=255)
    red = Image.new("RGB", size, (206, 32, 44))
    shade, shine = Image.new("L", size, 0), Image.new("L", size, 0)
    d = ImageDraw.Draw(shade)
    d.line(line(right + _curve((0.62, -1.10), (0.44, -1.06), (0.30, -1.12), (0.20, -1.26))), fill=210, width=round(0.13 * s))
    d.line(line(under), fill=170, width=round(0.12 * s))
    d.line(line(_curve((-0.70, -0.74), (-0.30, -0.98), (0.30, -1.00), (0.70, -0.78))), fill=150, width=round(0.16 * s))
    ImageDraw.Draw(shine).line(line(_curve((-0.46, -1.02), (-0.36, -1.28), (-0.12, -1.42), (0.16, -1.42))), fill=150, width=round(0.12 * s))
    red.paste((112, 8, 24), mask=shade.filter(ImageFilter.GaussianBlur(0.06 * s)))
    red.paste((255, 104, 104), mask=shine.filter(ImageFilter.GaussianBlur(0.07 * s)))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(red, mask=cloth)

    # The fur: a row of soft balls along the brim, and one big one at the tip.
    rnd = random.Random(4)
    fur = Image.new("L", size, 0)
    f = ImageDraw.Draw(fur)
    def ball(x, y, q):
        f.ellipse([*at(x - q, y - q), *at(x + q, y + q)], fill=255)
    brim = _curve((-0.80, -0.62), (-0.44, -0.90), (0.40, -0.92), (0.78, -0.66), n=26)
    for x, y in brim:
        ball(x, y, 0.125)
        a = rnd.random() * 6.28
        ball(x + 0.045 * math.cos(a), y + 0.045 * math.sin(a), 0.10)
    for i in range(16):
        ball(1.13 + 0.05 * math.cos(i * 0.393), -0.90 + 0.05 * math.sin(i * 0.393), 0.115 + 0.018 * (i % 2))
    white = Image.new("RGB", size, (244, 246, 252))
    low = ImageChops.offset(fur, 0, -round(0.075 * s)).filter(ImageFilter.GaussianBlur(0.045 * s))       # darker underneath
    white.paste((172, 178, 206), mask=ImageChops.invert(low))
    out.paste(white, mask=fur)
    return out.resize((w, h), Image.LANCZOS), (X0 * r, Y0 * r)


def png(r=150):
    b = io.BytesIO()
    hat(r)[0].save(b, "PNG")
    return b.getvalue()


if __name__ == "__main__":
    import sys
    open(sys.argv[1], "wb").write(png())
