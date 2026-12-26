"""Cards in the research-note style (brand.style: v3), agreed with the owner on 26 Dec 2026.

Two layouts:
- Note    the daily cards: green masthead, a headline that says what happened, one short paragraph, then numbered
          exhibits (chart, ruled tables) with a source line, like a brokerage note. White page, square corners.
- poster  big moments only (rate decision, KSE-100 move of 2-3%): one huge number, one tag, one simple chart.

Headlines are written by fixed rules from the day's numbers (`market_headline`), never by AI, so they cannot claim
something the numbers do not show. Every text is measured before it is drawn: it wraps or shrinks, never runs out.
Drawn with Pillow at twice the size and reduced once at the end.
"""
from __future__ import annotations

import io
import math
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .cards import _qr_matrix, clean

ASSETS = Path(__file__).resolve().parent.parent / "assets"
S = 2                      # drawing scale
W, L, R = 1080, 48, 1032
MIN_H, MAX_H = 1350, 1900
GREEN, YELLOW = "#0f4d2e", "#f2b21b"
INK, MUTED, LINE = "#15201a", "#55605a", "#c9cfca"
BAR, TINT = "#e6ebe7", "#fdf0cc"
UP, DOWN = "#0b7a3b", "#b3261e"
_FILES = {("f", 400): "LibreFranklin-Regular", ("f", 600): "LibreFranklin-SemiBold", ("f", 700): "LibreFranklin-Bold",
          ("f", 800): "LibreFranklin-ExtraBold", ("c", 600): "BarlowCondensed-SemiBold",
          ("c", 700): "BarlowCondensed-Bold", ("c", 800): "BarlowCondensed-ExtraBold"}


@lru_cache(maxsize=256)
def _font(size: float, wt: int = 400, fam: str = "f"):
    return ImageFont.truetype(str(ASSETS / "fonts" / (_FILES[fam, wt] + ".ttf")), round(size * S))


def width(s: str, size: float, wt: int = 400, fam: str = "f") -> float:
    return _font(size, wt, fam).getlength(s) / S


def plain(s) -> str:
    """Card text: no HTML, emoji or long dashes; the middle dots of the message texts become commas."""
    return re.sub(r"\s*·\s*", ", ", clean(str(s if s is not None else "")).replace("▲", "").replace("▼", "")).strip(" ,")


def wrap(s: str, w: float, size: float, wt: int = 400, fam: str = "f", balance: bool = False) -> list[str]:
    def run(limit):
        out, cur = [], ""
        for word in s.split():
            while width(word, size, wt, fam) > w and len(word) > 4:  # a word longer than the line (web address)
                k = max(1, int(len(word) * w / width(word, size, wt, fam)) - 1)
                out += [cur] if cur else []
                out, cur, word = out + [word[:k]], "", word[k:]
            nxt = f"{cur} {word}".strip()
            if cur and width(nxt, size, wt, fam) > limit:
                out.append(cur)
                cur = word
            else:
                cur = nxt
        return out + ([cur] if cur else [])
    lines = run(w)
    if balance and 1 < len(lines) <= 4:      # even line lengths for headlines
        lim = w
        while lim > w * 0.55 and len(run(lim - 20)) == len(lines):
            lim -= 20
        lines = run(lim)
    return lines


def _sign(x: float | None) -> str:
    return INK if x is None or abs(x) < 1e-9 else UP if x > 0 else DOWN


def pct(x: float | None, d: int = 1) -> str:
    return "" if x is None else f"{x:+.{d}f}%"


def _nice(lo: float, hi: float, n: int = 4) -> list[float]:
    """Round axis values covering lo..hi."""
    span = (hi - lo) or abs(hi) * 0.02 or 1
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 3, 5, 10) if m * mag >= raw * 0.999)
    a, out = math.floor(lo / step) * step, []
    while a < hi + step * 0.999:
        out.append(a)
        a += step
    return out


class _Canvas:
    def __init__(self, cfg: dict, h: int = 4200):
        self.cfg, self.y = cfg, 0.0
        self.im = Image.new("RGB", (W * S, h * S), "white")
        self.d = ImageDraw.Draw(self.im)

    def t(self, x, y, s, size, wt=400, color=INK, a="lm", fam="f"):
        self.d.text((x * S, y * S), s, font=_font(size, wt, fam), fill=color, anchor=a)

    def rect(self, x, y, w, h, color):
        self.d.rectangle([x * S, y * S, (x + w) * S - 1, (y + h) * S - 1], fill=color)

    def line(self, x1, y1, x2, y2, color=LINE, w=1.0):
        self.d.line([x1 * S, y1 * S, x2 * S, y2 * S], fill=color, width=max(1, round(w * S)))

    def dots(self, x1, x2, y, color=INK):
        x = x1
        while x < x2:
            self.line(x, y, min(x + 3, x2), y, color, 1.6)
            x += 8

    def logo(self, x, y, w):
        p = ASSETS / "logo-mark.png"
        if p.exists():
            im = Image.open(p).convert("RGB")
            self.im.paste(im.resize((round(w * S), round(w * S * im.height / im.width)), Image.LANCZOS),
                          (round(x * S), round(y * S)))

    def name(self) -> str:
        n = (self.cfg.get("brand") or {}).get("name") or "Pakistan Investors"
        return n.title() if n.isupper() else n

    def handle(self) -> str:
        h = ((self.cfg.get("brand") or {}).get("instagram") or "").lstrip("@").strip()
        return f"@{h}" if h else ""

    def out(self, h: float) -> bytes:
        im = self.im.crop((0, 0, W * S, round(h) * S)).resize((W, round(h)), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, format="PNG", optimize=True)
        return b.getvalue()


