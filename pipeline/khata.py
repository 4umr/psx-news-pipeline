"""'Hisaab Kitaab' reel: a shopkeeper's register filled in by pen in one continuous shot, under an Urdu voiceover (1080x1920, 30 fps).
Everything is written stroke by stroke on one long ruled page; the camera follows the pen. No scenes, templates or stock footage.
Episode 1: what is P/E? Times are seconds of the voice track (reels/pe-ratio.json, voice Algieba at 1.1x).
Run: python -m pipeline.khata voice.wav out.mp4  |  one frame: python -m pipeline.khata --still 12.5 out.png"""
from __future__ import annotations

import math
import subprocess
import sys
import wave
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .common import ROOT

W, H, FPS, S = 1080, 1920, 30, 1.25                    # S = world pixels for one screen pixel
PW, PH = 1080, 5900                                    # the page, in screen pixels
TOTAL = 49.0
BLUE, RED, GREEN, YELLOW = (24, 44, 128), (190, 34, 38), (20, 104, 58), (255, 226, 70)
FD = ROOT / "assets" / "fonts"
rng = np.random.default_rng(7)


@lru_cache(None)
def fnt(kind, size):
    if kind == "ur":
        f = ImageFont.truetype(str(FD / "NotoNastaliqUrdu.ttf"), int(size * S), layout_engine=ImageFont.Layout.RAQM)
        f.set_variation_by_axes([600])
        return f
    return ImageFont.truetype(str(FD / {"pen": "Kalam-Bold.ttf", "ui": "Inter-SemiBold.otf", "uib": "Inter-Bold.otf"}[kind]), int(size * S))


