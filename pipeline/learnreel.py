"""'Learn in 40 seconds' vertical reel (1080x1920, 30 fps). Episode 1: what is P/E? Drawn shape by shape with the reel.py
helpers: no stock footage, no generated imagery. Text and key shapes stay inside Instagram's safe area (y 230 to 1500).
The subtitles are the voiceover script, line by line: SUBS holds (start, end, text).
Run: python -m pipeline.learnreel out/reel/pe.mp4  |  stills: python -m pipeline.learnreel --still 3 out/reel/s.png"""
from __future__ import annotations

import math
import subprocess
import sys
import wave
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

from .common import ROOT
from .reel import BRAND, DOWN, FPS, GOLD, H, INK, LINE, MUTED, PANEL, PAPER, SS, UP, W, Frame, clamp, ease, ease_io, mix, prog

DEEP, CREAM, SOFT = (18, 58, 36), (250, 246, 232), (233, 229, 216)
TOTAL = 42.0
SUBS = [(0.3, 3.9, "Rs 50 wala share sasta hai, ya Rs 500 wala?"), (4.2, 6.5, "Sirf price dekh kar pata nahi chalta."),
        (6.8, 9.3, "Ek dukaan sochein. Qeemat 10 lakh."), (9.4, 11.4, "Saal ka munafa 2 lakh."),
        (11.5, 15.2, "To 5 saal mein poora paisa wapas."), (15.6, 20.0, "Yehi P/E hai: price ko saal ke munafe se divide karein."),
        (20.4, 23.6, "Rs 50 wala share: 25 saal."), (23.7, 26.4, "Rs 500 wala: sirf 5 saal."),
        (26.5, 29.6, "Yaani mehnga dikhne wala share sasta nikla."), (30.0, 32.4, "Lekin sirf kam P/E kaafi nahi."),
        (32.5, 36.6, "Hamare test mein aise shares, random chunne jaise hi nikle."),
        (37.0, 39.4, "Yeh bhi dekhein: munafa barh raha hai?"), (39.5, 41.8, "Kisi naye investor ko bhejein.")]
SCENES = [(0, 6.6), (6.6, 15.4), (15.4, 20.2), (20.2, 29.8), (29.8, 36.8), (36.8, 42.0)]


def back(x):          # ease-out with a small overshoot
    x = clamp(x)
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


def T(f, x, y, s, size, fill, weight="Bold", anchor="mm", a=1.0, display=True, bg=PAPER):
    if a > 0:
        f.text(x, y, s, size, mix(bg, fill, clamp(a)), weight, anchor, 1.0, display)


def wrap(f, s, size, width):
    out, cur = [], ""
    for w in s.split():
        t = f"{cur} {w}".strip()
        if f.tw(t, size, "SemiBold") > width and cur:
            out.append(cur); cur = w
        else:
            cur = t
    out.append(cur)
    if len(out) == 2:                                  # two even lines, no single word left alone
        ws = s.split()
        out = min(([" ".join(ws[:i]), " ".join(ws[i:])] for i in range(1, len(ws))), key=lambda q: max(f.tw(x, size, "SemiBold") for x in q))
    return out


_L: dict = {}


def logo_img(h, light=False):
    if (h, light) not in _L:
        p = ROOT / "assets" / "logo-mark.png"
        im = Image.open(p).convert("RGB")
        _L[(h, light)] = im.resize((int(im.width * h * SS / im.height), h * SS), Image.LANCZOS)
    return _L[(h, light)]


def brandbar(f, t):
    lg = logo_img(58)
    box = (60 * SS, 236 * SS, 60 * SS + lg.width, 236 * SS + lg.height)
    f.im.paste(ImageChops.multiply(f.im.crop(box), lg), box[:2])
    x = 60 + lg.width / SS + 20
    f.text(x, 240, "PAKISTAN INVESTORS", 25, BRAND, "Bold")
    f.text(x, 270, "Learn in 40 seconds", 23, MUTED, "Medium")
    f.rect(60, 318, W - 60, 322, LINE)
    f.rect(60, 318, 60 + (W - 120) * clamp(t / TOTAL), 322, GOLD)


