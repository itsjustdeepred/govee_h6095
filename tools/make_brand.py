#!/usr/bin/env python3
"""Draw the integration icon and logo (PIL, 4x supersampled) into custom_components/govee_h6095/brand."""
import math, os
from PIL import Image, ImageDraw, ImageFont
OUT = os.path.join(os.path.dirname(__file__), "../custom_components/govee_h6095/brand")
SS = 4
TOP, BOT = (112, 72, 232), (22, 18, 92)       # violet -> deep indigo
ACCENT, DARK, LIGHT = (104, 66, 224), (33, 30, 46), (255, 255, 255)
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

def star(d, cx, cy, r, p=0.52, fill=LIGHT):
    """Four-point sparkle: superellipse |x|^p + |y|^p = r^p."""
    pts = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + r * math.copysign(abs(c) ** (2 / p), c), cy + r * math.copysign(abs(s) ** (2 / p), s)))
    d.polygon(pts, fill=fill)

def line(d, pts, w):
    d.line(pts, fill=LIGHT, width=w, joint="curve")
    for x, y in pts:
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=LIGHT)

def icon(size):
    n = size * SS
    img = Image.new("RGB", (n, n))
    px = img.load()
    for y in range(n):
        for x in range(n):
            t = (0.75 * y + 0.25 * x) / n
            px[x, y] = tuple(round(TOP[i] + (BOT[i] - TOP[i]) * t) for i in range(3))
    d = ImageDraw.Draw(img)
    k = n / 256
    w = round(15 * k)
    line(d, [(41 * k, 126 * k), (128 * k, 46 * k), (215 * k, 126 * k)], w)            # roof
    line(d, [(66 * k, 108 * k), (66 * k, 210 * k), (190 * k, 210 * k), (190 * k, 108 * k)], w)  # walls
    star(d, 124 * k, 152 * k, 44 * k)
    star(d, 164 * k, 116 * k, 15 * k)
    star(d, 96 * k, 190 * k, 10 * k)
    return img.resize((size, size), Image.LANCZOS)

def logo(h, dark):
    n = h * SS
    f = ImageFont.truetype(FONT, round(n * 0.86))
    a, b = "H6095", "Local"
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    wa, wb = tmp.textlength(a, font=f), tmp.textlength(b, font=f)
    gap = round(n * 0.22)
    W = n + gap + round(wa + wb) + round(n * 0.04)
    img = Image.new("RGBA", (W, n), (0, 0, 0, 0))
    img.paste(icon(h).resize((n, n), Image.LANCZOS), (0, 0))
    d = ImageDraw.Draw(img)
    y = round(n * 0.53)
    d.text((n + gap, y), a, font=f, fill=(150, 120, 255) if dark else ACCENT, anchor="lm")
    d.text((n + gap + wa, y), b, font=f, fill=LIGHT if dark else DARK, anchor="lm")
    return img.resize((W // SS, h), Image.LANCZOS)

os.makedirs(OUT, exist_ok=True)
for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
    im = icon(size); im.save(os.path.join(OUT, name)); im.save(os.path.join(OUT, "dark_" + name))
for name, h in (("logo.png", 256), ("logo@2x.png", 512)):
    logo(h, False).save(os.path.join(OUT, name)); logo(h, True).save(os.path.join(OUT, "dark_" + name))
print(sorted(os.listdir(OUT)))
