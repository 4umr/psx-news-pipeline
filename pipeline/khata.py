"""'Hisaab Kitaab' reel: a shopkeeper's register filled in by pen in one continuous shot, under an Urdu voiceover (1080x1920, 30 fps).
Everything is written stroke by stroke on one long ruled page; the camera follows the pen. No scenes, templates or stock footage.
Episode 1: what is P/E? Times are seconds of the voice track (reels/pe-ratio.json, voice Algieba at 1.1x).
Page 2: dividends (reels/dividend.json, take ur2 at 1.12x). Page 3: khata_friends.py. The page is chosen with KHATA_PAGE.
Run: python -m pipeline.khata voice.wav out.mp4  |  one frame: python -m pipeline.khata --still 12.5 out.png"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import wave
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .common import ROOT

W, H, FPS, S = 1080, 1920, 30, 1.25                    # S = world pixels for one screen pixel
PW, PH, MX = 1080, 6750, 110                           # the page and the desk beside it, in screen pixels
EP = int(os.getenv("KHATA_PAGE", "1"))
TOTAL = 49.0
if EP == 2:
    PH, TOTAL = 8150, 47.5
if EP == 3:
    PH, TOTAL = 7900, 41.4
BLUE, RED, GREEN, YELLOW = (28, 48, 150), (214, 40, 44), (14, 122, 66), (255, 226, 70)
DEEP, CREAM, GOLD, CORAL, MINT, SUN = (16, 74, 46), (255, 252, 243), (240, 178, 42), (255, 178, 160), (164, 226, 186), (255, 218, 92)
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
    w, h = int((PW + 2 * MX) * S), int(PH * S); m, top = int(MX * S), int(40 * S)
    desk = np.ones((h, w, 3), "float32") * np.array(DEEP, "float32")
    desk += ((noise(h, w, 300, 21) - .5) * 14 + np.random.default_rng(9).normal(0, 3.2, (h, w)).astype("float32"))[..., None]
    im = Image.fromarray(np.clip(desk, 0, 255).astype("uint8"))
    pw, ph = int(PW * S), h - 2 * top
    base = np.ones((ph, pw, 3), "float32") * np.array([253, 250, 242], "float32")
    base += ((noise(ph, pw, 260, 1) - .5) * 5 + (noise(ph, pw, 4, 3) - .5) * 4 + np.random.default_rng(4).normal(0, 1.4, (ph, pw)).astype("float32"))[..., None]
    g = np.array([176, 206, 226], "float32"); st = int(54 * S)
    for y in range(st, ph, st):                        # squared paper, like a maths copy
        base[y:y + 2] = base[y:y + 2] * .62 + g * .38
    for x in range(st, pw, st):
        base[:, x:x + 2] = base[:, x:x + 2] * .62 + g * .38
    base *= (.90 + .10 * np.clip(np.arange(pw) / (110 * S), 0, 1) ** .7)[None, :, None]
    mask = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], int(26 * S), fill=255)
    sh = Image.new("L", im.size, 0); sh.paste(mask, (m + 10, top + 16)); im.paste((4, 26, 15), (0, 0), sh.filter(ImageFilter.GaussianBlur(20)).point(lambda q: int(q * .6)))
    im.paste(Image.fromarray(np.clip(base, 0, 255).astype("uint8")), (m, top), mask)
    d = ImageDraw.Draw(im)                             # gold wire binding
    for y in range(top + int(50 * S), h - top - int(30 * S), int(64 * S)):
        x = m + int(34 * S); d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(70, 78, 72))
        for k, c in ((9, (150, 106, 20)), (6, (240, 186, 60)), (2, (255, 236, 170))):
            d.arc([m - int(26 * S), y - int(20 * S), x, y + int(16 * S)], 172, 368, fill=c, width=k)
    return im


# ---------------------------------------------------------------- cut-out pictures laid on the page
class Cut:
    """A picture cut from paper, put down at t0: it lands with its shadow closing under it."""
    def __init__(self, im, cx, cy, t0, rot=0.0, dur=.26, kind="card"):
        self.im = im.rotate(rot, Image.BICUBIC, expand=True) if rot else im
        self.cx, self.cy, self.t0, self.t1, self.path, self.mark, self.kind = (cx + MX) * S, cy * S, t0, t0 + dur, None, False, kind


def cv(w, h):
    im = Image.new("RGBA", (int(w * S * 2), int(h * S * 2)), (0, 0, 0, 0)); d = ImageDraw.Draw(im); k = S * 2
    return im, d, k


def fin(im, border=0):
    """Halve the drawing; a border gives the white edge of a cut-out sticker."""
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    if border:
        n = int(border * S); al = im.split()[3].filter(ImageFilter.MaxFilter(2 * (n // 2) + 1)).filter(ImageFilter.MaxFilter(2 * (n // 2) + 1)).filter(ImageFilter.GaussianBlur(1.2)).point(lambda q: 255 if q > 200 else int(q * 1.27))
        bg = Image.new("RGBA", im.size, (255, 255, 255, 0)); bg.putalpha(al); im = Image.alpha_composite(bg, im)
    a = np.asarray(im, "float32").copy(); t = noise(im.height, im.width, 5, im.width) * .05 + .975; a[..., :3] = np.clip(a[..., :3] * t[..., None], 0, 255)
    return Image.fromarray(a.astype("uint8"))


def tx(d, k, x, y, s, size, fill, kind="ur", anchor="mm"):
    f = fnt(kind, size * 2); kw = {"direction": "rtl", "language": "ur"} if kind == "ur" else {}
    b = f.getbbox(s, **kw); d.text((x * k - (b[0] + b[2]) / 2, y * k - (b[1] + b[3]) / 2), s, font=f, fill=fill, **kw)


def share_card(price, c, light, head="ایک شیئر"):
    im, d, k = cv(400, 480); R = lambda x0, y0, x1, y1, f, r=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], r * k, fill=f)
    R(10, 10, 390, 470, CREAM, 24); R(26, 26, 374, 454, c, 16); R(40, 40, 360, 440, light, 10); R(80, 66, 320, 128, c, 31); tx(d, k, 200, 96, head, 33, CREAM)
    tx(d, k, 200, 245, price, 165, (24, 40, 34), "pen"); tx(d, k, 200, 372, "روپے", 58, c)
    return fin(im)


def shop():
    im, d, k = cv(640, 620); P = lambda pts, f: d.polygon([(x * k, y * k) for x, y in pts], fill=f); R = lambda x0, y0, x1, y1, f, r=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], r * k, fill=f)
    R(70, 190, 570, 570, (255, 226, 176)); R(70, 190, 570, 262, (238, 200, 142)); R(40, 566, 600, 592, (120, 128, 122), 6)
    R(100, 290, 350, 460, (120, 82, 48), 8); R(110, 300, 340, 450, (150, 214, 232), 4); P([(120, 445), (210, 305), (250, 305), (160, 445)], (190, 234, 244))
    for i, c in enumerate(((228, 72, 62), GOLD, (72, 160, 92), (228, 72, 62), (116, 92, 180))):   # goods on the shelf
        R(118 + 44 * i, 392, 154 + 44 * i, 450, c, 6); R(123 + 44 * i, 408, 149 + 44 * i, 428, CREAM, 2)
    R(395, 290, 530, 568, (30, 100, 66), 8); R(410, 306, 515, 420, (150, 214, 232), 4); d.ellipse([407 * k, 446 * k, 423 * k, 462 * k], fill=GOLD)
    for x, c in ((120, (228, 72, 62)), (196, GOLD), (272, (72, 160, 92))):                       # crates of fruit outside
        R(x, 510, x + 68, 566, (176, 122, 70), 4); R(x, 530, x + 68, 536, (140, 92, 50))
        for j in range(3):
            d.ellipse([(x + 4 + 20 * j) * k, 492 * k, (x + 26 + 20 * j) * k, 514 * k], fill=c)
    n, x0, sw = 8, 30, 72.5
    for i in range(n):
        c = (20, 122, 72) if i % 2 == 0 else CREAM; P([(70 + 62.5 * i, 150), (70 + 62.5 * (i + 1), 150), (x0 + sw * (i + 1), 250), (x0 + sw * i, 250)], c); d.ellipse([(x0 + sw * i) * k, 222 * k, (x0 + sw * (i + 1)) * k, 280 * k], fill=c)
    R(150, 40, 490, 140, (200, 44, 44), 16); R(162, 52, 478, 128, (228, 72, 62), 10); tx(d, k, 320, 88, "دکان", 58, CREAM)
    return fin(im, 14)


def coin(r=62):
    im, d, k = cv(2 * r + 8, 2 * r + 8); c = r + 4; E = lambda q, f: d.ellipse([(c - q) * k, (c - q) * k, (c + q) * k, (c + q) * k], fill=f)
    E(r, (178, 118, 14)); E(r * .95, (250, 196, 62)); E(r * .80, (214, 150, 28)); E(r * .76, (252, 208, 88)); tx(d, k, c, c, "Rs", r * .72, (150, 96, 8), "uib")
    d.arc([(c - r * .88) * k] * 2 + [(c + r * .88) * k] * 2, 200, 285, fill=(255, 244, 200), width=int(5 * k)); return fin(im)


def tag(big, small, c):
    im, d, k = cv(400, 200); d.polygon([(x * k, y * k) for x, y in ((14, 100), (84, 18), (386, 18), (386, 182), (84, 182))], fill=c); d.ellipse([58 * k, 86 * k, 86 * k, 114 * k], fill=CREAM)
    tx(d, k, 300, 100, big, 118, CREAM, "pen"); tx(d, k, 170, 100, small, 62, CREAM); return fin(im, 10)


def letter(s, c, w=250, h=330):
    im, d, k = cv(w, h); tx(d, k, w / 2, h / 2, s, 300, c, "uib"); return fin(im, 18)


def sticky(w, h, c):
    im, d, k = cv(w, h); d.rectangle([0, 0, w * k, h * k], fill=c); a = np.asarray(im, "float32").copy(); y = np.linspace(0, 1, a.shape[0])[:, None, None]; a[..., :3] *= 1.03 - .09 * y; a[: int(70 * k), :, :3] *= .965
    return fin(Image.fromarray(np.clip(a, 0, 255).astype("uint8")))


def tape(w=170, h=50, c=(255, 255, 255, 150)):
    im, d, k = cv(w, h); d.rectangle([0, 0, w * k, h * k], fill=c); return im.resize((im.width // 2, im.height // 2))


def year(n, c):
    im, d, k = cv(74, 74); d.rounded_rectangle([2 * k, 2 * k, 72 * k, 72 * k], 10 * k, fill=(255, 255, 255)); d.rounded_rectangle([2 * k, 2 * k, 72 * k, 30 * k], 10 * k, fill=c); d.rectangle([2 * k, 16 * k, 72 * k, 26 * k], fill=c)
    tx(d, k, 37, 48, str(n), 32, (40, 44, 42), "uib"); return fin(im)


def badge(c1=(14, 122, 66), text="سستا", ok=True):
    im, d, k = cv(330, 330); c = 165; pts = [(c + (150 if i % 2 else 128) * math.cos(i * math.pi / 18), c + (150 if i % 2 else 128) * math.sin(i * math.pi / 18)) for i in range(36)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=c1); d.ellipse([51 * k, 51 * k, 279 * k, 279 * k], outline=GOLD, width=int(6 * k)); 
    for ln in ([[(118, 122), (152, 156), (216, 88)]] if ok else [[(132, 78), (198, 144)], [(198, 78), (132, 144)]]):
        d.line([(x * k, y * k) for x, y in ln], fill=CREAM, width=int(20 * k), joint="curve")
    tx(d, k, 165, 212, text, 58 if ok else 46, SUN)
    return fin(im, 12)


def wallet():
    im, d, k = cv(460, 400); R = lambda x0, y0, x1, y1, f, q=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], q * k, fill=f)
    for x, y, c in ((90, 40, (120, 196, 142)), (120, 22, (72, 160, 92)), (150, 48, (150, 214, 166))):
        R(x, y, x + 230, y + 150, c, 10); R(x + 14, y + 14, x + 216, y + 24, (236, 250, 238), 4)
    R(20, 100, 440, 380, (128, 74, 40), 34); R(20, 128, 440, 380, (158, 96, 54), 34); R(34, 142, 426, 366, (172, 108, 62), 26)
    for i in range(20):
        R(46 + 19 * i, 150, 57 + 19 * i, 154, (232, 190, 130)); R(46 + 19 * i, 354, 57 + 19 * i, 358, (232, 190, 130))
    R(318, 212, 456, 296, (128, 74, 40), 24); d.ellipse([346 * k, 234 * k, 386 * k, 274 * k], fill=GOLD); return fin(im, 12)


def house():
    im, d, k = cv(430, 430); P = lambda q, f: d.polygon([(x * k, y * k) for x, y in q], fill=f); R = lambda x0, y0, x1, y1, f, q=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], q * k, fill=f)
    R(300, 70, 345, 170, (176, 122, 92)); R(70, 190, 360, 400, (255, 236, 200)); P([(24, 205), (215, 36), (406, 205)], (226, 84, 70)); P([(60, 205), (215, 70), (370, 205)], (240, 112, 94))
    R(180, 280, 250, 400, (22, 110, 72), 6); d.ellipse([232 * k, 336 * k, 243 * k, 347 * k], fill=GOLD)
    for x in (95, 275):
        R(x, 245, x + 62, 307, (120, 82, 48), 5); R(x + 7, 252, x + 55, 300, (150, 214, 232), 3); R(x + 28, 252, x + 34, 300, (120, 82, 48))
    d.ellipse([195 * k, 130 * k, 235 * k, 170 * k], fill=CREAM); R(30, 396, 400, 414, (92, 176, 104), 8)
    for x in (44, 352):
        d.ellipse([x * k, 350 * k, (x + 50) * k, 402 * k], fill=(60, 152, 82))
    return fin(im, 13)


def bundle(s):
    """A wrapped bundle: a green block with a paper band, no real banknote."""
    im, d, k = cv(380, 170); R = lambda x0, y0, x1, y1, f, q=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], q * k, fill=f)
    R(14, 26, 366, 158, (30, 116, 66), 12); R(14, 14, 366, 140, (84, 178, 108), 12); R(28, 28, 352, 126, (120, 202, 140), 8); R(118, 12, 262, 160, CREAM, 3)
    tx(d, k, 160, 82, "لاکھ", 50, (14, 110, 60)); tx(d, k, 226, 84, s, 92, (14, 110, 60), "pen"); return fin(im, 9)


def ribbon(s):
    im, d, k = cv(760, 220); P = lambda q, f: d.polygon([(x * k, y * k) for x, y in q], fill=f)
    P([(14, 70), (130, 70), (130, 206), (14, 206), (56, 138)], (196, 132, 16)); P([(746, 70), (630, 70), (630, 206), (746, 206), (704, 138)], (196, 132, 16))
    d.rounded_rectangle([80 * k, 18 * k, 680 * k, 178 * k], 12 * k, fill=GOLD); d.rounded_rectangle([94 * k, 32 * k, 666 * k, 164 * k], 8 * k, outline=(255, 236, 176), width=int(4 * k)); tx(d, k, 380, 98, s, 96, (70, 40, 0)); return fin(im, 11)


def pie():
    im, d, k = cv(420, 420); d.pieslice([40 * k, 50 * k, 380 * k, 390 * k], 0, 270, fill=(38, 156, 92)); d.pieslice([72 * k, 18 * k, 412 * k, 358 * k], 270, 360, fill=GOLD)
    tx(d, k, 165, 268, "منافع", 60, CREAM); tx(d, k, 304, 122, "آپ", 46, (70, 40, 0)); return fin(im, 12)


def strip(s):
    f = fnt("ui", 62); w = f.getlength(s) / (2 * S) + 50; im, d, k = cv(w, 58); d.rectangle([0, 0, w * k, 58 * k], fill=(255, 255, 255)); d.text((w * k / 2, 29 * k), s, font=f, fill=(60, 70, 64), anchor="mm"); return fin(im)


def bar(w, h, c):
    im, d, k = cv(w, h); d.rounded_rectangle([0, 0, w * k, h * k], 14 * k, fill=c)
    for i in range(1, int(h // 40)):
        d.line([(0, (i * 40 + 40) * k), (w * k, i * 40 * k)], fill=tuple(int(q * .93) for q in c), width=int(8 * k))
    return fin(im)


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
    x0 = (x + MX) * S - (ww - p if anchor == "r" else p if anchor == "l" else ww / 2); y0 = y * S - hh / 2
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
    w = np.stack([np.interp(np.arange(n), np.linspace(0, n, k), r.normal(0, wob, k)) for _ in (0, 1)], 1); q = (q + w + (MX, 0)) * S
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


def label():
    """The brand sticker: green, like the name label on a register."""
    im, d, k = cv(640, 168); d.rounded_rectangle([8 * k, 8 * k, 632 * k, 160 * k], 26 * k, fill=DEEP); d.rounded_rectangle([18 * k, 18 * k, 622 * k, 150 * k], 18 * k, outline=GOLD, width=int(3 * k)); d.rounded_rectangle([34 * k, 32 * k, 148 * k, 136 * k], 14 * k, fill=(255, 255, 255))
    lg = Image.open(ROOT / "assets" / "logo-mark.png").convert("RGB"); z = min(94 * k / lg.width, 84 * k / lg.height); lg = lg.resize((int(lg.width * z), int(lg.height * z)), Image.LANCZOS); im.paste(lg, (int(91 * k - lg.width / 2), int(84 * k - lg.height / 2)))
    d.text((172 * k, 64 * k), "PAKISTAN INVESTORS", font=fnt("uib", 73), fill=CREAM, anchor="lm"); d.text((172 * k, 112 * k), f"Hisaab Kitaab, page {min(EP, 2)}", font=fnt("ui", 55), fill=GOLD, anchor="lm")
    return fin(im, 10)


def lay(im, cx, cy, t0, rot=0.0, kind="card", dur=.26):
    ITEMS.append(Cut(im, cx, cy, t0, rot, dur, kind))


def script():
    lay(label(), 545, 215, -2)
    # 1 the question
    write("سستا کون سا؟", 545, 440, 132, -1.5, .3, RED, anchor="c")
    lay(share_card("50", (226, 84, 70), (255, 236, 230)), 800, 830, -2, -3); lay(share_card("500", (18, 118, 88), (228, 246, 236)), 290, 830, -2, 3)
    write("یا", 545, 830, 96, 1.5, 1.85, anchor="c")
    circle(800, 812, 158, 118, .45, 1.05, BLUE, 9); circle(290, 812, 162, 118, 2.1, 2.75, BLUE, 9)
    # 2 the shop
    write("ایک دکان", 985, 1215, 122, 4.75, 5.55); sp = shop(); lay(sp.resize((int(sp.width * .9), int(sp.height * .9)), Image.LANCZOS), 345, 1625, 5.6, -1.5, dur=.32)
    write("قیمت", 985, 1385, 76, 7.75, 8.35); tg = tag("10", "لاکھ", (226, 84, 70)); lay(tg.resize((int(tg.width * .9), int(tg.height * .9)), Image.LANCZOS), 825, 1548, 8.5, 2)
    write("سال کی کمائی", 985, 1712, 62, 9.85, 10.5); write("2", 985, 1845, 150, 10.5, 10.75, GREEN, "pen"); write("لاکھ", 865, 1845, 88, 10.8, 11.25, GREEN)
    for i in range(5):                                 # each year's profit pays back a part
        x = 890 - 172 * i
        for j in range(2):
            lay(coin(70), x + (6 if j else 0), 2040 - 26 * j, 11.95 + .24 * i + .06 * j, i * 17 - 30, "coin", .2)
        lay(year(i + 1, (14, 122, 66)), x, 2165, 12.1 + .24 * i, i * 3 - 6, "tick", .16)
    write("5", 965, 2310, 150, 13.2, 13.5, GREEN, "pen"); write("سال میں پیسہ واپس", 850, 2310, 86, 13.55, 14.6, GREEN)
    # 3 the name
    write("شیئر کا بھی یہی حساب", 985, 2560, 88, 15.0, 16.5)
    for ch, x, t, c, q in (("P", 330, 17.45, (14, 122, 66), -5), ("/", 535, 17.72, GOLD, 0), ("E", 740, 17.92, (226, 84, 70), 5)):
        lay(letter(ch, c), x, 2810, t, q)
    write("قیمت", 965, 3075, 84, 18.3, 18.6); write("÷", 725, 3075, 130, 18.62, 18.76, kind="pen", anchor="c"); write("سال کی کمائی", 645, 3075, 84, 18.8, 19.4)
    # 4 the two shares
    lay(sticky(470, 960, CORAL), 795, 3740, 19.5, -1.2); lay(tape(), 795, 3262, 19.55, 3, "quiet"); lay(sticky(470, 960, MINT), 290, 3740, 19.75, 1.2); lay(tape(), 290, 3262, 19.8, -4, "quiet")
    write("50", 1000, 3375, 150, 19.95, 20.4, kind="pen"); write("والا", 780, 3375, 82, 20.45, 20.85)
    write("کمائی", 1000, 3510, 60, 21.3, 21.7); write("2", 830, 3515, 116, 21.85, 22.05, RED, "pen"); write("روپے", 745, 3510, 60, 22.1, 22.45)
    for i in range(25):
        lay(year(i + 1, (214, 40, 44)), 965 - 85 * (i % 5), 3655 + 82 * (i // 5), 22.75 + 1.65 * i / 25, (i * 7 % 5) - 2, "tick", .12)
    write("25", 985, 4125, 150, 24.5, 24.9, RED, "pen"); write("سال", 765, 4125, 90, 24.93, 25.3, RED)
    write("500", 500, 3375, 150, 25.95, 26.4, kind="pen"); write("والا", 205, 3375, 82, 26.42, 26.7)
    write("کمائی", 500, 3510, 54, 26.75, 27.1); write("100", 382, 3515, 100, 27.3, 27.75, GREEN, "pen"); write("روپے", 195, 3510, 54, 27.8, 28.15)
    for i in range(5):
        lay(year(i + 1, (14, 122, 66)), 460 - 85 * i, 3655, 28.35 + .1 * i, (i * 7 % 5) - 2, "tick", .12)
    write("5", 430, 4125, 150, 28.95, 29.15, GREEN, "pen"); write("سال", 320, 4125, 90, 29.2, 29.55, GREEN)
    lay(badge(), 290, 3880, 31.25, -9, "stamp", .3)
    # 5 the catch
    write("مگر یاد رکھیں", 985, 4430, 118, 33.2, 34.1, RED)
    write("کم", 985, 4640, 80, 34.2, 34.6); write("P/E", 860, 4645, 118, 34.95, 35.35, kind="pen"); write("اچھا سودا؟", 610, 4640, 84, 35.5, 36.4); draw([(630, 4712), (420, 4702), (290, 4712)], 9, 36.6, 36.95, RED)
    lay(bar(190, 290, (38, 156, 92)), 740, 4925, 37.75); write("اس سال", 740, 5130, 72, 38.05, 38.4, GREEN, anchor="c")
    lay(bar(190, 110, (232, 92, 78)), 350, 5015, 38.5); write("اگلے سال", 350, 5130, 72, 38.75, 39.2, RED, anchor="c"); write("?", 352, 4850, 190, 39.3, 39.7, RED, "pen", "c")
    lay(sticky(900, 570, SUN), 545, 5540, 41.2, -1); lay(tape(200), 545, 5258, 41.25, 2, "quiet")
    write("ایک سوال", 950, 5350, 84, 41.65, 42.6, RED); write("کیا یہ کمائی اگلے سال", 950, 5525, 98, 43.0, 44.6); write("بھی آئے گی؟", 950, 5700, 98, 44.7, 45.7)
    lay(label(), 545, 5950, 46.3, 0)


def script2():
    small = lambda im, z: im.resize((int(im.width * z), int(im.height * z)), Image.LANCZOS)
    lay(label(), 545, 215, -2)
    # 1 the question
    write("کتنے ملیں گے؟", 545, 440, 132, -1.5, .3, RED, anchor="c")
    lay(share_card("10", (196, 132, 16), (255, 245, 214), "ڈیویڈنڈ"), 810, 835, -2, 3); lay(wallet(), 290, 850, -2, -3)
    circle(810, 818, 150, 116, .4, .95, BLUE, 9); draw([(590, 800), (545, 780), (505, 800)], 9, 1.3, 1.5, BLUE); draw([(530, 770), (500, 802), (540, 828)], 9, 1.52, 1.72, BLUE)
    write("?", 250, 885, 250, 2.35, 2.95, SUN, "pen", "c")
    # 2 the shop's profit, split
    write("دکان کی کمائی", 985, 1220, 112, 4.75, 5.8); lay(small(shop(), .78), 300, 1575, 5.95, -1.5)
    write("2", 985, 1425, 170, 7.45, 7.75, GREEN, "pen"); write("لاکھ", 850, 1425, 104, 7.82, 8.3, GREEN)
    lay(bundle("1"), 300, 1935, 9.15, 2); write("دکان میں", 300, 2080, 70, 9.65, 10.25, anchor="c")
    lay(small(house(), .95), 800, 1705, 10.75, 1.5); lay(bundle("1"), 800, 1960, 11.1, -2); write("آپ کے گھر", 800, 2095, 70, 11.5, 12.2, anchor="c")
    # 3 the name
    write("اسی کو کہتے ہیں", 545, 2262, 90, 13.05, 13.9, anchor="c"); lay(ribbon("ڈیویڈنڈ"), 545, 2500, 14.0, -1.5, dur=.32)
    lay(pie(), 290, 2790, 15.5, -4, dur=.32); write("منافع میں سے", 985, 2720, 86, 15.7, 16.45); write("آپ کا حصہ", 985, 2870, 100, 16.5, 17.35, GREEN)
    # 4 the yield
    write("اب شیئر دیکھیں", 985, 3070, 96, 17.95, 18.95)
    lay(share_card("100", (18, 118, 88), (228, 246, 236)), 800, 3400, 19.5, 3); lay(share_card("10", (196, 132, 16), (255, 245, 214), "ڈیویڈنڈ"), 290, 3400, 21.05, -3)
    write("10 ÷ 100", 545, 3745, 130, 21.95, 22.7, kind="pen", anchor="c")
    for ch, x, t, c, q in (("1", 330, 22.8, (14, 122, 66), -4), ("0", 505, 22.95, (14, 122, 66), 3), ("%", 750, 23.1, GOLD, -3)):
        lay(letter(ch, c, 330 if ch == "%" else 230), x, 3950, t, q)
    write("Dividend Yield", 545, 4170, 92, 24.4, 25.7, BLUE, "pen", "c")
    # 5 the tax
    write("ٹیکس پہلے ہی کٹ جاتا ہے", 985, 4390, 86, 26.05, 27.5, RED)
    for x, c, rot in ((795, MINT, 1.2), (290, CORAL, -1.2)):
        lay(sticky(470, 860, c), x, 4920, 27.55, rot); lay(tape(), x, 4492, 27.6, 3, "quiet")
    for b in (795, 290):
        for i in range(10):
            lay(coin(37), b + 172 - 86 * (i % 5), 4745 + 88 * (i // 5), 27.7 + .03 * i, i * 23 % 40 - 20, "coin" if i % 4 == 0 and b > 500 else "quiet", .14)
    X = lambda x, y, t: (draw([(x - 30, y - 30), (x + 30, y + 30)], 11, t, t + .1, RED, 1), draw([(x + 30, y - 30), (x - 30, y + 30)], 11, t + .12, t + .22, RED, 1))
    write("فائلر", 795, 4610, 96, 28.15, 28.5, anchor="c"); X(795 - 172, 4833, 28.55); draw([(795 - 86 + 26, 4803), (795 - 86 - 26, 4863)], 11, 28.8, 28.88, RED, 1)
    write("8.50", 795, 5030, 170, 28.95, 29.4, GREEN, "pen", "c"); write("روپے", 795, 5185, 80, 29.45, 29.75, GREEN, anchor="c")
    write("نان فائلر", 290, 4610, 88, 29.95, 30.4, anchor="c")
    for i in range(3):
        X(290 - 172 + 86 * i, 4833, 30.45 + .24 * i)
    write("7", 290, 5030, 180, 31.2, 31.5, RED, "pen", "c"); write("روپے", 290, 5185, 80, 31.55, 31.85, RED, anchor="c")
    lay(strip("Tax rates 2026-27, most companies"), 545, 5385, 27.95, 0, "quiet")
    # 6 the mistake
    write("ایک دن پہلے خریدیں؟", 985, 5600, 104, 33.7, 35.3, RED); lay(badge((206, 44, 44), "فائدہ نہیں", False), 205, 5930, 36.15, -8, "stamp", .3)
    lay(bar(200, 320, (38, 156, 92)), 850, 5960, 37.2); write("پہلے", 850, 6185, 76, 37.3, 37.6, GREEN, anchor="c"); write("100", 850, 5960, 104, 37.65, 38.0, CREAM, "pen", "c")
    lay(bar(200, 288, (232, 92, 78)), 540, 5976, 38.3); write("بعد میں", 540, 6185, 76, 38.4, 38.75, RED, anchor="c"); write("~90", 540, 5976, 104, 38.8, 39.2, CREAM, "pen", "c")
    draw([(690, 5790), (610, 5800), (565, 5820)], 9, 39.3, 39.6, BLUE)
    # 7 the real question
    lay(sticky(900, 610, SUN), 545, 6670, 40.2, -1); lay(tape(200), 545, 6368, 40.25, 2, "quiet")
    write("اصل سوال", 950, 6462, 84, 40.6, 41.5, RED); write("کیا یہ کمپنی ہر سال", 950, 6628, 92, 42.4, 43.75); write("ڈیویڈنڈ دیتی ہے؟", 950, 6838, 92, 43.85, 44.75)
    lay(label(), 545, 7095, 45.0, 0)


CAM2 = [(0, 806), (3.7, 806), (4.9, 1640), (12.4, 1660), (13.3, 2600), (17.4, 2640), (18.3, 3520), (22.2, 3560), (23.0, 3700), (25.8, 3720), (26.6, 4870), (32.2, 4880), (33.6, 5850), (39.7, 5870), (40.7, 6650), (47.5, 6670)]
CAPS2 = [(0, 1.75, "Company ne 10 rupay dividend diya"), (1.8, 3.7, "Aap ko kitne milenge?"), (3.85, 6.4, "Pehle apni dukaan par chalte hain"), (6.55, 8.8, "Dukaan ne saal mein 2 lakh kamaye"), (8.95, 10.7, "1 lakh dukaan mein laga diye"),
         (10.8, 12.7, "Aur 1 lakh aap ghar le aaye"), (12.8, 14.65, "Isi ko dividend kehte hain"), (14.7, 17.7, "Company ke munafe mein aap ka hissa"), (17.9, 19.2, "Ab share dekhein"), (19.5, 20.75, "Qeemat: 100 rupay"),
         (20.8, 22.7, "Saal ka dividend: 10 rupay"), (22.75, 23.8, "Yaani 10%"), (23.85, 25.85, "Isay kehte hain dividend yield"), (26.0, 27.95, "Lekin tax pehle hi kat jata hai"), (28.05, 29.85, "Filer ko milenge 8.50 rupay"), (29.95, 31.9, "Non-filer ko sirf 7"),
         (32.05, 33.6, "Ek baat yaad rakhein"), (33.7, 36.75, "Sirf dividend ke liye ek din pehle khareedne ka faida nahi"), (36.8, 40.1, "Dividend ke baad price bhi taqreeban utni hi girti hai"), (40.3, 42.2, "Asal sawal yeh hai"), (42.45, 45.6, "Kya yeh company har saal dividend deti hai?")]


CAM = [(0, 806), (4.0, 806), (5.3, 1540), (11.2, 1600), (12.2, 1900), (14.5, 1940), (15.5, 2740), (18.9, 2800), (20.0, 3690), (32.6, 3690), (33.7, 4690), (40.6, 4760), (41.8, 5510), (49, 5530)]
LIVE, FX, SHAKE, FOC, PACE = [], [], [], [(0, PW / 2, .925)], 1.0      # moving pictures, sounds, knocks, camera focus (page 3 on)
if EP == 3:
    from .khata_friends import build
    _E = build(sys.modules[__name__])
else:
    (script2 if EP == 2 else script)()
ORDER = sorted(ITEMS, key=lambda i: i.t0)
PEN = [i for i in ORDER if isinstance(i, Item)]
CAPS = [(0, 3.2, "50 wala share sasta hai, ya 500 wala?"), (3.3, 7.2, "Pehle ek dukaan ka hisaab karte hain"), (7.4, 9.3, "Dukaan ki qeemat: 10 lakh"), (9.4, 11.7, "Saal ki kamai: 2 lakh"),
        (11.75, 14.6, "Yaani 5 saal mein paisa wapas"), (14.9, 16.6, "Share mein bhi yehi hisaab hai"), (16.7, 19.2, "Isi ko P/E ratio kehte hain"), (19.6, 22.6, "50 wala share: saal ke sirf 2 rupay"),
        (22.7, 25.8, "Paisa wapas aane mein 25 saal"), (26.0, 28.3, "500 wala: saal ke 100 rupay"), (28.35, 30.0, "To sirf 5 saal"), (30.2, 32.2, "Sasta nikla: 500 wala"),
        (33.2, 34.1, "Ek baat yaad rakhein"), (34.15, 37.1, "Kam P/E hamesha acha sauda nahi"), (37.2, 40.2, "Ho sakta hai agle saal itna munafa na ho"), (40.5, 43.7, "Khareedne se pehle ek sawal poochein:"),
        (43.75, 47.2, "Kya yeh kamai agle saal bhi aayegi?")]


if EP == 2:
    CAM, CAPS = CAM2, CAPS2
if EP == 3:
    CAM, CAPS, LIVE, FX, SHAKE, FOC, PACE = (_E[q] for q in ("CAM", "CAPS", "LIVE", "FX", "SHAKE", "FOC", "V"))


def smooth(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)


def cam(t):
    for (a, ya), (b, yb) in zip(CAM, CAM[1:]):
        if a <= t < b:
            return ya + (yb - ya) * smooth((t - a) / (b - a))
    return CAM[-1][1]


def focus(t):
    for (a, xa, za), (b, xb, zb) in zip(FOC, FOC[1:]):
        if a <= t < b:
            u = smooth((t - a) / (b - a)); return xa + (xb - xa) * u, za + (zb - za) * u
    return FOC[-1][1:]


def put_live(cut, t, y0c):
    for a, b, fn in LIVE:
        if a <= t < b:
            for im, x, y, z, rot in fn(t / PACE):
                if z <= .03 or not -900 < y * S - y0c < cut.shape[0] + 900:
                    continue
                if abs(z - 1) > .004:
                    im = im.resize((max(1, int(im.width * z)), max(1, int(im.height * z))), Image.BILINEAR)
                put(cut, Cut(im, x, y, 0, rot), 1, y0c)


def progress(it, t):
    return min(1, max(0, (t - it.t0) / max(.01, it.t1 - it.t0)))


def put(world, it, p, dy=0):
    """A cut-out comes down onto the page: larger and with a wider shadow at first."""
    q = 1 - (1 - p) ** 3; zz = 1 + .22 * (1 - q); im = it.im if p >= 1 else it.im.resize((int(it.im.width * zz), int(it.im.height * zz)), Image.BILINEAR)
    lift = (1 - q) * 46 + (3 if it.kind in ("quiet",) else 9); b = 34; al = Image.new("L", (im.width + 2 * b, im.height + 2 * b), 0); al.paste(im.split()[3], (b, b)); sh = np.asarray(al.filter(ImageFilter.GaussianBlur(5 + lift * .35)), "float32") / 255
    for m, rgb, x, y in ((sh * (.30 if it.kind != "quiet" else .10) * min(1, p * 3), np.array([[[30, 40, 34]]], "float32"), it.cx - al.width / 2 + lift * .5, it.cy - dy - al.height / 2 + lift),
                         (np.asarray(im.split()[3], "float32") / 255 * min(1, p * 4), np.asarray(im.convert("RGB"), "float32"), it.cx - im.width / 2, it.cy - dy - im.height / 2 - (1 - q) * 30)):
        x, y = int(x), int(y); h, w = m.shape; X0, Y0, X1, Y1 = max(0, x), max(0, y), min(world.shape[1], x + w), min(world.shape[0], y + h)
        if X1 > X0 and Y1 > Y0:
            mm = m[Y0 - y:Y1 - y, X0 - x:X1 - x, None]; c = rgb if rgb.shape[0] == 1 else rgb[Y0 - y:Y1 - y, X0 - x:X1 - x]; world[Y0:Y1, X0:X1] = world[Y0:Y1, X0:X1] * (1 - mm) + c * mm


def stamp(world, it, p):
    """Ink soaks into the paper: multiply, never paint over."""
    if isinstance(it, Cut):
        return put(world, it, p)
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
    for it in PEN:
        if it.t0 <= t <= it.t1:
            p = progress(it, t) * (len(it.path) - 1); i = int(p); j = min(i + 1, len(it.path) - 1); f = p - i
            return (it.path[i][0] * (1 - f) + it.path[j][0] * f, it.path[i][1] * (1 - f) + it.path[j][1] * f, 0.0, it.mark)
        if it.t1 < t and (prev is None or it.t1 >= prev.t1):
            prev = it
        if it.t0 > t and nxt is None:
            nxt = it
    rest = lambda tt: ((1000 + MX) * S, (cam(tt) + 420) * S)
    if prev is None:
        return (*nxt.path[0], .3, nxt.mark)
    a = prev.path[-1]
    if nxt is None:
        k = smooth((t - prev.t1) / .7); r = ((1300 + MX) * S, (cam(t) + 950) * S); return (a[0] + (r[0] - a[0]) * k, a[1] + (r[1] - a[1]) * k, k, prev.mark)
    b, gap = nxt.path[0], nxt.t0 - prev.t1
    if prev.mark != nxt.mark:
        o = ((1250 + MX) * S, (cam(t) + 760) * S); q = (t - prev.t1) / gap; c, k, m = (a, smooth(q * 2), prev.mark) if q < .5 else (b, smooth(2 - 2 * q), nxt.mark)
        return (c[0] + (o[0] - c[0]) * k, c[1] + (o[1] - c[1]) * k, min(1, k * 3), m)
    if gap > 1.0:                                      # a long pause: the hand moves off the writing and waits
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
    y, x = np.mgrid[0:H, 0:W].astype("float32"); g = 1.045 - .03 * (x / W) - .04 * (y / H)
    r = np.hypot((x - W * .45) / W, (y - H * .42) / H); g -= .14 * np.clip(r - .45, 0, 1) ** 1.3
    return (g[..., None] * np.array([1.0, .997, .985], "float32"))


@lru_cache(None)
def footer():
    f = ImageFont.truetype(str(FD / "Inter-Medium.otf"), 24); s = "@pakistaninvestor   For information only, not investment advice"; w = int(f.getlength(s)) + 36
    im = Image.new("RGBA", (w, 46), (255, 252, 243, 235)); ImageDraw.Draw(im).text((w / 2, 23), s, font=f, fill=(70, 62, 46, 255), anchor="mm")
    return im


@lru_cache(64)
def caption(s):
    """Subtitle on a green paper strip; words between *stars* are gold."""
    f = ImageFont.truetype(str(FD / "Inter-Bold.otf"), 47 if EP < 3 else 52); ws, gold = [], False
    for w in s.split():
        g = gold or w.startswith("*"); gold = g and not w.endswith("*"); ws.append((w.strip("*"), g))
    wd = lambda q: f.getlength(" ".join(w for w, _ in q)); ln = [ws]
    if wd(ws) > 860:
        ln = min(([ws[:i], ws[i:]] for i in range(1, len(ws))), key=lambda q: max(map(wd, q)))
    w = int(max(map(wd, ln))) + 70; h = 64 * len(ln) + 36
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rectangle([22, 26, w + 22, h + 26], fill=(20, 14, 6, 90)); im = im.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(im)
    d.rectangle([18, 16, w + 18, h + 16], fill=(16, 74, 46, 255))
    for i, q in enumerate(ln):
        x = 18 + w / 2 - wd(q) / 2
        for t, g in q:
            d.text((x, 16 + 18 + 32 + 64 * i), t, font=f, fill=(255, 208, 84, 255) if g else (255, 250, 232, 255), anchor="lm"); x += f.getlength(t + " ")
    return im


def frame(t: float) -> Image.Image:
    w = world_at(t); act = [i for i in ORDER if i.t0 < t < i.t1]
    cy = cam(t); z = .925 + .010 * math.sin(t * .37)     # the phone is held by a person
    dx, dy, rot = 3.2 * math.sin(t * 1.3) + 2 * math.sin(t * 2.9 + 1), 3.6 * math.sin(t * 1.1 + 2) + 1.7 * math.sin(t * 3.3), .22 * math.sin(t * .8) + .1 * math.sin(t * 2.1)
    y0 = int((cy - 960) * S); y1 = int((cy + 1290) * S); y0c = max(0, y0); y1c = min(w.shape[0], y1)
    cut = w[y0c:y1c].copy()
    for it in act:
        if isinstance(it, Cut):
            put(cut, it, progress(it, t), y0c); continue
        it2 = Item(it.m, it.x, it.y - y0c, it.t0, it.t1, it.ink, it.path, it.rtl, it.order, it.mark); stamp(cut, it2, progress(it, t))
    put_live(cut, t, y0c)
    fx, fz = focus(t)
    if EP == 3:
        z = fz * (1 + .008 * math.sin(t * .37)); dx += fx - PW / 2
        for q in SHAKE:
            if q <= t < q + .45:
                e = 15 * math.exp(-(t - q) * 9); dx += e * math.sin((t - q) * 70); dy += e * math.cos((t - q) * 61)
    im = Image.fromarray(np.clip(cut, 0, 255).astype("uint8"))
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot)); k = S / z; ox, oy = (PW / 2 + MX + dx) * S, (cy + dy) * S - y0c
    A = (c * k, -s * k, ox - (c * W / 2 - s * H * .42) * k, s * k, c * k, oy - (s * W / 2 + c * H * .42) * k)
    im = im.transform((W, H), Image.AFFINE, A, Image.BICUBIC, fillcolor=DEEP)
    # pen
    px, py, lift, mk = pen_at(t); u, v = px - ox, py - y0c - oy; sx = (c * u + s * v) / k + W / 2; sy = (-s * u + c * v) / k + H * .42
    sp = pen_sprite(mk); L = 34 * lift
    a = sp.split()[3].filter(ImageFilter.GaussianBlur(9 + 8 * lift)).point(lambda q: int(q * .34)); im.paste((38, 26, 14), (int(sx - 100 + 20 + L), int(sy - 100 + 16 + L)), a)
    im.paste(sp, (int(sx - 100), int(sy - 100 - L)), sp)
    im = Image.fromarray(np.clip(np.asarray(im, "float32") * light(), 0, 255).astype("uint8"))
    for a_, b_, txt in CAPS:
        if a_ <= t < b_:
            cp = caption(txt); im.paste(cp, (W // 2 - cp.width // 2, 1420 - cp.height // 2 + int(14 * (1 - smooth((t - a_) / .15)))), cp)
    ft = footer(); im.paste(ft, (W // 2 - ft.width // 2, 1512), ft)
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
    for it in PEN:
        a, b = int(max(0, it.t0) * sr), int(max(0, it.t1) * sr)
        if b - a < 50:
            continue
        tt = np.arange(b - a) / sr; hz = 9 if it.order is None else 3
        env[a:b] = np.maximum(env[a:b], (.55 + .45 * np.abs(np.sin(np.pi * hz * tt + it.x))) * np.minimum(1, np.minimum(tt, tt[::-1]) / .012) * (.5 if it.mark else 1))
    x = np.random.default_rng(3).normal(0, 1, n); f = np.fft.rfft(x); q = np.fft.rfftfreq(n, 1 / sr); f *= np.exp(-((np.log(np.maximum(q, 1)) - np.log(2100)) / .55) ** 2)
    x = np.fft.irfft(f, n); x = x / np.sqrt(np.mean(x ** 2)) * env * .007         # far under the voice
    for t0_, kind in [(it.t0 + (it.t1 - it.t0) * .55, it.kind) for it in ORDER if isinstance(it, Cut) and it.t0 > 0 and it.kind != "quiet"] + FX:
        if t0_ < TOTAL - .4:
            f1, amp, d = {"coin": (1900, .022, .16), "tick": (620, .014, .05), "stamp": (110, .10, .16)}.get(kind, (150, .05, .10)); k = int(d * sr); i = int(t0_ * sr); tt = np.arange(k) / sr
            x[i:i + k] += (np.sin(2 * np.pi * f1 * tt) + (.6 * np.sin(2 * np.pi * f1 * 1.51 * tt) if kind == "coin" else 0)) * np.exp(-tt * 6 / d) * np.minimum(1, tt / .002) * amp
    return x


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