class Note(_Canvas):
    def __init__(self, cfg: dict, kind: str, date: str):
        super().__init__(cfg)
        self.n = 0
        self.rect(0, 0, W, 104, GREEN)
        self.rect(0, 0, 112, 104, "white")
        self.rect(0, 104, W, 8, YELLOW)
        self.logo(17, 13, 78)
        self.t(140, 53, self.name(), 32, 800, "white")
        room = R - 140 - width(self.name(), 32, 800) - 40
        ks = 25
        while width(kind, ks, 700) > room and ks > 19:
            ks -= 1
        self.t(R, 37, kind, ks, 700, "white", "rm")
        self.t(R, 70, date, 22, 400, "#dbe7df", "rm")
        self.y = 144

    # ---- text
    def h1(self, s: str) -> "Note":
        s = plain(s)
        for size in (58, 52, 46, 41, 37):
            lines = wrap(s, R - L, size, 800, balance=True)
            if len(lines) <= (2 if size > 52 else 3):
                break
        for ln in lines[:4]:
            self.y += size * 0.54
            self.t(L - 1, self.y, ln, size, 800)
            self.y += size * 0.54
        self.y += 20
        return self

    def para(self, s: str, size: float = 26, x: float = L, w: float = R - L, max_lines: int = 8) -> "Note":
        s = plain(s)
        lines = wrap(s, w, size)
        for ln in lines[:max_lines]:
            self.t(x, self.y + size * 0.71, ln, size)
            self.y += size * 1.42
        self.y += 20
        return self

    def points(self, title: str, items: list[str], size: float = 25, max_y: float = MAX_H - 90) -> "Note":
        """A short titled section: one paragraph per point."""
        items = [plain(x) for x in items if plain(x)]
        blocks = [wrap(x, R - L, size) for x in items]
        if not blocks or self.y + 60 + len(blocks[0]) * size * 1.38 > max_y:
            return self
        self.t(L, self.y + 14, plain(title), 27, 700)
        self.line(L, self.y + 38, R, self.y + 38, GREEN, 3)
        self.y += 54
        for b in blocks:
            if self.y + len(b) * size * 1.38 > max_y:
                break
            for ln in b:
                self.t(L, self.y + size * 0.69, ln, size)
                self.y += size * 1.38
            self.y += 11
        self.y += 10
        return self

    def source(self, s: str, x: float = L) -> "Note":
        for ln in wrap("Source: " + plain(s), R - L, 19)[:2]:
            self.t(x, self.y + 10, ln, 19, 400, MUTED)
            self.y += 26
        self.y += 14
        return self

    def exhibit(self, title: str, unit: str = "", x: float = L, w: float = R - L) -> "Note":
        self.n += 1
        self.rect(x, self.y, w, 42, BAR)
        self.rect(x, self.y, w, 3, GREEN)
        lab = f"Exhibit {self.n}: "
        self.t(x + 12, self.y + 23, lab, 22, 700)
        lw = width(lab, 22, 700)
        uw = width(unit, 21) + 24 if unit else 0
        self.t(x + 12 + lw, self.y + 23, self._fit(plain(title), w - lw - 24 - uw, 22), 22)
        if unit:
            self.t(x + w - 12, self.y + 23, unit, 21, 400, MUTED, "rm")
        self.y += 42
        return self

    @staticmethod
    def _fit(s: str, w: float, size: float, wt: int = 400) -> str:
        if width(s, size, wt) <= w:
            return s
        while s and width(s + "...", size, wt) > w:
            s = s[:-1]
        return s.rstrip(" ,") + "..."

    # ---- exhibits
    def table(self, heads: list[str], rows: list, ws: list[float], al: str, x: float = L, w: float = R - L,
              fs: float = 23, pad: float = 9, tint: int | None = None, two_line: int | None = None) -> "Note":
        """rows: cells are text or (text, sign). al: 'l' / 'r' per column. two_line: a column that may wrap once."""
        tot = sum(ws)
        ws = [w * v / tot for v in ws]
        xs = [x + sum(ws[:i]) for i in range(len(ws))]
        rh = fs * 1.3 + 2 * pad
        if any(heads):
            self.rect(x, self.y, w, rh - 3, GREEN)
            for h, cx, cw, a in zip(heads, xs, ws, al):
                h = self._fit(h, cw - 14, fs - 3, 600)
                self.t(cx + 9 if a == "l" else cx + cw - 9, self.y + rh / 2 - 1, h, fs - 3, 600, "white", a + "m")
            self.y += rh - 3
        for i, row in enumerate(rows):
            cells = [(c if isinstance(c, tuple) else (c, None)) for c in row]
            wrapped = None
            if two_line is not None:
                wrapped = wrap(plain(cells[two_line][0]), ws[two_line] - 18, fs)[:2]
            hh = rh + (fs * 1.3 if wrapped and len(wrapped) > 1 else 0)
            if tint == i:
                self.rect(x, self.y, w, hh, TINT)
            for j, ((s, sg), cx, cw, a) in enumerate(zip(cells, xs, ws, al)):
                wt = 700 if j == 0 or sg is not None else 400
                px = cx + 9 if a == "l" else cx + cw - 9
                if two_line == j:
                    for k, ln in enumerate(wrapped):
                        self.t(px, self.y + rh / 2 + k * fs * 1.3, ln, fs, wt, _sign(sg), a + "m")
                    continue
                s, sz = plain(s), fs
                while width(s, sz, wt) > cw - 12 and sz > fs - 4:
                    sz -= 0.5
                self.t(px, self.y + rh / 2, self._fit(s, cw - 10, sz, wt), sz, wt, _sign(sg), a + "m")
            self.y += hh
            self.line(x, self.y, x + w, self.y)
        self.y += 22
        return self

    def pair(self, left, right, gap: float = 28) -> "Note":
        """Two blocks side by side: each is a function (x, width)."""
        y0, w = self.y, (R - L - gap) / 2
        left(L, w)
        ya, self.y = self.y, y0
        right(L + w + gap, w)
        self.y = max(ya, self.y)
        return self

    def chart(self, vals: list[float], xlab: list[tuple[int, str]], h: float = 300, ref: float | None = None,
              ref_label: str = "", fmt: str = "{:,.0f}", x: float = L, w: float = R - L, refs: list | None = None) -> "Note":
        """Line chart: thin gridlines, values on the right, the reference line dotted with its label in free space."""
        refs = refs or ([(ref, ref_label)] if ref is not None else [])
        lv = vals + [r for r, _ in refs]
        lo, hi = min(lv), max(lv)
        ticks = _nice(lo, hi)
        lo, hi = ticks[0], ticks[-1]
        labs = [fmt.format(v) for v in ticks]
        rm = max(width(s, 21) for s in labs) + 14
        x1, y0, y1 = x + w - rm, self.y + 24, self.y + h - 34
        X = lambda i: x + i / (len(vals) - 1) * (x1 - x - 2)              # noqa: E731,N806
        Y = lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0)               # noqa: E731,N806
        for v, s in zip(ticks, labs):
            self.line(x, Y(v), x1, Y(v))
            self.t(x + w, Y(v), s, 21, 400, MUTED, "rm")
        pts = [(X(i) * S, Y(v) * S) for i, v in enumerate(vals)]
        self.d.line(pts, fill=GREEN, width=round(3 * S), joint="curve")
        for ref, ref_label in refs:
            self.dots(x, x1, Y(ref))
            if ref_label:
                lw, best = width(ref_label, 21), None
                for side in (-15, 15):         # above or below the dotted line, wherever the line chart is farthest
                    for k in range(0, 21):
                        a = x + 4 + k / 20 * (x1 - x - lw - 8)
                        near = [abs(py / S - (Y(ref) + side)) for px, py in pts if a - 6 <= px / S <= a + lw + 6]
                        clear = min(near) if near else 99
                        grid = min(abs(Y(v) - (Y(ref) + side)) for v in ticks)
                        score = min(clear, 40) + (0 if grid > 9 else -8)
                        if best is None or score > best[0]:
                            best = (score, a, side)
                if best[0] >= 12:
                    self.t(best[1], Y(ref) + best[2], ref_label, 21)
        for i, s in xlab:
            a = "lm" if i == 0 else "rm" if i >= len(vals) - 2 else "mm"
            self.t(min(X(i), x1), self.y + h - 14, s, 21, 400, MUTED, a)
        self.y += h + 18
        return self

    def bars(self, rows: list[tuple[str, float]], fmt: str = "{:+.0f}", rh: float = 44, signed: bool = True) -> "Note":
        lab_w = min(300, max(width(plain(n), 24, 600) for n, _ in rows) + 26)
        vw = max(width(fmt.format(v), 24, 700) for _, v in rows) + 14
        neg, pos = max([-v for _, v in rows if v < 0] or [0]), max([v for _, v in rows if v > 0] or [0])
        a, b = L + lab_w + (vw if neg else 0), R - (vw if pos else 0)
        k = (b - a) / ((neg + pos) or 1)
        z = a + neg * k
        self.y += 6
        for n, v in rows:
            c = self.y + rh / 2
            self.t(L + 9, c, self._fit(plain(n), lab_w - 16, 24, 600), 24, 600)
            bw = max(2, abs(v) * k)
            col = GREEN if v >= 0 else DOWN
            self.rect(z if v >= 0 else z - bw, c - rh * 0.29, bw, rh * 0.58, col)
            s = fmt.format(v)
            self.t(z + bw + 9 if v >= 0 else z - bw - 9, c, s, 24, 700, _sign(v) if signed else INK,
                   "lm" if v >= 0 else "rm")
            self.y += rh
            self.line(L, self.y, R, self.y)
        self.y += 22
        return self

    def dumbbell(self, rows: list[tuple[str, float | None, float]], ref: float | None, ref_label: str,
                 h: float = 330) -> "Note":
        """Yield by tenor: the last auction (ring) and this one (dot)."""
        vs = [v for _, o, n in rows for v in (o, n) if v is not None] + ([ref] if ref else [])
        ticks = _nice(min(vs) - 0.05, max(vs) + 0.05, 3)
        lo, hi, x1 = ticks[0], ticks[-1], R - 74
        y0, y1 = self.y + 26, self.y + h - 44
        Y = lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0)               # noqa: E731,N806
        for v in ticks:
            self.line(L, Y(v), x1, Y(v))
            self.t(R, Y(v), f"{v:.4g}%" if round(v, 1) != round(v, 2) else f"{v:.1f}%", 21, 400, MUTED, "rm")
        if ref is not None:
            self.dots(L, x1, Y(ref))
        step = (x1 - L) / len(rows)
        for i, (n, old, new) in enumerate(rows):
            x = L + step * (i + 0.45)
            if old is not None:
                self.line(x, Y(old), x, Y(new), GREEN, 5)
                for rr, c in ((12, GREEN), (7.5, "white")):
                    self.d.ellipse([(x - rr) * S, (Y(old) - rr) * S, (x + rr) * S, (Y(old) + rr) * S], fill=c)
            self.d.ellipse([(x - 12) * S, (Y(new) - 12) * S, (x + 12) * S, (Y(new) + 12) * S], fill=GREEN)
            self.t(x + 22, Y(new) - 4, f"{new:.2f}", 27, 700)
            self.t(x, self.y + h - 16, n, 22, 400, INK, "mm")
        if ref is not None:
            lw = width(ref_label, 20)      # in the gap between two tenors, so it never touches a ring
            self.t(L + step * (len(rows) - 1) - lw / 2 if len(rows) > 1 else x1 - lw, Y(ref) + 16, ref_label, 20)
        self.y += h + 6
        return self

    def stories(self, items: list[dict], max_y: float = MAX_H - 70) -> "Note":
        self.line(L, self.y, R, self.y, GREEN, 3)
        n = 0
        for it in items:
            head = wrap(plain(it["title"]), R - L - 72, 32, 700)[:3]
            body = wrap(plain(it.get("text")), R - L - 72, 25)[:3] if it.get("text") else []
            hh = 24 + len(head) * 39 + len(body) * 35 + 34 + 20
            if n and self.y + hh > max_y:
                break
            n += 1
            y = self.y + 24
            self.t(L, y + 20, str(n), 48, 800, GREEN)
            for ln in head:
                self.t(L + 72, y + 19, ln, 32, 700)
                y += 39
            for ln in body:
                self.t(L + 72, y + 19, ln, 25)
                y += 35
            self.t(L + 72, y + 18, self._fit(plain(it.get("meta")), R - L - 72, 20), 20, 400, MUTED)
            self.y += hh
            self.line(L, self.y, R, self.y)
        self.y += 16
        return self

    # ---- end of the page
    def png(self, page: str = "", last: bool = False) -> bytes:
        """last: the album's last page also carries the Instagram and WhatsApp scan codes."""
        b = self.cfg.get("brand") or {}
        codes = []
        if last:
            if self.handle():
                codes.append(("Instagram", self.handle(), f"https://instagram.com/{self.handle()[1:]}"))
            if (b.get("whatsapp_link") or "").startswith("http"):
                codes.append(("WhatsApp", "Join our group", b["whatsapp_link"]))
            codes = [c + (m,) for c in codes if (m := _qr_matrix(c[2])) is not None]
        foot = 74 + (124 if codes else 0)
        h = self.y + 6 + foot
        h = max(MIN_H if h > 1130 else 1080, h)      # a short page is a square, not a half-empty sheet
        y = h - foot
        if codes:
            x = L
            for kind, sub, _, m in codes:
                self._qr(m, x, y, 104)
                self.t(x + 122, y + 36, kind, 24, 700)
                self.t(x + 122, y + 68, sub, 22, 400, MUTED)
                x += (R - L) / 2
            y += 124
        self.line(L, y + 6, R, y + 6, GREEN, 2)
        self.t(L, y + 36, "For information only. Not investment advice.", 20, 400, MUTED)
        if page:
            self.t(R, y + 36, page, 20, 700, INK, "rm")
        if self.handle() and not codes:
            self.t(690 if page else R, y + 36, f"Instagram: {self.handle()}", 20, 400, MUTED,
                   "mm" if page else "rm")
        return self.out(h)

    def _qr(self, m, x, y, s):
        n = len(m)
        im = Image.new("1", (n, n), 1)
        im.putdata([0 if v else 1 for row in m for v in row])
        self.im.paste(im.convert("RGB").resize((s * S, s * S), Image.NEAREST), (round(x * S), round(y * S)))