def subtitle(f, t):
    for a, b, s in SUBS:
        if a <= t < b:
            k = back(prog(t, a, 0.22))
            ls = wrap(f, s, 43, 820)
            w = max(f.tw(x, 43, "SemiBold") for x in ls) + 76
            h = 58 * len(ls) + 38
            y = 1420 - h / 2 + 24 * (1 - k)
            f.rect(W / 2 - w / 2, y, W / 2 + w / 2, y + h, DEEP, 26)
            for i, x in enumerate(ls):
                f.text(W / 2, y + 19 + 29 + 58 * i, x, 43, CREAM, "SemiBold", "mm")


def share(f, cx, cy, price, k, w=400, h=330, mark=None, dim=0.0):
    """A share certificate: green header, price in the middle."""
    if k <= 0:
        return
    y = cy + (1 - k) * 420
    e = mix(PANEL, PAPER, dim)
    f.rect(cx - w / 2 + 8, y - h / 2 + 12, cx + w / 2 + 8, y + h / 2 + 12, SOFT, 30)
    f.rect(cx - w / 2, y - h / 2, cx + w / 2, y + h / 2, mark or LINE, 30)
    f.rect(cx - w / 2 + 5, y - h / 2 + 5, cx + w / 2 - 5, y + h / 2 - 5, e, 26)
    f.rect(cx - w / 2 + 34, y - h / 2 + 40, cx + w / 2 - 34, y - h / 2 + 88, mix(BRAND, PAPER, dim), 24)
    f.text(cx, y - h / 2 + 64, "1 SHARE", 25, CREAM, "Bold", "mm")
    f.text(cx, y + 48, price, 92, mix(INK, PAPER, dim), "Bold", "mm", display=True)


def coin(f, x, y, r=30):
    f.dot(x, y + 5, r, (146, 104, 26)); f.dot(x, y, r, GOLD); f.dot(x, y, r * 0.74, (214, 168, 74))
    f.text(x, y + 1, "Rs", r * 0.62, (120, 84, 18), "Bold", "mm")


def shop(f, cx, base, k):
    if k <= 0:
        return
    w, h = 520, 330 * k
    top = base - h
    f.rect(cx - w / 2, top, cx + w / 2, base, PANEL); f.rect(cx - w / 2, base - 8, cx + w / 2, base, BRAND)
    if k > .55:
        f.rect(cx - 205, base - 190 * k, cx - 5, base - 60, (207, 226, 214), 8)
        for i in range(3):
            f.rect(cx - 185 + 62 * i, base - 128, cx - 145 + 62 * i, base - 66, (GOLD, BRAND, DOWN)[i], 6)
        f.rect(cx + 60, base - 205 * k, cx + 190, base - 8, BRAND, 8); f.dot(cx + 82, base - 100, 7, GOLD)
    n, aw = 8, w + 60                                  # striped awning
    for i in range(n):
        x0 = cx - aw / 2 + aw / n * i
        c = BRAND if i % 2 == 0 else (236, 214, 160)
        f.rect(x0, top - 20, x0 + aw / n, top + 52, c); f.dot(x0 + aw / n / 2, top + 52, aw / n / 2, c)
    f.rect(cx - 150, top - 98, cx + 150, top - 28, DEEP, 14)
    f.text(cx, top - 62, "DUKAAN", 36, CREAM, "Bold", "mm")
    f.rect(cx - 280, base, cx + 280, base + 6, INK, 3)


