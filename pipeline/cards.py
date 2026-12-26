"""Infographic cards (PNG) in the PAKISTAN INVESTORS brand style.

Every brief and important alert is posted as a dark, premium infographic:
logo + tagline on top, a big serif title, rounded panels with large numbers,
sparklines, gainers/losers, "Key highlights" and the brand footer.

Colour system (from the brand kit): dark green background, growth green,
gold accent, cream text. Each content category has its own accent:
PSX green · US blue · commodities gold · fixed income purple ·
economy slate · breaking news / alerts red. Gains are green with ▲, losses
red with ▼, so colour is never the only signal.

Layout uses pixel coordinates from the top-left of the card (1080 px wide).
Drop a transparent `assets/logo.png` into the repo to replace the drawn logo.
"""
from __future__ import annotations

import io
import re
import textwrap
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False  # "$21bn · $26bn" must not become math text
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import to_rgb  # noqa: E402
from matplotlib.patches import Arc, Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# One light, easy-to-read scheme for every post (brand: deep green + gold on warm white)
CREAM = "#14281c"      # main text: near-black green (name kept from the old dark theme)
WORDMARK = "#1d5c36"   # brand green
GOLD = "#b8862a"
GOLD_L = "#c99a3c"
UP = "#1a8a4a"
DOWN = "#c8372f"
FLAT = "#8a928c"
SERIF = "STIXGeneral"
SANS = "DejaVu Sans"


def _style(cfg: dict) -> str:
    return str(((cfg or {}).get("brand") or {}).get("style", "v1"))


def _note_style(name: str):
    """brand.style v3: draw this card in the research-note style (`notecard.py`). If that fails, the v2 drawing below
    is used, so a layout problem can never cost a post."""
    def deco(fn):
        import functools

        @functools.wraps(fn)
        def run(cfg, *a, **kw):
            if _style(cfg) == "v3":
                from . import notecard
                from .common import log
                try:
                    return getattr(notecard, name)(cfg, *a, **kw)
                except Exception:  # noqa: BLE001
                    log.exception("research-note card %s failed: old layout used", name)
            return fn(cfg, *a, **kw)
        return run
    return deco


def _fonts() -> bool:
    """Register the bundled Inter family (assets/fonts, SIL OFL) once; False if the files are missing."""
    global _FONTS_OK
    if _FONTS_OK is None:
        from matplotlib import font_manager
        files = sorted((ASSETS / "fonts").glob("Inter*.otf")) + sorted((ASSETS / "fonts").glob("LibreFranklin*.ttf"))
        for f in files:
            try:
                font_manager.fontManager.addfont(str(f))
            except Exception:  # noqa: BLE001
                pass
        _FONTS_OK = bool(files)
    return _FONTS_OK


_FONTS_OK: bool | None = None

_LIGHT = {"bg": "#f3efe4", "bg2": "#fdfcf8", "accent": "#1d6b3c", "accent2": "#1d6b3c", "title2": "#a87b22",
          "panel": "#ffffff", "edge": "#e1dccd", "tile": "#f7f5ef", "muted": "#6b766e", "glow": "#d8b45a",
          "chip": "#1d6b3c", "chip2": "#55665b"}
# Same colours everywhere; the name only sets the footer label
THEMES = {name: {**_LIGHT, "nav": nav} for name, nav in (
    ("psx", "MARKETS"), ("us", "GLOBAL MARKETS"), ("commodity", "COMMODITIES"), ("fixed", "FIXED INCOME"),
    ("economy", "ECONOMY"), ("alert", "MARKETS"), ("gold", "MARKETS"), ("research", "RESEARCH"))}

_EMOJI = re.compile("[\U00010000-\U0010FFFF☀-➿️‍⬀-⯿←-⇿⌚-⏿]")


def clean(s: str) -> str:
    """Plain text for images: no HTML, no emoji (the card font can't draw them)."""
    import html as _html

    from .style import tidy
    s = re.sub(r"<[^>]+>", "", s or "")
    s = tidy(_html.unescape(s))  # no emoji, no long dashes
    s = _EMOJI.sub("", s)
    return re.sub(r"[ \t]+", " ", s).strip()


LEVEL_COL = {"High": "#d64545", "Medium": "#b8862a", "Low": "#5d7387"}
TONE_COL = {"Positive": "#2f9e5b", "Negative": "#d64545", "Mixed": "#b8862a", "Neutral": "#5d7387"}


_QR_CACHE: dict[str, object] = {}


def _qr_matrix(url: str):
    """QR code rows (1 = dark) for the channel link, or None (no link set / segno not installed)."""
    url = (url or "").strip()
    if not url.startswith("http"):
        return None
    if url not in _QR_CACHE:
        try:
            import segno
            _QR_CACHE[url] = [list(r) for r in segno.make(url, error="m", micro=False).matrix]
        except Exception:  # noqa: BLE001 - no QR is better than no card
            _QR_CACHE[url] = None
    return _QR_CACHE[url]


_SP_CASE = False


def sp(s: str) -> str:
    """Letter-spaced caps (the brand's wide-tracked look)."""
    if _SP_CASE:   # research-note style: sentence case, no tracking
        return s[:1].upper() + s[1:]
    return " ".join(s.upper())


def _col(x: float | None) -> str:
    if x is None or abs(x) < 1e-9:
        return FLAT
    return UP if x > 0 else DOWN


def _tri(x: float | None) -> str:
    if x is None or abs(x) < 1e-9:
        return "■"
    return "▲" if x > 0 else "▼"


def _num(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}"


def _wrap(s: str, width_px: float, size: float, bold: bool = False, serif: bool = False) -> list[str]:
    per_char = size * 1.389 * (0.50 if serif else (0.60 if bold else 0.55))
    return textwrap.wrap(clean(s), max(8, int(width_px / per_char)))