# ===================================================================== poster
def poster(cfg: dict, kind: str, date: str, big: str, tag: str, side: str, head: str, bars=None, rows=None,
           text: str = "", bars_title: str = "", source: str = "PSX") -> bytes:
    """Big moments: one number, what it means, one simple chart or a few lines."""
    c = _Canvas(cfg)
    H = MIN_H  # noqa: N806
    c.rect(0, 0, W, 536, GREEN)
    c.t(L, 64, kind, 34, 600, "white", "lm", "c")
    c.t(R, 64, date, 34, 600, "white", "rm", "c")
    size = 310
    while width(big, size, 800, "c") > R - L + 8 and size > 90:
        size -= 6
    c.t(L - 6, 240, big, size, 800, "white", "lm", "c")
    x = L
    if tag:
        tw = width(tag, 54, 800, "c") + 40
        c.rect(L, 424, tw, 72, YELLOW)
        c.t(L + 20, 459, tag, 54, 800, INK, "lm", "c")
        x += tw + 24
    if side:
        sz = 42
        while width(side, sz, 600, "c") > R - x and sz > 24:
            sz -= 1
        c.t(x, 460, side, sz, 600, "white", "lm", "c")
    y = 582
    for hs in (68, 60, 52, 46):
        lines = wrap(plain(head), R - L, hs, 800, "c", balance=True)
        if len(lines) <= 2:
            break
    for ln in lines[:3]:
        c.t(L, y + hs * 0.42, ln, hs, 800, INK, "lm", "c")
        y += hs * 1.06
    y += 10
    bottom = H - 128
    if text:
        for ln in wrap(plain(text), R - L, 27)[:5]:
            c.t(L, y + 18, ln, 27)
            y += 39
        y += 18
    if bars:
        if bars_title:
            c.t(L, y + 14, bars_title, 30, 600, MUTED, "lm", "c")
            y += 40
        rh = min(74, (bottom - y) / len(bars))
        neg, pos = max([-v for _, v in bars if v < 0] or [0]), max([v for _, v in bars if v > 0] or [0])
        lw = max(width(plain(n), 38, 600, "c") for n, _ in bars) + 24
        vw = 92
        a, b = L + lw + (vw if neg else 0), R - (vw if pos else 0)
        k = (b - a) / ((neg + pos) or 1)
        z = a + neg * k
        for n, v in bars:
            m = y + rh / 2
            c.t(L, m, plain(n), 38, 600, INK, "lm", "c")
            bw = max(2, abs(v) * k)
            c.rect(z if v >= 0 else z - bw, m - rh * 0.3, bw, rh * 0.6, GREEN if v >= 0 else DOWN)
            c.t(z + bw + 12 if v >= 0 else z - bw - 12, m, f"{v:+.0f}", 39, 700, _sign(v), "lm" if v >= 0 else "rm", "c")
            y += rh
            c.line(L, y, R, y)
    for lab, val, sg in rows or []:
        if y + 66 > bottom:
            break
        c.t(L, y + 33, plain(lab), 36, 600, INK, "lm", "c")
        c.t(R, y + 33, plain(val), 40, 700, _sign(sg), "rm", "c")
        y += 66
        c.line(L, y, R, y)
    c.logo(L, H - 98, 66)
    c.t(L + 84, H - 80, c.name(), 25, 700)
    c.t(L + 84, H - 49, f"Source: {plain(source)}. For information only, not investment advice.", 20, 400, MUTED)
    c.t(R, H - 80, c.handle(), 24, 600, INK, "rm")
    return c.out(H)


# ===================================================================== words from numbers
def streak(closes: list[float]) -> int:
    """Sessions in a row in the last session's direction (closes oldest first)."""
    moves = [b - a for a, b in zip(closes, closes[1:])][::-1]
    n = 0
    while n < len(moves) and moves[n] * moves[0] > 0:
        n += 1
    return n


