"""'PSX in 60 Seconds' vertical reel (1080x1920, 30 fps MP4) from the day's closing data.

Same brand as the cards (paper, brand green, gold, Inter). Drawn frame by frame with PIL at 2x and scaled down (smooth
lines), piped to ffmpeg (H.264, yuv420p, faststart: plays on Instagram / WhatsApp / Telegram). No stock footage, no
generated imagery: every shape is a number from the session.

Scenes: intro, KSE-100 (counter + intraday line drawn as it happened), breadth, who moved the index (points),
top gainers / losers, sectors, why it moved, outro. `collect()` reads scstrade's live view + our intraday path;
`render(data, path)` writes the file. CLI: python -m pipeline reel [--out out/reel.mp4] [--send].
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .common import ROOT, log

W, H, FPS, SS = 1080, 1920, 30, 2
PAPER, INK, MUTED, BRAND, GOLD = (247, 245, 239), (20, 40, 28), (110, 120, 112), (29, 92, 54), (184, 134, 42)
UP, DOWN, FLAT, LINE, PANEL = (26, 138, 74), (200, 55, 47), (138, 146, 140), (226, 222, 210), (255, 255, 255)
FONTS = ROOT / "assets" / "fonts"
_F: dict = {}


def font(size: float, weight: str = "Regular", display: bool = False) -> ImageFont.FreeTypeFont:
    name = f"{'InterDisplay' if display else 'Inter'}-{weight}.otf"
    key = (name, int(size * SS))
    if key not in _F:
        p = FONTS / name
        if not p.exists():
            p = FONTS / f"Inter-{weight}.otf"
        _F[key] = ImageFont.truetype(str(p), max(1, int(size * SS)))
    return _F[key]


# ---------------------------------------------------------------- easing / timing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):          # ease-out cubic
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def prog(t, t0, dur):
    return clamp((t - t0) / dur) if dur > 0 else float(t >= t0)


def mix(c1, c2, a):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * a)) for i in range(3))


def col(v):
    return UP if v > 0 else DOWN if v < 0 else FLAT


def sgn(v, d=2, unit="%"):
    return f"{'+' if v > 0 else '-' if v < 0 else ''}{abs(v):,.{d}f}{unit}"


# ---------------------------------------------------------------- drawing helpers (1080 coordinates)
class Frame:
    def __init__(self):
        self.im = Image.new("RGB", (W * SS, H * SS), PAPER)
        self.d = ImageDraw.Draw(self.im)

    def rect(self, x0, y0, x1, y1, fill, r=0):
        if x1 <= x0 or y1 <= y0:
            return
        box = [x0 * SS, y0 * SS, x1 * SS, y1 * SS]
        if r:
            self.d.rounded_rectangle(box, radius=r * SS, fill=fill)
        else:
            self.d.rectangle(box, fill=fill)

    def text(self, x, y, s, size, fill=INK, weight="Regular", anchor="la", alpha=1.0, display=False):
        if alpha <= 0:
            return
        c = mix(PAPER, fill, alpha) if alpha < 1 else fill
        self.d.text((x * SS, y * SS), s, font=font(size, weight, display), fill=c, anchor=anchor)

    def tw(self, s, size, weight="Regular", display=False):
        return self.d.textlength(s, font=font(size, weight, display)) / SS

    def line(self, pts, fill, w=3):
        if len(pts) >= 2:
            self.d.line([(x * SS, y * SS) for x, y in pts], fill=fill, width=int(w * SS), joint="curve")

    def dot(self, x, y, r, fill):
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=fill)

    def dashed(self, x0, x1, y, fill, dash=12, gap=10, w=2):
        x = x0
        while x < x1:
            self.line([(x, y), (min(x1, x + dash), y)], fill, w)
            x += dash + gap

    def out(self):
        return self.im.resize((W, H), Image.LANCZOS)


def logo(f: Frame, x, y, s=64):
    f.rect(x, y, x + s, y + s, BRAND, r=s * 0.22)
    f.text(x + s / 2, y + s / 2 + 1, "PI", s * 0.46, GOLD, "Bold", anchor="mm", display=True)


def chrome(f: Frame, d: dict, t: float, total: float):
    f.rect(0, 0, W, 14, BRAND)
    logo(f, 60, 58, 62)
    f.text(140, 66, "PAKISTAN INVESTORS", 26, BRAND, "Bold")
    f.text(140, 100, "PSX in 60 Seconds", 22, MUTED, "Medium")
    f.text(W - 60, 80, d["day"], 24, INK, "SemiBold", anchor="rm")
    f.rect(60, 152, W - 60, 154, LINE)
    # progress
    f.rect(60, H - 70, W - 60, H - 66, LINE)
    f.rect(60, H - 70, 60 + (W - 120) * clamp(t / total), H - 66, GOLD)
    f.text(60, H - 112, "@pakistaninvestor", 22, MUTED, "Medium")
    f.text(W - 60, H - 112, "Info only, not investment advice", 20, MUTED, anchor="ra")


def appear(t, t0, t1, fade=0.35):
    """0..1 opacity of a scene shown from t0 to t1 (fade in and out)."""
    return min(ease(prog(t, t0, fade)), 1 - ease(prog(t, t1 - fade, fade)))


def kicker(f, y, s, a, color=GOLD):
    f.text(60, y, s.upper(), 24, color, "Bold", alpha=a)


# ---------------------------------------------------------------- scenes
def s_intro(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    off = 40 * (1 - ease(prog(t, t0, 0.7)))
    f.text(60, 520 + off, "Market close", 34, GOLD, "SemiBold", alpha=a)
    f.text(60, 580 + off, "PSX in", 130, INK, "Bold", alpha=a, display=True)
    f.text(60, 730 + off, "60 seconds", 130, BRAND, "Bold", alpha=a, display=True)
    w_ = (W - 120) * ease(prog(t, t0 + 0.4, 0.9))
    f.rect(60, 920, 60 + w_, 928, GOLD)
    f.text(60, 980, d["date_long"], 34, MUTED, "Medium", alpha=a)


def s_index(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "KSE-100 index", a)
    p = ease_io(prog(t, t0 + 0.2, 2.2))
    v = d["prev"] + (d["close"] - d["prev"]) * p
    f.text(60, 262, f"{v:,.0f}", 150, INK, "Bold", alpha=a, display=True)
    pa = a * ease(prog(t, t0 + 1.6, 0.6))
    c = col(d["chg"])
    pill = f"{'▲' if d['chg'] > 0 else '▼' if d['chg'] < 0 else ''} {sgn(d['chg'], 0, ' pts')}   {sgn(d['pct'])}"
    pw = f.tw(pill, 40, "Bold") + 56
    if pa > 0:
        f.rect(60, 460, 60 + pw, 536, mix(PAPER, c, pa * 0.12), r=38)
        f.text(88, 498, pill, 40, c, "Bold", anchor="lm", alpha=pa)
    # intraday chart
    pts = d["path"]
    x0, x1, y0, y1 = 80, W - 80, 640, 1280
    f.rect(60, 600, W - 60, 1330, mix(PAPER, PANEL, a), r=28)
    if pts and a > 0:
        lo = min(min(v for _, v in pts), d["prev"])
        hi = max(max(v for _, v in pts), d["prev"])
        pad = (hi - lo) * 0.12 or 1
        lo, hi = lo - pad, hi + pad
        X = lambda i: x0 + (x1 - x0) * i / max(1, len(pts) - 1)  # noqa: E731
        Y = lambda v: y1 - (y1 - y0) * (v - lo) / (hi - lo)  # noqa: E731
        yp = Y(d["prev"])
        f.dashed(x0, x1, yp, mix(PAPER, FLAT, a), w=2)
        f.text(x1, yp - 10, f"Previous close {d['prev']:,.0f}", 20, FLAT, "Medium", anchor="rb", alpha=a)
        k = int(len(pts) * ease_io(prog(t, t0 + 0.4, 3.6)))
        seg = [(X(i), Y(v)) for i, (_, v) in enumerate(pts[:max(2, k)])]
        last = pts[max(1, k) - 1][1]
        f.line(seg, mix(PAPER, col(last - d["prev"]), a), w=5)
        if k >= 2:
            f.dot(*seg[-1], 10, col(last - d["prev"]))
            if k < len(pts):
                f.text(seg[-1][0] - 16, seg[-1][1] - 18, pts[k - 1][0], 22, MUTED, "Medium", anchor="rb", alpha=a)
        for lab, tm in (("09:30", 0), ("13:00", len(pts) // 2), ("Close", len(pts) - 1)):
            f.text(X(tm), y1 + 30, lab, 20, MUTED, anchor="ma", alpha=a)
        ra = a * ease(prog(t, t0 + 4.0, 0.6))
        if ra > 0:
            ih, il = max(range(len(pts)), key=lambda i: pts[i][1]), min(range(len(pts)), key=lambda i: pts[i][1])
            f.dot(X(ih), Y(pts[ih][1]), 7, GOLD)
            f.text(X(ih), Y(pts[ih][1]) - 16, f"High {d['high']:,.0f}", 22, INK, "SemiBold", anchor="mb", alpha=ra)
            f.dot(X(il), Y(pts[il][1]), 7, GOLD)
            f.text(X(il), Y(pts[il][1]) + 18, f"Low {d['low']:,.0f}", 22, INK, "SemiBold", anchor="ma", alpha=ra)
    sa = a * ease(prog(t, t0 + 4.3, 0.6))
    f.text(60, 1400, "Day range", 26, MUTED, "Medium", alpha=sa)
    f.text(60, 1440, f"{d['low']:,.0f}  to  {d['high']:,.0f}", 44, INK, "Bold", alpha=sa)
    f.text(W - 60, 1400, "Swing in the day", 26, MUTED, "Medium", anchor="ra", alpha=sa)
    f.text(W - 60, 1440, f"{d['high'] - d['low']:,.0f} pts", 44, INK, "Bold", anchor="ra", alpha=sa)


def s_breadth(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "Market breadth", a)
    f.text(60, 262, "KSE-100 stocks", 64, INK, "Bold", alpha=a, display=True)
    n = max(1, d["up"] + d["dn"] + d["flat"])
    p = ease_io(prog(t, t0 + 0.3, 1.6))
    y = 440
    for lab, v, c in (("Went up", d["up"], UP), ("Went down", d["dn"], DOWN), ("Unchanged", d["flat"], FLAT)):
        f.text(60, y, lab, 34, INK, "SemiBold", alpha=a)
        f.text(W - 60, y - 6, f"{round(v * p)}", 64, c, "Bold", anchor="ra", alpha=a, display=True)
        f.rect(60, y + 80, W - 60, y + 112, mix(PAPER, LINE, a), r=16)
        f.rect(60, y + 80, 60 + (W - 120) * v / n * p, y + 112, mix(PAPER, c, a), r=16)
        y += 220
    # 100 dots, one per KSE-100 stock, filling in order: up, down, unchanged
    cols = [UP] * d["up"] + [DOWN] * d["dn"] + [FLAT] * d["flat"]
    k = int(len(cols) * ease_io(prog(t, t0 + 0.5, 1.8)))
    for i in range(min(100, len(cols))):
        x, yy = 120 + (i % 10) * 93, 1290 + (i // 10) * 48
        f.dot(x, yy, 16, mix(PAPER, cols[i] if i < k else LINE, a))
    ra = a * ease(prog(t, t0 + 2.0, 0.6))
    msg = ("More stocks rose than fell" if d["up"] > d["dn"] else
           "More stocks fell than rose" if d["dn"] > d["up"] else "As many rose as fell")
    f.text(60, 1180, msg, 40, INK, "SemiBold", alpha=ra)


RH = 132


def _bars(f, rows, t, t0, a, y, label_fmt, unit, scale_max):
    """Diverging bars from the centre: rows = [(label, value)]; room left for the value label on the outside."""
    cx = W / 2
    for i, (lab, v) in enumerate(rows):
        p = ease(prog(t, t0 + 0.12 * i, 0.8))
        ba = a * p
        if ba <= 0:
            y += RH
            continue
        L = max(8, (W / 2 - 230) * abs(v) / scale_max) * p
        c = col(v)
        if v >= 0:
            f.rect(cx, y, cx + L, y + 80, mix(PAPER, c, ba), r=12)
            f.text(cx - 22, y + 40, lab, 38, INK, "Bold", anchor="rm", alpha=ba)
            f.text(cx + L + 16, y + 40, label_fmt(v), 32, c, "Bold", anchor="lm", alpha=ba)
        else:
            f.rect(cx - L, y, cx, y + 80, mix(PAPER, c, ba), r=12)
            f.text(cx + 22, y + 40, lab, 38, INK, "Bold", anchor="lm", alpha=ba)
            f.text(cx - L - 16, y + 40, label_fmt(v), 32, c, "Bold", anchor="rm", alpha=ba)
        y += RH
    return y


def s_movers(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "Who moved the index", a)
    f.text(60, 262, "Index points", 64, INK, "Bold", alpha=a, display=True)
    rows = d["lift"] + d["drag"]
    m = max([abs(v) for _, v in rows] or [1])
    f.rect(W / 2 - 1, 450, W / 2 + 1, 470 + RH * len(rows), mix(PAPER, LINE, a))
    f.text(W / 2 + 22, 430, "LIFTED", 26, UP, "Bold", anchor="lb", alpha=a)
    f.text(W / 2 - 22, 430, "DRAGGED", 26, DOWN, "Bold", anchor="rb", alpha=a)
    y = _bars(f, rows, t, t0 + 0.3, a, 470, lambda v: sgn(v, 0, " pts"), "pts", m)
    na = a * ease(prog(t, t0 + 1.6, 0.6))
    f.rect(60, y + 40, W - 60, y + 190, mix(PAPER, PANEL, na), r=24)
    f.text(100, y + 115, "Net for the index", 36, MUTED, "Medium", anchor="lm", alpha=na)
    f.text(W - 100, y + 115, sgn(d["chg"], 0, " pts"), 56, col(d["chg"]), "Bold", anchor="rm", alpha=na, display=True)


def s_gainers(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "KSE-100 biggest moves", a)
    y = 300
    for title, rows, c in (("Top gainers", d["gainers"], UP), ("Top losers", d["losers"], DOWN)):
        f.text(60, y, title, 52, INK, "Bold", alpha=a, display=True)
        y += 90
        for i, (sym, pct, px) in enumerate(rows):
            p = ease(prog(t, t0 + 0.3 + 0.15 * i + (0.8 if c == DOWN else 0), 0.6))
            ra = a * p
            xo = 60 * (1 - p)
            f.rect(60 + xo, y, W - 60 + xo, y + 100, mix(PAPER, PANEL, ra), r=18)
            f.rect(60 + xo, y, 72 + xo, y + 100, mix(PAPER, c, ra), r=6)
            f.text(100 + xo, y + 50, sym, 40, INK, "Bold", anchor="lm", alpha=ra)
            f.text(400 + xo, y + 50, f"Rs {px:,.2f}", 30, MUTED, "Medium", anchor="lm", alpha=ra)
            f.text(W - 90 + xo, y + 50, sgn(pct), 42, c, "Bold", anchor="rm", alpha=ra)
            y += 118
        y += 60


def s_sectors(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "Sectors", a)
    f.text(60, 262, "Best and worst", 64, INK, "Bold", alpha=a, display=True)
    rows = d["sectors"]
    m = max([abs(v) for _, v in rows] or [1])
    f.rect(W / 2 - 1, 450, W / 2 + 1, 470 + RH * len(rows), mix(PAPER, LINE, a))
    y = _bars(f, rows, t, t0 + 0.3, a, 470, lambda v: sgn(v), "%", m)
    na = a * ease(prog(t, t0 + 1.4, 0.6))
    f.text(60, y + 60, "Average move of the sector's KSE-100 stocks today", 28, MUTED, alpha=na)


def wrap(f, s, size, width, weight="Regular"):
    words, out, cur = s.split(), [], ""
    for w_ in words:
        nxt = (cur + " " + w_).strip()
        if f.tw(nxt, size, weight) <= width:
            cur = nxt
        else:
            out.append(cur)
            cur = w_
    return out + ([cur] if cur else [])


def s_why(f, d, t, t0, t1):
    a = appear(t, t0, t1)
    kicker(f, 220, "Why it moved", a)
    f.text(60, 262, "The day in short", 64, INK, "Bold", alpha=a, display=True)
    y = 460
    for i, s in enumerate(d["why"][:3]):
        p = ease(prog(t, t0 + 0.4 + 0.9 * i, 0.7))
        ra = a * p
        lines = wrap(f, s, 46, W - 230, "Medium")
        h = 70 * len(lines) + 80
        oy = 30 * (1 - p)
        f.rect(60, y + oy, W - 60, y + h + oy, mix(PAPER, PANEL, ra), r=26)
        f.text(100, y + 46 + oy, f"{i + 1}", 50, GOLD, "Bold", alpha=ra, display=True)
        for j, ln in enumerate(lines):
            f.text(165, y + 44 + 70 * j + oy, ln, 46, INK, "Medium", alpha=ra)
        y += h + 44


def s_outro(f, d, t, t0, t1):
    a = appear(t, t0, t1 + 1)
    c = col(d["chg"])
    f.text(W / 2, 560, "KSE-100 closed at", 36, MUTED, "Medium", anchor="ma", alpha=a)
    f.text(W / 2, 620, f"{d['close']:,.0f}", 140, INK, "Bold", anchor="ma", alpha=a, display=True)
    f.text(W / 2, 800, f"{sgn(d['chg'], 0, ' pts')}  ({sgn(d['pct'])})", 48, c, "Bold", anchor="ma", alpha=a)
    s = 120
    la = ease(prog(t, t0 + 0.5, 0.7)) * a
    if la > 0:
        logo(f, W / 2 - s / 2, 1000, s)
    f.text(W / 2, 1160, "PAKISTAN INVESTORS", 40, BRAND, "Bold", anchor="ma", alpha=la)
    f.text(W / 2, 1220, "Follow @pakistaninvestor for the close every day", 30, MUTED, "Medium", anchor="ma", alpha=la)
    f.text(W / 2, 1300, f"Next session: {d['next']}", 30, INK, "SemiBold", anchor="ma", alpha=la)


SCENES = [(s_intro, 2.6), (s_index, 7.0), (s_breadth, 4.6), (s_movers, 5.4), (s_gainers, 6.0), (s_sectors, 5.0),
          (s_why, 6.4), (s_outro, 3.6)]


# ---------------------------------------------------------------- data
def collect(cfg: dict, state=None) -> dict:
    from datetime import datetime, timedelta

    from . import briefs
    from . import watchers as w
    from .common import now_pkt
    from .sources import scs
    view = scs.kse100_view()
    act = scs.daily_activity()
    idx = briefs.fresh_indices(view)
    k = briefs._kse(idx) or {}
    close = float(k.get("kse_index_close") or view[0]["CurrentIndex"])
    prev = float(view[0].get("PreIndex") or close - float(k.get("kse_index_change") or 0))
    chg = close - prev
    now = now_pkt()
    sd = ((state.data.get("snap") or {}).get("kse_session_date") if state is not None else None)
    if sd:                                   # the session the numbers belong to (after midnight = still that day)
        now = datetime.strptime(sd, "%Y-%m-%d").replace(hour=17)
    path = []
    if state is not None:
        ip = (state.data.get("intraday") or {}).get(f"{now:%Y-%m-%d}") or {}
        path = [(a, float(b)) for a, b in ip.get("pts") or []]
    if len(path) < 20:
        path = [("09:30", prev), ("Close", close)]
    up = sum(1 for r in view if r.get("LDCP") and r["CurrentPrice"] > r["LDCP"])
    dn = sum(1 for r in view if r.get("LDCP") and r["CurrentPrice"] < r["LDCP"])
    pos, neg = w.contributors(view, 4)
    rows = sorted([r for r in view if r.get("LDCP") and r.get("CurrentPrice")], key=lambda r: r["CurrentPrice"] / r["LDCP"])
    pc = lambda r: (r["company_code"], (r["CurrentPrice"] / r["LDCP"] - 1) * 100, r["CurrentPrice"])  # noqa: E731
    secs = briefs.sector_rows(view, act)
    pick = secs[:3] + [x for x in secs[-3:] if x not in secs[:3]]
    sec = sorted([(n, p) for n, p, _ in pick], key=lambda x: -x[1])
    why = []
    if secs:
        b, wo = secs[0], secs[-1]
        why.append(f"{b[0]} led, adding {b[2]:,.0f} points; {wo[0]} took away {abs(wo[2]):,.0f}.")
    if pos and neg:
        why.append(f"Biggest lift: {pos[0]['company_code']} ({pos[0]['NetIndexPoint']:+,.0f} pts). "
                   f"Biggest drag: {neg[0]['company_code']} ({neg[0]['NetIndexPoint']:+,.0f} pts).")
    hi, lo = float(k.get("kse_index_high") or close), float(k.get("kse_index_low") or close)
    why.append(f"The index swung {hi - lo:,.0f} points in the day and closed "
               f"{'near the low' if close - lo < (hi - lo) * 0.3 else 'near the high' if hi - close < (hi - lo) * 0.3 else 'mid-range'}.")
    nxt = now + timedelta(days=1 if now.weekday() < 4 else 7 - now.weekday())
    return {"day": f"{now:%a %d %b %Y}", "date_long": f"{now:%A, %d %B %Y}", "close": close, "prev": prev, "chg": chg,
            "pct": chg / prev * 100 if prev else 0.0, "high": hi, "low": lo, "path": path, "up": up, "dn": dn,
            "flat": len(view) - up - dn,
            "lift": [(r["company_code"], r["NetIndexPoint"]) for r in pos],
            "drag": [(r["company_code"], r["NetIndexPoint"]) for r in neg],
            "gainers": [pc(r) for r in reversed(rows[-4:]) if r["CurrentPrice"] > r["LDCP"]],
            "losers": [pc(r) for r in rows[:4] if r["CurrentPrice"] < r["LDCP"]],
            "sectors": sec, "why": why, "next": f"{nxt:%A %d %b}", "_made": datetime.now().isoformat()}


# ---------------------------------------------------------------- render
def render(d: dict, path: str | Path, fps: int = FPS) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    total = sum(s for _, s in SCENES)
    n = int(total * fps)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    bounds, t0 = [], 0.0
    for fn, dur in SCENES:
        bounds.append((fn, t0, t0 + dur))
        t0 += dur
    for i in range(n):
        t = i / fps
        f = Frame()
        chrome(f, d, t, total)
        for fn, a, b in bounds:
            if a - 0.05 <= t <= b + 0.05:
                fn(f, d, t, a, b)
        p.stdin.write(f.out().tobytes())
    p.stdin.close()
    p.wait()
    log.info("reel: %s (%d frames, %.1f s)", path, n, total)
    return path


def poster(d: dict, path: str | Path, at: float = 8.5) -> Path:
    """One still frame (for checking the look)."""
    total = sum(s for _, s in SCENES)
    f = Frame()
    chrome(f, d, at, total)
    t0 = 0.0
    for fn, dur in SCENES:
        if t0 <= at <= t0 + dur:
            fn(f, d, at, t0, t0 + dur)
        t0 += dur
    f.out().save(path)
    return Path(path)


def run(cfg: dict, out: str = "out/reel.mp4", send: bool = False, state=None, dry: bool = False) -> Path:
    d = collect(cfg, state)
    p = render(d, ROOT / out)
    if send:
        from .telegram import Sender
        Sender(dry_run=dry).send_video(p.read_bytes(), "psx-in-60-seconds.mp4",
                                           caption=f"PSX in 60 Seconds · {d['day']}")
    return p