# ===================================================================== card
class Card:
    W = 1080
    L, R = 40, 1040

    def __init__(self, cfg: dict, theme: str = "psx", height: int = 1560):
        self.cfg = cfg
        self.v2 = _style(cfg) in ("v2", "v3") and _fonts()
        self.v3 = self.v2 and _style(cfg) == "v3"
        global _SP_PLAIN, _SP_CASE
        _SP_PLAIN, _SP_CASE = self.v2, self.v3
        self.t = THEMES.get(theme, THEMES["psx"])
        self.H = height
        self.fig = plt.figure(figsize=(self.W / 100, height / 100), dpi=100)
        self._background()
        self._header()

    # ------------------------------------------------------------ primitives
    def _x(self, x: float) -> float:
        return x / self.W

    def _y(self, y: float) -> float:
        return 1 - y / self.H

    def text(self, x, y, s, size, color=CREAM, bold=False, ha="left", va="center", serif=False,
             alpha=1.0, italic=False):
        if self.v2:  # Inter everywhere; titles in Inter Display (no serif, no italic tricks)
            fam = "Inter Display" if serif else "Inter"
            wt = "bold" if (bold or serif) else "normal"
            if self.v3:
                fam, wt = ("Libre Franklin ExtraBold", 800) if serif else ("Libre Franklin", wt)
            size = size * (0.86 if serif else 1.0)
        else:
            fam, wt = (SERIF if serif else SANS), ("bold" if bold else "normal")
        self._mark(y + size * (1.2 if va == "center" else 1.5))
        self.fig.text(self._x(x), self._y(y), s, fontsize=size, color=color, ha=ha, va=va, alpha=alpha,
                      fontweight=wt, fontstyle="italic" if italic else "normal", family=fam, zorder=10)

    def rect(self, x, y, w, h, color, radius=18, edge=None, lw=1.2, alpha=1.0, z=1):
        self._mark(y + h)
        if self.v3:
            radius = 0
        self.fig.patches.append(FancyBboxPatch(
            (self._x(x), self._y(y + h)), w / self.W, h / self.H, transform=self.fig.transFigure,
            boxstyle=f"round,pad=0,rounding_size={radius / self.W}" if radius else "square,pad=0",
            facecolor=color, edgecolor=edge or "none", linewidth=lw if edge else 0, alpha=alpha, zorder=z))

    def line(self, x1, y1, x2, y2, color=None, lw=1.0, alpha=1.0):
        self.fig.add_artist(plt.Line2D([self._x(x1), self._x(x2)], [self._y(y1), self._y(y2)],
                                       transform=self.fig.transFigure, color=color or self.t["edge"],
                                       lw=lw, alpha=alpha, zorder=4))

    def axes(self, x, y, w, h, z=5):
        self._mark(y + h)
        ax = self.fig.add_axes([self._x(x), self._y(y + h), w / self.W, h / self.H], zorder=z)
        ax.patch.set_alpha(0)
        ax.axis("off")
        return ax

    def _mark(self, bottom: float) -> None:
        """Lowest point drawn by the card's content (not the footer): used to close up empty space."""
        if not getattr(self, "_in_footer", False):
            self._ymax = max(getattr(self, "_ymax", 0.0), bottom)

    def png(self) -> bytes:
        buf = io.BytesIO()
        self.fig.savefig(buf, format="png", dpi=100)
        plt.close(self.fig)
        data = buf.getvalue()
        # v2: a card whose content ends well above the footer is closed up (the calendar card was half empty)
        fy = getattr(self, "_footer_y", None)
        bottom = getattr(self, "_ymax", 0.0)
        if self.v2 and fy and bottom and fy - (bottom + 40) > 60:
            from PIL import Image
            im = Image.open(io.BytesIO(data))
            cut_from, cut_to = int(bottom + 40), int(fy - 10)
            top, foot = im.crop((0, 0, im.width, cut_from)), im.crop((0, cut_to, im.width, im.height))
            out = Image.new(im.mode, (im.width, top.height + foot.height))
            out.paste(top, (0, 0))
            out.paste(foot, (0, top.height))
            b2 = io.BytesIO()
            out.save(b2, format="PNG")
            data = b2.getvalue()
        return data

    # ------------------------------------------------------------ frame
    def _background(self):
        ax = self.fig.add_axes([0, 0, 1, 1], zorder=-10)
        ax.axis("off")
        if self.v2:  # one flat paper colour: the gradient + glow read as a template
            ax.add_patch(Rectangle((0, 0), 1, 1, color="#ffffff" if self.v3 else "#f7f5ef", transform=ax.transAxes))
            if self.v3:
                ax.add_patch(Rectangle((0, 1 - 104 / self.H), 1, 104 / self.H, color="#0f4d2e", transform=ax.transAxes))
                ax.add_patch(Rectangle((0, 1 - 104 / self.H), 112 / self.W, 104 / self.H, color="#ffffff", transform=ax.transAxes))
                ax.add_patch(Rectangle((0, 1 - 112 / self.H), 1, 8 / self.H, color="#f2b21b", transform=ax.transAxes))
            else:
                ax.add_patch(Rectangle((0, 1 - 8 / self.H), 1, 8 / self.H, color=WORDMARK, transform=ax.transAxes))
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            return
        top, bot = np.array(to_rgb(self.t["bg2"])), np.array(to_rgb(self.t["bg"]))
        k = np.linspace(0, 1, 400)[:, None, None] ** 0.8
        grad = np.repeat(top * (1 - k) + bot * k, 2, axis=1)
        ax.imshow(grad, extent=[0, 1, 0, 1], aspect="auto", interpolation="bicubic", origin="upper")
        yy, xx = np.mgrid[0:1:220j, 0:1:220j]
        aspect = self.H / self.W
        glow = np.zeros((220, 220, 4))
        glow[..., :3] = to_rgb(self.t["glow"])
        d = np.sqrt((xx - 0.86) ** 2 + ((yy - 0.10) * aspect) ** 2)
        glow[..., 3] = np.clip(1 - d / 0.80, 0, 1) ** 2.2 * 0.16
        ax.imshow(glow, extent=[0, 1, 0, 1], aspect="auto", origin="upper", interpolation="bilinear")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    def logo(self, x, y, s):
        ax = self.axes(x, y, s, s, z=8)
        p = ASSETS / "logo.png"
        if p.exists():
            ax.imshow(plt.imread(str(p)))
            ax.set_aspect("equal")
            return
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        # "P": cream stem + bowl, green inner stem with a minaret tip
        ax.add_patch(Rectangle((2, 4), 17, 86, color=CREAM, zorder=2))
        ax.add_patch(Rectangle((2, 86), 30, 8, color=CREAM, zorder=2))
        ax.add_patch(Rectangle((2, 50), 30, 8, color=CREAM, zorder=2))
        ax.add_patch(Arc((32, 72), 36, 36, theta1=-90, theta2=90, color=CREAM, lw=s * 0.058, zorder=2))
        ax.add_patch(Rectangle((7, 4), 7, 52, color="#2f8f4e", zorder=3))
        ax.add_patch(Polygon([(7, 56), (10.5, 66), (14, 56)], color="#2f8f4e", zorder=3))
        # rising bars (green -> gold) and the gold arrow
        for bx, bh, c in ((56, 26, "#2f8f4e"), (70, 40, "#7aa548"), (84, 56, GOLD)):
            ax.add_patch(Rectangle((bx, 4), 11, bh, color=c, zorder=2))
        ax.annotate("", xy=(99, 98), xytext=(46, 40), zorder=5,
                    arrowprops={"arrowstyle": "-|>,head_length=0.8,head_width=0.5", "color": GOLD_L, "lw": 3.2})

    def _header(self):
        b = self.cfg.get("brand", {})
        if self.v3:
            ax = self.axes(17, 13, 78, 76, z=8)
            ax.imshow(plt.imread(str(ASSETS / "logo-mark.png")))
            n = b.get("name") or "Pakistan Investors"
            self.text(140, 53, n.title() if n.isupper() else n, 23, "white", serif=True)
            return
        if self.v2:  # compact masthead: mark + wordmark left, nothing decorative on the right
            self.logo(40, 34, 64)
            self.text(118, 56, (b.get("name") or "PAKISTAN INVESTORS").upper(), 19, WORDMARK, bold=True)
            self.text(119, 84, "Pakistan Stock Exchange research and data", 10.5, self.t["muted"])
            self.line(self.L, 124, self.R, 124, color=self.t["edge"], lw=1.2)
            return
        self.logo(40, 26, 100)
        words = (b.get("name") or "PAKISTAN INVESTORS").upper().split(" ", 1)
        self.text(158, 52, sp(words[0]), 23, WORDMARK, bold=True, serif=True)
        if len(words) > 1:
            self.text(158, 88, sp(words[1]), 23, WORDMARK, bold=True, serif=True)
        self.text(160, 118, "IDEAS  |  INSIGHTS  |  OPPORTUNITIES  |  COMMUNITY", 8.6, self.t["muted"], bold=True)
        self.text(self.R, 62, sp("Understand money."), 11, CREAM, ha="right")
        self.text(self.R, 86, sp("Understand markets."), 11, CREAM, ha="right")

    def title_block(self, t1: str, t2: str, sub: str, y: int = 160, series=None, base=None) -> int:
        if self.v3:
            self.text(self.R, 53, sub, 16, "#dbe7df", ha="right")
            ttl = clean(f"{t1} {t2}")
            ttl = ttl if any(ch.islower() for ch in ttl) else ttl.capitalize()
            size = min(42, 1000 / max(1, len(ttl)) / 1.389 / 0.52)
            self.text(self.L - 1, y + 28, ttl, size, CREAM, serif=True)
            return y + 84
        s1 = min(80, 1000 / max(1, len(t1)) / 1.389 / 0.74)
        s2 = min(50, 1000 / max(1, len(t2)) / 1.389 / 0.74)
        if series and len(series) >= 2 and not self.v2:
            # keep the decorative chart clear of the title text
            x0 = max(640, 40 + max(len(t1) * s1, len(t2) * s2) * 1.389 * 0.74 + 50)
            if x0 <= 1040 - 220:
                self._deco(series, base, x0)
        self.text(self.L, y + 70, t1.upper(), s1, CREAM, bold=True, serif=True)
        self.text(self.L + 2, y + 150, t2.upper(), s2, self.t["title2"], bold=True, serif=True)
        self.text(self.L + 4, y + 205, sp(sub), 14, CREAM, alpha=0.85)
        return y + 245

    def _deco(self, series, base=None, x0=640):
        """Faint real-data chart beside the title (top-right), like the brand templates."""
        ax = self.axes(x0, 150, 1040 - x0, 240, z=0)
        xs = np.arange(len(series))
        col = self.t["accent"]
        ax.plot(xs, series, color=col, lw=10, alpha=0.06, solid_capstyle="round")
        ax.plot(xs, series, color=col, lw=2.2, alpha=0.40)
        lo, hi = min(series), max(series)
        pad = (hi - lo) * 0.15 or 1
        ax.fill_between(xs, series, lo - pad, color=col, alpha=0.05)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(0, len(series) - 1)

    def footer(self):
        if self.v3:
            b = self.cfg.get("brand", {})
            y0 = self.H - 74
            self._in_footer, self._footer_y = True, y0
            self.line(self.L, y0 + 6, self.R, y0 + 6, color="#0f4d2e", lw=2)
            self.text(self.L, y0 + 38, "For information only. Not investment advice.", 14.4, self.t["muted"])
            if ig := (b.get("instagram") or "").lstrip("@").strip():
                self.text(self.R, y0 + 38, f"Instagram: @{ig}", 14.4, self.t["muted"], ha="right")
            self._in_footer = False
            return
        if self.v2:  # name + disclaimer left; Instagram / WhatsApp (logo, handle, scan code) right
            b = self.cfg.get("brand", {})
            y0 = self.H - 150
            self._in_footer, self._footer_y = True, y0
            self.line(self.L, y0, self.R, y0, color=self.t["edge"], lw=1.2)
            self.text(self.L, y0 + 50, (b.get("name") or "PAKISTAN INVESTORS").upper(), 12, WORDMARK, bold=True)
            self.text(self.L, y0 + 78, "For information only. Not investment advice.", 10.5, self.t["muted"])
            socials = []
            ig = (b.get("instagram") or "").lstrip("@").strip()
            if ig:
                socials.append(("instagram", f"@{ig}", f"https://instagram.com/{ig}"))
            wa = (b.get("whatsapp_link") or "").strip()
            if wa.startswith("http"):
                socials.append(("whatsapp", b.get("whatsapp_label") or "WhatsApp", wa))
            x = self.R
            for kind, label, url in reversed(socials):
                q = _qr_matrix(url)
                qs = 92
                if q is not None:
                    self._qr(q, x - qs / 2, y0 + 72, qs)
                    x -= qs + 22
                self._brand_glyph(kind, x - 15, y0 + 56, 30)
                self.text(x, y0 + 92, label, 11, CREAM, ha="right", bold=True)
                x -= max(150, len(label) * 9) + 26
            self._in_footer = False  # anything drawn after the footer still counts as content
            return
        y0 = self.H - 172
        self.line(self.L, y0, self.R, y0, color=GOLD, lw=1, alpha=0.45)
        navs = [(self.t.get("nav", "MARKETS"), "bars" if self.t.get("nav") != "GLOBAL MARKETS" else "globe"),
                ("INSIGHTS", "search"), ("EDUCATION", "book"), ("COMMUNITY", "people")]
        cw = (self.R - self.L) / 4
        b = self.cfg.get("brand", {})
        qr = _qr_matrix(b.get("channel_link") or "")
        for i, (label, icon) in enumerate(navs):
            cx = self.L + cw * (i + 0.5)
            if qr is not None and i == len(navs) - 1:
                # Pipeline 2.0: a scan-to-join code on every card, so a forwarded image brings readers back
                self._qr(qr, cx, y0 + 54, 74)
                self.text(cx, y0 + 112, sp("SCAN TO JOIN"), 9.5, CREAM, ha="center", alpha=0.9, bold=True)
            else:
                self._icon(icon, cx, y0 + 52, 46)
                self.text(cx, y0 + 98, sp(label), 9.5, CREAM, ha="center", alpha=0.9)
            if i:
                self.line(self.L + cw * i, y0 + 24, self.L + cw * i, y0 + 112, alpha=0.6)
        self.text(self.L, self.H - 30, "Sources: PSX · SBP · PBS · NCCPL", 10.5, self.t["muted"])
        if b.get("channel_link"):
            self.text(self.W / 2, self.H - 30, clean(b["channel_link"]).replace("https://", ""), 10.5,
                      self.t["accent2"], ha="center")
        self.text(self.R, self.H - 30, "Information only · not investment advice", 10.5, self.t["muted"], ha="right")

    def _brand_glyph(self, kind: str, cx: float, cy: float, s: float):
        """Simple one-colour Instagram / WhatsApp marks (as the platforms' guidelines allow for linking)."""
        ax = self.axes(cx - s / 2, cy - s / 2, s, s, z=7)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        ax.set_aspect("equal")
        col = CREAM
        if kind == "instagram":
            ax.add_patch(FancyBboxPatch((1, 1), 8, 8, boxstyle="round,pad=0,rounding_size=2.4", fill=False,
                                        edgecolor=col, lw=s * 0.075))
            ax.add_patch(Circle((5, 5), 2.0, fill=False, edgecolor=col, lw=s * 0.075))
            ax.add_patch(Circle((7.35, 7.35), 0.55, color=col))
        else:  # WhatsApp: round speech bubble with a tail and a handset
            ax.add_patch(Circle((5.2, 5.2), 3.9, fill=False, edgecolor=col, lw=s * 0.075))
            ax.add_patch(Polygon([(1.0, 0.6), (1.9, 3.1), (3.4, 1.8)], closed=True, color=col))
            ax.add_patch(Arc((5.2, 5.2), 3.6, 3.6, theta1=200, theta2=340, color=col, lw=s * 0.14))
            ax.add_patch(Circle((3.6, 4.5), 0.55, color=col))
            ax.add_patch(Circle((6.8, 4.5), 0.55, color=col))

    def _qr(self, m, cx: float, cy: float, s: float):
        """Draw a QR matrix (rows of 0/1) as a square of side s px centred on (cx, cy), with a white quiet zone."""
        n = len(m)
        self.rect(cx - s / 2 - 6, cy - s / 2 - 6, s + 12, s + 12, "#ffffff", radius=6, z=6)
        ax = self.axes(cx - s / 2, cy - s / 2, s, s, z=7)
        ax.imshow(1 - np.array(m, dtype=float), cmap="gray", vmin=0, vmax=1, interpolation="nearest",
                  extent=[0, n, 0, n])
        ax.set_xlim(0, n)
        ax.set_ylim(0, n)

    def _icon(self, kind: str, cx: float, cy: float, s: float):
        ax = self.axes(cx - s / 2, cy - s / 2, s, s, z=7)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        kw = {"fill": False, "edgecolor": CREAM, "lw": 1.8, "alpha": 0.9}
        if kind == "bars":
            for bx, bh in ((1.2, 3.5), (4.2, 5.5), (7.2, 8)):
                ax.add_patch(Rectangle((bx, 1), 2, bh, **kw))
        elif kind == "globe":
            ax.add_patch(Circle((5, 5), 4.2, **kw))
            ax.add_patch(Arc((5, 5), 4, 8.4, **{k: v for k, v in kw.items() if k != "fill"}))
            ax.plot([0.8, 9.2], [5, 5], color=CREAM, lw=1.6, alpha=0.9)
            ax.plot([1.6, 8.4], [7.5, 7.5], color=CREAM, lw=1.2, alpha=0.9)
            ax.plot([1.6, 8.4], [2.5, 2.5], color=CREAM, lw=1.2, alpha=0.9)
        elif kind == "search":
            ax.add_patch(Circle((4.2, 5.8), 3.0, **kw))
            ax.plot([6.4, 9.2], [3.6, 0.8], color=CREAM, lw=2.6, alpha=0.9, solid_capstyle="round")
        elif kind == "book":
            ax.add_patch(Polygon([(5, 1.5), (0.6, 2.6), (0.6, 8.8), (5, 7.7)], **kw))
            ax.add_patch(Polygon([(5, 1.5), (9.4, 2.6), (9.4, 8.8), (5, 7.7)], **kw))
        elif kind == "people":
            for hx, hy, r, bw in ((5, 7.2, 1.35, 5.2), (1.9, 6.0, 1.0, 3.4), (8.1, 6.0, 1.0, 3.4)):
                ax.add_patch(Circle((hx, hy), r, **kw))
                ax.add_patch(Arc((hx, hy - r - 2.4), bw, 4.4, theta1=0, theta2=180,
                                 **{k: v for k, v in kw.items() if k != "fill"}))
        elif kind == "doc":
            ax.add_patch(Polygon([(1.5, 0.5), (1.5, 9.5), (6.5, 9.5), (8.5, 7.5), (8.5, 0.5)], **kw))
            for yy in (6.5, 4.8, 3.1):
                ax.plot([3, 7], [yy, yy], color=CREAM, lw=1.4, alpha=0.9)

    # ------------------------------------------------------------ blocks
    def panel(self, x, y, w, h, edge=None, fill=None, lw=1.3):
        if self.v3:   # no box: a green rule on top and a hairline under the block
            self.rect(x, y, w, 3, "#0f4d2e", z=3)
            self.line(x, y + h, x + w, y + h, color="#c9cfca", lw=1)
            self._mark(y + h)
            self._panel_at = (x, y, w)
            return
        self.rect(x, y, w, h, fill or self.t["panel"], radius=20, edge=edge or self.t["edge"], lw=lw, alpha=1.0)

    def label(self, x, y, s, size=13, color=None, ha="left"):
        if self.v3 and (p := getattr(self, "_panel_at", None)) and 28 <= y - p[1] <= 48 and p[0] <= x <= p[0] + p[2]:
            self.rect(p[0], p[1] + 3, p[2], min(48, 2 * (y - p[1]) - 18), "#e6ebe7", radius=0, z=2)   # the exhibit bar
            x = min(x, p[0] + 14) if x - p[0] <= 34 else x
            y = p[1] + 4 + min(48, 2 * (y - p[1]) - 18) / 2
            color = CREAM
        self.text(x, y, sp(s), size, color or CREAM, bold=True, ha=ha)

    def spark(self, x, y, w, h, series, base=None, color=None, dot=True, times=None):
        if not series or len(series) < 2:
            return
        ax = self.axes(x, y, w, h)
        xs = np.arange(len(series))
        b = base if base is not None else series[0]
        col = color or _col(series[-1] - b)
        lo, hi = min(series + [b]), max(series + [b])
        pad = (hi - lo) * 0.12 or abs(hi) * 0.002 or 1
        ax.fill_between(xs, series, lo - pad, color=col, alpha=0.10, lw=0)
        ax.plot(xs, series, color=col, lw=7, alpha=0.13, solid_capstyle="round")
        ax.plot(xs, series, color=col, lw=2.3, solid_capstyle="round")
        if base is not None:
            ax.axhline(base, color=FLAT, lw=1, ls=(0, (3, 4)), alpha=0.45)
        if dot:
            ax.scatter([xs[-1]], [series[-1]], s=40, color=col, zorder=3, edgecolors="none")
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(0, len(series) - 1 + 0.4)
        if times:
            self.text(x, y + h + 14, times[0], 9.5, self.t["muted"])
            self.text(x + w, y + h + 14, times[-1], 9.5, self.t["muted"], ha="right")

    def hero(self, y, label, value, change, pct, series=None, base=None, times=None, unit="pts", h=210) -> int:
        self.panel(self.L, y, 1000, h)
        self.label(self.L + 30, y + 40, label, 17)
        self.text(self.L + 28, y + 108, _num(value), 58, CREAM, bold=True)
        if change is not None:
            chg = f"{_tri(change)} {change:+,.0f}" if abs(change) >= 10 else f"{_tri(change)} {change:+,.2f}"
            self.text(self.L + 30, y + 172, f"{chg} {unit}  ({pct:+.2f}%)".replace("  (", " ("), 22,
                      _col(change), bold=True)
        self.spark(self.L + 520, y + 30, 450, h - 75, series, base, times=times)
        return y + h + 16

    def strip(self, y, items, h=108) -> int:
        """items: (label, value, colour or None)."""
        if not items:
            return y
        self.panel(self.L, y, 1000, h)
        cw = 1000 / len(items)
        for i, it in enumerate(items):
            lab, val, col = it[:3]
            x = self.L + cw * i + 28
            self.text(x, y + 36, sp(lab), 11, self.t["muted"], bold=True)
            if len(it) > 3 and it[3] is not None:  # level in ink, the day's change beside it in colour
                pct = it[3]
                self.text(x, y + 76, val, 21 if len(items) <= 4 else 18, CREAM, bold=True)
                self.text(x + cw - 50, y + 77, f"{_tri(pct)} {abs(pct):.2f}%", 12.5, _col(pct), bold=True, ha="right")
                if i:
                    self.line(self.L + cw * i, y + 20, self.L + cw * i, y + h - 20, alpha=0.8)
                continue
            self.text(x, y + 76, val, 21 if len(items) <= 4 else 18, col or CREAM, bold=True)
            if i:
                self.line(self.L + cw * i, y + 20, self.L + cw * i, y + h - 20, alpha=0.8)
        return y + h + 16

    def movers(self, y, left, right, left_title="Top gainers", right_title="Top losers", n=5) -> int:
        """left/right: (code, % change)."""
        if not left and not right:
            return y
        h = 70 + n * 44 + 14
        self.panel(self.L, y, 1000, h)
        self.line(self.L + 500, y + 22, self.L + 500, y + h - 22, alpha=0.8)
        for x0, title, rows in ((self.L + 30, left_title, left), (self.L + 530, right_title, right)):
            self.label(x0, y + 38, title, 14)
            for i, (code, pct) in enumerate(rows[:n]):
                yy = y + 88 + i * 44
                self.text(x0, yy, _tri(pct), 15, _col(pct))
                self.text(x0 + 34, yy, clean(code)[:16], 17, CREAM, bold=True)
                self.text(x0 + 440, yy, f"{pct:+.2f}%", 17, _col(pct), bold=True, ha="right")
            if not rows:
                self.text(x0, y + 88, "None today", 15, self.t["muted"])
        return y + h + 16

    def highlights(self, y, lines, title="Key highlights", h=None, max_lines=7) -> int:
        lines = [clean(x) for x in lines if clean(x)]
        if not lines:
            return y
        # never run into the footer, whatever the caller asked for
        room = self.H - 172 - 16 - y
        limit = min(h, room) if h else room
        wrapped, used = [], 0
        for ln in lines:
            w = _wrap(ln, 860, 15)
            if used + len(w) > max_lines or 92 + (used + len(w)) * 34 + (len(wrapped) + 1) * 8 > limit:
                continue  # skip what doesn't fit; a shorter bullet further down may still fit
            wrapped.append(w)
            used += len(w)
        if not wrapped:
            return y
        n = sum(len(w) for w in wrapped)
        natural = 78 + n * 34 + len(wrapped) * 8
        h = min(h, room) if h and h - natural < 260 else natural  # fill the space, but don't leave a huge empty box
        self.panel(self.L, y, 1000, h)
        if not self.v2:
            self._icon("doc", self.L + 50, y + 44, 40)
        self.label(self.L + (30 if self.v2 else 92), y + 44, title, 15)
        yy = y + 92
        for w in wrapped:
            self.rect(self.L + 98, yy - 5, 10, 10, self.t["accent"], radius=5, z=6)
            for j, ln in enumerate(w):
                self.text(self.L + 124, yy + j * 34, ln, 15, CREAM)
            yy += len(w) * 34 + 8
        return y + h + 16

    def tiles(self, y, items, title=None, cols=3, tile_h=96) -> int:
        """items: (label, value, change % or None[, consumer]); consumer=True shows a price rise in red (fuel, food)."""
        if not items:
            return y
        rows = (len(items) + cols - 1) // cols
        top = 62 if title else 22
        h = top + rows * tile_h + (rows - 1) * 12 + 22
        self.panel(self.L, y, 1000, h)
        if title:
            self.label(self.L + 30, y + 38, title, 14)
        tw = (1000 - 44 - 12 * (cols - 1)) / cols
        for i, it in enumerate(items):
            lab, val, chg = it[:3]
            inv = len(it) > 3 and it[3]
            r, c = divmod(i, cols)
            x, yy = self.L + 22 + c * (tw + 12), y + top + r * (tile_h + 12)
            if self.v3:
                self.line(x, yy + tile_h, x + tw, yy + tile_h, color="#c9cfca", lw=1)
            else:
                self.rect(x, yy, tw, tile_h, self.t["tile"], radius=14, edge=self.t["edge"], lw=0.8, alpha=1.0, z=2)
            self.text(x + 18, yy + 28, clean(lab), 11.5, self.t["muted"])
            self.text(x + 18, yy + 66, val, 20 if cols <= 3 else 17, CREAM, bold=True)
            if chg is not None:
                self.text(x + tw - 14, yy + 66, f"{_tri(chg)} {chg:+.1f}%", 12, _col(-chg if inv else chg), bold=True, ha="right")
        return y + h + 16

    def bars(self, y, title, labels, values, fmt="{:+.0f}", signed=True, h=None, x0=250) -> int:
        if not values:
            return y
        h = h or 80 + len(values) * 40
        self.panel(self.L, y, 1000, h)
        self.label(self.L + 30, y + 38, title, 14)
        ax = self.axes(self.L + x0, y + 62, 1000 - x0 - 110, h - 80)
        ys = list(range(len(values)))[::-1]
        cols = [_col(v) for v in values] if signed else [self.t["accent"]] * len(values)
        ax.barh(ys, values, height=0.58, color=cols, alpha=0.95)
        m = max(abs(v) for v in values) or 1
        lo = -m * 1.05 if signed and min(values) < 0 else 0
        ax.set_xlim(lo, m * 1.05 if max(values) > 0 else m * 0.1)
        ax.set_ylim(-0.6, len(values) - 0.4)
        if signed and min(values) < 0 < max(values):
            ax.axvline(0, color=FLAT, lw=1, alpha=0.6)
        for yy, lab, v in zip(ys, labels, values):
            fy = y + 62 + (h - 80) * (1 - (yy + 0.6) / len(values))
            self.text(self.L + x0 - 18, fy, clean(lab)[:18], 13.5, CREAM, bold=True, ha="right")
            self.text(self.R - 24, fy, fmt.format(v), 13.5, _col(v) if signed else CREAM, bold=True, ha="right")
        return y + h + 16

    def table(self, y, title, rows, right_title="", max_rows=12) -> int:
        """rows: (left, middle, right, sign|None) — one line each."""
        if not rows:
            return y
        rows = rows[:max_rows]
        h = 78 + len(rows) * 42
        self.panel(self.L, y, 1000, h)
        self.label(self.L + 30, y + 38, title, 14)
        if right_title:
            self.text(self.R - 30, y + 38, sp(right_title), 10.5, self.t["muted"], bold=True, ha="right")
        for i, (left, mid, right, sign) in enumerate(rows):
            yy = y + 84 + i * 42
            self.text(self.L + 30, yy, clean(left)[:12], 15, self.t["accent2"], bold=True)
            self.text(self.L + 190, yy, clean(mid)[:62], 13.5, CREAM)
            if right:
                self.text(self.R - 30, yy, clean(right), 14.5, _col(sign) if sign is not None else CREAM,
                          bold=True, ha="right")
        return y + h + 16

    def entries(self, y, title, items, right_title="", max_h=None) -> int:
        """Two-level list: code + headline (bold) with a wrapped detail line, value on the right.
        items: (code, headline, detail, right, sign|None)."""
        if not items:
            return y
        blocks, total = [], 0
        for code, head, detail, right, sign in items:
            lines = _wrap(detail, 700, 12.5)[:2] if detail else []
            hh = 40 + len(lines) * 26 + 14
            if max_h and 76 + total + hh > max_h:
                break
            blocks.append((code, head, lines, right, sign, hh))
            total += hh
        if not blocks:
            return y
        h = 76 + total
        self.panel(self.L, y, 1000, h)
        self.label(self.L + 30, y + 38, title, 14)
        if right_title:
            self.text(self.R - 30, y + 38, sp(right_title), 10.5, self.t["muted"], bold=True, ha="right")
        yy = y + 76
        for i, (code, head, lines, right, sign, hh) in enumerate(blocks):
            if i:
                self.line(self.L + 30, yy - 6, self.R - 30, yy - 6, alpha=0.5)
            self.text(self.L + 30, yy + 16, clean(code)[:10], 16, self.t["accent2"], bold=True)
            self.text(self.L + 190, yy + 16, clean(head)[:60], 14, CREAM, bold=True)
            for j, ln in enumerate(lines):
                self.text(self.L + 190, yy + 48 + j * 26, ln, 12.5, self.t["muted"])
            if right:
                self.text(self.R - 30, yy + 16, clean(right), 15, _col(sign) if sign is not None else CREAM,
                          bold=True, ha="right")
            yy += hh
        return y + h + 16

    def grid(self, y, title, headers, rows, xs, aligns, right_title="", row_h=42, max_rows=16) -> int:
        """Multi-column table. rows: list of cells; a cell is text or (text, colour)."""
        rows = rows[:max_rows]
        if not rows:
            return y
        h = 104 + len(rows) * row_h
        self.panel(self.L, y, 1000, h)
        self.label(self.L + 30, y + 38, title, 14)
        if right_title:
            self.text(self.R - 30, y + 38, sp(right_title), 10.5, self.t["muted"], bold=True, ha="right")
        for x, hd, al in zip(xs, headers, aligns):
            self.text(self.L + x, y + 80, hd.upper(), 10, self.t["muted"], bold=True, ha=al)
        self.line(self.L + 30, y + 96, self.R - 30, y + 96, alpha=0.7)
        for i, row in enumerate(rows):
            yy = y + 96 + row_h * (i + 0.5) + 4
            for j, (x, cell, al) in enumerate(zip(xs, row, aligns)):
                txt, col = (cell if isinstance(cell, tuple) else (cell, None))
                self.text(self.L + x, yy, clean(str(txt)), 13.5, col or (self.t["accent2"] if j == 0 else CREAM),
                          bold=j == 0 or col is not None, ha=al)
        return y + h + 16

    def chip(self, x, y, s, color, size=12.5) -> float:
        if self.v3:   # plain bold words in the colour, no pill
            s = clean(s)
            self.text(x, y, s, size + 3, color, bold=True)
            return x + len(s) * (size + 3) * 0.86 + 26
        s = clean(s).upper()
        w = 26 + len(s) * size * 1.08
        self.rect(x, y - 19, w, 38, color, radius=10, z=6)
        self.text(x + 13, y, s, size, "white", bold=True)
        return x + w + 10