_ORD = {2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth"}
_SECTOR = {"E&P": "Oil and gas", "OMCs": "Fuel marketing", "Commercial Banks": "Banks", "Tech & Telecom": "Tech and telecom",
           "Textile Composite": "Textiles", "Food & FMCG": "Food", "Inv. Banks/Brokers": "Investment companies"}


def sector(n: str) -> str:
    n = _SECTOR.get(n, n)
    return n.replace(" & ", " and ")


def market_headline(chg: float, base: float, sec: list[tuple[str, float]], run: int = 1, done: bool = True) -> str:
    """What happened to the KSE-100. sec: (sector, index points). A sector is named only when it made at least 40%
    of the net move, in the same direction, and more than any other."""
    p = chg / base * 100 if base else 0
    if abs(p) < 0.1:
        return "KSE-100 ended the day flat" if done else "KSE-100 is flat so far"
    down, pts = chg < 0, f"{abs(chg):,.0f}"
    lead = min(sec, key=lambda s: s[1]) if sec and down else max(sec, key=lambda s: s[1]) if sec else None
    again = f" for a {_ORD[run]} day" if done and run in _ORD else ""
    if lead and lead[1] * chg > 0 and abs(lead[1]) >= 0.4 * abs(chg):
        who = sector(lead[0])
        if done:
            return f"{who} {'pulled' if down else 'lifted'} the KSE-100 {'down' if down else 'higher'}{again or f' by {pts} points'}"
        return f"KSE-100 {'down' if down else 'up'} {pts} points, {who[0].lower() + who[1:]} {'the main drag' if down else 'in the lead'}"
    if done:
        return f"KSE-100 {'fell' if down else 'rose'} {pts} points{again}"
    return f"KSE-100 {'down' if down else 'up'} {pts} points so far"


def market_lead(cur: float, chg: float, base: float, sec: list[tuple[str, float]], view: list[dict],
                secmap: dict[str, str], done: bool = True) -> str:
    """One paragraph: the level, the sector behind the move with its main stock, and the other side."""
    p = chg / base * 100 if base else 0
    out = [f"The index {'closed at' if done else 'is at'} {cur:,.0f}, "
           + (f"{'down' if chg < 0 else 'up'} {abs(chg):,.0f} points ({abs(p):.2f}%)." if chg else "unchanged.")]
    pts = {r["company_code"]: (r.get("NetIndexPoint") or 0) for r in view}
    rows = sorted(sec, key=lambda s: s[1])
    if rows and rows[0][1] <= -1:
        n, v = rows[0]
        mem = sorted((x for x in pts if secmap.get(x) == n), key=lambda x: pts[x])
        s = f"{sector(n)} took {abs(v):,.0f} points off it"
        if mem and pts[mem[0]] <= -1:
            s += f", {abs(pts[mem[0]]):,.0f} of them from {mem[0]}" if abs(pts[mem[0]]) <= abs(v) else f", led by {mem[0]}"
        out.append(s + ".")
    if rows and rows[-1][1] >= 1:
        n, v = rows[-1]
        mem = sorted((x for x in pts if secmap.get(x) == n), key=lambda x: -pts[x])
        ch = next((x for x in view if mem and x["company_code"] == mem[0] and x.get("LDCP")), None)
        s = f"{sector(n)} added {v:,.0f}"
        if ch and pts[mem[0]] >= 1 and ch["CurrentPrice"] > ch["LDCP"]:
            s += f", with {mem[0]} up {(ch['CurrentPrice'] / ch['LDCP'] - 1) * 100:.1f}%"
        out.append(s + ".")
    return " ".join(out)


# ===================================================================== daily cards
def _k(idx, name="KSE 100"):
    return next((r for r in idx or [] if r["kse_index_type"] == name), None)


def _contrib(view, n=5):
    rows = sorted((r for r in view if r.get("NetIndexPoint") is not None and r.get("LDCP") and r.get("CurrentPrice")),
                  key=lambda r: r["NetIndexPoint"])
    f = lambda r: (r["company_code"], f"{r['CurrentPrice']:,.2f}",                                   # noqa: E731
                   (pct((r["CurrentPrice"] / r["LDCP"] - 1) * 100), r["CurrentPrice"] - r["LDCP"]),
                   (f"{r['NetIndexPoint']:+,.0f}", r["NetIndexPoint"]))
    return [f(r) for r in rows[:n] if r["NetIndexPoint"] < 0], [f(r) for r in reversed(rows[-n:]) if r["NetIndexPoint"] > 0]


def _movers(view, n=5):
    rows = sorted((r for r in view if r.get("LDCP") and r.get("CurrentPrice")), key=lambda r: r["CurrentPrice"] / r["LDCP"])
    f = lambda r: (r["company_code"], f"{r['CurrentPrice']:,.2f}",                                   # noqa: E731
                   (pct((r["CurrentPrice"] / r["LDCP"] - 1) * 100), r["CurrentPrice"] - r["LDCP"]))
    return ([f(r) for r in reversed(rows[-n:]) if r["CurrentPrice"] > r["LDCP"]],
            [f(r) for r in rows[:n] if r["CurrentPrice"] < r["LDCP"]])


def _two(c: Note, ta, ra, tb, rb, heads, ws, al="lrrr"):
    def side(title, rows):
        def draw(x, w):
            c.exhibit(title, x=x, w=w)
            c.table(heads, rows or [("None", "", "", "")[:len(heads)]], ws, al, x=x, w=w)
        return draw
    return c.pair(side(ta, ra), side(tb, rb))


def _time_labels(ts: list[str]) -> list[tuple[int, str]]:
    n = len(ts)
    mins = [int(t[:2]) * 60 + int(t[3:]) for t in ts]
    if mins[-1] - mins[0] >= 180:    # round clock times, 90 minutes apart
        out = []
        for m in range(570, 990, 90):
            i = min(range(n), key=lambda j: abs(mins[j] - m))
            if abs(mins[i] - m) <= 6:
                out.append((0 if i <= 2 else n - 1 if i >= n - 6 else i, f"{(m // 60 - 1) % 12 + 1}:{m % 60:02d}"))
        if len(out) >= 3:
            return out
    h12 = lambda t: f"{(int(t[:2]) - 1) % 12 + 1}:{t[3:]}"                                          # noqa: E731
    return [(i, h12(ts[i])) for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})] if n >= 12 else [(0, h12(ts[0])), (n - 1, h12(ts[-1]))]