# ---------------------------------------------------------------- scenes
def s_hook(f, t):
    T(f, W / 2, 440, "Which share", 92, INK, a=1); T(f, W / 2, 545, "is cheaper?", 92, BRAND, a=1)
    share(f, 290, 860, "Rs 50", back(prog(t, 0.05, .45))); share(f, 790, 860, "Rs 500", back(prog(t, 0.45, .45)))
    q = back(prog(t, 1.1, .4))
    if q > 0:
        r = 62 * q * (1 + .05 * math.sin(t * 6))
        f.dot(W / 2, 860, r, GOLD); f.text(W / 2, 862, "?", 78 * q, PANEL, "Bold", "mm", display=True)
    k = ease(prog(t, 4.2, .4))
    if k > 0:
        T(f, W / 2, 1130, "The price alone can't tell you.", 50, DOWN, "SemiBold", a=k)
        for cx in (290, 790):
            f.line([(cx - 130, 1062 + 0), (cx - 130 + 260 * k, 1062)], DOWN, 8)


def s_shop(f, t):
    t -= 6.6
    T(f, W / 2, 420, "Imagine you buy a shop", 66, INK, a=prog(t, .1, .3))
    shop(f, 350, 930, back(prog(t, .15, .5)))
    for i, (lab, val, c, t0) in enumerate((("You pay", "Rs 10 lakh", DOWN, 1.0), ("Profit a year", "Rs 2 lakh", UP, 2.9))):
        k = ease(prog(t, t0, .4)); y = 625 + 170 * i; x = 690 + 50 * (1 - k)
        if k > 0:
            f.text(x, y, lab, 34, MUTED, "Medium", "la", k); f.text(x, y + 42, val, 62, c, "Bold", "la", k, True)
    # five years of profit fill the 10 lakh
    x0, x1, y0 = 90, 990, 1005
    k = ease(prog(t, 4.6, .3))
    if k > 0:
        f.rect(x0, y0, x1, y0 + 130, mix(PAPER, SOFT, k), 24); seg = (x1 - x0) / 5
        for i in range(5):
            p = back(prog(t, 4.9 + .52 * i, .35))
            if p > 0:
                f.rect(x0 + seg * i + 7, y0 + 7, x0 + seg * i + 7 + (seg - 14) * min(p, 1), y0 + 123, mix(UP, BRAND, i / 5), 18)
                if p > .6:
                    coin(f, x0 + seg * (i + .5), y0 + 65 - 60 * (1 - clamp(p)), 34)
                    f.text(x0 + seg * (i + .5), y0 + 165, f"Year {i + 1}", 32, INK, "SemiBold", "mm")
    k = back(prog(t, 7.6, .35))
    if k > 0:
        T(f, W / 2, 1258, "Money back in 5 years", 60 * k, BRAND)


def s_formula(f, t):
    t -= 15.4
    T(f, W / 2, 470, "That number is the", 60, INK, "SemiBold", a=prog(t, .1, .3))
    k = back(prog(t, .35, .4))
    if k > 0:
        f.text(W / 2, 610, "P/E ratio", 150 * k, BRAND, "Bold", "mm", display=True)
    k = ease(prog(t, 1.3, .4))
    if k > 0:
        f.rect(100, 790, 980, 1190, mix(PAPER, PANEL, k), 36)
        T(f, 400, 885, "Share price", 66, INK, a=k, bg=PANEL)
    k = ease_io(prog(t, 1.8, .4)); f.line([(180, 960), (180 + 440 * k, 960)], GOLD, 9) if k > .02 else None
    k = ease(prog(t, 2.2, .4))
    if k > 0:
        T(f, 400, 1035, "Yearly profit", 66, INK, a=k, bg=PANEL); T(f, 400, 1105, "per share", 42, MUTED, "SemiBold", a=k, bg=PANEL)
    k = back(prog(t, 2.9, .4))
    if k > 0:
        T(f, 690, 958, "=", 80, MUTED, bg=PANEL); f.text(850, 930, "years", 58 * k, BRAND, "Bold", "mm", display=True)
        T(f, 850, 988, "to earn it back", 30, MUTED, "SemiBold", bg=PANEL)
        T(f, W / 2, 1255, "if profit stays the same", 34, MUTED, "Medium", display=False)