# ===================================================================== data helpers
def _idx(idx: list[dict], name: str) -> dict | None:
    return next((r for r in idx if r["kse_index_type"] == name), None)


def _index_tiles(idx: list[dict]) -> list:
    out = []
    for name, label in (("KSE 30", "KSE-30"), ("KMI 30", "KMI-30"), ("KSE ALL", "All Share")):
        if r := _idx(idx, name):
            prev = r["kse_index_close"] - r["kse_index_change"]
            out.append((label, f"{r['kse_index_close']:,.0f}", r["kse_index_change"] / prev * 100 if prev else None))
    return out


def _rates_items(sbp: dict, cpi: dict | None = None) -> list:
    items = []
    if sbp.get("policy_rate") is not None:
        items.append(("SBP policy rate", f"{sbp['policy_rate']:.2f}%", None))
    g = (cpi or {}).get("general")
    if g:
        items.append((f"CPI inflation ({g['month'][:3]})", f"{g['yoy']:.1f}%", None))
        if sbp.get("policy_rate") is not None:
            items.append(("Real policy rate", f"{sbp['policy_rate'] - g['yoy']:+.1f}%", None))
    if (m := sbp.get("mtb")) and m["yields"].get("3-M"):
        items.append(("3M T-bill cut-off", f"{m['yields']['3-M']:.2f}%", None))
    if u := sbp.get("usdpkr"):
        items.append(("USD/PKR interbank", f"{u['m2m']:.2f}", None))
    if r := sbp.get("reserves"):
        items.append(("SBP reserves", f"${r['sbp'] / 1000:.2f}bn", None))
    if (k := sbp.get("kibor")) and len(items) < 6:
        items.append(("6M KIBOR", f"{k['6M'][1]:.2f}%", None))
    return items


