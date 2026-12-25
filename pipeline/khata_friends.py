"""Hisaab Kitaab page 3: three friends, one share. A mystery (why did Bilal get less?) that teaches dividend, filer tax and the
ex-date fall. build(K) puts everything on the page of khata.py (K) and returns the camera, captions, moving pictures and sounds.
Times are seconds of reels/three-friends.json, take 1 (Algieba, 'ur') at 1.12x; SPEED then tightens everything to 1.18x."""
from __future__ import annotations

import math
from functools import lru_cache

SPEED = 1.12 / 1.18
TOTAL = 43.6 * SPEED
SKIN, SKIN2, HAIR = (226, 172, 128), (206, 148, 104), (38, 30, 28)


def back(x):                                           # settle with a small overshoot
    x = min(1, max(0, x)); return 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2


def build(K):
    write, draw, lay, cv, fin, tx, letter, sticky, tape, badge, ribbon, bundle, label, strip, coin = (getattr(K, n) for n in "write draw lay cv fin tx letter sticky tape badge ribbon bundle label strip coin".split())
    RED, GREEN, BLUE, CREAM, GOLD, CORAL, MINT, SUN = K.RED, K.GREEN, K.BLUE, K.CREAM, K.GOLD, K.CORAL, K.MINT, K.SUN
    small = lambda im, z: im.resize((max(1, int(im.width * z)), max(1, int(im.height * z))), K.Image.LANCZOS)

    @lru_cache(None)
    def guy(who, mood, blink=False):
        """A friend cut from paper. Moods: calm, happy, sad, sly, shock."""
        im, d, k = cv(440, 540); E = lambda x0, y0, x1, y1, f: d.ellipse([x0 * k, y0 * k, x1 * k, y1 * k], fill=f); P = lambda q, f: d.polygon([(x * k, y * k) for x, y in q], fill=f)
        L = lambda q, f, w: (d.line([(x * k, y * k) for x, y in q], fill=f, width=int(w * k), joint="curve"), [E(x - w / 2, y - w / 2, x + w / 2, y + w / 2, f) for x, y in (q[0], q[-1])]); A = lambda b, a0, a1, f, w: d.arc([v * k for v in b], a0, a1, fill=f, width=int(w * k))
        c, dk = {"ali": ((38, 156, 92), (22, 118, 66)), "bilal": ((226, 96, 74), (184, 66, 50)), "hamza": ((86, 116, 214), (58, 84, 172))}[who]
        if mood == "happy":                            # arms up
            for s in (-1, 1):
                L([(220 + s * 110, 420), (220 + s * 176, 320), (220 + s * 168, 196)], dk, 50); E(220 + s * 168 - 27, 146, 220 + s * 168 + 27, 204, SKIN)
        d.rounded_rectangle([96 * k, 372 * k, 344 * k, 600 * k], 66 * k, fill=c); d.rectangle([184 * k, 330 * k, 256 * k, 392 * k], fill=SKIN2); P([(178, 374), (262, 374), (220, 430)], SKIN2)
        L([(178, 376), (220, 432), (262, 376)], dk, 12); L([(220, 436), (220, 520)], dk, 5)
        for y in (456, 490):
            E(214, y, 226, y + 12, CREAM)
        for x in (100, 318):
            E(x, 226, x + 34, 278, SKIN2)
        E(112, 104, 328, 356, SKIN)
        if who == "ali":                               # side parting
            d.pieslice([106 * k, 86 * k, 334 * k, 300 * k], 180, 360, fill=HAIR); P([(110, 190), (110, 236), (126, 214), (150, 200), (232, 176), (300, 208), (330, 236), (330, 180)], HAIR); E(130, 172, 330, 262, SKIN); P([(120, 200), (240, 150), (318, 200), (318, 172), (220, 120), (120, 160)], HAIR)
        elif who == "bilal":                           # curls and a short beard
            d.pieslice([112 * k, 150 * k, 328 * k, 358 * k], 8, 172, fill=(64, 46, 40)); E(142, 196, 298, 330, SKIN)
            for x, y, q in ((128, 170, 36), (152, 128, 40), (192, 104, 42), (236, 100, 42), (278, 118, 40), (308, 160, 36), (220, 132, 40), (174, 146, 32), (264, 146, 32)):
                E(x - q, y - q, x + q, y + q, HAIR)
        else:                                          # spikes
            P([(108, 214), (100, 140), (136, 156), (140, 88), (182, 122), (208, 66), (240, 116), (286, 76), (296, 134), (340, 120), (332, 214), (300, 190), (220, 176), (140, 190)], (78, 48, 30))
        for s in (-1, 1):
            x = 220 + s * 46; y = 236
            if blink or (mood == "sly" and s == 1):
                A((x - 20, y - 12, x + 20, y + 14), 20, 160, HAIR, 7)
            elif mood == "happy":
                A((x - 21, y - 8, x + 21, y + 26), 195, 345, HAIR, 9)
            else:
                q = 25 if mood == "shock" else 20; E(x - q, y - q, x + q, y + q, (255, 255, 255)); o = {"sad": (0, 6), "sly": (8, 0), "shock": (0, 0)}.get(mood, (0, 1)); z = 8 if mood == "shock" else 11; E(x + o[0] - z, y + o[1] - z, x + o[0] + z, y + o[1] + z, HAIR); E(x + o[0] - 6, y + o[1] - 7, x + o[0], y + o[1] - 1, (255, 255, 255))
            b = {"calm": (200, 198), "happy": (190, 196), "sad": (190, 208), "sly": (206, 194), "shock": (176, 182)}[mood]      # inner, outer height
            L([(220 + s * 22, b[0]), (220 + s * 72, b[1])], HAIR, 9)
        A((206, 252, 236, 282), 30, 150, SKIN2, 7)
        if mood == "happy":
            d.chord([176 * k, 258 * k, 264 * k, 332 * k], 0, 180, fill=(150, 40, 40)); d.rectangle([188 * k, 295 * k, 252 * k, 304 * k], fill=(255, 255, 255))
        elif mood == "sad":
            A((186, 304, 254, 348), 200, 340, (110, 40, 36), 9)
        elif mood == "shock":
            E(200, 288, 240, 338, (120, 36, 36))
            for x in (118, 322):
                E(x - 30, 270, x + 30, 336, SKIN); L([(x, 330), (x + (-26 if x < 220 else 26), 430)], dk, 46)
        else:
            A((180, 266, 260, 318), 25 if mood == "calm" else 5, 155 if mood == "calm" else 120, (110, 40, 36), 9)
        return fin(im.crop((0, 0, im.width, int(536 * k))), 13)

    @lru_cache(None)
    def plate(s, c):
        im, d, k = cv(250, 104); d.rounded_rectangle([6 * k, 6 * k, 244 * k, 98 * k], 22 * k, fill=c); tx(d, k, 125, 50, s, 56, CREAM); return fin(im, 7)

    @lru_cache(None)
    def money(v, c):
        s = f"{v:,}"; im, d, k = cv(470, 190); tx(d, k, 235, 92, s, 150, c, "pen"); return fin(im, 10)

    def firm():
        im, d, k = cv(520, 560); R = lambda x0, y0, x1, y1, f, q=0: d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], q * k, fill=f)
        R(80, 90, 440, 540, (70, 112, 190), 10); R(80, 90, 150, 540, (54, 90, 160), 10); R(40, 280, 200, 540, (96, 142, 220), 8); R(320, 240, 480, 540, (96, 142, 220), 8)
        for x0, x1, y0 in ((168, 312, 180), (56, 190, 310), (336, 470, 270)):
            for y in range(y0, 470, 62):
                for x in range(x0, x1 - 30, 46):
                    R(x, y, x + 32, y + 40, (255, 232, 150) if (x * 7 + y * 3) % 5 < 3 else (196, 224, 248), 4)
        R(214, 462, 306, 540, (30, 48, 92), 6); R(130, 24, 390, 126, (30, 60, 130), 14); tx(d, k, 260, 74, "کمپنی", 60, SUN); R(20, 536, 500, 552, (120, 128, 122), 6); return fin(im, 14)

    def cloud():
        im, d, k = cv(470, 330); q = ((110, 170, 90), (190, 110, 96), (300, 105, 90), (370, 175, 82), (240, 190, 110), (150, 205, 70), (330, 215, 70))
        for g, f in ((8, (120, 160, 220)), (0, (255, 255, 255))):
            for x, y, z in q:
                d.ellipse([(x - z - g) * k, (y - z - g) * k, (x + z + g) * k, (y + z + g) * k], fill=f)
            for x, y, z in ((110, 285, 20), (70, 316, 11)):
                d.ellipse([(x - z - g / 2) * k, (y - z - g / 2) * k, (x + z + g / 2) * k, (y + z + g / 2) * k], fill=f)
        tx(d, k, 240, 118, "مفت کے", 62, BLUE); tx(d, k, 240, 222, "پیسے!", 66, (196, 132, 16)); return fin(im, 4)

    LIVE, FX, SHAKE = [], [], []

    def live(t0, t1, fn):
        LIVE.append((t0, t1, fn))

    def person(who, x, y, t0, t1, moods, z=1.0, jumps=(), slide=0):
        """Breathes, blinks, changes mood and jumps."""
        def fn(t):
            m = [q for a, q in moods if a <= t][-1]; since = t - [a for a, q in moods if a <= t][-1]; bl = (t * 1.0 + len(who)) % 2.7 < .12
            e = back((t - t0) / .4) if t0 > 0 else 1; pop = 1 + .10 * math.exp(-since * 7) * math.cos(since * 22) if since < 1 and t > .6 else 1
            dy = -5 * math.sin(t * 2.6 + len(who)); rot = 1.6 * math.sin(t * 1.9 + len(who))
            for j in jumps:
                if j < t < j + .9:
                    u = (t - j) / .45; dy -= 62 * abs(math.sin(math.pi * u)) * (1 if u < 1 else .45)
            if m == "sad":
                dy += 10 * min(1, since * 3); rot = 2.2 * math.sin(t * 2.4) - 2
            if m == "shock" and since < .8:
                rot += 4 * math.sin(since * 50) * (1 - since / .8)
            return [(guy(who, m, bl), x + slide * (1 - e), y + dy, z * pop * (e if not slide else 1), rot)]
        live(t0, t1, fn)

    def count(x, y, v, c, t0, t1, dur=.7, z=1.0):
        live(t0, t1, lambda t: [(money(int(round(v * (1 - (1 - min(1, (t - t0) / dur)) ** 3) / 50)) * 50, c), x, y, z * (back((t - t0) / .25) + .10 * math.exp(-max(0, t - t0 - dur) * 8) * (t > t0 + dur)), 0)])
        FX.extend((t0 + dur * i / 9, "tick") for i in range(9))

    def rain(x, y, t0, n=16):
        r = [(math.sin(i * 12.9) * 175, (i * 37 % 100) / 100 * .7, i * 53 % 360, .5 + (i * 29 % 10) / 32) for i in range(n)]
        cn = coin(52)
        live(t0, t0 + 1.9, lambda t: [(cn, x + a, y - 560 + 900 * u * u + 160 * u, z, q + 260 * u) for a, d, q, z in r if 0 < (u := (t - t0 - d) / 1.0) < 1])
        FX.extend((t0 + .5 + .16 * i, "coin") for i in range(6))

    T = 43.6
    # 1 the mystery
    lay(label(), 545, 215, -2); write("ایک ہی شیئر", 545, 432, 128, -1.5, .35, BLUE, anchor="c")
    person("ali", 800, 850, -1, 12.0, ((-1, "calm"), (5.3, "happy")), .92, (5.4, 6.2)); person("bilal", 290, 850, -1, 12.0, ((-1, "calm"), (7.9, "sad")), .92)
    lay(plate("علی", (22, 118, 66)), 800, 1135, -2, -2); lay(plate("بلال", (196, 70, 52)), 290, 1135, -2, 2)
    count(800, 1285, 8500, GREEN, 5.4, 12); rain(800, 850, 5.35); count(290, 1285, 7000, RED, 7.85, 12)
    im, d, k = cv(600, 300); d.rounded_rectangle([14 * k, 14 * k, 586 * k, 286 * k], 60 * k, fill=(214, 40, 44)); tx(d, k, 300, 150, "کیوں؟", 128, SUN); why = fin(im, 15)
    live(8.6, 12, lambda t: [(why, 545, 455, (1 + 1.1 * (1 - min(1, (t - 8.6) / .16)) ** 2) * (1 + .02 * math.sin(t * 9)), -7 + 1.5 * math.sin(t * 5))]); FX.append((8.74, "stamp")); SHAKE.append(8.75)
    # 2 the share pays
    write("دونوں نے لگائے", 545, 1600, 104, 9.95, 10.7, anchor="c"); lay(small(bundle("1"), 1.1), 800, 1765, 10.75, 2); lay(small(bundle("1"), 1.1), 290, 1765, 11.0, -2)
    lay(firm(), 545, 2120, 11.9, 0, dur=.32); cn = coin(50)

    def pay(t):
        out = []
        for i in range(20):
            u = (t - 13.2 - .045 * (i // 2)) / .6; s = 1 if i % 2 else -1
            if 0 < u < 1:
                out.append((cn, 545 + s * 262 * u, 2060 - 250 * math.sin(math.pi * u) + 415 * u, 1, 300 * u))
        return out
    live(13.2, 14.6, pay); FX.extend((13.75 + .09 * i, "coin") for i in range(6))
    for x in (800, 290):
        count(x, 2490, 10000, (196, 132, 16), 13.7, 24, .6, .86)
    lay(ribbon("ڈیویڈنڈ"), 545, 2660, 15.25, -1.5, dur=.32)
    # 3 the tax
    for x, c, r in ((795, MINT, 1.2), (290, CORAL, -1.2)):
        lay(sticky(470, 800, c), x, 3390, 16.45, r); lay(tape(), x, 2992, 16.5, 3, "quiet")
    person("ali", 640, 3010, 16.6, 32, ((0, "calm"), (17.3, "happy")), .5, (17.4,)); person("bilal", 135, 3010, 16.8, 32, ((0, "calm"), (20.5, "sad")), .5)
    write("فائلر", 1000, 3110, 104, 17.25, 17.75); write("نان فائلر", 515, 3115, 80, 20.2, 20.75)
    c1 = coin(38); hw = c1.width // 2; half1, half2 = c1.copy(), c1.copy(); half1.paste((0, 0, 0, 0), (0, 0, hw, c1.height)); half2.paste((0, 0, 0, 0), (hw, 0, c1.width, c1.height))

    def purse(x0, gone, t0):
        def fn(t):
            out = []
            for i in range(10):
                x, y = x0 + 172 - 86 * (i % 5), 3275 + 90 * (i // 5); ld = 16.75 + .035 * i
                if t < ld:
                    continue
                e = back((t - ld) / .2); j = 9 - i; f = 1 if j < int(gone) else .5 if j < gone else 0; u = max(0, t - t0 - .16 * j)
                fly = lambda im: (im, x + 40 * u * (1 if j % 2 else -1), y - 330 * u + 1500 * u * u, 1, 260 * u)
                if f == 1:
                    out.append(fly(c1) if u else (c1, x, y, e, 0))
                elif f == .5:
                    out += [(half1, x, y, 1, 0), fly(half2)] if u else [(c1, x, y, e, 0)]
                else:
                    out.append((c1, x, y, e, 0))
            return [q for q in out if q[2] < 4300]
        live(16.7, 32, fn); FX.extend((t0 + .16 * j, "coin") for j in range(math.ceil(gone)))
    purse(795, 1.5, 18.75); purse(290, 3, 21.4)
    for x, v, t in ((795, 1500, 18.9), (290, 3000, 21.45)):
        write("ٹیکس کٹا", x, 3490, 76, t - .75, t - .1, anchor="c"); count(x + (45 if x > 500 else -45), 3650, v, RED, t, 32, .5, .8)
    im, d, k = cv(300, 300); pts = [(150 + (138 if i % 2 else 116) * math.cos(i * math.pi / 16), 150 + (138 if i % 2 else 116) * math.sin(i * math.pi / 16)) for i in range(32)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=(206, 44, 44)); tx(d, k, 150, 112, "2x", 110, SUN, "uib"); tx(d, k, 150, 194, "ڈبل", 54, CREAM); dbl = fin(im, 11)
    live(22.65, 32, lambda t: [(dbl, 545, 3625, .82 + 1.2 * (1 - min(1, (t - 22.65) / .15)) ** 2, -12)]); FX.append((22.78, "stamp")); SHAKE.append(22.8)
    lay(strip("Tax rates 2026-27, most companies"), 545, 3825, 17, 0, "quiet")
    # 4 Hamza's trick
    write("تیسرا دوست", 985, 4075, 104, 24.1, 24.85); person("hamza", 330, 4420, 24.6, 39, ((0, "calm"), (25.8, "sly"), (32.45, "shock")), 1.0, (28.9,), slide=-700)
    lay(plate("حمزہ", (58, 84, 172)), 330, 4730, 25.0, -2)
    im, d, k = cv(280, 270); d.rounded_rectangle([8 * k, 8 * k, 272 * k, 262 * k], 26 * k, fill=(255, 255, 255)); d.rounded_rectangle([8 * k, 8 * k, 272 * k, 86 * k], 26 * k, fill=(214, 40, 44)); d.rectangle([8 * k, 56 * k, 272 * k, 86 * k], fill=(214, 40, 44)); tx(d, k, 140, 46, "ڈیویڈنڈ سے", 34, CREAM); tx(d, k, 140, 142, "ایک دن", 62, (40, 44, 42)); tx(d, k, 140, 218, "پہلے", 56, (214, 40, 44)); lay(fin(im, 8), 810, 4270, 27.0, 5)
    cl = cloud(); live(28.55, 39, lambda t: [(cl, 800, 4590 + 7 * math.sin(t * 2.2), back((t - 28.55) / .35), 1.5 * math.sin(t * 1.7))])
    # the next day
    write("اگلے دن", 985, 4895, 96, 30.75, 31.4); draw([(140, 4860), (140, 5270), (960, 5270)], 7, 31.45, 31.85)
    draw([(170, 4985), (230, 4970), (300, 4992), (370, 4972), (440, 4985), (490, 4978)], 13, 31.9, 32.3, GREEN, 2); draw([(490, 4978), (505, 5150)], 15, 32.35, 32.55, RED, 1); draw([(505, 5150), (570, 5162), (640, 5144), (720, 5160), (800, 5148), (880, 5156)], 13, 32.6, 33.0, RED, 2)
    SHAKE.append(32.5); FX.append((32.5, "stamp")); write("قیمت", 330, 5060, 66, 33.05, 33.35, GREEN, anchor="c"); write("ڈیویڈنڈ جتنی کمی", 960, 5060, 70, 33.5, 34.75, RED)
    write("مفت کا پیسہ", 985, 5425, 112, 35.3, 36.4); no = badge((206, 44, 44), "نہیں", False); live(36.85, 44, lambda t: [(no, 210, 5420, .9 + 1.2 * (1 - min(1, (t - 36.85) / .15)) ** 2, 10)]); FX.append((36.98, "stamp")); SHAKE.append(37.0)
    # 5 who are you?
    write("آپ کون ہیں؟", 545, 5880, 140, 38.0, 39.3, RED, anchor="c")
    for who, x, t, m, nm, c in (("ali", 865, 39.75, "happy", "علی", (22, 118, 66)), ("bilal", 545, 40.35, "sad", "بلال", (196, 70, 52)), ("hamza", 225, 40.95, "sly", "حمزہ", (58, 84, 172))):
        person(who, x, 6240, 37.6, T + 1, ((0, "calm"), (t, m)), .74, (t,)); lay(plate(nm, c), x, 6475, t, 2 if x == 545 else -2)
    im, d, k = cv(720, 130); d.rounded_rectangle([8 * k, 8 * k, 712 * k, 122 * k], 57 * k, fill=GOLD); tx(d, k, 360, 62, "کمنٹ میں بتائیں", 50, (60, 36, 0)); ask = fin(im, 9)
    live(41.6, T + 1, lambda t: [(ask, 545, 6620, back((t - 41.6) / .3) * (1 + .03 * math.sin((t - 41.6) * 8)), 0)])

    CAM = [(0, 806), (4.5, 806), (5.0, 960), (8.3, 960), (8.6, 830), (9.5, 830), (10.1, 1980), (11.7, 2010), (12.2, 2110), (16.1, 2150), (16.9, 3360), (23.5, 3380), (24.3, 4350), (30.2, 4380), (30.9, 5020), (34.8, 5050), (35.5, 5130), (37.4, 5150), (38.2, 6260), (45, 6300)]
    FOC = [(0, 545, .925), (.5, 545, .925), (4.4, 545, .96), (4.95, 740, 1.22), (6.5, 740, 1.24), (6.95, 350, 1.22), (8.45, 350, 1.24), (8.65, 545, 1.0), (9.5, 545, .96), (10.1, 545, .925), (17.0, 545, .925), (17.5, 700, 1.08), (19.7, 700, 1.09), (20.2, 390, 1.08), (22.3, 390, 1.09),
           (22.7, 545, .94), (24.3, 545, .925), (25.6, 480, 1.0), (28.3, 545, .95), (31.0, 545, .925), (32.3, 545, .94), (32.5, 545, 1.03), (34.0, 545, .95), (38.2, 545, .925), (39.7, 545, .925), (45, 545, .95)]
    CAPS = [(0, 1.8, "Ali aur Bilal ne *ek hi share* khareeda"), (1.85, 4.4, "Ek hi din, *ek hi price* par"), (4.6, 6.6, "Ali ko mile *8,500*"), (6.8, 8.5, "Aur Bilal ko sirf *7,000*"), (8.55, 9.7, "*Kyun?*"), (9.9, 11.9, "Dono ne *1-1 lakh* lagaye thay"), (12.0, 14.9, "Company ne munafe se *10,000* ka hissa diya"),
            (15.1, 16.75, "Isi ko *dividend* kehte hain"), (16.9, 18.05, "Lekin Ali *filer* hai"), (18.1, 20.0, "Us ka tax kata: *1,500*"), (20.15, 21.0, "Bilal filer *nahi*"), (21.05, 22.5, "Us ka kata: *3,000*"), (22.55, 23.6, "*Poora double!*"), (23.9, 25.6, "Ab aaya teesra dost, *Hamza*"),
            (25.7, 28.55, "Socha: dividend se *ek din pehle* khareedo"), (28.6, 30.4, "Aur *muft ke paise* le lo"), (30.6, 33.4, "Lekin agle din *price hi gir gayi*"), (33.5, 35.5, "Taqreeban utni hi, *jitna dividend* tha"), (35.65, 37.6, "Muft ka paisa *hota hi nahi*"), (37.8, 39.6, "To batayein, *aap kaun hain?*"), (39.7, 46, "Ali, Bilal ya Hamza? *Comment karein*")]
    v = SPEED
    for it in K.ITEMS:
        it.t0 *= v; it.t1 *= v
    return {"CAM": [(a * v, y) for a, y in CAM], "FOC": [(a * v, x, z) for a, x, z in FOC], "CAPS": [(a * v, b * v, s) for a, b, s in CAPS], "FX": [(a * v, q) for a, q in FX], "SHAKE": [a * v for a in SHAKE], "LIVE": [(a * v, b * v, fn) for a, b, fn in LIVE], "V": v}