def s_race(f, t):
    t -= 20.2
    win = ease(prog(t, 6.4, .4))
    T(f, W / 2, 425, "Now compare again", 66, INK, a=prog(t, .1, .3) * (1 - win))
    T(f, W / 2, 425, "The Rs 500 share is cheaper", 64, BRAND, a=win)
    for j, (pr, eps, pe, y, t0, dur) in enumerate((("Rs 50", "Rs 2", 25, 520, .4, 2.4), ("Rs 500", "Rs 100", 5, 890, 3.5, 1.0))):
        k = ease(prog(t, t0 - .3, .4)) if j else ease(prog(t, .1, .4))
        if k <= 0:
            continue
        good = j == 1 and win > 0
        f.rect(56, y - 4, W - 56, y + 324, mix(LINE, UP, win) if good else LINE, 34)
        f.rect(60 + (4 if good else 0), y, W - 60 - (4 if good else 0), y + 320, PANEL, 30)
        f.text(100, y + 34, pr, 66, INK, "Bold", "la", display=True)
        f.text(100, y + 116, f"earns {eps} a year", 33, MUTED, "Medium", "la")
        p = prog(t, t0, dur); n = int(round(pe * p))
        c = UP if j else DOWN
        f.text(980, y + 30, f"P/E {n}", 84, c if p > 0 else MUTED, "Bold", "ra", display=True)
        f.text(980, y + 124, f"{n} years to earn it back", 28, MUTED, "Medium", "ra")
        for i in range(25):
            x = 100 + 35.4 * i
            f.rect(x, y + 200, x + 27, y + 274, c if i < pe * p - 1e-6 else SOFT, 7)
    if win > 0:
        T(f, W / 2, 1268, "Low price is not the same as cheap", 42, INK, "SemiBold", a=win)


def s_test(f, t):
    t -= 29.8
    T(f, W / 2, 430, "But low P/E alone", 72, INK, a=prog(t, .1, .3)); T(f, W / 2, 520, "is not enough", 72, DOWN, a=prog(t, .1, .3))
    k = ease(prog(t, 2.2, .4))
    if k > 0:
        T(f, W / 2, 625, "Chance of finding a share that grew 3x in 5 years", 33, MUTED, "SemiBold", a=k, display=False)
    base = 1150
    for i, (lab, l2, v, c) in enumerate((("5 lowest", "P/E shares", 47, BRAND), ("5 picked", "at random", 46, GOLD))):
        p = ease_io(prog(t, 2.7 + .5 * i, 1.0)); x = 210 + 380 * i
        if k > 0:
            h = 400 * v / 50 * p
            f.rect(x, base - max(h, 8), x + 280, base, c, 20); f.rect(x, base - min(h, 24), x + 280, base, c)
            f.text(x + 140, base - h - 48, f"{v * p:.0f}%", 78, c, "Bold", "mm", display=True)
            f.text(x + 140, base + 36, lab, 34, INK, "SemiBold", "mm"); f.text(x + 140, base + 78, l2, 34, INK, "SemiBold", "mm")
    if k > 0:
        f.rect(170, base, 910, base + 5, INK)
        T(f, W / 2, 1290, "Our test: 36 largest KSE-100 companies, bought 2011 to 2021", 27, MUTED, "Medium", a=k, display=False)