def _pct_movers(view: list[dict], n: int = 5):
    rows = [(r["company_code"], (r["CurrentPrice"] / r["LDCP"] - 1) * 100) for r in view
            if r.get("LDCP") and r.get("CurrentPrice")]
    rows.sort(key=lambda x: -x[1])
    return [x for x in rows[:n] if x[1] > 0], [x for x in rows[::-1][:n] if x[1] < 0]


def _contributors(view: list[dict], n: int = 5):
    rows = sorted([r for r in view if r.get("NetIndexPoint") is not None], key=lambda r: r["NetIndexPoint"])
    pos = [r for r in reversed(rows[-n:]) if r["NetIndexPoint"] > 0]
    neg = [r for r in rows[:n] if r["NetIndexPoint"] < 0]
    data = pos + neg
    return [r["company_code"] for r in data], [r["NetIndexPoint"] for r in data]


def _breadth(act: list[dict]):
    up = sum(1 for r in act if (r.get("trading_change") or 0) > 0)
    dn = sum(1 for r in act if (r.get("trading_change") or 0) < 0)
    vol = sum(r.get("trading_vol") or 0 for r in act)
    return up, dn, len(act) - up - dn, vol


def _intraday(ctx):
    pts = (ctx.get("intraday") or {}).get("pts") or []
    return [p[0] for p in pts], [p[1] for p in pts], (ctx.get("intraday") or {}).get("prev")


def _mk_line(mk: dict, sym: str, name: str, fmt: str = "{:,.2f}"):
    d = mk.get(sym)
    return (name, fmt.format(d["last"]), d.get("pct")) if d else None