def noise(h, w, cell, seed):
    r = np.random.default_rng(seed)
    a = (r.random((max(2, h // cell + 2), max(2, w // cell + 2))) * 255).astype("uint8")
    return np.asarray(Image.fromarray(a).resize((w, h), Image.BICUBIC), "float32") / 255


# ---------------------------------------------------------------- the empty page
def page():
    w, h = int(PW * S), int(PH * S)
    base = np.ones((h, w, 3), "float32") * np.array([243, 236, 216], "float32")
    n = (noise(h, w, 260, 1) - .5) * 13 + (noise(h, w, 40, 2) - .5) * 6 + (noise(h, w, 4, 3) - .5) * 7
    n += np.random.default_rng(4).normal(0, 2.1, (h, w)).astype("float32")
    base += n[..., None]
    line = np.array([128, 160, 190], "float32")
    wob = (noise(h, w, 500, 5) - .5)
    for y in range(int(150 * S), h, int(110 * S)):     # printed rules, ink slightly uneven
        for k, a in ((0, .55), (1, .42), (2, .16)):
            aa = (a * (.75 + .5 * (wob[min(y + k, h - 1)] + .5)))[:, None]
            base[min(y + k, h - 1)] = base[min(y + k, h - 1)] * (1 - aa) + line * aa
    for x in (int(1000 * S), int(1010 * S)):           # the double red margin
        for k in range(3):
            base[:, x + k] = base[:, x + k] * .55 + np.array([206, 96, 96], "float32") * .45
    sh = np.clip(np.arange(w) / (90 * S), 0, 1)        # the page curls into the binding on the left
    base *= (.60 + .40 * sh ** .6)[None, :, None]
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
    # a tea ring: every register has one
    ring = Image.new("L", im.size, 0); d = ImageDraw.Draw(ring)
    cx, cy, r = int(205 * S), int(2080 * S), int(118 * S)
    for i in range(9):
        rr = r + rng.normal(0, 2.6) * S; ox, oy = rng.normal(0, 2, 2) * S
        d.arc([cx - rr + ox, cy - rr + oy, cx + rr + ox, cy + rr + oy], int(rng.integers(0, 360)), int(rng.integers(380, 640)), fill=int(rng.integers(40, 95)), width=int(rng.integers(2, 7)))
    ring = ring.filter(ImageFilter.GaussianBlur(1.6))
    im = Image.composite(ImageChops.multiply(im, Image.new("RGB", im.size, (205, 160, 104))), im, ring)
    lb = label(); lb = lb.resize((int(lb.width * S), int(lb.height * S)), Image.LANCZOS)
    for x, y in ((60, 185), (225, 4930)):
        im.paste(lb, (int(x * S), int(y * S)), lb)
    return im


# ---------------------------------------------------------------- things written on it
class Item:
    """mask (full ink), box position in world pixels, and how the pen moves over it between t0 and t1."""
    def __init__(self, mask, x, y, t0, t1, ink, path, rtl=None, order=None, mark=False):
        self.m, self.x, self.y, self.t0, self.t1, self.ink, self.path, self.rtl, self.order, self.mark = mask, int(x), int(y), t0, t1, ink, path, rtl, order, mark


ITEMS: list[Item] = []


def _ink(mask, seed, mark=False):
    a = np.asarray(mask, "float32") / 255
    h, w = a.shape
    n = noise(h, w, 14, seed) * .5 + noise(h, w, 3, seed + 1) * .5
    a = np.clip(a * ((.86 + .2 * n) if mark else (.70 + .42 * n)), 0, 1)
    return a


def write(s, x, y, size, t0, t1, ink=BLUE, kind="ur", anchor="r", rot=0.0):
    """Text whose ink is centred on y; x is its right edge ('r'), left edge ('l') or centre ('c')."""
    f = fnt(kind, size)
    kw = {"direction": "rtl", "language": "ur"} if kind == "ur" else {}
    b = f.getbbox(s, **kw); p = int(14 * S)
    im = Image.new("L", (b[2] - b[0] + 2 * p, b[3] - b[1] + 2 * p), 0)
    ImageDraw.Draw(im).text((p - b[0], p - b[1]), s, font=f, fill=255, **kw)
    seed = len(ITEMS) * 10 + 11
    # a hand is never exact: bend the line a little
    a = np.asarray(im); hh, ww = a.shape; ph = seed % 7
    sh = (np.sin(np.arange(ww) / (92 * S) + ph) * 2.6 * S).astype(int)
    a = np.stack([np.roll(a[:, i], sh[i]) for i in range(ww)], 1)
    im = Image.fromarray(a).rotate(rot + (seed * 37 % 11 - 5) * .12, Image.BICUBIC, expand=True)
    ww, hh = im.size
    x0 = x * S - (ww - p if anchor == "r" else p if anchor == "l" else ww / 2); y0 = y * S - hh / 2
    rtl = kind == "ur"
    pts = []                                           # the pen rides on the ink it uncovers
    arr = np.asarray(im)
    for i in range(41):
        q = i / 40; cx = int((1 - q if rtl else q) * (ww - 1)); col = np.nonzero(arr[:, max(0, cx - 6):cx + 7].max(1) > 90)[0]
        yy = (col[0] if i % 2 else col[-1]) if len(col) else hh * .55
        pts.append((x0 + cx, y0 + yy))
    ITEMS.append(Item(_ink(im, seed), x0, y0, t0, t1, ink, pts, rtl=rtl))
    return ww / S


def draw(points, width, t0, t1, ink=BLUE, wob=1.6, mark=False, closed=False):
    """A line drawn by hand through the points (screen pixels)."""
    P = np.array(points, "float32"); seg = np.hypot(*np.diff(P, axis=0).T); L = np.concatenate([[0], np.cumsum(seg)]); n = max(8, int(L[-1] / 5))
    u = np.linspace(0, L[-1], n); q = np.stack([np.interp(u, L, P[:, 0]), np.interp(u, L, P[:, 1])], 1)
    r = np.random.default_rng(len(ITEMS) * 13 + 5); k = max(3, n // 12)
    w = np.stack([np.interp(np.arange(n), np.linspace(0, n, k), r.normal(0, wob, k)) for _ in (0, 1)], 1); q = (q + w) * S
    pad = int((width + 8) * S); x0, y0 = q.min(0) - pad; x1, y1 = q.max(0) + pad
    im = Image.new("L", (int(x1 - x0), int(y1 - y0)), 0); order = np.full((im.height, im.width), 2.0, "float32")
    d = ImageDraw.Draw(im); oi = Image.fromarray(order); od = ImageDraw.Draw(oi)
    for i in range(n - 1, 0, -1):
        a, b = q[i - 1] - (x0, y0), q[i] - (x0, y0); rad = width * S / 2 * (1 if mark else .82 + .3 * math.sin(i / 9 + len(ITEMS)) ** 2)
        d.line([*a, *b], fill=255, width=max(1, int(rad * 2))); d.ellipse([b[0] - rad, b[1] - rad, b[0] + rad, b[1] + rad], fill=255)
        od.line([*a, *b], fill=i / n, width=int(rad * 2 + 4)); od.ellipse([b[0] - rad - 2, b[1] - rad - 2, b[0] + rad + 2, b[1] + rad + 2], fill=i / n)
    im = im.filter(ImageFilter.GaussianBlur(.7))
    ITEMS.append(Item(_ink(im, len(ITEMS) * 10 + 11, mark), x0, y0, t0, t1, ink, [tuple(v) for v in q], order=np.asarray(oi), mark=mark))


def circle(cx, cy, rx, ry, t0, t1, ink=RED, width=7):
    a = np.linspace(-2.2, -2.2 + 2 * math.pi * 1.09, 60); g = np.linspace(.96, 1.06, 60)
    draw([(cx + rx * g[i] * math.cos(v), cy + ry * g[i] * math.sin(v)) for i, v in enumerate(a)], width, t0, t1, ink, 3)


def tally(x, y, n, t0, t1, ink, h=64, gap=17):
    """Tally marks in fives, right to left: how a shopkeeper counts."""
    dt = (t1 - t0) / n
    for i in range(n):
        g, k = divmod(i, 5); xx = x - g * (gap * 5 + 22); a = t0 + i * dt
        if k < 4:
            draw([(xx - k * gap, y - h / 2), (xx - k * gap - 4, y + h / 2)], 6, a, a + dt * .8, ink, 1)
        else:
            draw([(xx + 13, y + h * .30), (xx - 3 * gap - 15, y - h * .30)], 6, a, a + dt * .8, ink, 1)


def script():
    # 1 the question
    write("سستا کون سا؟", 960, 420, 92, -.9, .35, RED)
    write("50", 850, 640, 150, .35, .75, kind="pen", anchor="c"); write("روپے", 850, 770, 50, .78, 1.15, anchor="c")
    write("500", 330, 640, 150, 1.95, 2.55, kind="pen", anchor="c"); write("روپے", 330, 770, 50, 2.6, 2.95, anchor="c")
    draw([(590, 560), (585, 830)], 6, 1.45, 1.75)
    # 2 the shop
    write("ایک دکان", 960, 1010, 84, 4.6, 5.5)
    for i, p in enumerate(([(150, 1500), (150, 1210), (520, 1210), (520, 1500)], [(110, 1210), (155, 1110), (515, 1110), (560, 1210), (110, 1210)],
                           [(225, 1112), (205, 1208)], [(300, 1112), (293, 1208)], [(375, 1112), (380, 1208)], [(448, 1112), (468, 1208)],
                           [(110, 1210), (147, 1248), (185, 1212), (222, 1248), (260, 1212), (297, 1248), (335, 1212), (372, 1248), (410, 1212), (447, 1248), (485, 1212), (522, 1248), (560, 1212)],
                           [(390, 1500), (390, 1310), (475, 1310), (475, 1500)], [(195, 1310), (340, 1310), (340, 1405), (195, 1405), (195, 1310)], [(90, 1502), (590, 1500)])):
        draw(p, 6, 5.6 + .2 * i, 5.78 + .2 * i)
    write("قیمت", 960, 1240, 58, 7.75, 8.3); write("10", 800, 1245, 100, 8.45, 8.75, kind="pen", anchor="r"); write("لاکھ", 670, 1240, 56, 8.8, 9.2, anchor="r")
    write("سال کی کمائی", 960, 1395, 50, 9.85, 10.45); write("2", 755, 1530, 100, 10.5, 10.75, GREEN, "pen"); write("لاکھ", 675, 1525, 56, 10.8, 11.2, GREEN)
    tally(900, 1700, 5, 11.9, 12.9, GREEN, 96, 27); write("5", 690, 1705, 120, 12.95, 13.2, GREEN, "pen"); write("سال میں پیسہ واپس", 585, 1705, 52, 13.25, 14.3, GREEN)
    # 3 the name
    write("شیئر کا بھی یہی حساب", 960, 1930, 62, 15.0, 16.4)
    write("P/E", 560, 2150, 230, 17.35, 18.4, RED, "pen", "c"); draw([(380, 2262), (560, 2254), (750, 2262)], 8, 18.45, 18.75, RED)
    write("قیمت", 880, 2395, 60, 18.8, 19.0); write("÷", 705, 2395, 96, 19.02, 19.12, kind="pen", anchor="c"); write("سال کی کمائی", 640, 2395, 60, 19.15, 19.5)
    # 4 the two shares
    draw([(590, 2560), (584, 3290)], 6, 19.55, 19.8)
    write("50", 940, 2640, 116, 19.9, 20.3, kind="pen"); write("والا", 775, 2640, 58, 20.35, 20.75)
    write("کمائی", 950, 2800, 48, 21.3, 21.7); write("2", 800, 2805, 92, 21.85, 22.05, kind="pen"); write("روپے", 725, 2800, 48, 22.1, 22.4)
    dt = 1.75 / 25
    for i in range(25):                                # 25 years: two rows of tallies
        g, k = divmod(i, 5); row, c = divmod(g, 3); xx = 930 - c * 108; y = 2930 + row * 90; a = 22.7 + i * dt
        draw([(xx - k * 17, y - 32), (xx - k * 17 - 3, y + 32)] if k < 4 else [(xx + 13, y + 19), (xx - 66, y - 19)], 6, a, a + dt * .85, RED, 1)
    write("25", 945, 3165, 130, 24.5, 24.85, RED, "pen"); write("سال", 765, 3165, 62, 24.88, 25.15, RED)
    write("500", 500, 2640, 116, 25.9, 26.3, kind="pen"); write("والا", 275, 2640, 58, 26.35, 26.65)
    write("کمائی", 520, 2800, 48, 26.75, 27.1); write("100", 385, 2805, 92, 27.3, 27.75, kind="pen"); write("روپے", 215, 2800, 48, 27.8, 28.15)
    tally(480, 2930, 5, 28.35, 28.85, GREEN); write("5", 440, 3165, 130, 28.95, 29.15, GREEN, "pen"); write("سال", 345, 3165, 62, 29.2, 29.45, GREEN)
    circle(325, 2900, 256, 382, 30.95, 31.75, GREEN, 9); write("یہ سستا ہے", 345, 3385, 66, 31.8, 32.6, GREEN, anchor="c")
    # 5 the catch
    write("مگر یاد رکھیں", 960, 3640, 78, 33.2, 34.1, RED)
    write("کم", 960, 3800, 66, 34.2, 34.6); write("P/E", 850, 3805, 92, 34.95, 35.35, kind="pen"); write("ہمیشہ اچھا سودا نہیں", 665, 3800, 62, 35.45, 36.95)
    draw([(655, 3862), (430, 3856), (150, 3864)], 7, 37.0, 37.4, RED)
    # this year's profit, and next year's that may not come
    draw([(190, 4215), (900, 4210)], 6, 37.45, 37.7)
    draw([(640, 4210), (640, 3960), (800, 3960), (800, 4210)], 7, 37.75, 38.2, GREEN); write("اس سال", 720, 4280, 46, 38.22, 38.42, GREEN, anchor="c")
    draw([(290, 4210), (290, 4135), (450, 4135), (450, 4210)], 7, 38.45, 38.75, RED); write("اگلے سال", 370, 4280, 46, 38.78, 39.1, RED, anchor="c"); write("?", 372, 4050, 120, 39.3, 39.7, RED, "pen", "c")
    write("ایک سوال:", 960, 4470, 72, 41.6, 42.6, RED)
    write("کیا یہ کمائی اگلے سال", 960, 4620, 74, 43.0, 44.6); write("بھی آئے گی؟", 960, 4760, 74, 44.7, 45.6)
    draw([(170, 4640), (965, 4634)], 60, 46.35, 46.7, YELLOW, 2, True); draw([(480, 4782), (965, 4776)], 60, 46.75, 47.0, YELLOW, 2, True)

script()
ORDER = sorted(ITEMS, key=lambda i: i.t0)
CAM = [(0, 800), (4.0, 800), (5.2, 1230), (11.3, 1290), (12.3, 1530), (14.4, 1560), (15.4, 2010), (18.3, 2130), (19.6, 2620), (22.4, 2760), (24.3, 2900), (25.9, 2800), (28.5, 2900), (32.4, 2960),
       (33.6, 3620), (37.0, 3800), (38.2, 4030), (40.6, 4060), (42.0, 4560), (49, 4600)]
CAPS = [(0, 3.2, "50 wala share sasta hai, ya 500 wala?"), (3.3, 7.2, "Pehle ek dukaan ka hisaab karte hain"), (7.4, 9.3, "Dukaan ki qeemat: 10 lakh"), (9.4, 11.7, "Saal ki kamai: 2 lakh"),
        (11.75, 14.6, "Yaani 5 saal mein paisa wapas"), (14.9, 16.6, "Share mein bhi yehi hisaab hai"), (16.7, 19.2, "Isi ko P/E ratio kehte hain"), (19.6, 22.6, "50 wala share: saal ke sirf 2 rupay"),
        (22.7, 25.8, "Paisa wapas aane mein 25 saal"), (26.0, 28.3, "500 wala: saal ke 100 rupay"), (28.35, 30.0, "To sirf 5 saal"), (30.2, 32.2, "Sasta nikla: 500 wala"),
        (33.2, 34.1, "Ek baat yaad rakhein"), (34.15, 37.1, "Kam P/E hamesha acha sauda nahi"), (37.2, 40.2, "Ho sakta hai agle saal itna munafa na ho"), (40.5, 43.7, "Khareedne se pehle ek sawal poochein:"),
        (43.75, 47.2, "Kya yeh kamai agle saal bhi aayegi?")]


def smooth(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)


def cam(t):
    for (a, ya), (b, yb) in zip(CAM, CAM[1:]):
        if a <= t < b:
            return ya + (yb - ya) * smooth((t - a) / (b - a))
    return CAM[-1][1]


def progress(it, t):
    return min(1, max(0, (t - it.t0) / max(.01, it.t1 - it.t0)))


def stamp(world, it, p):
    """Ink soaks into the paper: multiply, never paint over."""
    a = it.m
    if p < 1:
        h, w = a.shape
        if it.order is not None:
            a = a * (it.order <= p)
        else:
            g = np.linspace(1, 0, w) if it.rtl else np.linspace(0, 1, w)
            a = a * np.clip((p * 1.04 - g) * w / (7 * S), 0, 1)[None, :]
    h, w = a.shape; y, x = it.y, it.x; X0, Y0 = max(0, x), max(0, y); X1, Y1 = min(world.shape[1], x + w), min(world.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    q = world[Y0:Y1, X0:X1]; m = a[Y0 - y:Y1 - y, X0 - x:X1 - x, None].astype("float32")
    c = np.array(it.ink, "float32") / 255
    world[Y0:Y1, X0:X1] = q * (1 - m) + q * m * (c if it.mark else c * 1.05) if it.mark else q * (1 - m * .93) + np.array(it.ink, "float32") * (.78 + .22 * q / 255) * m * .93


@lru_cache(None)
def pen_sprite(marker=False):
    """The four-colour ballpoint every shop has (it writes blue, red and green), or a yellow highlighter. Tip at (100, 100)."""
    n = 1100; a = np.zeros((240, n, 4), "float32")

    def tube(x0, x1, r0, r1, col, gloss=.5):
        for x in range(x0, x1):
            q = r0 + (r1 - r0) * (x - x0) / max(1, x1 - x0); ys = np.arange(int(120 - q), int(120 + q) + 1); v = (ys - 120) / max(q, 1)
            sh = .55 + .5 * np.sqrt(np.clip(1 - (v + .25) ** 2, 0, 1)) + gloss * np.exp(-((v + .42) / .13) ** 2)
            a[ys, x, :3] = np.clip(np.array(col)[None] * sh[:, None], 0, 255); a[ys, x, 3] = 255
    if marker:
        tube(4, 40, 13, 16, (226, 206, 40), .1); tube(40, 110, 22, 40, (46, 48, 50), .3); tube(110, 760, 43, 43, (250, 222, 52), .35); tube(300, 560, 43.5, 43.5, (46, 48, 50), .25); tube(760, 780, 40, 30, (46, 48, 50), .2)
    else:
        tube(4, 26, 2, 5, (176, 170, 150), .4); tube(26, 104, 8, 26, (188, 186, 180), .6); tube(104, 640, 29, 29, (244, 244, 240), .12)
        tube(640, 652, 30, 30, (188, 186, 180), .6); tube(652, 1000, 30, 29, (52, 104, 190), .45); tube(1000, 1024, 24, 16, (188, 186, 180), .5)
        for c, y in (((190, 34, 38), 97), ((20, 120, 66), 112), ((30, 30, 34), 127)):
            a[y:y + 9, 850:960, :3] = c
    big = Image.new("RGBA", (2400, 2400), (0, 0, 0, 0)); big.paste(Image.fromarray(a.astype("uint8")), (1200 - 4, 1080))
    return big.rotate(-52, Image.BICUBIC, center=(1200, 1200)).crop((1100, 1100, 2100, 2300))


def pen_at(t):
    """Tip in world pixels, lift 0..1 and which tool; between strokes the pen travels lifted."""
    prev, nxt = None, None
    for it in ORDER:
        if it.t0 <= t <= it.t1:
            p = progress(it, t) * (len(it.path) - 1); i = int(p); j = min(i + 1, len(it.path) - 1); f = p - i
            return (it.path[i][0] * (1 - f) + it.path[j][0] * f, it.path[i][1] * (1 - f) + it.path[j][1] * f, 0.0, it.mark)
        if it.t1 < t and (prev is None or it.t1 >= prev.t1):
            prev = it
        if it.t0 > t and nxt is None:
            nxt = it
    rest = lambda tt: (930 * S, (cam(tt) + 330) * S)
    if prev is None:
        return (*nxt.path[0], .3, nxt.mark)
    a = prev.path[-1]
    if nxt is None:
        k = smooth((t - prev.t1) / .7); r = (1300 * S, (cam(t) + 900) * S); return (a[0] + (r[0] - a[0]) * k, a[1] + (r[1] - a[1]) * k, k, prev.mark)
    b, gap = nxt.path[0], nxt.t0 - prev.t1
    if prev.mark != nxt.mark:
        o = (1250 * S, (cam(t) + 760) * S); q = (t - prev.t1) / gap; c, k, m = (a, smooth(q * 2), prev.mark) if q < .5 else (b, smooth(2 - 2 * q), nxt.mark)
        return (c[0] + (o[0] - c[0]) * k, c[1] + (o[1] - c[1]) * k, min(1, k * 3), m)
    if gap > 1.3:                                      # a long pause: the hand moves off the writing and waits
        r = rest(t); k = smooth((t - prev.t1) / .5); q = smooth((t - (nxt.t0 - .45)) / .45)
        x, y = a[0] + (r[0] - a[0]) * k, a[1] + (r[1] - a[1]) * k; return (x + (b[0] - x) * q, y + (b[1] - y) * q, max(.0, min(1, 1.2 * min(k * 3, (1 - q) * 3))), nxt.mark)
    k = smooth((t - prev.t1) / max(gap, .01)); return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, math.sin(math.pi * k) * min(1, gap * 2.5), nxt.mark)


_C: dict = {}


def world_at(t):
    """The page with everything finished before t; each worker keeps its own copy and only moves forward."""
    if "base" not in _C:
        _C["base"] = np.asarray(page(), "float32"); _C["i"] = 0; _C["w"] = None
    done = [i for i in ORDER if i.t1 <= t]
    if _C["w"] is None or _C.get("t", 0) > t:
        _C["w"] = _C["base"].copy(); _C["seen"] = set()
    for it in done:
        if id(it) not in _C["seen"]:
            stamp(_C["w"], it, 1); _C["seen"].add(id(it))
    _C["t"] = t
    return _C["w"]


@lru_cache(None)
def light():
    y, x = np.mgrid[0:H, 0:W].astype("float32"); g = 1.03 - .13 * (x / W) * .6 - .10 * (y / H)
    r = np.hypot((x - W * .45) / W, (y - H * .42) / H); g -= .30 * np.clip(r - .42, 0, 1) ** 1.4
    return (g[..., None] * np.array([1.0, .985, .945], "float32"))


@lru_cache(None)
def label():
    """The paper sticker of a school register, with the brand on it."""
    im = Image.new("RGBA", (620, 190), (0, 0, 0, 0)); sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([22, 24, 602, 170], 10, fill=(30, 20, 10, 110)); im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(7)))
    d = ImageDraw.Draw(im); d.rounded_rectangle([14, 12, 594, 158], 10, fill=(252, 249, 238, 255)); d.rounded_rectangle([22, 20, 586, 150], 6, outline=(29, 92, 54, 255), width=3)
    lg = Image.open(ROOT / "assets" / "logo-mark.png").convert("RGB"); lg = lg.resize((int(lg.width * 84 / lg.height), 84), Image.LANCZOS); bg = Image.new("RGB", lg.size, (252, 249, 238)); im.paste(ImageChops.multiply(bg, lg), (44, 43))
    x = 44 + lg.width + 24; f = lambda k, s: ImageFont.truetype(str(FD / k), s)
    d.text((x, 44), "PAKISTAN INVESTORS", font=f("Inter-Bold.otf", 31), fill=(29, 92, 54, 255)); d.text((x, 86), "Hisaab Kitaab, page 1", font=f("Inter-Medium.otf", 27), fill=(90, 96, 90, 255))
    return im.rotate(1.1, Image.BICUBIC, expand=True)


@lru_cache(None)
def footer():
    f = ImageFont.truetype(str(FD / "Inter-Medium.otf"), 24); s = "@pakistaninvestor   For information only, not investment advice"; w = int(f.getlength(s)) + 36
    im = Image.new("RGBA", (w, 46), (244, 238, 220, 215)); ImageDraw.Draw(im).text((w / 2, 23), s, font=f, fill=(70, 62, 46, 255), anchor="mm")
    return im


@lru_cache(64)
def caption(s):
    f = ImageFont.truetype(str(FD / "Inter-SemiBold.otf"), 44); ws = s.split(); ln = [s]
    if f.getlength(s) > 860:
        ln = min(([" ".join(ws[:i]), " ".join(ws[i:])] for i in range(1, len(ws))), key=lambda q: max(f.getlength(x) for x in q))
    w = int(max(f.getlength(x) for x in ln)) + 70; h = 60 * len(ln) + 36
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rectangle([22, 26, w + 22, h + 26], fill=(20, 14, 6, 90)); im = im.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(im)
    d.rectangle([18, 16, w + 18, h + 16], fill=(255, 254, 249, 255))
    for i, x in enumerate(ln):
        d.text((18 + w / 2, 16 + 18 + 30 + 60 * i), x, font=f, fill=(24, 28, 26, 255), anchor="mm")
    return im


def frame(t: float) -> Image.Image:
    w = world_at(t); act = [i for i in ORDER if i.t0 < t < i.t1]
    cy = cam(t); z = 1.035 + .012 * math.sin(t * .37)     # the phone is held by a person
    dx, dy, rot = 3.2 * math.sin(t * 1.3) + 2 * math.sin(t * 2.9 + 1), 3.6 * math.sin(t * 1.1 + 2) + 1.7 * math.sin(t * 3.3), .22 * math.sin(t * .8) + .1 * math.sin(t * 2.1)
    y0 = int((cy - 1130) * S); y1 = int((cy + 1130) * S); y0c = max(0, y0); y1c = min(w.shape[0], y1)
    cut = w[y0c:y1c].copy()
    for it in act:
        it2 = Item(it.m, it.x, it.y - y0c, it.t0, it.t1, it.ink, it.path, it.rtl, it.order, it.mark); stamp(cut, it2, progress(it, t))
    im = Image.fromarray(np.clip(cut, 0, 255).astype("uint8"))
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot)); k = S / z; ox, oy = (W / 2 + dx) * S, (cy + dy) * S - y0c
    A = (c * k, -s * k, ox - (c * W / 2 - s * H * .42) * k, s * k, c * k, oy - (s * W / 2 + c * H * .42) * k)
    im = im.transform((W, H), Image.AFFINE, A, Image.BICUBIC, fillcolor=(74, 52, 34))
    # pen
    px, py, lift, mk = pen_at(t); u, v = px - ox, py - y0c - oy; sx = (c * u + s * v) / k + W / 2; sy = (-s * u + c * v) / k + H * .42
    sp = pen_sprite(mk); L = 34 * lift
    a = sp.split()[3].filter(ImageFilter.GaussianBlur(9 + 8 * lift)).point(lambda q: int(q * .34)); im.paste((38, 26, 14), (int(sx - 100 + 20 + L), int(sy - 100 + 16 + L)), a)
    im.paste(sp, (int(sx - 100), int(sy - 100 - L)), sp)
    im = Image.fromarray(np.clip(np.asarray(im, "float32") * light(), 0, 255).astype("uint8"))
    for a_, b_, txt in CAPS:
        if a_ <= t < b_:
            cp = caption(txt); im.paste(cp, (W // 2 - cp.width // 2, 1440 - cp.height // 2 + int(14 * (1 - smooth((t - a_) / .15)))), cp)
    ft = footer(); im.paste(ft, (W // 2 - ft.width // 2, 1532), ft)
    return im


def _raw(i):
    return frame(i / FPS).tobytes()


def _part(a):
    lo, hi, path = a
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "1", path], stdin=subprocess.PIPE)
    for i in range(lo, hi):
        p.stdin.write(_raw(i))
    p.stdin.close(); assert p.wait() == 0
    return path


def scratch(sr=44100):
    """The pen on paper: soft filtered noise only while it writes, louder when it moves faster."""
    n = int(TOTAL * sr); env = np.zeros(n, "float32")
    for it in ITEMS:
        a, b = int(max(0, it.t0) * sr), int(max(0, it.t1) * sr)
        if b - a < 50:
            continue
        tt = np.arange(b - a) / sr; hz = 9 if it.order is None else 3
        env[a:b] = np.maximum(env[a:b], (.55 + .45 * np.abs(np.sin(np.pi * hz * tt + it.x))) * np.minimum(1, np.minimum(tt, tt[::-1]) / .012) * (.5 if it.mark else 1))
    x = np.random.default_rng(3).normal(0, 1, n); f = np.fft.rfft(x); q = np.fft.rfftfreq(n, 1 / sr); f *= np.exp(-((np.log(np.maximum(q, 1)) - np.log(3300)) / .62) ** 2)
    x = np.fft.irfft(f, n); return x / np.abs(x).max() * env * .30


def render(voice: Path, out: Path):
    with wave.open(str(voice)) as w:
        sr = w.getframerate(); v = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).mean(1) / 32768
    x = scratch(sr); m = min(len(v), len(x)); x[:m] += v[:m]; x = np.clip(x, -.98, .98)
    wav = out.with_suffix(".mix.wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype("<i2").tobytes())
    n, k = int(TOTAL * FPS), 4; cuts = [n * i // k for i in range(k + 1)]
    with Pool(k) as p:
        parts = p.map(_part, [(cuts[i], cuts[i + 1], str(out.with_suffix(f".p{i}.mp4"))) for i in range(k)])
    lst = out.with_suffix(".txt"); lst.write_text("".join(f"file '{Path(q).resolve()}'\n" for q in parts))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)
    for q in [*parts, lst, wav]:
        Path(q).unlink()


if __name__ == "__main__":
    if sys.argv[1] == "--still":
        frame(float(sys.argv[2])).save(sys.argv[3])
    else:
        render(Path(sys.argv[1]), Path(sys.argv[2]))