def s_end(f, t):
    t -= 36.8
    T(f, W / 2, 430, "Before you buy, check", 66, INK, a=prog(t, .1, .3))
    for i, (h, s) in enumerate((("P/E", "How many years to earn it back?"), ("Profit growth", "Is profit rising each year?"), ("One-time gain", "Will this profit come again?"))):
        k = back(prog(t, .3 + .55 * i, .4)); y = 530 + 205 * i
        if k > 0:
            x = 60 + 160 * (1 - k)
            f.rect(x, y, x + 960, y + 175, PANEL, 30); f.dot(x + 95, y + 88, 46, UP)
            p = prog(t, .6 + .55 * i, .3); pts = [(x + 73, y + 90), (x + 89, y + 107), (x + 119, y + 70)]
            if p > 0:
                f.line(pts[:2] if p < .5 else pts, PANEL, 10)
            f.text(x + 175, y + 34, h, 50, INK, "Bold", "la", display=True); f.text(x + 175, y + 102, s, 34, MUTED, "Medium", "la")
    k = back(prog(t, 2.7, .4))
    if k > 0:
        f.text(W / 2, 1200, "Save it. Send it.", 72 * k, BRAND, "Bold", "mm", display=True)
        T(f, W / 2, 1275, "@pakistaninvestor", 38, GOLD, "Bold", display=False)


DRAW = [s_hook, s_shop, s_formula, s_race, s_test, s_end]


def frame(t: float) -> Image.Image:
    i = next((i for i, (a, b) in enumerate(SCENES) if a <= t < b), len(SCENES) - 1)
    f = Frame()
    DRAW[i](f, t)
    # scene change: the new scene slides over the old one
    if i and t - SCENES[i][0] < .3:
        k = ease_io((t - SCENES[i][0]) / .3)
        o = Frame(); DRAW[i - 1](o, SCENES[i][0] - 1e-3)
        dx = int(W * SS * k); im = Image.new("RGB", f.im.size, PAPER)
        im.paste(o.im, (-dx, 0)); im.paste(f.im, (W * SS - dx, 0)); f.im.paste(im)
    brandbar(f, t); subtitle(f, t)
    f.text(W / 2, 1532, "For information only, not investment advice", 23, MUTED, "Medium", "mm")
    return f.out()


def _raw(i):
    return frame(i / FPS).tobytes()


def sound(path: Path, sr=44100):
    """Quiet effects on the movements (soft taps, a tick per year, a chime on the answers); the voice goes on top."""
    x = np.zeros(int(TOTAL * sr))

    def add(t0, freq, dur, amp, harm=(1, .35, .12)):
        n = int(dur * sr); tt = np.arange(n) / sr; e = np.exp(-tt * 5 / dur) * np.minimum(1, tt / .004)
        s = sum(h * np.sin(2 * np.pi * freq * (j + 1) * tt) for j, h in enumerate(harm)) * e * amp
        i = int(t0 * sr); m = min(n, len(x) - i); x[i:i + m] += s[:m]
    for t0 in (.15, .55, 1.15, 7.0, 7.7, 9.6, 15.8, 16.8, 20.4, 23.6, 32.6, 37.2, 37.75, 38.3):
        add(t0, 196, .22, .16)
    for i in range(5):
        add(11.55 + .52 * i, 523 * 2 ** (i * 2 / 12), .35, .13)
    for i in range(25):
        add(20.6 + 2.4 * i / 25, 880, .05, .05)
    for i in range(5):
        add(23.7 + .2 * i, 880, .06, .07)
    for t0 in (14.25, 26.65, 39.55):
        for d, q in ((0, 523), (.08, 659), (.16, 784)):
            add(t0 + d, q, .9, .10)
    add(4.25, 147, .4, .16); add(30.0, 147, .4, .16)
    x = np.tanh(x) * .9
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype("<i2").tobytes())


def render(path: Path):
    wav = path.with_suffix(".wav"); sound(wav)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for b in pool.imap(_raw, range(int(TOTAL * FPS)), chunksize=8):
            p.stdin.write(b)
    p.stdin.close(); assert p.wait() == 0; wav.unlink()


if __name__ == "__main__":
    if sys.argv[1] == "--still":
        frame(float(sys.argv[2])).save(sys.argv[3])
    else:
        render(Path(sys.argv[1]))