# ===================================================================== brief cards
def psx_card(cfg: dict, now: datetime, ctx: dict, kind: str) -> bytes:
    """Main PSX card: kind = open | midday | close."""
    idx, view, act = ctx.get("idx") or [], ctx.get("view") or [], ctx.get("act") or []
    labels, vals, prev = _intraday(ctx)
    k = _idx(idx, "KSE 100")
    hist = ctx.get("hist") or []
    c = Card(cfg, "psx")
    if kind == "open":
        series = [r["kse_index_close"] for r in hist][-22:]
        y = c.title_block("PSX", ctx.get("title2", "Market open"), f"{now:%a, %d %b %Y}", series=series)
        if k:
            chg = k["kse_index_change"]
            y = c.hero(y, "KSE-100 · last close", k["kse_index_close"], chg, chg / (k["kse_index_close"] - chg) * 100,
                       series, base=series[0] if series else None,
                       times=[hist[-len(series)]["date"].strftime("%d %b"), hist[-1]["date"].strftime("%d %b")]
                       if len(series) >= 2 else None)
        strip = [(lab, val, _col(p), p) if c.v2 else (lab, val, _col(p)) for lab, val, p in _index_tiles(idx)]
        if len(series) >= 2:
            m = (series[-1] / series[0] - 1) * 100
            strip.append((f"{len(series)}-day change", f"{_tri(m)} {abs(m):.1f}%", _col(m)))
        y = c.strip(y, strip)
        y = c.tiles(y, _rates_items(ctx.get("sbp") or {}, ctx.get("cpi"))[:6], "Rates · PKR · Macro", cols=3, tile_h=92)
    else:
        if kind in ("midday", "opening"):
            cur = view[0].get("CurrentIndex") if view else None
            pre = view[0].get("PreIndex") if view else None
            hl, lo = (max(vals), min(vals)) if vals else (None, None)
        else:
            cur = k["kse_index_close"] if k else None
            pre = cur - k["kse_index_change"] if k else None
            hl, lo = (k["kse_index_high"], k["kse_index_low"]) if k else (None, None)
        if not cur or not pre:
            raise ValueError("no KSE-100 level")
        base = prev or pre
        times = [labels[0], labels[-1]] if len(labels) >= 2 else None
        if len(vals) < 3 and len(hist) >= 5:  # no intraday path recorded: show the 1-month trend instead
            vals = [r["kse_index_close"] for r in hist][-22:]
            base = vals[0]
            times = [hist[-len(vals)]["date"].strftime("%d %b"), hist[-1]["date"].strftime("%d %b")]
        y = c.title_block("PSX", {"midday": "Midday pulse", "opening": "Opening bell"}.get(kind, "Market close"),
                          f"{now:%a, %d %b %Y}" + (f" · {now:%H:%M} PKT" if kind != "close" else ""),
                          series=vals, base=base)
        y = c.hero(y, "KSE-100" + (f" · at {now:%H:%M}" if kind != "close" else ""), cur, cur - pre,
                   (cur / pre - 1) * 100, vals, base=base, times=times)
        up, dn, _, vol = _breadth(act) if act else (0, 0, 0, 0)
        strip = []
        if hl:
            strip += [("High", f"{hl:,.0f}", None), ("Low", f"{lo:,.0f}", None)]
        if act:
            strip += [("Volume", f"{vol / 1e6:,.0f} Mn", None), ("Up / Down", f"{up} / {dn}", _col(up - dn))]
        y = c.strip(y, strip)
        g, losers = _pct_movers(view)
        y = c.movers(y, g, losers)
    c.highlights(y, ctx.get("highlights") or [], title=ctx.get("highlights_title", "Key highlights"),
                 h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def deep_dive_card(cfg: dict, now: datetime, ctx: dict, title2: str) -> bytes:
    """Index movers, sector performance, flows/rates/indices."""
    view = ctx.get("view") or []
    c = Card(cfg, "psx")
    y = c.title_block("Market", title2, f"{now:%a, %d %b %Y}")
    lab, val = _contributors(view, 4)
    y = c.bars(y, "Biggest index movers (points)", lab, val, h=360)
    sec = sorted(ctx.get("sectors") or [], key=lambda s: -s[1])
    if sec:
        y = c.bars(y, "Sector performance (KSE-100, %)", [s[0] for s in sec], [s[1] for s in sec],
                   fmt="{:+.2f}%", h=min(330, 80 + len(sec) * 40))
    items = list(_index_tiles(ctx.get("idx") or []))
    f = (ctx.get("fipi") or {}).get("summary", {}).get("FIPI", {})
    if f.get("net") is not None:
        items.append(("Foreign flow (FIPI)", f"{f['net']:+.2f}m $", None))
    pool = {i[0]: i for i in _rates_items(ctx.get("sbp") or {}, ctx.get("cpi"))}
    items += [pool[n] for n in ("SBP policy rate", "USD/PKR interbank", "3M T-bill cut-off", "Real policy rate")
              if n in pool]
    mk = ctx.get("mk") or {}
    items += [x for x in (_mk_line(mk, "BZ=F", "Brent oil", "${:,.2f}"), _mk_line(mk, "GC=F", "Gold", "${:,.0f}")) if x]
    room = c.H - 172 - 16 - y
    rows = max(1, min(3, int((room - 72) // 104)))
    c.tiles(y, items[: rows * 3], "Indices · flows · rates", cols=3, tile_h=92)
    c.footer()
    return c.png()


US_SYMS = ["^GSPC", "^IXIC", "^DJI"]
MEGA = ["NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "XOM"]
CUES = [("ES=F", "S&P futures", "{:,.0f}"), ("NQ=F", "Nasdaq futures", "{:,.0f}"), ("^N225", "Nikkei", "{:,.0f}"),
        ("^HSI", "Hang Seng", "{:,.0f}"), ("DX-Y.NYB", "Dollar index", "{:,.2f}"), ("^TNX", "US 10Y yield", "{:.2f}%"),
        ("^VIX", "VIX (fear)", "{:,.2f}"), ("BTC-USD", "Bitcoin", "${:,.0f}"), ("^BSESN", "Sensex", "{:,.0f}")]


def us_card(cfg: dict, now: datetime, mk: dict) -> bytes | None:
    if not all(s in mk for s in US_SYMS):
        return None
    c = Card(cfg, "us")
    when = datetime.strptime(mk["^GSPC"]["date"], "%Y-%m-%d")
    y = c.title_block("US market", "Close", f"{when:%a, %d %b %Y}", series=(mk["^GSPC"].get("hist") or [])[-22:])
    pw = (1000 - 32) / 3
    for i, (sym, name) in enumerate(zip(US_SYMS, ("S&P 500", "Nasdaq", "Dow Jones"))):
        d = mk[sym]
        x = c.L + i * (pw + 16)
        c.panel(x, y, pw, 230)
        c.label(x + 22, y + 36, name, 14)
        c.text(x + 22, y + 86, f"{d['last']:,.0f}", 30, CREAM, bold=True)
        ch = d["last"] - d["prev"]
        c.text(x + 22, y + 128, f"{_tri(ch)} {ch:+,.1f} ({d['pct']:+.2f}%)", 13.5, _col(ch), bold=True)
        c.text(x + pw - 20, y + 36, "1 MONTH", 9, c.t["muted"], ha="right")
        c.spark(x + 18, y + 150, pw - 36, 64, (d.get("hist") or [])[-22:], dot=True)
    y += 246
    mega = sorted([(s, mk[s]["pct"]) for s in MEGA if s in mk and mk[s].get("pct") is not None], key=lambda x: -x[1])
    if mega:
        y = c.movers(y, [m for m in mega[:5] if m[1] > 0], [m for m in mega[::-1][:5] if m[1] < 0],
                     "Mega-caps · top", "Mega-caps · bottom")
    cues = [x for x in (_mk_line(mk, s, n, f) for s, n, f in CUES) if x][:6]
    y = c.tiles(y, cues, "Global cues", cols=3, tile_h=88)
    hl = []
    moves = [(n, mk[s]["pct"]) for s, n in zip(US_SYMS, ("S&P 500", "Nasdaq", "Dow")) if mk[s].get("pct") is not None]
    if moves:
        verb = "higher" if sum(p for _, p in moves) > 0 else "lower"
        hl.append(f"Wall Street closed {verb}: " + " · ".join(f"{n} {p:+.2f}%" for n, p in moves))
    if mega:
        hl.append(f"Biggest mega-cap moves: {mega[0][0]} {mega[0][1]:+.1f}% · {mega[-1][0]} {mega[-1][1]:+.1f}%")
    if v := mk.get("^VIX"):
        mood = "calm" if v["last"] < 16 else ("elevated" if v["last"] < 25 else "high fear")
        hl.append(f"VIX at {v['last']:.1f} — volatility {mood}")
    if t := mk.get("^TNX"):
        hl.append(f"US 10-year yield {t['last']:.2f}% · higher US yields tend to pull money from frontier markets")
    c.highlights(y, hl, h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


COMMOD_MAIN = [("GC=F", "Gold", "USD/oz", "${:,.0f}"), ("BZ=F", "Brent oil", "USD/bbl", "${:,.2f}"),
               ("SI=F", "Silver", "USD/oz", "${:,.2f}"), ("NG=F", "Natural gas", "USD/MMBtu", "${:,.2f}")]
COMMOD_WHY = {
    "BZ=F": ("lifts E&P earnings (OGDC, PPL, MARI) but widens Pakistan's oil import bill",
             "eases Pakistan's import bill and inflation; a headwind for E&P earnings"),
    "GC=F": ("safe-haven demand; local gold prices usually follow", "risk appetite improving; local gold may ease"),
    "CT=F": ("raises input costs for textile mills", "cheaper input for textile mills"),
    "NG=F": ("a proxy for LNG costs — fertilizer and power", "eases LNG-linked costs for fertilizer and power"),
}


def commodity_card(cfg: dict, now: datetime, mk: dict) -> bytes | None:
    main = [(s, n, u, f) for s, n, u, f in COMMOD_MAIN if s in mk]
    if len(main) < 2:
        return None
    c = Card(cfg, "commodity")
    y = c.title_block("Commodity", "Update", f"{now:%a, %d %b %Y}", series=(mk[main[0][0]].get("hist") or [])[-22:])
    pw = (1000 - 16) / 2
    for i, (sym, name, unit, fmt) in enumerate(main[:4]):
        d = mk[sym]
        r, col = divmod(i, 2)
        x, yy = c.L + col * (pw + 16), y + r * 216
        c.panel(x, yy, pw, 200)
        c.label(x + 24, yy + 36, name, 15)
        c.text(x + 24, yy + 62, unit, 11, c.t["muted"])
        c.text(x + 24, yy + 112, fmt.format(d["last"]), 30, CREAM, bold=True)
        ch = d["last"] - d["prev"]
        c.text(x + 24, yy + 158, f"{_tri(ch)} {d['pct']:+.2f}%", 15, _col(ch), bold=True)
        c.text(x + pw - 24, yy + 36, "1 MONTH", 9, c.t["muted"], ha="right")
        c.spark(x + 230, yy + 70, pw - 254, 100, (d.get("hist") or [])[-22:])
    y += ((len(main[:4]) + 1) // 2) * 216
    rows = []
    for sym, (name, sector) in (cfg.get("commodities") or {}).items():
        if (d := mk.get(sym)) and d.get("pct") is not None:
            rows.append((name, d["last"], d["pct"], sector))
    if (d := mk.get("CL=F")) and d.get("pct") is not None:
        rows.insert(0, ("WTI oil", d["last"], d["pct"], "OMCs / refineries"))
    if rows:
        h = 76 + len(rows[:6]) * 42
        c.panel(c.L, y, 1000, h)
        c.label(c.L + 30, y + 38, "PSX-linked commodities", 14)
        c.text(c.R - 30, y + 38, "SECTOR LINK", 10.5, c.t["muted"], bold=True, ha="right")
        for i, (name, last, pct, sector) in enumerate(rows[:6]):
            yy = y + 84 + i * 42
            c.text(c.L + 30, yy, _tri(pct), 13, _col(pct))
            c.text(c.L + 60, yy, clean(name), 15, CREAM, bold=True)
            c.text(c.L + 420, yy, f"{last:,.2f}", 15, CREAM, ha="right")
            c.text(c.L + 540, yy, f"{pct:+.2f}%", 15, _col(pct), bold=True, ha="right")
            c.text(c.R - 30, yy, clean(sector)[:30], 13, c.t["muted"], ha="right")
        y += h + 16
    hl = []
    for sym, name, _, fmt in main:
        p = mk[sym].get("pct")
        if sym in COMMOD_WHY and p is not None and abs(p) >= 0.3:
            hl.append(f"{name} {p:+.1f}% — {COMMOD_WHY[sym][0 if p > 0 else 1]}")
    if (d := mk.get("CT=F")) and d.get("pct") is not None and abs(d["pct"]) >= 0.5:
        hl.append(f"Cotton {d['pct']:+.1f}% — {COMMOD_WHY['CT=F'][0 if d['pct'] > 0 else 1]}")
    if not hl:
        hl.append("Quiet session for commodities — no major moves overnight")
    c.highlights(y, hl, h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


@_note_style("news_card")
def news_card(cfg: dict, now: datetime, items: list[dict], title2: str) -> bytes | None:
    """Top stories: impact chip, topic, headline, sectors in focus, source."""
    if not items:
        return None
    from .impact import sectors_line
    c = Card(cfg, "economy")
    y = c.title_block("Top stories", title2, f"{now:%a, %d %b %Y}")
    room = c.H - 172 - 16
    for it in items:
        imp = it.get("impact") or {"level": "Medium", "tone": "Neutral", "summary": "", "pos": [], "neg": [],
                                   "sectors": []}
        lines = _wrap(it["t"], 930, 17, bold=True)[:2]
        summ = _wrap(imp["summary"], 930, 12.5)[:2]
        h = 88 + len(lines) * 30 + len(summ) * 24 + 28
        if y + h > room:
            break
        c.panel(c.L, y, 1000, h)
        x = c.chip(c.L + 26, y + 34, f"{imp['level']} impact", LEVEL_COL[imp["level"]], 10.5)
        if imp["tone"] != "Neutral":
            x = c.chip(x, y + 34, imp["tone"], TONE_COL[imp["tone"]], 10.5)
        c.text(x + 6, y + 34, clean(it.get("topic_label", "")).upper(), 11, c.t["accent2"], bold=True)
        yy = y + 74
        for ln in lines:
            c.text(c.L + 26, yy, ln, 17, CREAM, bold=True)
            yy += 30
        for ln in summ:
            c.text(c.L + 26, yy, ln, 12.5, CREAM, alpha=0.85)
            yy += 24
        meta = " · ".join(x for x in (clean(it.get("s", "")), sectors_line(imp)) if x)
        c.text(c.L + 26, yy + 4, meta[:120], 11.5, c.t["muted"], bold=True)
        y += h + 12
    c.footer()
    return c.png()


@_note_style("morning_cards")
def morning_cards(cfg: dict, now: datetime, ctx: dict) -> list[bytes]:
    out = [psx_card(cfg, now, ctx, "open")]
    if ctx.get("calendar"):
        try:
            out.append(calendar_card(cfg, "Today's", "Calendar", f"{now:%A, %d %B %Y}", ctx["calendar"],
                                     note="'Expected' = the usual release day; the publisher can move it."))
        except Exception:  # noqa: BLE001
            from .common import log
            log.exception("calendar card failed")
    mk = ctx.get("gmk") or {}
    for fn in (us_card, commodity_card):
        try:
            if png := fn(cfg, now, mk):
                out.append(png)
        except Exception:  # noqa: BLE001 — one card failing must not drop the album
            from .common import log
            log.exception("%s failed", fn.__name__)
    if png := news_card(cfg, now, ctx.get("headlines") or [], "Overnight"):
        out.append(png)
    return out


@_note_style("midday_cards")
def midday_cards(cfg: dict, now: datetime, ctx: dict) -> list[bytes]:
    out = [psx_card(cfg, now, ctx, "midday"), deep_dive_card(cfg, now, ctx, "Movers & sectors")]
    if png := news_card(cfg, now, ctx.get("headlines") or [], "So far today"):
        out.append(png)
    return out


@_note_style("close_cards")
def close_cards(cfg: dict, now: datetime, ctx: dict) -> list[bytes]:
    out = [psx_card(cfg, now, ctx, "close"), deep_dive_card(cfg, now, ctx, "Movers & sectors")]
    if png := news_card(cfg, now, ctx.get("headlines") or [], "Today"):
        out.append(png)
    return out


@_note_style("week_cards")
def week_cards(cfg: dict, now: datetime, ctx: dict) -> list[bytes]:
    out = []
    hist = ctx.get("hist") or []
    series = [r["kse_index_close"] for r in hist][-22:]
    c = Card(cfg, "psx")
    y = c.title_block("Week in", "Review", ctx.get("week_label", f"{now:%d %b %Y}"), series=series)
    w = ctx.get("week")
    if w:
        y = c.hero(y, "KSE-100 · this week", w["close"], w["chg"], w["pct"], series, base=series[0] if series else None,
                   times=[hist[-len(series)]["date"].strftime("%d %b"), hist[-1]["date"].strftime("%d %b")]
                   if len(series) >= 2 else None)
    y = c.strip(y, ctx.get("week_strip") or [])
    y = c.movers(y, ctx.get("week_gain") or [], ctx.get("week_lose") or [], "Week's top gainers", "Week's top losers")
    c.highlights(y, ctx.get("week_highlights") or [], title=ctx.get("highlights_title", "Key highlights"),
                 h=c.H - 172 - 16 - y)
    c.footer()
    out.append(c.png())

    out.append(calendar_card(cfg, "The week", "Ahead", ctx.get("ahead_label", ""), ctx.get("ahead") or []))
    return out


def calendar_card(cfg: dict, a: str, b: str, sub: str, groups: list[tuple[str, list[tuple[str, str]]]],
                  note: str = "") -> bytes:
    """Panels of (left, right) rows: the week ahead (day | event) and the morning's calendar (kind | event).
    The right column wraps to two lines so a list of companies is not cut off mid-name."""
    c = Card(cfg, "gold")
    y = c.title_block(a, b, sub)
    bottom = c.H - 188 - (40 if note else 0)
    for title, rows in groups:
        if not rows:
            continue
        lines = [_wrap(clean(right), 700, 14)[:2] or [""] for _, right in rows]
        h = 72 + sum(len(ls) for ls in lines) * 34 + len(rows) * 8
        while rows and y + h > bottom:  # drop rows that do not fit instead of the whole panel
            rows, lines = rows[:-1], lines[:-1]
            h = 72 + sum(len(ls) for ls in lines) * 34 + len(rows) * 8
        if not rows:
            break
        c.panel(c.L, y, 1000, h)
        c.label(c.L + 30, y + 38, title, 14, c.t["accent2"])
        yy = y + 82
        for (left, _), ls in zip(rows, lines):
            c.text(c.L + 30, yy, clean(left), 14.5, CREAM, bold=True)
            for j, ln in enumerate(ls):
                c.text(c.L + 250, yy + j * 34, ln, 14, CREAM, alpha=0.9)
            yy += len(ls) * 34 + 8
        y += h + 16
    if note:
        c.text(c.L, y + 14, note, 11, c.t["muted"], italic=True)
    c.footer()
    return c.png()


@_note_style("broker_card")
def broker_card(cfg: dict, now: datetime, items: list[dict]) -> bytes | None:
    """Today's broker research headlines, each credited to its broker."""
    if not items:
        return None
    c = Card(cfg, "psx")
    y = c.title_block("Broker", "Views", f"{now:%a, %d %b %Y} · research notes")
    room = c.H - 172 - 60
    for it in items:
        lines = _wrap(it["title"], 930, 15, bold=True)[:2]
        h = 70 + len(lines) * 28
        if y + h > room:
            break
        c.panel(c.L, y, 1000, h)
        x = c.chip(c.L + 26, y + 32, it["short"], c.t["chip"], 10.5)
        if it.get("kind"):
            c.text(x + 6, y + 32, it["kind"].upper(), 10.5, c.t["muted"], bold=True)
        for j, ln in enumerate(lines):
            c.text(c.L + 26, y + 68 + j * 28, ln, 15, CREAM, bold=True)
        y += h + 12
    c.text(c.L, y + 18, "Views belong to the respective brokers. Compiled from their public research notes.",
           11, c.t["muted"], italic=True)
    c.footer()
    return c.png()


@_note_style("opening_cards")
def opening_cards(cfg: dict, now: datetime, ctx: dict) -> list[bytes]:
    return [psx_card(cfg, now, ctx, "opening")]


@_note_style("results_card")
def results_card(cfg: dict, now: datetime, ctx: dict) -> bytes:
    """Results season tracker: today's results with EPS vs the same period last year."""
    c = Card(cfg, "psx")
    y = c.title_block("Results", "Tracker", f"{now:%a, %d %b %Y}")
    y = c.strip(y, ctx.get("stats") or [])
    y = c.table(y, "Results today", ctx.get("rows") or [], "EPS vs last year", max_rows=12)
    c.highlights(y, ctx.get("highlights") or [], title=ctx.get("highlights_title", "Key highlights"),
                 h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def macro_card(cfg: dict, now: datetime, ctx: dict) -> bytes:
    """Monthly macro dashboard (posted on CPI day): inflation, rates, reserves, PKR, market."""
    c = Card(cfg, "economy")
    y = c.title_block("Macro", "Dashboard", ctx.get("label", f"{now:%B %Y}"))
    y = c.tiles(y, ctx.get("tiles") or [], "Pakistan at a glance", cols=3, tile_h=96)
    cpi = ctx.get("cpi_hist") or []
    if len(cpi) >= 3:
        y = c.bars(y, "CPI inflation by month (% YoY)", [m for m, _ in cpi], [v for _, v in cpi], fmt="{:.1f}%",
                   signed=False, h=min(420, 80 + len(cpi) * 40), x0=200)
    c.highlights(y, ctx.get("highlights") or [], title=ctx.get("highlights_title", "Key highlights"),
                 h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def street_card(cfg: dict, now: datetime, ctx: dict) -> bytes | None:
    """Street View: which brokerages' forecasts (CPI, SBP decisions) have been most accurate."""
    rows, pending = ctx.get("rows") or [], ctx.get("pending") or []
    if not rows and not pending:
        return None
    c = Card(cfg, "gold")
    y = c.title_block("Street view", "Scoreboard", "Forecast accuracy · tracked by us")
    if rows:
        y = c.table(y, "Most accurate forecasters", rows, "Correct calls", max_rows=8)
    lines = pending + ["Scored automatically when PBS releases CPI and SBP announces its decision. "
                       "Forecasts are captured from published news, with sources."]
    c.highlights(y, lines, title="Calls on the table", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


# ===================================================================== alert cards
@_note_style("alert_card")
def alert_card(cfg: dict, spec: dict, when: datetime, tiles: list | None = None) -> bytes:
    """One important alert / news item.

    spec keys: theme, kicker, title, stats [(label, value, sign|None, sub)], rows_title,
    rows [(left, middle, right, sign|None)], why, sectors [..], source.
    """
    theme = spec.get("theme", "economy")
    t = THEMES.get(theme, THEMES["economy"])
    title_size = 34 if len(clean(spec.get("title", ""))) > 70 else 40
    tlines = _wrap(spec.get("title", ""), 1000, title_size, serif=True)[:4]
    why = _wrap(spec.get("why", ""), 900, 15)[:5]
    rows = spec.get("rows") or []
    mx = 200 if any(r[0] for r in rows) else 30  # rows without a left label use the full width
    rows_wrapped = [(r, _wrap(r[1], (760 if r[2] else 930) - mx, 14)[:2]) for r in rows[:14]]
    h = 175 + 60 + len(tlines) * title_size * 1.55 + 46
    h += 206 if spec.get("stats") else 0
    h += (80 + sum(18 + 30 * max(1, len(w)) for _, w in rows_wrapped)) if rows else 0
    imp = spec.get("impact")
    h += (82 + 30 * min(5, sum(len(_wrap(x, 900, 14.5)) for x in spec.get("extra") or []))) if spec.get("extra") else 0
    h += 86 if spec.get("stocks") else 0
    h += (76 + len(why) * 32) + 16 if why else 0
    h += 60 if imp else 0
    h += 86 * ((1 if imp["pos"] else 0) + (1 if imp["neg"] else 0)) if imp and (imp["pos"] or imp["neg"]) else \
        (86 if spec.get("sectors") or (imp and imp.get("sectors")) else 0)
    h += 150 if tiles else 0
    h += 50 + 190
    c = Card(cfg, theme, height=int(max(1080, h)))
    y = 190
    c.chip(c.L, y, spec.get("kicker", "Market update"), DOWN if theme == "alert" else t["chip"])
    y += 54
    for ln in tlines:
        y += title_size * 1.55 * 0.5
        c.text(c.L, y, ln, title_size, CREAM, bold=True, serif=True)
        y += title_size * 1.55 * 0.5
    c.text(c.L + 2, y + 24, sp(f"{when:%a, %d %b %Y · %H:%M} PKT"), 12.5, CREAM, alpha=0.8)
    y += 60
    if imp:
        x = c.chip(c.L, y + 18, f"{imp['level']} impact", LEVEL_COL[imp["level"]], 12)
        if imp["tone"] != "Neutral":
            c.chip(x, y + 18, imp["tone"], TONE_COL[imp["tone"]], 12)
        y += 60
    if stats := spec.get("stats"):
        stats = stats[:3]
        pw = (1000 - 16 * (len(stats) - 1)) / len(stats)
        for i, st in enumerate(stats):
            lab, val, sign = st[0], st[1], st[2]
            sub = st[3] if len(st) > 3 else ""
            x = c.L + i * (pw + 16)
            c.panel(x, y, pw, 190, edge=t["accent"] if i == 0 else None, lw=1.6 if i == 0 else 1.3)
            c.text(x + 24, y + 40, sp(clean(lab)), 11.5, t["muted"], bold=True)
            size = 38 if len(val) <= 8 else (30 if len(val) <= 11 else 24)
            c.text(x + 22, y + 104, clean(val), size, CREAM if sign is None else _col(sign), bold=True)
            if sub:
                c.text(x + 24, y + 156, clean(sub), 12.5, _col(sign) if sign is not None else t["muted"], bold=True)
        y += 206
    if rows:
        ph = 80 + sum(18 + 30 * max(1, len(w)) for _, w in rows_wrapped) - 10
        c.panel(c.L, y, 1000, ph)
        c.label(c.L + 30, y + 38, spec.get("rows_title", "Details"), 13.5)
        yy = y + 84
        for (left, mid, right, sign), w in rows_wrapped:
            if left:
                c.text(c.L + 30, yy, clean(left)[:14], 15, t["accent2"], bold=True)
            for j, ln in enumerate(w or [""]):
                c.text(c.L + mx, yy + j * 30, ln, 14, CREAM)
            if right:
                c.text(c.R - 30, yy, clean(right), 15, _col(sign) if sign is not None else CREAM, bold=True, ha="right")
            yy += 18 + 30 * max(1, len(w))
        y += ph + 16
    if why:
        ph = 66 + len(why) * 32
        c.panel(c.L, y, 1000, ph)
        if not c.v2:
            c._icon("search", c.L + 48, y + 38, 30)
        c.label(c.L + (30 if c.v2 else 80), y + 38, spec.get("why_title") or ("What it means" if imp else "Why it matters"), 13.5)
        for j, ln in enumerate(why):
            c.text(c.L + 30, y + 80 + j * 32, ln, 15, CREAM)
        y += ph + 16
    if extra := [ln for x in spec.get("extra") or [] for ln in _wrap(x, 900, 14.5)][:5]:
        ph = 66 + len(extra) * 30
        c.panel(c.L, y, 1000, ph)
        c.label(c.L + 30, y + 38, spec.get("extra_title", "The bigger picture"), 13.5)
        for j, ln in enumerate(extra):
            c.text(c.L + 30, y + 80 + j * 30, ln, 14.5, CREAM)
        y += ph + 16
    groups = []
    if imp and (imp["pos"] or imp["neg"]):
        groups = [(lab, secs, col) for lab, secs, col in (("Positive for", imp["pos"], "#2f7d4f"),
                                                          ("Pressure on", imp["neg"], "#a83a3a")) if secs]
    elif sectors := (spec.get("sectors") or (imp or {}).get("sectors")):
        groups = [("Sectors in focus", sectors, t["chip2"])]
    if spec.get("stocks"):
        groups.append(("Stocks in view", spec["stocks"], "#3d5a80"))
    for lab, secs, col in groups:
        c.label(c.L, y + 22, lab, 12, t["muted"])
        x = c.L
        for s in secs[:6]:
            x = c.chip(x, y + 62, s, col, 11.5)
        y += 86
    if tiles:
        c.label(c.L, y + 20, "Market right now", 12, t["muted"])
        cw = (1000 - 16 * (len(tiles[:3]) - 1)) / len(tiles[:3])
        for i, (lab, val, chg) in enumerate(tiles[:3]):
            x = c.L + i * (cw + 16)
            c.panel(x, y + 40, cw, 96)
            c.text(x + 20, y + 68, clean(lab), 11.5, t["muted"])
            c.text(x + 20, y + 106, val, 20, CREAM, bold=True)
            if chg is not None:
                c.text(x + cw - 16, y + 106, f"{_tri(chg)} {chg:+.2f}%", 12.5, _col(chg), bold=True, ha="right")
        y += 150
    if spec.get("source"):
        c.text(c.L, y + 20, "Source: " + clean(spec["source"])[:100], 12, t["muted"], italic=True)
    c.footer()
    return c.png()

# ===================================================================== swing research (private)
VERDICT_COL = {"Works": UP, "Promising": GOLD, "Reliable warning": DOWN, "Weak warning": GOLD,
               "No edge": FLAT, "Not a warning": FLAT, "Too few cases": FLAT}


def _p(x) -> str:
    return "n/a" if x is None or x != x else f"{x * 100:+.1f}%"


def swing_cards(cfg: dict, ctx: dict) -> list[bytes]:
    """Daily Swing Radar (admin chat): new ideas, warnings, open ideas and the live scoreboard."""
    out = []
    d, longs, risks = ctx["date"], ctx["longs"], ctx["risks"]
    opens, done = ctx["open"], ctx["done"]
    c = Card(cfg, "research")
    y = c.title_block("Swing", "Radar", f"{d:%a, %d %b %Y}  ·  private research")
    y = c.strip(y, [("New ideas", str(len(longs)), None), ("Caution", str(len(risks)), None),
                    ("Open ideas", str(len(opens)), None), ("Finished", str(len(done)), None)])
    room = c.H - 172 - 16
    if longs:
        y = c.entries(y, "Ideas to research", [(e["sym"], " + ".join(e["names"]), e["detail"], f"Rs {e['close']:,.2f}", None)
                                               for e in longs], f"{len(longs)} new",
                      max_h=(room - y) * (0.6 if risks else 1))
    if risks:
        y = c.entries(y, "Caution", [(e["sym"], " + ".join(e["names"]), e["detail"], f"{e['chg'] * 100:+.1f}%", e["chg"])
                                      for e in risks], f"{len(risks)} new", max_h=room - y)
    if not longs and not risks:
        y = c.highlights(y, ["No new signals today. Open ideas are tracked on the next card."], title="Today")
    if room - y > 150 and ctx.get("notes"):
        c.highlights(y, ctx["notes"], title="Track record since 2018", h=room - y)
    c.footer()
    out.append(c.png())
    if opens or done:
        c = Card(cfg, "research")
        y = c.title_block("Swing", "Tracker", f"Every signal followed to the end  ·  {d:%d %b %Y}")
        if done:
            n = len(done)
            worked = sum(1 for e in done if (e["edge"] > 0) == (e["kind"] == "long")) / n
            longs_done = [e["edge"] for e in done if e["kind"] == "long"]
            avg = sum(longs_done) / len(longs_done) if longs_done else None
            y = c.strip(y, [("Finished", str(n), None), ("Worked as expected", f"{worked * 100:.0f}%", None),
                            ("Ideas vs similar", _p(avg), _col(avg) if avg is not None else None)])
        seen, rows = set(), []
        for e in opens:  # one row per stock and day (two rules can fire on the same results)
            if (e["sym"], e["date"]) in seen:
                continue
            seen.add((e["sym"], e["date"]))
            rows.append((e["sym"], f"{ctx['names'].get(e['sig'], e['sig'])[:30]}, {e['date'][8:]}/{e['date'][5:7]}, day {e['held']} of {e['h']}",
                         (_p(e["ret"]), _col(e["ret"])), (_p(e["edge"]), _col(e["edge"]))))
        if rows:
            y = c.grid(y, "Open ideas", ["Stock", "Rule, signal date, days held", "Return", "Vs similar"], rows,
                       [30, 190, 790, 970], ["left", "left", "right", "right"], max_rows=14)
        recent = sorted(done, key=lambda e: e.get("exit_date", ""), reverse=True)
        fit = int((c.H - 172 - 16 - y - 104 - (230 if ctx.get("plan") else 0)) / 42)
        if recent and fit >= 1:
            rows = [(e["sym"], ("Caution: " if e["kind"] == "risk" else "") + ctx["names"].get(e["sig"], e["sig"]),
                     (_p(e["ret"]), _col(e["ret"])), (_p(e["edge"]), _col(e["edge"]))) for e in recent[:fit]]
            y = c.grid(y, "Recently finished", ["Stock", "Rule", "Return", "Vs similar"], rows,
                       [30, 190, 790, 970], ["left", "left", "right", "right"], max_rows=fit)
        if ctx.get("plan") and c.H - 172 - 16 - y > 150:
            c.highlights(y, ctx["plan"], title="Plan check", h=c.H - 172 - 16 - y)
        c.footer()
        out.append(c.png())
    return out


def _rule_rows(s) -> list:
    return [(r["name"][:32], f"{int(r['n']):,}", (_p(r["edge"]), _col(r["edge"])),
             (_p(r.get("edge_d")), _col(r.get("edge_d"))), (_p(r.get("edge_t")), _col(r.get("edge_t"))),
             (r["verdict"], VERDICT_COL.get(r["verdict"], FLAT))) for _, r in s.iterrows()]


_RULE_COLS = (["Rule", "Cases", "All years", "2018-22", "2023-26", "Verdict"],
              [30, 430, 545, 655, 765, 970], ["left", "right", "right", "right", "right", "right"])


def backtest_cards(cfg: dict, summary, stats: dict) -> list[bytes]:
    """Research report: every rule tested on PSX since 2018, with the verdict."""
    out = []
    s = summary.sort_values(["live", "edge"], ascending=[False, False])
    on, off = s[s["live"].astype(bool)], s[~s["live"].astype(bool)]
    c = Card(cfg, "research")
    y = c.title_block("Swing rules", "Backtest", f"PSX {stats.get('period', '')}  ·  {stats.get('stocks', 0)} stocks")
    works = int(s["verdict"].isin(["Works", "Promising"]).sum())
    warns = int(s["verdict"].isin(["Reliable warning", "Weak warning"]).sum())
    y = c.strip(y, [("Rules tested", str(len(s)), None), ("Trades", f"{int(s['n'].sum()):,}", None),
                    ("Work", str(works), UP), ("Warnings", str(warns), DOWN)])
    y = c.grid(y, "Switched on: avg vs similar stocks", *_RULE_COLS[:1], _rule_rows(on), *_RULE_COLS[1:], max_rows=10)
    c.highlights(y, ["Avg: return after costs minus same-size stocks bought the same day; entry at the next open.",
                     "A rule must work in BOTH 2018-22 and 2023-26 to be switched on.",
                     "Re-tested every Saturday; a rule that stops qualifying switches off by itself."],
                 title="How to read", h=c.H - 172 - 16 - y)
    c.footer()
    out.append(c.png())
    if len(off):
        c = Card(cfg, "research")
        y = c.title_block("Tested", "Not used", "Rules that did not hold up after costs, in both periods")
        c.grid(y, "Avg vs similar stocks", *_RULE_COLS[:1], _rule_rows(off), *_RULE_COLS[1:], row_h=36, max_rows=20)
        c.footer()
        out.append(c.png())
    for _, r in on.iterrows():
        c = Card(cfg, "research")
        y = c.title_block("Rule test", r["name"], f"Hold {int(r['h'])} sessions  ·  verdict: {r['verdict']}")
        y = c.strip(y, [("Cases", f"{int(r['n']):,}", None), ("Avg vs similar", _p(r["edge"]), _col(r["edge"])),
                        ("Beat similar", f"{r['beat'] * 100:.0f}%", None), ("Worst 10%", _p(r["p10"]), DOWN)])
        yrs = [v for v in range(2018, 2027) if r.get(f"y{v}") == r.get(f"y{v}")]
        if yrs:
            y = c.bars(y, "Edge by year (vs similar stocks, after costs)", [str(v) for v in yrs],
                       [r[f"y{v}"] * 100 for v in yrs], fmt="{:+.1f}%", h=80 + len(yrs) * 40, x0=200)
        warn = r["kind"] == "risk"
        notes = [r["rule"] + ".",
                 f"Average return after costs {_p(r['avg'])}; similar stocks over the same days {_p(r['avg'] - r['edge'])}.",
                 f"Median case {_p(r['med_edge'])} vs similar stocks; "
                 + (f"{(1 - r['beat']) * 100:.0f}% of cases did worse than similar stocks."
                    if warn else f"{r['beat'] * 100:.0f}% beat them, so the average comes from fewer, bigger winners.")]
        if not warn:
            notes.append("Spread money over several cases; never one big bet on a single signal.")
        c.highlights(y, notes, title="The rule", h=c.H - 172 - 16 - y)
        c.footer()
        out.append(c.png())
    return out


def weekly_cards(cfg: dict, ctx: dict) -> list[bytes]:
    """Sunday public cards (data only): mid and small caps this week, and results due next week."""
    out = []
    c = Card(cfg, "psx")
    y = c.title_block("Mid & small caps", "This week", ctx["label"])
    y = c.strip(y, ctx["strip"])
    y = c.movers(y, ctx["gain"], ctx["lose"], "Top gainers", "Top losers")
    if ctx.get("active"):
        y = c.grid(y, "Trading picked up the most", ["Stock", "Size", "Value traded vs usual", "Week"],
                   ctx["active"], [30, 190, 790, 970], ["left", "left", "right", "right"], max_rows=5)
    room = c.H - 172 - 16 - y
    if ctx.get("quiet") and room > 170:
        y = c.entries(y, "Big moves, no company filing in 2 weeks", ctx["quiet"], max_h=room)
    room = c.H - 172 - 16 - y
    if room > 130:
        c.highlights(y, ctx["notes"], title="How to read", h=room)
    c.footer()
    out.append(c.png())
    if ctx.get("calendar"):
        c = Card(cfg, "psx")
        y = c.title_block("Results", "Week ahead", ctx["cal_label"])
        y = c.grid(y, "Board meetings (results expected)", ["Day", "Stock", "Last result vs a year ago", "Change"],
                   ctx["calendar"], [30, 190, 790, 970], ["left", "left", "right", "right"], max_rows=17, row_h=40)
        room = c.H - 172 - 16 - y
        if room > 130:
            c.highlights(y, ctx["cal_notes"], title="Good to know", h=room)
        c.footer()
        out.append(c.png())
    return out


def pd_concat(parts):
    import pandas as pd
    return pd.concat(parts)


def education_card(cfg: dict, summary, stats: dict) -> bytes:
    """Public-ready lesson from the backtest (no stock names). Posted only if the owner chooses to."""
    plain = {"Works": ("Worked", UP), "Promising": ("Worked, weaker", GOLD), "Reliable warning": ("Useful warning", DOWN),
             "Weak warning": ("Mild warning", GOLD), "No edge": ("Did not work", FLAT),
             "Not a warning": ("Not a warning", FLAT), "Too few cases": ("Too few cases", FLAT)}
    s = summary.sort_values(["live", "edge"], ascending=[False, False])
    c = Card(cfg, "research")
    y = c.title_block("Trading rules", "Put to the test", f"PSX {stats.get('period', '')}  ·  {int(s['n'].sum()):,} trades")
    live = s["live"].astype(bool)
    shown = pd_concat([s[live], s[~live].sort_values("n", ascending=False).head(16 - int(live.sum()))])
    rows = [(r["name"][:34], f"{int(r['n']):,}", (_p(r["edge"]), _col(r["edge"])),
             plain.get(r["verdict"], (r["verdict"], FLAT))) for _, r in shown.iterrows()]
    more = len(s) - len(shown)
    y = c.grid(y, "Each rule vs simply holding similar stocks", ["Rule", "Cases", "Avg vs similar", "Result"], rows,
               [30, 560, 760, 970], ["left", "right", "right", "right"], row_h=33, max_rows=16,
               right_title=f"+{more} more tested" if more else "")
    c.highlights(y, ["Chart patterns did not beat similar stocks once costs were counted.",
                     "Following foreign or mutual fund sector buying did not help either.",
                     "Strong, accelerating results did better for about 3 months.",
                     "Even that worked only half the time: never bet big on one signal."],
                 title="Lessons", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def portfolio_card(cfg: dict, o: dict) -> bytes:
    """Portfolio test of the live idea rules vs the market (research report, admin)."""
    t = o["table"].set_index("plan")
    main = o["variants"]["10 slots"]["curve"]["equity"]
    c = Card(cfg, "research")
    y = c.title_block("Portfolio test", "Following the ideas", f"{main.index[0]:%b %Y} to {main.index[-1]:%b %Y}  ·  10 equal slots")
    k, e = t.loc["KSE-100 (no dividends)"], t.loc["All liquid stocks, equal weight"]
    y = c.strip(y, [("Ideas plan / yr", _p(t.loc["10 slots", "cagr"]), _col(t.loc["10 slots", "cagr"])),
                    ("KSE-100 / yr", _p(k["cagr"]), _col(k["cagr"])), ("All liquid / yr", _p(e["cagr"]), _col(e["cagr"])),
                    ("Worst fall", _p(t.loc["10 slots", "maxdd"]), DOWN)])
    c.panel(c.L, y, 1000, 330)
    c.label(c.L + 30, y + 38, "Growth of Rs 100 (log scale)", 14)
    ax = c.axes(c.L + 70, y + 64, 900, 230)
    for series, col, lab in ((main, UP, "Ideas plan"), (o["kse"], GOLD, "KSE-100"), (o["ew"], FLAT, "All liquid")):
        s = series.dropna() * 100
        ax.plot(s.index, s.values, color=col, lw=2.2 if lab == "Ideas plan" else 1.6, label=lab)
    ax.set_yscale("log")
    ax.tick_params(labelsize=9, colors=CREAM)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper left", fontsize=10, frameon=False)
    c.text(c.L + 70, y + 310, f"{main.index[0]:%b %Y}", 10.5, c.t["muted"])
    c.text(c.L + 970, y + 310, f"{main.index[-1]:%b %Y}", 10.5, c.t["muted"], ha="right")
    c.text(c.L + 970, y + 38, f"Rs 100 became Rs {main.iloc[-1] * 100:,.0f}", 12, UP, bold=True, ha="right")
    y += 346
    rows = []
    for plan in ("10 slots", "10 slots, stop -15%", "5 slots", "20 slots"):
        r = t.loc[plan]
        rows.append((plan, (_p(r["cagr"]), _col(r["cagr"])), (_p(r["maxdd"]), DOWN), f"{int(r['trades'])}",
                     f"{r['avg_slots'] * 100:.0f}%"))
    y = c.grid(y, "Plans compared", ["Plan", "Per year", "Worst fall", "Trades", "Slots used"], rows,
               [30, 560, 720, 850, 970], ["left", "right", "right", "right", "right"], row_h=38)
    c.highlights(y, ["Beats similar mid and small caps; near the KSE-100 plus dividends.",
                     "Idle cash earned nothing here; in practice it earns T-bill interest.",
                     "A -15% stop-loss made results worse, so none is used."],
                 title="What it means", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def market_health_card(cfg: dict, ctx: dict) -> bytes:
    """Sunday: how broad is the market? (share of liquid stocks above their 200-day average, highs vs lows)."""
    c = Card(cfg, "psx")
    y = c.title_block("Market", "Health check", ctx["label"])
    y = c.strip(y, ctx["strip"])
    s = ctx["series"]
    if len(s) >= 20:
        c.panel(c.L, y, 1000, 330)
        c.label(c.L + 30, y + 38, "Share of liquid stocks above their 200-day average", 14)
        ax = c.axes(c.L + 70, y + 64, 900, 230)
        ax.fill_between(range(len(s)), s.values * 100, color=UP, alpha=0.10, lw=0)
        ax.plot(range(len(s)), s.values * 100, color=UP, lw=2.2)
        ax.axhline(50, color=FLAT, lw=1, ls=(0, (3, 4)))
        ax.set_ylim(0, 100)
        ax.set_xlim(0, len(s) - 1)
        c.text(c.L + 64, y + 70, "100%", 10, c.t["muted"], ha="right")
        c.text(c.L + 64, y + 179, "50%", 10, c.t["muted"], ha="right")
        c.text(c.L + 64, y + 290, "0%", 10, c.t["muted"], ha="right")
        c.text(c.L + 70, y + 312, f"{s.index[0]:%b %Y}", 10.5, c.t["muted"])
        c.text(c.L + 970, y + 312, f"{s.index[-1]:%d %b %Y}", 10.5, c.t["muted"], ha="right")
        y += 346
    y = c.movers(y, ctx["highs"], ctx["lows"], "New 52-week highs", "New 52-week lows", n=4)
    c.highlights(y, ctx["notes"], title="How to read", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def payouts_card(cfg: dict, ctx: dict) -> bytes:
    c = Card(cfg, "psx")
    y = c.title_block("Payouts", "Coming up", ctx["label"])
    y = c.grid(y, "Ex-dates: buy before this date to receive the payout", ["Ex-date", "Stock", "Payout", "Price"],
               ctx["rows"], [30, 190, 790, 970], ["left", "left", "right", "right"], max_rows=15, row_h=40)
    c.highlights(y, ctx["notes"], title="Good to know", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def sector_results_card(cfg: dict, ctx: dict) -> bytes:
    c = Card(cfg, "psx")
    y = c.title_block("Results season", "By sector", ctx["label"])
    y = c.strip(y, ctx["strip"])
    y = c.grid(y, "Results reported this week", ["Sector", "Reported", "Profit up / down", "Typical change"],
               ctx["rows"], [30, 600, 800, 970], ["left", "right", "right", "right"], max_rows=14, row_h=40)
    c.highlights(y, ctx["notes"], title="How to read", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


def sector_value_card(cfg: dict, ctx: dict) -> bytes:
    c = Card(cfg, "psx")
    y = c.title_block("Sector", "Valuations", ctx["label"])
    y = c.grid(y, "Median P/E of liquid stocks vs the same sector since 2018", ["Sector", "P/E now", "Usual", "Vs history"],
               ctx["rows"], [30, 480, 590, 970], ["left", "right", "right", "right"], max_rows=16, row_h=40)
    c.highlights(y, ctx["notes"], title="How to read", h=c.H - 172 - 16 - y)
    c.footer()
    return c.png()


# ===================================================================== Stock of the Day
def _place_image(c: "Card", path: str, x: float, y: float, w: float, h: float) -> bool:
    """Draw a logo inside the box (kept in proportion, centred). False if it can't be drawn."""
    try:
        from PIL import Image
        im = Image.open(path).convert("RGBA")
    except Exception:  # noqa: BLE001
        return False
    iw, ih = im.size
    scale = min(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    ax = c.axes(x + (w - dw) / 2, y + (h - dh) / 2, dw, dh, z=8)
    ax.imshow(np.asarray(im), interpolation="lanczos")
    ax.set_xlim(0, iw)
    ax.set_ylim(ih, 0)
    return True


def _initials(c: "Card", sym: str, x: float, y: float, s: float):
    c.fig.patches.append(Circle((c._x(x + s / 2), c._y(y + s / 2)), s / 2 / c.W, transform=c.fig.transFigure,
                                facecolor=WORDMARK, edgecolor="none", zorder=7))
    c.text(x + s / 2, y + s / 2, sym[:4], s * 0.22 if len(sym) > 3 else s * 0.28, "white", bold=True, ha="center")


def _bn_val(x) -> float | None:
    return None if x is None or x != x else x * 1000 / 1e9   # PSX reports Rs thousands


def _grouped_bars(c: "Card", y: int, title: str, labels: list[str], series: list[tuple[str, list, str]], h: int = 380,
                  unit: str = "Rs bn") -> int:
    if not labels or not series:
        return y
    c.panel(c.L, y, 1000, h)
    c.label(c.L + 30, y + 38, title, 14)
    lx = c.R - 30
    for name, _, col in reversed(series):
        c.text(lx, y + 38, name, 11.5, col, bold=True, ha="right")
        lx -= len(name) * 9 + 30
    ax = c.axes(c.L + 50, y + 70, 920, h - 130)
    n, k = len(labels), len(series)
    width = 0.8 / k
    top = max([abs(v) for _, vals, _ in series for v in vals if v is not None] or [1])
    for j, (name, vals, col) in enumerate(series):
        xs = [i - 0.4 + width * (j + 0.5) for i in range(n)]
        ax.bar(xs, [v or 0 for v in vals], width=width * 0.9, color=col, alpha=0.95)
        for xx, v in zip(xs, vals):
            if v is not None:
                ax.text(xx, (v if v >= 0 else 0) + top * 0.03, f"{v:,.1f}", ha="center", va="bottom", fontsize=9.5,
                        color=CREAM, fontweight="bold")
    ax.axhline(0, color=FLAT, lw=1)
    ax.set_xlim(-0.6, n - 0.4)
    ax.set_ylim(min(0, min(v or 0 for _, vals, _ in series for v in vals) * 1.2), top * 1.22)
    for i, lab in enumerate(labels):  # x axis runs from -0.6 to n-0.4: bar group i sits at (i + 0.6) / n of the width
        c.text(c.L + 50 + 920 * (i + 0.6) / n, y + h - 40, lab, 12.5, CREAM, bold=True, ha="center")
    c.text(c.L + 30, y + h - 14, unit, 10, c.t["muted"])
    return y + h + 16


def _range_bar(c: "Card", y: int, lo: float, hi: float, now: float, h: int = 120) -> int:
    c.panel(c.L, y, 1000, h)
    c.label(c.L + 30, y + 36, "12-month price range", 13)
    x0, x1, yy = c.L + 60, c.R - 60, y + 80
    c.rect(x0, yy - 6, x1 - x0, 12, c.t["tile"], radius=6, edge=c.t["edge"], z=5)
    pos = x0 + (x1 - x0) * ((now - lo) / (hi - lo) if hi > lo else 0.5)
    c.fig.patches.append(Circle((c._x(pos), c._y(yy)), 11 / c.W, transform=c.fig.transFigure, facecolor=GOLD,
                                edgecolor="white", lw=2, zorder=9))
    c.text(x0, yy + 26, f"Low {lo:,.2f}", 11, c.t["muted"])
    c.text(x1, yy + 26, f"High {hi:,.2f}", 11, c.t["muted"], ha="right")
    return y + h + 16


def sotd_cards(cfg: dict, d: dict) -> list[bytes]:
    """Seven cards: cover, business, financials, latest results, valuation, past-present-future, quick check."""
    out = []
    rp = d.get("report") or {}
    prof = d["profile"]
    sym, name = d["sym"], d["name"]
    sub = f"{d['sector']}  ·  {'KMI-30  ·  ' if d.get('kmi') else ''}Stock of the day  ·  {pd_date(d.get('published') or d['date'])}"
    pe_lab = f"P/E (FY{str(d.get('eps_year', ''))[-2:]})" if d.get("eps_year") else "P/E"

    def card():
        return Card(cfg, "psx")

    def foot(c):
        c.footer()
        out.append(c.png())

    # 1. cover
    c = card()
    y = c.title_block(sym, name[:34], sub)
    c.panel(c.L, y, 1000, 250)
    if not (d.get("logo") and _place_image(c, d["logo"], c.L + 30, y + 30, 260, 190)):
        _initials(c, sym, c.L + 85, y + 50, 150)
    what = (rp.get("what_they_do") or {}).get("text") or (prof.get("description") or "")
    lines = _wrap(what, 640, 14.5)[:6]
    for i, ln in enumerate(lines):
        c.text(c.L + 330, y + 46 + i * 32, ln, 14.5, CREAM)
    y += 266
    one_y = d["returns"].get("1 year")
    y = c.strip(y, [(f"Price, {pd_date(d['date'])[:6]}", f"Rs {d['price']:,.2f}", None),
                    ("Market value", f"Rs {d['mcap'] / 1e9:,.0f} bn" if d.get("mcap") else "n/a", None),
                    (pe_lab, f"{d['pe']:.1f}" if d.get("pe") else "not shown", None),
                    ("1 year", _p(one_y), _col(one_y))])
    ser = [x for _, x in d["series"]]
    kse = [x for _, x in d.get("kse_series") or []]
    if len(ser) > 20:
        c.panel(c.L, y, 1000, 330)
        c.label(c.L + 30, y + 38, f"{sym} vs KSE-100, 12 months (start = 100)", 14)
        ax = c.axes(c.L + 50, y + 70, 920, 230)
        ax.plot(range(len(ser)), [x / ser[0] * 100 for x in ser], color=UP if ser[-1] >= ser[0] else DOWN, lw=2.4, label=sym)
        if len(kse) > 20:
            ax.plot([i * (len(ser) - 1) / (len(kse) - 1) for i in range(len(kse))], [x / kse[0] * 100 for x in kse],
                    color=GOLD, lw=1.6, label="KSE-100")
        ax.axhline(100, color=FLAT, lw=1, ls=(0, (3, 4)))
        ax.legend(loc="upper left", fontsize=10, frameon=False)
        c.text(c.L + 50, y + 314, pd_date(d["series"][0][0]), 10, c.t["muted"])
        c.text(c.L + 970, y + 314, pd_date(d["series"][-1][0]), 10, c.t["muted"], ha="right")
        y += 346
    c.highlights(y, [f"{t}" for _, t in d["facts"][:4]], title="Quick look", h=c.H - 172 - 16 - y)
    foot(c)

    # 2. the business
    c = card()
    y = c.title_block("The business", name[:34], sub)
    room = c.H - 172 - 16
    segs = rp.get("segments") or []
    if segs:
        y = c.highlights(y, [f"{s_['name']}: {s_['detail']}" for s_ in segs], title="What they sell", max_lines=9,
                         h=int((room - y) * 0.42))
    places = [f"{p_['place']}: {p_['what']}" for p_ in (rp.get("locations") or [])]
    places += [x["text"] for x in (rp.get("capacity") or [])]
    if places and room - y > 160:
        y = c.highlights(y, places, title="Where they operate and how big", max_lines=9, h=int((room - y) * 0.55))
    grp = []
    if (rp.get("parent") or {}).get("text"):
        grp.append(rp["parent"]["text"])
    grp += [f"{x['name']}{' (' + x['stake'] + ')' if x.get('stake') else ''}{': ' + x['what'] if x.get('what') else ''}"
            for x in (rp.get("subsidiaries") or [])][:4]
    people = [f"{n_} ({r_})" for n_, r_ in prof.get("people", [])[:3]]
    if prof.get("auditor"):
        people.append(f"Auditor: {prof['auditor'].split(' Fiscal')[0][:60]}")
    if prof.get("year_end"):
        people.append(f"Financial year ends: {prof['year_end']}")
    if not segs and not places and prof.get("description"):
        grp = [prof["description"]] + grp
    if room - y > 150:  # people first so they always fit; then the group
        c.highlights(y, people + grp, title="People, auditor and group" if grp else "People and auditor", h=room - y,
                     max_lines=12)
    foot(c)

    # 3. financials, 4 years
    c = card()
    y = c.title_block("Financials", "Four years", sub)
    ann = prof.get("annual") or {}
    years = sorted(ann)[-4:]
    top_key = "Sales" if any("Sales" in ann[x] for x in years) else ("Total Income" if any("Total Income" in ann[x] for x in years) else None)
    series = []
    if top_key:
        series.append((top_key if top_key != "Sales" else "Sales", [_bn_val(ann[x].get(top_key)) for x in years], c.t["accent"]))
    series.append(("Profit after tax", [_bn_val(ann[x].get("Profit after Taxation")) for x in years], GOLD))
    y = _grouped_bars(c, y, "Sales and profit by year" if top_key == "Sales" else "Income and profit by year", years, series)
    rat = prof.get("ratios") or {}
    tiles = []
    for yr in sorted(rat)[-2:]:
        for k_, lab in (("Gross Profit Margin (%)", "Gross margin"), ("Net Profit Margin (%)", "Net margin")):
            if k_ in rat[yr]:
                tiles.append((f"{lab} {yr}", f"{rat[yr][k_]:.1f}%", None))
    if tiles:
        y = c.tiles(y, tiles[:4], "Margins", cols=min(4, len(tiles[:4])), tile_h=90)
    divs = d.get("divs") or []
    if divs and any(v for _, v in divs) and c.H - 172 - 16 - y > 300:
        y = c.bars(y, "Dividends declared (% of face value)", [str(a) for a, _ in divs], [v for _, v in divs],
                   fmt="{:.0f}%", signed=False, h=min(300, 80 + len(divs) * 40), x0=200)
    notes = ["Profit, not earnings per share, is shown over the years: a bonus issue or split changes EPS but not profit.",
             "Figures as filed with PSX."]
    c.highlights(y, notes, title="Note", h=c.H - 172 - 16 - y)
    foot(c)

    # 4. latest results and health
    c = card()
    y = c.title_block("Latest results", d.get("latest_label", ""), sub)
    q = prof.get("quarterly") or {}
    qs = list(q)[::-1]
    if qs:
        y = _grouped_bars(c, y, "Profit after tax, last four quarters", qs,
                          [("Profit after tax", [_bn_val(q[x].get("Profit after Taxation")) for x in qs], GOLD)], h=330)
    t_ = list(d.get("result_lines") or [])
    bs = rp.get("balance_sheet") or {}
    for k_, lab in (("borrowings", "Borrowings"), ("cash", "Cash and bank"), ("equity", "Equity")):
        if bs.get(k_):
            t_.append(f"{lab}: {bs[k_]}" + (f" ({bs['basis']})" if bs.get("basis") and k_ == "equity" else ""))
    if t_:
        y = c.highlights(y, t_, title="Results and balance sheet", max_lines=8)
    yr = [x["text"] for x in (rp.get("this_year") or [])]
    if yr and c.H - 172 - 16 - y > 150:
        c.highlights(y, yr, title="The year in the annual report", h=c.H - 172 - 16 - y)
    foot(c)

    # 5. valuation and market
    c = card()
    y = c.title_block("Valuation", "and market", sub)
    y = c.tiles(y, [(pe_lab, f"{d['pe']:.1f}" if d.get("pe") else "not shown", None),
                    (f"EPS FY{str(d.get('eps_year', ''))[-2:]}", f"Rs {d['eps']:,.2f}" if d.get("eps") is not None else "n/a", None),
                    ("Market value", f"Rs {d['mcap'] / 1e9:,.0f} bn" if d.get("mcap") else "n/a", None)],
                "Price and earnings (last full year, as filed)", cols=3, tile_h=92)
    rt = [(k_, _p(v_), None) for k_, v_ in d["returns"].items()]
    if d.get("kse_1y") is not None:
        rt.append(("KSE-100, 1 year", _p(d["kse_1y"]), None))
    if rt:
        y = c.tiles(y, rt[:6], "Returns (payouts included)", cols=3, tile_h=92)
    if d.get("hi") and d.get("lo"):
        y = _range_bar(c, y, d["lo"], d["hi"], d["ac_last"])
    y = c.strip(y, [("Size", f"{d['tier']} cap", None),
                    ("Traded a day", f"Rs {d['adtv'] / 1e6:,.0f} m" if d.get("adtv") else "n/a", None),
                    ("Free float", f"{prof.get('free_float_pct', 0):.0f}%" if prof.get("free_float_pct") else "n/a", None)])
    c.highlights(y, ["P/E = price / earnings per share of the last full year, as filed with PSX. Not shown after a loss "
                     "or when a bonus or split came after that year.",
                     "A low P/E can mean cheap, or that profits are expected to fall."], title="How to read",
                 h=c.H - 172 - 16 - y)
    foot(c)

    # 6. past, present, future
    c = card()
    y = c.title_block("Past, present", "and future", sub)
    room = c.H - 172 - 16
    mil = [f"{m_['year']}: {m_['event']}" for m_ in (rp.get("milestones") or [])]
    fut = [x["text"] for x in (rp.get("future") or [])]
    risks = [x["text"] for x in (rp.get("risks") or [])]
    if not (mil or fut or risks):
        mil = ["The annual report could not be read today; this section returns with the next report."]
    for title_, items, share in (("Milestones", mil, 0.34), ("Plans and projects, as stated by the company", fut, 0.55),
                                 ("Risks the company names", risks, 1.0)):
        if items and room - y > 150:
            y = c.highlights(y, items, title=title_, max_lines=8, h=int((room - y) * share))
    foot(c)

    # 7. quick check and what to watch
    c = card()
    y = c.title_block("Quick check", "What to watch", sub)
    fac = d["facts"]
    if fac:
        rows_h = 76 + len(fac) * 44
        c.panel(c.L, y, 1000, rows_h)
        c.label(c.L + 30, y + 38, "Plain facts", 14)
        for i, (tone, text) in enumerate(fac):
            yy = y + 80 + i * 44
            col = UP if tone == "up" else (DOWN if tone == "down" else GOLD)
            c.fig.patches.append(Circle((c._x(c.L + 40), c._y(yy)), 7 / c.W, transform=c.fig.transFigure,
                                        facecolor=col, edgecolor="none", zorder=8))
            c.text(c.L + 60, yy, clean(text)[:88], 13.5, CREAM)
        y += rows_h + 16
    ev = d.get("events") or ["No board meeting or payout date announced yet."]
    y = c.highlights(y, ev, title="Coming up")
    src = ["Figures: the company's filings with the Pakistan Stock Exchange."]
    if rp.get("report"):
        src.append(f"Business, plans and risks: the company's annual report {rp['report']['period']}, "
                   "every number checked against it.")
    src.append("Prices: Pakistan Stock Exchange. Research, not investment advice.")
    c.highlights(y, src, title="Sources", h=c.H - 172 - 16 - y)
    foot(c)
    return out


def pd_date(s: str) -> str:
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return s