def _day_labels(ds: list[datetime]) -> list[tuple[int, str]]:
    n = len(ds)
    return [(i, f"{ds[i]:%-d %b}") for i in sorted({0, n // 3, 2 * n // 3, n - 1})] if n >= 8 else [(0, f"{ds[0]:%-d %b}"), (n - 1, f"{ds[-1]:%-d %b}")]


def _rates(sbp: dict, cpi: dict | None) -> list[tuple[str, str]]:
    out = []
    if sbp.get("policy_rate") is not None:
        out.append(("SBP policy rate", f"{sbp['policy_rate']:.2f}%"))
    if g := (cpi or {}).get("general"):
        out.append((f"Inflation ({g['month'][:3]})", f"{g['yoy']:.1f}%"))
    if (m := sbp.get("mtb")) and m["yields"].get("3-M"):
        out.append(("3-month T-bill", f"{m['yields']['3-M']:.2f}%"))
    if (k := sbp.get("kibor")) and k.get("6M"):
        out.append(("6-month KIBOR", f"{k['6M'][1]:.2f}%"))
    if u := sbp.get("usdpkr"):
        out.append(("Dollar, interbank", f"Rs {u['m2m']:.2f}"))
    if r := sbp.get("reserves"):
        out.append(("SBP reserves", f"${r['sbp'] / 1000:.2f}bn"))
    return out


def _date(d: datetime) -> str:
    return f"{d:%A, %-d %B %Y}"


def _market_page(cfg, now, ctx, kind: str) -> Note:
    """kind: opening | midday | close."""
    idx, view = ctx.get("idx") or [], ctx.get("view") or []
    k = _k(idx)
    done = kind == "close"
    if done:
        cur, pre = k["kse_index_close"], k["kse_index_close"] - k["kse_index_change"]
    else:
        cur, pre = view[0]["CurrentIndex"], view[0]["PreIndex"]
    chg = cur - pre
    sec = [(n, p) for n, _, p in ctx.get("sector_pts") or []]
    hist = ctx.get("hist") or []
    closes = [r["kse_index_close"] for r in hist]
    if closes and abs(closes[-1] - cur) > 1:     # the day's close is not in the history yet
        closes = (closes if abs(closes[-1] - pre) <= 1 else []) + [cur]
    c = Note(cfg, {"close": "Daily Market Wrap", "midday": "Midday Update", "opening": "Opening Bell"}[kind],
             _date(now) + ("" if done else f", {now:%-I:%M} {'am' if now.hour < 12 else 'pm'}"))
    c.h1(market_headline(chg, pre, sec, streak(closes), done))
    c.para(market_lead(cur, chg, pre, sec, view, ctx.get("secmap") or {}, done))
    pts = [p for p in (ctx.get("intraday") or {}).get("pts") or [] if "09:15" <= p[0] <= ("15:35" if now.weekday() != 4 else "16:35")]
    if len(pts) >= 6:
        c.exhibit("KSE-100 through the day" if done else "KSE-100 so far today", "Points")
        c.chart([p[1] for p in pts], _time_labels([p[0] for p in pts]), ref=pre, ref_label=f"Previous close {pre:,.0f}")
    elif len(hist) >= 5:
        c.exhibit(f"KSE-100, last {len(hist[-22:])} sessions", "Points")
        c.chart([r["kse_index_close"] for r in hist][-22:], _day_labels([r["date"] for r in hist][-22:]))
    dn, up = _contrib(view)
    _two(c, "Biggest drags", dn, "Biggest supports", up, ["Stock", "Price (Rs)" if not done else "Close (Rs)", "Change", "Points"], [27, 28, 24, 21])
    cells = []
    for name, lab in (("KSE 30", "KSE-30"), ("KMI 30", "KMI-30")):
        if r := _k(idx, name):
            b = r["kse_index_close"] - r["kse_index_change"]
            cells.append((lab, f"{r['kse_index_close']:,.0f} ({r['kse_index_change'] / b * 100:+.2f}%)", 24))
    rows = [r for r in view if r.get("LDCP") and r.get("CurrentPrice")]
    if rows:
        cells.append(("KSE-100 up / down", f"{sum(r['CurrentPrice'] > r['LDCP'] for r in rows)} / {sum(r['CurrentPrice'] < r['LDCP'] for r in rows)}", 21))
    f = (((ctx.get("fipi") or {}).get("summary") or {}).get("FIPI") or {}).get("net")
    if f is not None:
        cells.append(("Foreign buying", f"{'+' if f >= 0 else '-'}${abs(f):.2f}m", 18))
    if act := ctx.get("act"):
        cells.append(("Shares traded", f"{sum(r.get('trading_vol') or 0 for r in act) / 1e6:,.0f}m", 18))
    if len(cells) >= 2:
        _strip(c, cells)
    c.y -= 2
    c.source("PSX, Pakistan Investors Research. Points = effect on the KSE-100.")
    return c


def _strip(c: Note, cells: list[tuple[str, str, float]]):
    """A one-row table with a light header: levels that need no exhibit of their own."""
    tot, x = sum(w for *_, w in cells), L
    c.rect(L, c.y, R - L, 38, BAR)
    for i, (lab, val, w) in enumerate(cells):
        w = (R - L) * w / tot
        last = i == len(cells) - 1
        a, px = ("rm", x + w - 10) if last else ("lm", x + 10)
        c.t(px, c.y + 20, c._fit(lab, w - 14, 20, 600), 20, 600, INK, a)
        sz = 22
        while width(val, sz) > w - 14 and sz > 17:
            sz -= 0.5
        c.t(px, c.y + 60, val, sz, 400, INK, a)
        x += w
    c.y += 84
    c.line(L, c.y, R, c.y)
    c.y += 12


def _why_page(cfg, now, ctx, kind: str) -> Note:
    """Second page: why it moved (when there is a checked explanation), sectors, winners and losers, rates."""
    view = ctx.get("view") or []
    sec = sorted([(n, p) for n, _, p in ctx.get("sector_pts") or []], key=lambda s: -s[1])
    c = Note(cfg, "Sectors and Movers", _date(now))
    good, bad = [s for s in sec if s[1] >= 1], [s for s in reversed(sec) if s[1] <= -1]
    if good and bad:
        a, b = sector(good[0][0]), sector(bad[0][0])
        c.h1(f"{a} helped most, {b if b.isupper() else b[0].lower() + b[1:]} hurt most")
    else:
        c.h1("Where the points came from")
    pick = (good[:4] + bad[:4][::-1]) if len(sec) > 8 else [s for s in sec if abs(s[1]) >= 1]
    if ctx.get("highlights_title"):      # set only when the AI text passed its number check
        c.points(ctx["highlights_title"], (ctx.get("highlights") or [])[:4])
    if pick:
        c.exhibit("Index points by sector", "Points")
        c.bars([(sector(n), v) for n, v in pick], rh=42)
    g, lo = _movers(view)
    _two(c, "Rose most in the KSE-100", g, "Fell most in the KSE-100", lo, ["Stock", "Rs", "Change"], [42, 31, 27], "lrr")
    r = _rates(ctx.get("sbp") or {}, ctx.get("cpi"))
    if len(r) >= 4 and c.y < 1330:
        _strip(c, [(a, b, 1) for a, b in r[:5]])
    c.source("PSX, State Bank of Pakistan, Pakistan Investors Research")
    return c


def _news_page(cfg, now, items: list[dict], when: str) -> Note | None:
    if not items:
        return None
    from .impact import sectors_line
    rows = []
    for it in items:
        imp = it.get("impact") or {}
        sl = sectors_line(imp) if imp else ""
        rows.append({"title": it["t"], "text": imp.get("summary") or "",
                     "meta": ". ".join(x for x in (it.get("s", ""), plain(sl).replace("Sectors in focus:", "Sectors:")) if x)})
    c = Note(cfg, "News", _date(now))
    n = {1: "One story that matters", 2: "Two stories that matter", 3: "Three stories that matter",
         4: "Four stories that matter", 5: "Five stories that matter"}
    rows = rows[:5]
    c.h1(f"{n[len(rows)]} for the market{when}")
    c.stories(rows)
    return c


def _album(pages: list) -> list[bytes]:
    pages = [p for p in pages if p]
    return [p if isinstance(p, bytes) else p.png(f"{i} of {len(pages)}" if len(pages) > 1 else "", i == len(pages))
            for i, p in enumerate(pages, 1)]


def close_cards(cfg, now, ctx) -> list[bytes]:
    k = _k(ctx.get("idx"))
    pages = [_market_page(cfg, now, ctx, "close"), _why_page(cfg, now, ctx, "close"),
             _news_page(cfg, now, ctx.get("headlines") or [], " today")]
    base = k["kse_index_close"] - k["kse_index_change"]
    p = k["kse_index_change"] / base * 100
    if abs(p) >= 2:      # a big day opens with the poster
        pages.insert(0, _index_poster(cfg, now, k["kse_index_close"], base, ctx.get("sector_pts") or [], "KSE-100 close"))
    return _album(pages)


def _index_poster(cfg, now, cur, pre, sector_pts, kind) -> bytes:
    chg, sec = cur - pre, sorted([(n, v) for n, _, v in sector_pts], key=lambda s: -s[1])
    pick = [s for s in (sec if len(sec) <= 6 else sec[:2] + sec[-4:] if chg < 0 else sec[:4] + sec[-2:]) if abs(s[1]) >= 1]
    return poster(cfg, kind, f"{now:%A %-d %B}", f"{cur:,.0f}", f"{'Down' if chg < 0 else 'Up'} {abs(chg):,.0f} points",
                  f"{abs(chg / pre * 100):.2f}% {'lower' if chg < 0 else 'higher'}", market_headline(chg, pre, [(n, v) for n, v in sec]),
                  bars=[(sector(n), v) for n, v in pick], bars_title="Points each sector added to or took from the index")


def midday_cards(cfg, now, ctx) -> list[bytes]:
    return _album([_market_page(cfg, now, ctx, "midday"), _why_page(cfg, now, ctx, "midday"),
                   _news_page(cfg, now, ctx.get("headlines") or [], " so far")])


def opening_cards(cfg, now, ctx) -> list[bytes]:
    return _album([_market_page(cfg, now, ctx, "opening")])


def _tidy_points(ctx, hl: list[str]) -> list[str]:
    """The rule-based list in plain words, without what the tables already show. AI points stay as they are."""
    if ctx.get("highlights_title"):
        return hl
    hl = [x for x in hl if not re.match(r"CPI |3M T-bill|SBP reserves", plain(x))]
    hl = [re.sub(r"T-bills vs policy rate: .*?market is pricing NO cut.*",
                 "T-bills pay more than the policy rate: banks do not expect a cut soon", x) for x in hl]
    return [re.sub(r"\s*\(\d{4}-\d\d-\d\d\)", "", x) for x in hl]


def _morning_page(cfg, now, ctx) -> Note:
    idx, hist = ctx.get("idx") or [], (ctx.get("hist") or [])[-22:]
    k = _k(idx)
    c = Note(cfg, "Morning Briefing", _date(now))
    closes = [r["kse_index_close"] for r in hist]
    m = (closes[-1] / closes[0] - 1) * 100 if len(closes) >= 10 else None
    cur, chg = k["kse_index_close"], k["kse_index_change"]
    p = chg / (cur - chg) * 100
    if m is not None and abs(m) >= 2:
        c.h1(f"KSE-100 starts from {cur:,.0f}, {'down' if m < 0 else 'up'} {abs(m):.1f}% in {len(closes)} sessions")
    else:
        c.h1(f"KSE-100 starts the day from {cur:,.0f}")
    c.para(f"The index last closed {'down' if chg < 0 else 'up'} {abs(chg):,.0f} points ({abs(p):.2f}%)."
           + (f" Its highest close in these {len(closes)} sessions was {max(closes):,.0f} and its lowest {min(closes):,.0f}." if len(closes) >= 10 else ""))
    if len(closes) >= 5:
        c.exhibit(f"KSE-100, last {len(closes)} sessions", "Points")
        c.chart(closes, _day_labels([r["date"] for r in hist]), h=280)
    hl = _tidy_points(ctx, ctx.get("highlights") or [])
    c.points(ctx.get("highlights_title") or "What to know today", hl[:5])
    r = _rates(ctx.get("sbp") or {}, ctx.get("cpi"))
    if r:
        half = (len(r) + 1) // 2
        c.exhibit("Rates, rupee and reserves")
        c.table(["", "", "", ""], [(a[0], (a[1], None), (b[0] if b else ""), (b[1] if b else ""))
                                   for a, b in zip(r[:half], r[half:] + [None] * (2 * half - len(r)))], [30, 20, 30, 20], "lrlr")
        c.source("PSX, State Bank of Pakistan, PBS")
    return c


def _us_page(cfg, mk) -> Note | None:
    from .cards import CUES, MEGA, US_SYMS
    if not all(s in mk for s in US_SYMS):
        return None
    sp = mk["^GSPC"]
    c = Note(cfg, "Wall Street Close", _date(datetime.strptime(sp["date"], "%Y-%m-%d")))
    ps = [mk[s]["pct"] for s in US_SYMS]
    word = "higher" if min(ps) > 0 else "lower" if max(ps) < 0 else "mixed"
    c.h1(f"Wall Street closed {word}; S&P 500 {'up' if sp['pct'] >= 0 else 'down'} {abs(sp['pct']):.1f}%")
    rows = [(n, f"{mk[s]['last']:,.0f}", (f"{mk[s]['last'] - mk[s]['prev']:+,.0f}", mk[s]["pct"]), (pct(mk[s]["pct"], 2), mk[s]["pct"]))
            for s, n in zip(US_SYMS, ("S&P 500", "Nasdaq", "Dow Jones"))]
    c.exhibit("US indices")
    c.table(["Index", "Close", "Points", "Change"], rows, [34, 24, 21, 21], "lrrr", fs=25, pad=10)
    h = [v for v in (sp.get("hist") or [])[-22:] if v]
    if len(h) >= 8:
        c.exhibit(f"S&P 500, last {len(h)} sessions", "Points")
        c.chart(h, [], h=270)
    mega = sorted([(s, (pct(mk[s]["pct"]), mk[s]["pct"])) for s in MEGA if s in mk and mk[s].get("pct") is not None], key=lambda x: -x[1][1])
    if len(mega) >= 6:
        _two(c, "Large US stocks, best", mega[:4], "Large US stocks, weakest", mega[::-1][:4], ["Stock", "Change"], [55, 45], "lr")
    cues = [(n, f.format(mk[s]["last"]), (pct(mk[s]["pct"]), mk[s]["pct"])) for s, n, f in CUES if s in mk and mk[s].get("pct") is not None][:6]
    if cues:
        c.exhibit("Other markets")
        c.table(["Market", "Level", "Change"], cues, [50, 28, 22], "lrr")
    c.source("Yahoo Finance")
    return c


def _commodity_page(cfg, now, mk) -> Note | None:
    from .cards import COMMOD_MAIN, COMMOD_WHY
    main = [(s, n, u, f) for s, n, u, f in COMMOD_MAIN if s in mk and mk[s].get("pct") is not None]
    if len(main) < 2:
        return None
    c = Note(cfg, "Commodities", _date(now))
    s0, n0, u0, f0 = max(main, key=lambda x: abs(mk[x[0]]["pct"]) if x[0] in ("BZ=F", "GC=F") else 0)
    p0 = mk[s0]["pct"]
    if abs(p0) >= 1:
        c.h1(f"{n0.replace(' oil', '')} {'rose' if p0 > 0 else 'fell'} {abs(p0):.1f}% to {f0.format(mk[s0]['last'])}")
    else:
        c.h1("A quiet night for oil and gold")
    why = [f"{n} {'up' if mk[s]['pct'] > 0 else 'down'} {abs(mk[s]['pct']):.1f}%: {COMMOD_WHY[s][0 if mk[s]['pct'] > 0 else 1]}."
           for s, n, _, _ in main if s in COMMOD_WHY and abs(mk[s]["pct"]) >= 0.5][:3]
    if why:
        c.para(" ".join(why))
    h = [v for v in (mk[s0].get("hist") or [])[-22:] if v]
    if len(h) >= 8:
        c.exhibit(f"{n0}, last {len(h)} sessions", u0.replace("/", " per "))
        c.chart(h, [], h=280, fmt=f0)
    rows = [(n, u.replace("/", " / "), f.format(mk[s]["last"]), (pct(mk[s]["pct"]), mk[s]["pct"])) for s, n, u, f in main]
    c.exhibit("Energy and metals")
    c.table(["Commodity", "Unit", "Price", "Change"], rows, [32, 26, 22, 20], "llrr")
    linked = [(n, sct, f"{mk[s]['last']:,.2f}", (pct(mk[s]["pct"]), mk[s]["pct"])) for s, (n, sct) in (cfg.get("commodities") or {}).items()
              if s in mk and mk[s].get("pct") is not None and s not in {x[0] for x in main}][:7]
    if linked:
        c.exhibit("Others that matter for PSX companies")
        c.table(["Commodity", "Who it affects", "Price", "Change"], linked, [28, 36, 18, 18], "llrr")
    c.source("Yahoo Finance (futures prices)")
    return c


def calendar_note(cfg, kind: str, head: str, date: str, groups, note: str = "") -> Note:
    c = Note(cfg, kind, date)
    c.h1(head)
    for title, rows in groups:
        rows = [(a, b) for a, b in rows if b]
        if not rows or c.y > MAX_H - 260:
            continue
        c.exhibit(title)
        c.table(["", ""], rows[:9], [26, 74], "ll", fs=24, two_line=1)
        c.y += 6
    if note:
        c.source(note.replace("'Expected'", "PSX, SBP. Expected"))
    else:
        c.source("PSX, State Bank of Pakistan, PBS")
    return c


def morning_cards(cfg, now, ctx) -> list[bytes]:
    from .common import log
    mk = ctx.get("gmk") or {}
    pages = [_morning_page(cfg, now, ctx)]
    cal = [g for g in ctx.get("calendar") or [] if g[1]]
    for fn in (lambda: calendar_note(cfg, "Calendar", "What is due today and next", _date(now), cal,
                                     "'Expected' is the usual release day; the publisher can move it.") if cal else None,
               lambda: _us_page(cfg, mk), lambda: _commodity_page(cfg, now, mk),
               lambda: _news_page(cfg, now, ctx.get("headlines") or [], " this morning")):
        try:
            pages.append(fn())
        except Exception:  # noqa: BLE001 - one page failing must not drop the album
            log.exception("a morning page failed")
    return _album(pages)


def week_cards(cfg, now, ctx) -> list[bytes]:
    hist = (ctx.get("hist") or [])[-22:]
    w = ctx.get("week")
    c = Note(cfg, "Week in Review", ctx.get("week_label") or _date(now))
    if w:
        c.h1(f"KSE-100 {'lost' if w['chg'] < 0 else 'gained'} {abs(w['chg']):,.0f} points this week")
        c.para(f"The index closed the week at {w['close']:,.0f}, {'down' if w['chg'] < 0 else 'up'} {abs(w['pct']):.2f}%.")
    else:
        c.h1("The week on PSX")
    if len(hist) >= 5:
        c.exhibit(f"KSE-100, last {len(hist)} sessions", "Points")
        c.chart([r["kse_index_close"] for r in hist], _day_labels([r["date"] for r in hist]), h=280)
    g, lo = ([(x[0], (pct(x[1]), x[1])) for x in ctx.get(k) or []][:5] for k in ("week_gain", "week_lose"))
    _two(c, "Rose most this week", g, "Fell most this week", lo, ["Stock", "Change"], [55, 45], "lr")
    if s := ctx.get("week_strip"):
        _strip(c, [(plain(x[0]), re.sub(r"^([+-]?)([\d.]+)m \$$", r"\1$\2m", plain(x[1])), 1) for x in s])
    c.points(ctx.get("highlights_title") or "Also this week", _tidy_points(ctx, ctx.get("week_highlights") or [])[:4])
    c.source("PSX, NCCPL, Pakistan Investors Research")
    return _album([c, calendar_note(cfg, "Week Ahead", "What to watch next week", ctx.get("ahead_label", ""), ctx.get("ahead") or [])])


def news_card(cfg, now, items, title2: str) -> bytes | None:
    c = _news_page(cfg, now, items, "")
    return c.png("", True) if c else None


def broker_card(cfg, now, items) -> bytes | None:
    if not items:
        return None
    c = Note(cfg, "Broker Research", _date(now))
    c.h1("What the brokers published today")
    c.stories([{"title": it["title"], "text": "", "meta": ", ".join(x for x in (it["short"], it.get("kind") or "") if x)} for it in items])
    c.source("the brokers named above. The views are theirs, not ours.")
    return c.png("", True)


def results_card(cfg, now, ctx) -> bytes:
    rows = ctx.get("rows") or []
    c = Note(cfg, "Results", _date(now))
    up, dn = sum(1 for r in rows if (r[3] or 0) > 0), sum(1 for r in rows if (r[3] or 0) < 0)
    c.h1(f"{len(rows)} {'company' if len(rows) == 1 else 'companies'} reported today: {up} better, {dn} worse than a year ago"
         if up + dn else "Results announced today")
    if rows:
        c.exhibit("Results today", "EPS against a year ago")
        c.table(["Company", "Result", "Change"], [(a, b, (r, s) if s is not None else r) for a, b, r, s in rows[:14]], [18, 56, 26], "llr", fs=22, two_line=1)
    if s := ctx.get("stats"):
        _strip(c, [(plain(x[0]), plain(x[1]), 1) for x in s])
    c.points(ctx.get("highlights_title") or "Worth noting", (ctx.get("highlights") or [])[:5])
    c.source("PSX announcements")
    return c.png("", True)


# ===================================================================== alerts
def _auction(cfg, spec, when) -> bytes:
    a = spec["auction"]
    ys, old, pr = a["yields"], a.get("old") or {}, a.get("policy")
    full = lambda t: {"1-M": "1 month"}.get(t, t.replace("-M", " months").replace("-Y", " years"))     # noqa: E731
    got = [(t, y) for t, y in ys.items() if y is not None]
    mv = [round((y - old[t]) * 100) for t, y in got if old.get(t) is not None]
    name = "T-bill" if a["kind"] == "mtb" else "PIB"
    t, y = got[-1]
    try:
        day = f"{datetime.strptime(a['date'], '%b %d, %Y'):%-d %B %Y}"
    except (ValueError, TypeError):
        day = str(a["date"])
    c = Note(cfg, "Fixed Income", f"Auction of {day}")
    if mv and min(mv) > 0:
        c.h1(f"{name} yields rise at every tenor; the {full(t).replace(' months', '-month').replace(' years', '-year')} now pays {y:.2f}%")
    elif mv and max(mv) < 0:
        c.h1(f"{name} yields fall at every tenor; the {full(t).replace(' months', '-month').replace(' years', '-year')} now pays {y:.2f}%")
    else:
        c.h1(f"{name} auction: the {full(t).replace(' months', '-month').replace(' years', '-year')} pays {y:.2f}%")
    lead = []
    if pr is not None:
        ab, be = [t for t, v in got if v > pr + 0.005], [t for t, v in got if v < pr - 0.005]
        if len(ab) == len(got):
            lead.append(f"Every tenor sold above the {pr:g}% policy rate, a sign that banks do not expect a rate cut soon.")
        elif len(be) == len(got):
            lead.append(f"Every tenor sold below the {pr:g}% policy rate, a sign that banks expect rates to come down.")
        else:
            lead.append(f"The policy rate is {pr:g}%.")
    lead.append(f"After 15% tax, a filer keeps about {y * 0.85:.2f}% a year on the {full(t).replace(' months', '-month').replace(' years', '-year')} {'bill' if a['kind'] == 'mtb' else 'bond'}"
                + (f", against inflation of {a['cpi']:.1f}%." if a.get("cpi") is not None else "."))
    c.para(" ".join(lead))
    has_old = any(old.get(t) is not None for t, _ in got)
    c.exhibit("Cut-off yield" + (", this auction against the last" if has_old else ""), "ring = last, dot = now" if has_old else "")
    c.dumbbell([(full(t), old.get(t), v) for t, v in got], pr, "Policy rate")
    c.exhibit("Auction result")
    rows = []
    for t, v in ys.items():
        o = old.get(t)
        d = f"{round((v - o) * 100):+d}" if v is not None and o is not None else ""
        rows.append((full(t), f"{o:.2f}%" if o is not None else "", f"{v:.2f}%" if v is not None else "no bids accepted", d, f"{v * 0.85:.2f}%" if v is not None else ""))
    c.table(["Tenor", "Last auction", "This auction", "Change (bps)", "After 15% tax"], rows, [22, 19, 20, 19, 20], "lrrrr", fs=25, pad=10)
    c.source("State Bank of Pakistan, PBS. 100 bps = 1%.")
    return c.png("", True)


def _spec_date(when: datetime) -> str:
    return f"{when:%A, %-d %B %Y}, {when:%-I:%M %p}".replace("AM", "am").replace("PM", "pm")


def alert_card(cfg, spec: dict, when: datetime, tiles=None) -> bytes:
    """One alert or news item (same spec as cards.alert_card), or a poster when spec['big'] says so."""
    if spec.get("auction") and any(v is not None for v in spec["auction"]["yields"].values()):
        return _auction(cfg, spec, when)
    if b := spec.get("big"):
        return poster(cfg, plain(b.get("kind") or spec.get("kicker", "")), f"{when:%A %-d %B}", b["value"], b.get("tag", ""), b.get("side", ""),
                      b.get("head") or spec.get("title", ""), bars=b.get("bars"), rows=b.get("rows"), text=b.get("text", ""),
                      bars_title=b.get("bars_title", ""), source=spec.get("source") or "PSX")
    parts = [plain(x) for x in re.split(r"\s*·\s*", clean(spec.get("kicker") or "Market update")) if x.strip()]
    if parts[0].lower() == "important":
        parts = ["Market News"] + parts[1:]
    c = Note(cfg, parts[0], _spec_date(when))
    if len(parts) > 1:
        sub = ", ".join(parts[1:])
        c.t(L, c.y + 8, c._fit(sub[0].upper() + sub[1:], R - L, 23, 700), 23, 700, GREEN)
        c.y += 34
    c.h1(spec.get("title", ""))
    imp = spec.get("impact")
    if spec.get("why") and imp:            # news: the short explanation comes first
        c.para(spec["why"])
    if st := spec.get("stats"):
        _stats(c, st[:4])
    rows = spec.get("rows") or []
    if rows:
        left, right = any(r[0] for r in rows), any(r[2] for r in rows)
        c.exhibit(spec.get("rows_title") or "Details")
        data, ws, al = [], [], ""
        lw = min(34, 6 + max(width(plain(r[0]), 24, 700) for r in rows) / (R - L) * 100) if left else 0
        rw = min(38, 5 + max(width(plain(r[2]), 24, 700) for r in rows) / (R - L) * 100) if right else 0
        mid = any(plain(r[1]) for r in rows)
        for a, b, v, sg in rows[:14]:
            row = ([a] if left else []) + ([b] if mid or not left else []) + ([(v, sg) if sg is not None else v] if right else [])
            data.append(row)
        if left:
            ws.append(lw)
            al += "l"
        if mid or not left:
            ws.append(max(20, 100 - lw - rw))
            al += "l"
        if right:
            ws.append(rw if mid or not left else 100 - lw)
            al += "r"
        two = (1 if left else 0) if (mid or not left) else None
        if two == 0:       # facts only: plain weight, full sentences
            for r in data:
                for i, ln in enumerate(wrap(plain(r[0]), R - L - (rw / 100 * (R - L)) - 18, 25)[:3]):
                    c.t(L + 9, c.y + 25 + i * 35, ln, 25)
                    c.y += 35 if i else 0
                if right:
                    v, sg = r[-1] if isinstance(r[-1], tuple) else (r[-1], None)
                    c.t(R - 9, c.y + 25, plain(v), 25, 700, _sign(sg), "rm")
                c.y += 50
                c.line(L, c.y, R, c.y)
            c.y += 14
        else:
            c.table([""] * len(ws), data, ws, al, fs=24, pad=10, two_line=two)
            c.y += 4
    if spec.get("why") and not imp:
        c.points(spec.get("why_title") or "Why it matters", [spec["why"]])
    if spec.get("extra"):
        c.points(spec.get("extra_title") or "The bigger picture", spec["extra"][:4])
    lines = []
    if imp and (imp.get("pos") or imp.get("neg")):
        lines += [("Likely to help", imp["pos"])] if imp.get("pos") else []
        lines += [("Under pressure", imp["neg"])] if imp.get("neg") else []
    elif sectors := (spec.get("sectors") or (imp or {}).get("sectors")):
        lines.append(("Sectors", sectors))
    if spec.get("stocks"):
        lines.append(("Stocks", spec["stocks"]))
    for lab, xs in lines:
        lw = width(lab + ": ", 24, 700)
        for i, ln in enumerate(wrap(plain(", ".join(xs[:7])), R - L - lw - 8, 24)[:2]):
            if not i:
                c.t(L, c.y + 16, lab + ": ", 24, 700)
            c.t(L + lw + 4, c.y + 16, ln, 24)
            c.y += 35
        c.y += 5
    if lines:
        c.y += 8
    if tiles:
        _strip(c, [(plain(a), v + (f" ({p:+.2f}%)" if p is not None else ""), 1.25 if p is not None else 1) for a, v, p in tiles[:3]])
    if spec.get("source"):
        c.source(spec["source"])
    return c.png("", True)


def _stats(c: Note, st: list):
    """Two to four headline figures in a ruled row: label, big value, note."""
    w = (R - L) / len(st)
    c.line(L, c.y, R, c.y, GREEN, 3)
    subs = [plain(s[3]) if len(s) > 3 and s[3] else "" for s in st]
    h = 134 if any(subs) else 104
    for i, (s, sub) in enumerate(zip(st, subs)):
        x = L + i * w + (18 if i else 2)
        rm = w - 26
        c.t(x, c.y + 28, c._fit(plain(s[0]), rm, 21), 21, 400, MUTED)
        v, sz = plain(s[1]), 44
        while width(v, sz, 800) > rm and sz > 24:
            sz -= 1
        c.t(x, c.y + 70, v, sz, 800, _sign(s[2]) if not sub else INK)
        if sub:
            z = 21
            while width(sub, z, 600) > rm and z > 16:
                z -= 0.5
            c.t(x, c.y + 112, c._fit(sub, rm, z, 600), z, 600, _sign(s[2]) if s[2] is not None else MUTED)
        if i:
            c.line(L + i * w, c.y + 18, L + i * w, c.y + h - 14)
    c.y += h
    c.line(L, c.y, R, c.y)
    c.y += 22


# ===================================================================== price tables (pkprices.py)
class Prices(Note):
    """Takes the same blocks as `cards.Card` (tiles, grid, highlights), so the price cards need one description only."""

    @staticmethod
    def _cell(c):
        from . import cards
        if not isinstance(c, tuple):
            return c
        s = str(c[0]).replace("▲ ", "+").replace("▼ ", "-")
        return s, 1 if c[1] == cards.UP else -1 if c[1] == cards.DOWN else None

    def grid(self, y, title, headers, rows, xs, aligns, right_title="", row_h=40, max_rows=40):
        n = len(headers)
        ends = [xs[i + 1] - (0 if aligns[i + 1] == "left" else 118) if i + 1 < n else 984 for i in range(n)]
        ws = [max(70, e - (x if a == "left" else x - 118)) for x, a, e in zip(xs, aligns, ends)]
        ws = [ends[0] - xs[0]] + [(xs[i] - max(xs[i - 1], 0) if aligns[i] == aligns[i - 1] == "right" else ws[i]) for i in range(1, n)]
        self.exhibit(title, right_title.capitalize())
        self.table(headers, [[self._cell(c) for c in r] for r in rows[:max_rows]], ws,
                   "".join("l" if a == "left" else "r" for a in aligns), fs=22 if row_h < 38 else 24, pad=5 if row_h < 38 else 8)
        return self.y

    def tiles(self, y, items, title=None, cols=3):
        rows = []
        for it in items:
            ch, consumer = it[2], len(it) > 3 and it[3]
            sg = None if ch is None or abs(ch) < 0.05 else (-ch if consumer else ch)
            rows.append((it[0], it[1], (("n/a" if ch is None else f"{ch:+.1f}%" if abs(ch) >= 0.05 else "0.0%"), sg)))
        self.exhibit(title or "Prices")
        self.table(["Item", "Price", "Change"], rows, [52, 28, 20], "lrr", fs=25, pad=9)
        return self.y

    def highlights(self, y, lines, title="", max_lines=8):
        if title == "How to read":     # small print
            self.para(" ".join(lines[:max_lines]), 21)
        else:
            self.points(title, lines[:max_lines], max_y=4000)
        return self.y


def prices(cfg, kind: str, head: str, sub: str, blocks) -> bytes:
    c = Prices(cfg, kind, sub)
    c.h1(head)
    for b in blocks:
        b(c, c.y)
    return c.png("")
