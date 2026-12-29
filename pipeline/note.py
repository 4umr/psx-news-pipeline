"""Stock of the Day as a brokerage-style research note (up to 9 A4 pages: PNG for Telegram + one PDF; since
2 Dec 2026 also a checklist before investing, multi-year financial analysis, valuation and peers, ownership and
governance pages: see deepdive.py).

Layout follows the usual sell-side company note: a firm header band, title block with a factual headline,
a left sidebar of key data and price performance, a main column of short written sections and the financial
summary, a second page of business tables, and a disclosures block. Since 13 Nov 2026 (owner's decision) a
"Technical analysis and valuation" page follows the financials: price chart with averages, support and
resistance, Fibonacci levels, the pattern line to watch and volume at price; the tested setup with its levels;
the fair value methods; the chart read, patterns and maths, each with what the PSX evidence says.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from functools import lru_cache

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402

from .cards import clean  # strips HTML, emoji and long dashes

W, H, DPI = 1240, 1754, 150          # A4 portrait at 150 dpi
M = 70                                # page margin
SIDE_W = 330                          # sidebar width
GAP = 34
MAIN_X = M + SIDE_W + GAP
MAIN_W = W - M - MAIN_X
BOTTOM = H - 80                       # content must end above the footer rule
FONT = "DejaVu Sans"                  # ships with matplotlib, so pages look the same on every machine
INK = "#1b2a22"
GREEN = "#174f33"
GOLD = "#a8822d"
LIGHT = "#e9efe9"
ZEBRA = "#f6f8f5"
RULE = "#c9d3cb"
MUTED = "#5f6b63"
UP, DOWN = "#1a7a43", "#b33a2f"
PAD = 8
_PROPS: dict = {}


def _fp(bold: bool) -> FontProperties:
    if bold not in _PROPS:
        _PROPS[bold] = FontProperties(family=FONT, weight="bold" if bold else "normal")
    return _PROPS[bold]


def px(size: float) -> float:
    """Points to pixels."""
    return size * DPI / 72


@lru_cache(maxsize=20000)
def _w1(s: str, bold: bool) -> float:
    """Width of a string at 10 pt (cached; widths scale linearly with the font size)."""
    return TextPath((0, 0), s, size=10, prop=_fp(bold)).get_extents().width * DPI / 72 * 1.04 if s else 0.0


def text_w(s: str, size: float, bold: bool = False) -> float:
    if not s:
        return 0.0
    return _w1(s, bold) * size / 10


def wrap(s: str, width: float, size: float, bold: bool = False) -> list[str]:
    """Greedy word wrap. A line's width = its words' widths + the spaces (each word measured once and cached;
    measuring every growing line made long pages take minutes)."""
    words, lines, cur, cur_w = clean(str(s)).split(), [], "", 0.0
    sp = text_w("a a", size, bold) - text_w("aa", size, bold)
    for w in words:
        ww = text_w(w, size, bold)
        if cur and cur_w + sp + ww > width:
            lines.append(cur)
            cur, cur_w = w, ww
        else:
            cur, cur_w = (f"{cur} {w}", cur_w + sp + ww) if cur else (w, ww)
    if cur:
        lines.append(cur)
    return lines


def fit_sentences(s: str, width: float, size: float, max_lines: int) -> str:
    """Trim text to whole sentences that fit in max_lines (never cut mid-sentence)."""
    s = clean(s)
    if len(wrap(s, width, size)) <= max_lines:
        return s
    parts = re.split(r"(?<=[.!?])\s+", s)
    out = ""
    for part in parts:
        t = f"{out} {part}".strip()
        if len(wrap(t, width, size)) > max_lines:
            break
        out = t
    return out or " ".join(wrap(s, width, size)[:max_lines])


class Page:
    def __init__(self, n: int, total: int, meta: dict):
        self.fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI)
        self.fig.patch.set_facecolor("white")
        self.n, self.total, self.meta = n, total, meta
        self._header()
        self._footer()

    # ---- primitives (pixel coordinates from the top-left; y of text = baseline)
    def text(self, x, y, s, size=9, color=INK, bold=False, ha="left", italic=False):
        self.fig.text(x / W, 1 - y / H, s, fontsize=size, color=color, ha=ha, va="baseline", family=FONT,
                      fontweight="bold" if bold else "normal", fontstyle="italic" if italic else "normal")

    def rect(self, x, y, w, h, color, z=1):
        self.fig.patches.append(Rectangle((x / W, 1 - (y + h) / H), w / W, h / H, transform=self.fig.transFigure,
                                          facecolor=color, edgecolor="none", zorder=z))

    def rule(self, x1, y, x2, color=RULE, lw=0.8):
        self.fig.add_artist(plt.Line2D([x1 / W, x2 / W], [1 - y / H, 1 - y / H], color=color, lw=lw))

    # ---- blocks: each takes the top y and returns the next free y
    def para(self, x, y, s, width, size=9, color=INK, bold=False, lead=1.45, max_lines=99, max_y=None) -> float:
        step = px(size) * lead
        lines = wrap(s, width, size, bold)[:max_lines]
        if max_y:
            lines = lines[:max(0, int((max_y - y) // step))]
        for i, ln in enumerate(lines):
            self.text(x, y + px(size) + i * step, ln, size, color, bold)
        return y + len(lines) * step + (step - px(size)) * 0.5

    def section(self, x, y, w, title) -> float:
        self.rect(x, y, w, 26, LIGHT)
        self.rect(x, y, 5, 26, GREEN, z=2)
        self.text(x + 14, y + 18, title.upper(), 8.5, GREEN, bold=True)
        return y + 26 + 10

    def bullets(self, x, y, items, width, size=9, gap=7, max_y=None) -> tuple[float, int]:
        step = px(size) * 1.42
        shown = 0
        for it in items:
            lines = wrap(it, width - 20, size)
            if max_y and y + len(lines) * step > max_y:
                break
            self.rect(x + 3, y + px(size) * 0.55, 6, 6, GOLD)
            for i, ln in enumerate(lines):
                self.text(x + 20, y + px(size) + i * step, ln, size)
            y += len(lines) * step + gap
            shown += 1
        return y, shown

    def table(self, x, y, widths, rows, header=None, size=8.5, align=None, max_y=None, colors=None,
              bold_first=False) -> float:
        """rows: lists of strings; every cell wraps inside its column."""
        align = align or (["left"] + ["right"] * (len(widths) - 1))
        step = px(size) * 1.38
        if header:
            hh = step + 12
            self.rect(x, y, sum(widths), hh, GREEN)
            cx = x
            for w, h_, al in zip(widths, header, align):
                self.text(cx + PAD if al == "left" else cx + w - PAD, y + hh / 2 + px(size - 0.5) * 0.36, h_,
                          size - 0.5, "white", bold=True, ha=al)
                cx += w
            y += hh
        for r_i, row in enumerate(rows):
            cells = [wrap(v, w - 2 * PAD, size) or [""] for w, v in zip(widths, row)]
            hgt = max(len(c) for c in cells) * step + 10
            if max_y and y + hgt > max_y:
                break
            if r_i % 2 == 1:
                self.rect(x, y, sum(widths), hgt, ZEBRA)
            cx = x
            for c_i, (w, cl, al) in enumerate(zip(widths, cells, align)):
                col = colors[r_i][c_i] if colors and colors[r_i] and colors[r_i][c_i] else INK
                for li, ln in enumerate(cl):
                    self.text(cx + PAD if al == "left" else cx + w - PAD, y + 5 + px(size) + li * step, ln, size,
                              col, bold=bold_first and c_i == 0, ha=al)
                cx += w
            self.rule(x, y + hgt, x + sum(widths), lw=0.5)
            y += hgt
        return y + 8

    def chart(self, x, y, w, h, series, bench=None, label="", blabel="KSE-100"):
        # legend as text above the plot so it never covers the lines
        self.rect(x, y + 4, 18, 3, GREEN)
        self.text(x + 24, y + 11, label, 7.5, INK)
        bx = x + 34 + text_w(label, 7.5)
        if bench is not None and len(bench) > 2:
            self.rect(bx, y + 4, 18, 3, GOLD)
            self.text(bx + 24, y + 11, blabel, 7.5, INK)
        top = y + 22
        ax = self.fig.add_axes([(x + 34) / W, 1 - (top + h) / H, (w - 34) / W, h / H])
        s = np.array(series, dtype=float)
        ax.plot(np.arange(len(s)), s / s[0] * 100, color=GREEN, lw=1.5)
        if bench is not None and len(bench) > 2:
            b = np.array(bench, dtype=float)
            ax.plot(np.linspace(0, len(s) - 1, len(b)), b / b[0] * 100, color=GOLD, lw=1.1)
        ax.axhline(100, color=RULE, lw=0.8)
        ax.tick_params(labelsize=6.5, colors=MUTED, length=2)
        ax.set_xticks([])
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(RULE)
        ax.set_xlim(0, len(s) - 1)
        return top + h + 12

    def bars(self, x, y, w, h, labels, values):
        """Simple column chart with value labels (losses in red)."""
        ax = self.fig.add_axes([(x + 10) / W, 1 - (y + h) / H, (w - 20) / W, h / H])
        cols = [GREEN if v >= 0 else DOWN for v in values]
        ax.bar(range(len(values)), values, color=cols, width=0.55)
        span = max(abs(v) for v in values) or 1
        for i, v in enumerate(values):
            ax.text(i, v + (span * 0.03 if v >= 0 else -span * 0.03), f"{v:,.1f}", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=8, color=INK, family=FONT)
        ax.set_xticks(range(len(values)))
        ax.set_xticklabels(labels, fontsize=8, color=MUTED, family=FONT)
        ax.set_yticks([])
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(RULE)
        ax.set_ylim(min(0, min(values) * 1.2), max(0, max(values)) * 1.15 + (0 if max(values) > 0 else span * 0.1))
        return y + h + 34

    def _header(self):
        m = self.meta
        self.rect(0, 0, W, 64, GREEN)
        self.text(M, 42, "PAKISTAN INVESTORS", 15, "white", bold=True)
        self.text(W - M, 40, m.get("band", "EQUITY RESEARCH  |  COMPANY PROFILE"), 9, "#e8dcc0", bold=True, ha="right")
        self.rect(0, 64, W, 4, GOLD)
        self.text(M, 96, m["date_long"], 9, MUTED)
        self.text(W - M, 96, m["tag"], 9, MUTED, ha="right")
        self.rule(M, 108, W - M)

    def _footer(self):
        y = H - 58
        self.rule(M, y, W - M, color=GREEN, lw=1)
        self.text(M, y + 22, self.meta.get("foot") or ("PAKISTAN INVESTORS  |  For information only, not investment advice. "
                  f"Please read the disclosures on page {self.total}."), 7.5, MUTED)
        self.text(W - M, y + 22, f"Page {self.n} of {self.total}", 7.5, MUTED, ha="right")

    def png(self) -> bytes:
        buf = io.BytesIO()
        self.fig.savefig(buf, format="png", dpi=DPI, facecolor="white")
        return buf.getvalue()


# ---------------------------------------------------------------- content helpers
def _bn(x) -> str:
    return "-" if x is None else f"{x * 1000 / 1e9:,.1f}"     # PSX figures are Rs thousands


def _pct(x, dec: int = 1) -> str:
    if x is None or x != x:
        return "-"
    v = round(x * 100, dec)
    return f"{0:.{dec}f}%" if v == 0 else f"{v:+.{dec}f}%"


def _fy(y) -> str:
    return f"FY{str(y)[-2:]}" if y else ""


def headline(d: dict) -> str:
    """Factual one-line headline from the filed figures (no opinion)."""
    ann = d["profile"].get("annual") or {}
    ys = sorted(ann)
    if len(ys) >= 2:
        a, b = ann[ys[-1]].get("Profit after Taxation"), ann[ys[-2]].get("Profit after Taxation")
        if a is not None and b is not None:
            fy = _fy(ys[-1])
            if a > 0 and b > 0:
                ch = a / b - 1
                if abs(ch) < 0.005:
                    return f"{fy} profit flat at Rs {a * 1000 / 1e9:,.1f}bn"
                return f"{fy} profit {'up' if ch > 0 else 'down'} {abs(ch) * 100:.0f}% to Rs {a * 1000 / 1e9:,.1f}bn"
            if a > 0 >= b:
                return f"{fy}: back to profit at Rs {a * 1000 / 1e9:,.1f}bn"
            if a < 0:
                return f"{fy}: loss of Rs {abs(a) * 1000 / 1e9:,.1f}bn"
    return "Company profile"


def subhead(d: dict) -> str:
    """Second line: the latest quarter vs a year earlier, or the dividend."""
    lines = d.get("result_lines") or []
    q = [ln for ln in lines if not ln.startswith("Year")]
    if q and d.get("latest_label") and not d["latest_label"].startswith("Year"):
        return q[0].replace("profit after tax", "quarterly profit")
    divs = dict(d.get("divs") or [])
    ann = d["profile"].get("annual") or {}
    ys = sorted(ann)
    if ys and divs.get(int(ys[-1])):
        return f"Dividends for {_fy(ys[-1])}: {divs[int(ys[-1])]:.0f}% of face value"
    return ""


def fin_rows(d: dict) -> tuple[list[str], list[list[str]], list]:
    prof = d["profile"]
    ann = prof.get("annual") or {}
    ys = sorted(ann)[-4:]
    rat = prof.get("ratios") or {}
    top = next((k for k in ("Sales", "Total Income") if any(k in ann[y] for y in ys)), None)
    divs = dict(d.get("divs") or [])
    rows = []

    def growth(key):
        out = []
        for i, y in enumerate(ys):
            prev = ann[ys[i - 1]].get(key) if i else None
            cur = ann[y].get(key)
            out.append(_pct(cur / prev - 1, 0) if cur is not None and prev and prev > 0 else "-")
        return out

    def ratio(key):
        return [f"{rat[y][key]:.1f}%" if key in rat.get(y, {}) else "-" for y in ys]
    if top:
        rows.append(["Sales" if top == "Sales" else "Total income"] + [_bn(ann[y].get(top)) for y in ys])
        rows.append(["Sales growth" if top == "Sales" else "Income growth"] + growth(top))
    if any("Gross Profit Margin (%)" in rat.get(y, {}) for y in ys):
        rows.append(["Gross margin"] + ratio("Gross Profit Margin (%)"))
    rows.append(["Profit after tax"] + [_bn(ann[y].get("Profit after Taxation")) for y in ys])
    rows.append(["Profit growth"] + growth("Profit after Taxation"))
    if any("Net Profit Margin (%)" in rat.get(y, {}) for y in ys):
        rows.append(["Net margin"] + ratio("Net Profit Margin (%)"))
    rows.append(["EPS (Rs)"] + [f"{ann[y]['EPS']:,.2f}" if ann[y].get("EPS") is not None else "-" for y in ys])
    rows.append(["Dividend (% of FV)"] + [f"{divs[int(y)]:.0f}%" if divs.get(int(y)) else "-" for y in ys])
    colors = [[None] + [(UP if v.startswith("+") else DOWN) if r[0].endswith("growth") and v != "-" else None
                        for v in r[1:]] for r in rows]
    return ["Rs bn"] + [_fy(y) for y in ys], rows, colors


def _figure(v: str) -> str:
    """A balance sheet value must be a short figure, not a sentence."""
    v = clean(v or "").strip(" .")
    ok = re.fullmatch(r"(Rs\.?|PKR|USD|US\$)?\s*\(?-?[\d,]+(\.\d+)?\)?\s*(million|billion|thousand|mn|bn|m)?", v, re.I)
    return v if ok else ""


def _locations(rp: dict) -> list[list[str]]:
    locs = [[clean(x.get("place", "")), clean(x.get("what", ""))] for x in rp.get("locations") or []]
    specific = [r for r in locs if r[0].lower().strip(". ") != "pakistan"]
    return specific or locs


def _kse_ret(d: dict, n: int):
    k = [v for _, v in d.get("kse_series") or []]
    return k[-1] / k[-1 - n] - 1 if len(k) > n and k[-1 - n] else None


DISCLOSURE = ("This note is prepared by PAKISTAN INVESTORS from the company's filings with the Pakistan Stock Exchange, "
              "its latest annual report and exchange price data. It is for information and education only. It is not "
              "a recommendation or an offer to buy or sell any security. The setup label, zones, targets and fair "
              "value on the technical page come from fixed, rule-based formulas on public data (explained on that page); "
              "zones and targets are chart levels that have not been tested, and the fair value is a model estimate. "
              "Checklist marks are common analyst rules of thumb, not a rating. "
              "Financial figures are as filed by the company with PSX (standalone); statements about the business, "
              "plans and risks are the company's own, taken from its annual report. Past performance does not "
              "indicate future results. Readers should check the official filings and seek independent advice "
              "before investing.")


# ---------------------------------------------------------------- the note
def _title(p: Page, d: dict, price_day: datetime) -> float:
    """Company name, price line, factual headline and logo. Returns the y where the body starts."""
    logo_w = 0
    if d.get("logo"):
        try:
            from PIL import Image
            im = Image.open(d["logo"]).convert("RGBA")
            iw, ih = im.size
            sc = min(250 / iw, 92 / ih)
            ax = p.fig.add_axes([(W - M - iw * sc) / W, 1 - (130 + ih * sc) / H, iw * sc / W, ih * sc / H])
            ax.imshow(np.asarray(im))
            ax.axis("off")
            logo_w = int(iw * sc) + 30
        except Exception:  # noqa: BLE001
            logo_w = 0
    title_w = W - 2 * M - logo_w
    tsize = 22
    while tsize > 15 and text_w(d["name"], tsize, True) > title_w:
        tsize -= 1
    p.text(M, 162, d["name"], tsize, GREEN, bold=True)
    p.text(M, 196, f"PSX: {d['sym']}   |   {d['sector']}   |   Rs {d['price']:,.2f} "
                   f"({price_day.day} {price_day:%b %Y} close)", 9.5, MUTED)
    y = p.para(M, 214, headline(d), title_w, size=14, color=INK, bold=True, lead=1.3, max_lines=1)
    sh = subhead(d)
    if sh:
        y = p.para(M, y, sh, title_w, size=10, color=MUTED, max_lines=1)
    y = max(y, 250)
    p.rule(M, y + 6, W - M, color=GREEN, lw=1.2)
    return y + 28


def _page_title(p: Page, d: dict, title: str) -> float:
    name = f"{d['name']} ({d['sym']})"
    p.text(M, 152, name, 15, GREEN, bold=True)
    if text_w(name, 15, True) + text_w(title, 10) + 40 <= W - 2 * M:  # long names: the sections carry the topic
        p.text(W - M, 152, title, 10, MUTED, ha="right")
    p.rule(M, 166, W - M, color=GREEN, lw=1.2)
    return 190


def build(d: dict) -> tuple[list[bytes], bytes]:
    """Returns ([page PNGs], pdf bytes). Three pages: summary, financials, business and outlook
    (two pages when the annual report could not be read)."""
    rp = d.get("report") or {}
    prof = d["profile"]
    pub = datetime.strptime(str(d.get("published") or d["date"])[:10], "%Y-%m-%d")
    price_day = datetime.strptime(str(d["date"])[:10], "%Y-%m-%d")
    meta = {"date_long": f"{pub.day} {pub:%B %Y}",
            "tag": f"{d['sector']}  |  {'KMI-30  |  ' if d.get('kmi') else ''}PSX: {d['sym']}"}
    if d.get("deep"):  # /report: full research report with a plain-words front page (deepreport.py)
        meta["band"] = "RESEARCH REPORT  |  ON REQUEST"
    tech = d.get("ta") or {}
    story = bool(rp) and has_story(rp)
    from . import deepdive
    divs_rec = deepdive.dividends(d)
    has_analysis = (bool(d.get("fin")) or len(divs_rec) >= 2 or bool(rp.get("segment_results")) or bool(d.get("divrec"))
                    or bool((d.get("khi") or {}).get("lines")))
    has_value = len(d.get("peers") or []) >= 2 or bool((d.get("val_hist") or {}).get("now"))
    has_owner = bool((rp.get("shareholding") or {}).get("rows") or any((rp.get("governance") or {}).values())
                     or d.get("filings"))
    dl = d.get("deals") or {}
    has_deals = bool((dl.get("mix") or {}) or dl.get("past") or dl.get("plans") or dl.get("filings") or dl.get("news"))
    has_news = bool((d.get("news") or {}).get("items"))
    order = ((["verdict"] if d.get("deep") else []) + ["summary", "check", "fin"] + (["analysis"] if has_analysis else []) + (["value"] if has_value else [])
             + (["tech"] if tech else []) + (["story"] if story else []) + (["deals"] if has_deals else [])
             + (["news"] if has_news else []) + (["owner"] if has_owner else [])
             + (["biz"] if rp else []))
    pages = [Page(i, len(order), meta) for i in range(1, len(order) + 1)]
    P = dict(zip(order, pages))
    last = order[-1]
    tech_page, story_page, biz_page = P.get("tech"), P.get("story"), P.get("biz")
    SP = 18  # space between blocks
    if d.get("deep"):
        from .deepreport import draw_page
        draw_page(P["verdict"], d, d["deep"], price_day)
    _check_page(P["check"], d)
    if has_analysis:
        _analysis_page(P["analysis"], d, rp, divs_rec, BOTTOM - 190 if last == "analysis" else BOTTOM)
    if has_value:
        _value_page(P["value"], d, BOTTOM - 190 if last == "value" else BOTTOM)
    if has_owner:
        _owner_page(P["owner"], d, rp, BOTTOM - 190 if last == "owner" and not rp else BOTTOM)
    if has_deals:
        _deals_page(P["deals"], d, BOTTOM - 190 if last == "deals" else BOTTOM)
    if has_news:
        _news_page(P["news"], d, BOTTOM - 190 if last == "news" else BOTTOM)

    # ================= page 1: summary (sidebar of key data, main column of the story)
    p = P["summary"]
    top = _title(p, d, price_day)
    x, sy = M, top
    ey = d.get("eps_year", "")
    sy = p.section(x, sy, SIDE_W, "Key data")
    shares = prof.get("shares")
    kd = [["Price (Rs)", f"{d['price']:,.2f}"],
          ["Market value (Rs bn)", f"{d['mcap'] / 1e9:,.1f}" if d.get("mcap") else "-"],
          ["Shares (m)", f"{shares / 1e6:,.1f}" if shares else "-"],
          ["Free float", f"{prof['free_float_pct']:.1f}%" if prof.get("free_float_pct") else "-"],
          ["12M high / low (Rs)", f"{d['hi']:,.0f} / {d['lo']:,.0f}"],
          ["Daily value (Rs m)", f"{d['adtv'] / 1e6:,.0f}" if d.get("adtv") else "-"],
          [f"EPS {_fy(ey)} (Rs)", f"{d['eps']:,.2f}" if d.get("eps") is not None else "-"],
          [f"P/E {_fy(ey)} (x)", f"{d['pe']:.1f}" if d.get("pe") else "n/m"],
          ["Size", f"{d['tier']} cap"],
          ["Year end", (prof.get("year_end") or "-").title()]]
    sy = p.table(x, sy, [215, SIDE_W - 215], kd, size=8.3)
    sy = p.section(x, sy + SP, SIDE_W, "Price performance")
    rets = d.get("returns") or {}
    perf = [["1M", _pct(rets.get("1 month")), _pct(_kse_ret(d, 21))],
            ["3M", _pct(rets.get("3 months")), _pct(_kse_ret(d, 63))],
            ["12M", _pct(rets.get("1 year")), _pct(d.get("kse_1y"))]]
    cols = [[None] + [UP if v.startswith("+") else DOWN if v.startswith("-") and v != "-" else None for v in r[1:]]
            for r in perf]
    sy = p.table(x, sy, [110, 110, SIDE_W - 220], perf, header=["Period", d["sym"], "KSE-100"], size=8.3, colors=cols)
    ser = [v for _, v in d.get("series") or []]
    if len(ser) > 20:
        sy = p.section(x, sy + SP, SIDE_W, "12 months, rebased to 100")
        sy = p.chart(x, sy, SIDE_W, 170, ser, [v for _, v in d.get("kse_series") or []], d["sym"])
    mg = [[r, n] for n, r in prof.get("people", [])[:3]]
    if prof.get("auditor"):
        mg.append(["Auditor", re.sub(r"M/s\.?|Chartered Accountants.*", "", prof["auditor"]).strip(" ,")])
    if mg and BOTTOM - sy > 120:
        sy = p.section(x, sy + SP, SIDE_W, "Management")
        sy = p.table(x, sy, [125, SIDE_W - 125], mg, size=8, align=["left", "left"], max_y=BOTTOM)

    x, my, mw = MAIN_X, top, MAIN_W
    my = p.section(x, my, mw, "Company overview")
    over = (rp.get("what_they_do") or {}).get("text") or prof.get("description", "")
    my = p.para(x, my, fit_sentences(over, mw, 9.5, 7 if rp else 12), mw, size=9.5)
    segs = rp.get("segments") or []
    if segs:
        my = p.section(x, my + SP, mw, "Business mix")
        my, _ = p.bullets(x, my, [f"{clean(s['name'])}: {clean(s['detail'])}" for s in segs[:6]], mw, size=9,
                          max_y=BOTTOM - 330)
    lines = list(d.get("result_lines") or [])
    if lines:
        lab = d.get("latest_label", "")
        lab = _fy(lab.split()[-1]) if lab.startswith("Year") else lab
        my = p.section(x, my + SP, mw, f"Latest results ({lab}, vs a year earlier)")
        lines = [re.sub(r"\bin 20(\d\d)\b", lambda m_: f"in FY{m_.group(1)}", ln.replace("Year 20", "FY"))
                 if ln.startswith("Year") else ln for ln in lines[:3]]
        my, _ = p.bullets(x, my, lines, mw, size=9, max_y=BOTTOM - 150)
    fut = [clean(f["text"]) for f in (rp.get("future") or [])]
    fut_left = fut
    if fut and BOTTOM - my > 160:
        my = p.section(x, my + SP, mw, "Outlook and projects (as stated by the company)")
        my, shown = p.bullets(x, my, fut, mw, size=9, max_y=BOTTOM)
        fut_left = fut[shown:]

    # ================= financials (PSX filings)
    p = P["fin"]
    full = W - 2 * M
    half = (full - GAP) / 2
    lx, rx = M, M + half + GAP
    y = _page_title(p, d, "Financials")
    head, rows, colors = fin_rows(d)
    n = len(head) - 1
    y = p.section(M, y, full, "Financial summary (standalone, as filed with PSX)")
    y = p.table(M, y, [full - n * 170] + [170] * n, rows, header=head, size=9, colors=colors)
    p.text(M, y + 8, "Rs bn unless stated. FV = face value. Source: company filings with PSX.", 7.2, MUTED)
    y += 26
    q = prof.get("quarterly") or {}
    if q:
        qs = list(q)[::-1]
        tk = next((k for k in ("Sales", "Total Income") if any(k in q[c] for c in qs)), None)
        qrows = []
        if tk:
            qrows.append(["Sales" if tk == "Sales" else "Total income"] + [_bn(q[c].get(tk)) for c in qs])
        qrows.append(["Profit after tax"] + [_bn(q[c].get("Profit after Taxation")) for c in qs])
        qrows.append(["EPS (Rs)"] + [f"{q[c]['EPS']:,.2f}" if q[c].get("EPS") is not None else "-" for c in qs])
        y = p.section(M, y + SP, full, "Recent quarters (Rs bn)")
        y = p.table(M, y, [full - len(qs) * 170] + [170] * len(qs), qrows, header=["Quarter"] + qs, size=9)
    y += SP
    # charts side by side: sales (or total income) and profit after tax
    ann = prof.get("annual") or {}
    ys = sorted(ann)[-4:]
    top_k = next((k for k in ("Sales", "Total Income") if all(ann[k_].get(k) is not None for k_ in ys)), None)
    charts = []
    if top_k and len(ys) >= 2:
        charts.append(("Sales, Rs bn" if top_k == "Sales" else "Total income, Rs bn", [ann[k][top_k] for k in ys]))
    pats = [ann[k].get("Profit after Taxation") for k in ys]
    if len(ys) >= 2 and all(v is not None for v in pats):
        charts.append(("Profit after tax, Rs bn", pats))
    cy = y
    for i, (lab, vals) in enumerate(charts):
        cx = lx if i == 0 else rx
        yy = p.section(cx, y, half, lab)
        cy = max(cy, p.bars(cx, yy, half, 200, [_fy(k) for k in ys], [v * 1000 / 1e9 for v in vals]))
    ly = ry = cy + (SP if charts else 0)
    facts = [clean(t) for _, t in d.get("facts") or []]
    if facts:
        ly = p.section(lx, ly, half, "Track record")
        ly, _ = p.bullets(lx, ly, facts, half, size=8.6, gap=6, max_y=BOTTOM)
    bs = rp.get("balance_sheet") or {}
    brow = [[lab, _figure(bs.get(k))] for k, lab in (("borrowings", "Borrowings"), ("cash", "Cash and bank"),
                                                     ("equity", "Total equity")) if _figure(bs.get(k))]
    if brow:
        ry = p.section(rx, ry, half, "Balance sheet (latest annual report)")
        ry = p.table(rx, ry, [half * 0.5, half * 0.5], brow, size=8.6) + SP
    ev = d.get("events") or []
    if ev:
        ry = p.section(rx, ry, half, "Coming up")
        ry, _ = p.bullets(rx, ry, ev[:4], half, size=8.6, gap=6, max_y=BOTTOM)

    if tech:
        _tech_page(tech_page, d, tech, reserve=last == "tech")
    if not rp:
        _disclosures(P[last], rp, max(ly, ry) + SP if last == "fin" else BOTTOM - 150, bool(d.get("khi")))
        return _finish(pages, f"{d['name']} ({d['sym']}) research note")

    if story_page:
        _story_page(story_page, d, rp)

    # ================= business and outlook (last page)
    p = biz_page
    y = _page_title(p, d, "Business, outlook and risks")
    disc_top = BOTTOM - 185
    ly = ry = y
    limit = disc_top - 330
    locs = _locations(rp)
    if locs:
        ly = p.section(lx, ly, half, "Operations")
        ly = p.table(lx, ly, [150, half - 150], locs[:7], size=8, align=["left", "left"], max_y=limit,
                     bold_first=True)
    cap = [clean(c["text"]) for c in (rp.get("capacity") or [])]
    if cap and limit - ly > 80:
        ly = p.section(lx, ly + SP, half, "Capacity")
        ly, _ = p.bullets(lx, ly, cap[:4], half, size=8.3, gap=5, max_y=limit)
    subs = rp.get("subsidiaries") or []
    if subs:
        has_stake = sum(1 for s_ in subs if s_.get("stake")) >= len(subs) / 2
        ry = p.section(rx, ry, half, "Group companies")
        if has_stake:
            srows = [[clean(s_["name"]), clean(s_.get("what") or "-"), clean(s_.get("stake") or "-")] for s_ in subs[:7]]
            ry = p.table(rx, ry, [190, half - 265, 75], srows, header=["Company", "Business", "Stake"], size=7.8,
                         align=["left", "left", "right"], max_y=limit)
        else:
            srows = [[clean(s_["name"]), clean(s_.get("what") or "-")] for s_ in subs[:7]]
            ry = p.table(rx, ry, [200, half - 200], srows, size=7.8, align=["left", "left"], max_y=limit,
                         bold_first=True)
    mil = rp.get("milestones") or []
    if mil and limit - ry > 80:
        ry = p.section(rx, ry + SP, half, "Milestones")
        ry = p.table(rx, ry, [70, half - 70], [[str(m_["year"]), clean(m_["event"])] for m_ in mil[:7]], size=7.8,
                     align=["left", "left"], max_y=limit, bold_first=True)
    y = max(ly, ry)
    if fut_left:
        y = p.section(M, y + SP, full, "Outlook and projects (continued)")
        y, _ = p.bullets(M, y, fut_left, full, size=8.8, gap=6, max_y=disc_top - 140)
    ind = [clean(i_["text"]) for i_ in (rp.get("industry") or [])]
    if ind and disc_top - y > 200:
        y = p.section(M, y + SP, full, "Industry and competition (as stated by the company)")
        y, _ = p.bullets(M, y, ind, full, size=8.8, gap=6, max_y=disc_top - 130)
    risks = [clean(r_["text"]) for r_ in (rp.get("risks") or [])]
    if risks:
        y = p.section(M, y + SP, full, "Key risks (as stated by the company)")
        y, _ = p.bullets(M, y, risks[:5], full, size=8.8, gap=6, max_y=disc_top - 10)
    _disclosures(p, rp, disc_top, bool(d.get("khi")))
    return _finish(pages, f"{d['name']} ({d['sym']}) research note")


def has_story(rp: dict) -> bool:
    return bool((rp.get("story") or {}).get("text") or rp.get("profit_sources") or rp.get("holdings")
                or any((rp.get("background") or {}).values()))


def _rs(v: str) -> str:
    """A report amount as Rs bn when its unit is clear, else exactly as written."""
    from .reader import rupees
    x = rupees(v or "")
    if x is None:
        return clean(v or "") or "-"
    return f"{x / 1e9:,.1f}" if abs(x) >= 5e7 else f"{x / 1e9:,.2f}"


def _deals_page(p: Page, d: dict, end: float) -> None:
    """Where the earnings come from (share of revenue and profit by business, income of the company itself), deals
    done (annual report), deals and projects the company says it plans, deal filings with PSX and deal news."""
    full = W - 2 * M
    SP = 18
    dl = d.get("deals") or {}
    mx = dl.get("mix") or {}
    y = _page_title(p, d, "Earnings mix, deals and plans")
    seg = mx.get("segments") or []
    if seg:
        basis = mx.get("segment_basis") or ""
        y = p.section(M, y, full, "Where the earnings come from, by business" + (f" ({mx['year']})" if mx.get("year") else "")
                      + (f": {basis} figures" if basis else ""))
        rows, cols = [], []
        for r in seg[:8]:
            rows.append([clean(r["name"]), f"{r['rev'] / 1e9:,.1f}" if r.get("rev") is not None else "-",
                         f"{r['rev_pct']:.0f}%" if r.get("rev_pct") is not None else "-",
                         f"{r['prof'] / 1e9:,.1f}" if r.get("prof") is not None else "-",
                         f"{r['prof_pct']:.0f}%" if r.get("prof_pct") is not None else "-"])
            cols.append([None, None, None, DOWN if (r.get("prof") or 0) < 0 else None, DOWN if (r.get("prof") or 0) < 0 else None])
        y = p.table(M, y, [full - 4 * 165, 165, 165, 165, 165], rows,
                    header=["Business (segment)", "Revenue, Rs bn", "% of revenue", "Profit, Rs bn", "% of profit"],
                    size=8.4, align=["left", "right", "right", "right", "right"], colors=cols, max_y=end - 400)
        y = p.para(M, y + 2, "From the segment note of the annual report. Shares are of the total of the segments listed "
                             "(inter-segment eliminations and unallocated items left out); a loss-making business is shown "
                             "in red. Group (consolidated) figures include subsidiaries in full.",
                   full, size=7.3, color=MUTED) + SP
    inc = mx.get("income") or []
    if inc:
        y = p.section(M, y, full, "Income of the company itself (standalone)")
        y = p.table(M, y, [full - 2 * 200, 200, 200],
                    [[clean(r["name"]), f"{r['value'] / 1e9:,.1f}", f"{r['pct']:.0f}%"] for r in inc[:8]],
                    header=["Source", "Rs bn", "% of the total"], size=8.4, align=["left", "right", "right"],
                    max_y=end - 330) + SP
    past = dl.get("past") or []
    if past:
        y = p.section(M, y, full, "Deals done (as described in the annual report)")
        y = p.table(M, y, [90, 170, full - 90 - 170 - 120 - 200, 120, 200],
                    [[clean(x.get("year") or "-"), clean(x.get("kind") or "-"), clean(x.get("target") or "-"),
                      clean(x.get("stake") or "-"), clean(x.get("price") or "-")] for x in past[:8]],
                    header=["Year", "Deal", "Company / business", "Stake", "Price paid / received"], size=8,
                    align=["left", "left", "left", "right", "right"], max_y=end - 260) + SP
    plans = [clean(x["text"]) + (f" (p. {x['p']})" if x.get("p") else "") for x in dl.get("plans") or []]
    if plans:
        y = p.section(M, y, full, "Deals and projects the company says it plans")
        y, _ = p.bullets(M, y, plans, full, size=8.6, gap=5, max_y=end - 200)
        y += SP
    fil = dl.get("filings") or []
    if fil and end - y > 120:
        y = p.section(M, y, full, "Deal filings with PSX (last 3 years)")
        y = p.table(M, y, [150, full - 150], [[x["date"], clean(x["title"])] for x in fil[:6]], size=8,
                    align=["left", "left"], max_y=end - 120) + SP
    nw = dl.get("news") or []
    if nw and end - y > 120:
        y = p.section(M, y, full, "Deal news (last 12 months)")
        y = p.table(M, y, [150, full - 150 - 230, 230],
                    [[x["date"], clean(x["title"]), clean(x.get("source") or "") + ("" if x.get("trusted") else " (unconfirmed)")]
                     for x in nw[:5]], size=8, align=["left", "left", "left"], max_y=end - 70)
    p.para(M, min(end - 50, y + 8), "Only what the company has stated, filed or what the press has reported is listed: "
           "no deal is predicted. News from outlets outside our trusted list is marked unconfirmed.",
           full, size=7.3, color=MUTED, max_y=end)


def _news_page(p: Page, d: dict, end: float) -> None:
    """Current news on the company (30 days), its sector and peers (14 days), and what each item means for this
    company (stocknews.py: AI reading checked against the headlines and our facts, or headline tone only)."""
    from . import stocknews
    from .newsrisk import _when
    full = W - 2 * M
    nw = d.get("news") or {}
    y = _page_title(p, d, "News and what it means")
    y = p.section(M, y, full, "The news flow in one line")
    y = p.para(M, y, stocknews.summary_line(nw) + ".", full, size=9, bold=True)
    if nw.get("balance"):
        y = p.para(M, y + 2, nw["balance"], full, size=9)
    y += 14
    for scope, title in (("company", "Company news (last 30 days)"), ("sector", "Sector news (last 14 days)"),
                         ("peer", "Peers in the news (last 14 days)")):
        rows = [x for x in nw.get("items") or [] if x["scope"] == scope]
        if not rows or end - y < 140:
            continue
        y = p.section(M, y, full, title)
        cells, cols = [], []
        for x in rows:
            head = clean(x["title"]) + f" ({clean(x.get('source') or 'news')}" + ("" if x.get("trusted") else ", unconfirmed") + ")"
            cells.append([_when(x["date"]), head, stocknews.label(x), clean(x.get("why") or "-")])
            c = UP if x["effect"] == "positive" else DOWN if x["effect"] == "negative" else GOLD if x["effect"] == "mixed" else None
            cols.append([None, None, c, None])
        if nw.get("by") == "ai":
            y = p.table(M, y, [95, full - 95 - 190 - 520, 190, 520], cells,
                        header=["Date", "Headline (source)", "Effect, size", "What it means for the company"],
                        size=8, align=["left", "left", "left", "left"], colors=cols, max_y=end - 90) + 14
        else:  # no AI reading: no 'why' column, tone from the headline words only
            y = p.table(M, y, [95, full - 95 - 230, 230], [c[:3] for c in cells],
                        header=["Date", "Headline (source)", "Tone, size"], size=8.3,
                        align=["left", "left", "left"], colors=[c[:3] for c in cols], max_y=end - 90) + 14
    p.para(M, min(end - 60, y), "Company news is searched by ticker, name and legal name; sector news by the sector's "
           "words with Pakistan. 'Effect' is for this company's business and earnings, not a price forecast; 'high' = "
           "can move earnings, a key risk or ownership materially. Outlets outside our trusted list are marked "
           "unconfirmed. Reading, not a tested signal.", full, size=7.3, color=MUTED, max_y=end)


def _story_page(p: Page, d: dict, rp: dict) -> None:
    """Company story, where the income comes from, what it owns (and what listed stakes are worth today), and a
    background check. Everything from the annual report (checked against its pages) or PSX data."""
    full = W - 2 * M
    half = (full - GAP) / 2
    lx, rx = M, M + half + GAP
    SP = 18
    y = _page_title(p, d, "Story, earnings and holdings")
    st = (rp.get("story") or {}).get("text")
    if st:
        y = p.section(M, y, full, "The story so far")
        y = p.para(M, y, fit_sentences(st, full, 9.3, 8), full, size=9.3) + 4
    ly = ry = y + (SP if st else 0)
    period = (rp.get("report") or {}).get("period", "")
    src = rp.get("profit_sources") or []
    if src:
        ly = p.section(lx, ly, half, "Where the income comes from" + (f" ({period})" if period else ""))
        ly = p.table(lx, ly, [half - 130, 130], [[clean(s_["source"]), _rs(s_.get("amount"))] for s_ in src[:8]],
                     header=["Source (standalone)", "Rs bn"], size=8.2, max_y=BOTTOM - 600)
    assets = rp.get("assets") or []
    if assets and not src:
        ly = p.section(lx, ly, full, "What it owns (standalone balance sheet, Rs bn)")
        a6 = [[clean(a_["item"]), _rs(a_.get("value"))] for a_ in assets[:6]]
        a6 += [["", ""]] * (len(a6) % 2)
        n2 = len(a6) // 2
        ly = p.table(lx, ly, [half - 130, 130, GAP, half - 130, 130],
                     [a6[i] + [""] + a6[i + n2] for i in range(n2)], size=8.2,
                     align=["left", "right", "left", "left", "right"], max_y=BOTTOM - 600)
    elif assets:
        ry = p.section(rx, ry, half, "What it owns (standalone balance sheet)")
        ry = p.table(rx, ry, [half - 130, 130], [[clean(a_["item"]), _rs(a_.get("value"))] for a_ in assets[:6]],
                     header=["Asset", "Rs bn"], size=8.2, max_y=BOTTOM - 600)
    y = max(ly, ry)
    hold = rp.get("holdings") or []
    stakes = d.get("stakes") or {}
    mv = {r_["name"]: r_ for r_ in stakes.get("rows") or []}
    if hold:
        y = p.section(M, y + SP, full, "Investments in other companies")
        rows = []
        for h in hold[:10]:
            m_ = mv.get(h["name"])
            rows.append([clean(h["name"]) + (f" ({m_['sym']})" if m_ else ""), clean(h.get("what") or "-"),
                         clean(h.get("stake") or "-"), _rs(h.get("value")) if h.get("value") else "-",
                         f"{m_['value'] / 1e9:,.1f}" if m_ else "-"])
        y = p.table(M, y, [300, full - 300 - 3 * 130, 130, 130, 130], rows,
                    header=["Company", "Business", "Stake", "Book, Rs bn", "Market, Rs bn"], size=7.9,
                    align=["left", "left", "right", "right", "right"], max_y=BOTTOM - 330)
        if stakes.get("total"):
            share = stakes.get("share_of_mcap")
            line = (f"At today's PSX prices the listed stakes above are worth Rs {stakes['total'] / 1e9:,.1f} bn"
                    + (f", equal to {share * 100:,.0f}% of {d['sym']}'s own market value of Rs {d['mcap'] / 1e9:,.1f} bn."
                       if share and d.get("mcap") else "."))
            y = p.para(M, y, line, full, size=8.6, bold=True, color=GREEN) + 2
        y = p.para(M, y, "Book value = what the company paid or carries the stake at in its own accounts. Market "
                         "value = stake x the listed company's shares x today's price (listed companies only).",
                   full, size=7.4, color=MUTED)
    # background check: the report's own statements plus PSX records
    bg = rp.get("background") or {}
    prof = d.get("profile") or {}
    chk = []
    owner = (bg.get("sponsors") or {}).get("text") or (rp.get("parent") or {}).get("text")
    if owner:
        chk.append(["Owner / sponsor", clean(owner)])
    aud = re.sub(r"M/s\.?|Chartered Accountants.*", "", prof.get("auditor") or "").strip(" ,")
    op = (bg.get("audit") or {}).get("text")
    if aud or op:
        chk.append(["Auditor and opinion", "; ".join(x for x in (aud, clean(op or "")) if x)])
    if r_ := (bg.get("rating") or {}).get("text"):
        chk.append(["Credit rating", clean(r_)])
    cont = [clean(c_["text"]) for c_ in bg.get("contingencies") or []]
    if cont:
        chk.append(["Tax, legal and other claims", " | ".join(cont[:3])])
    chk.append(["PSX defaulter list", "Yes: the company is on PSX's defaulter list" if d.get("defaulter")
                else "Not on PSX's defaulter list"])
    if prof.get("free_float_pct"):
        chk.append(["Free float", f"{prof['free_float_pct']:.1f}% of shares are available to trade"])
    y = p.section(M, y + SP, full, "Background check")
    p.table(M, y, [230, full - 230], chk, size=8.2, align=["left", "left"], max_y=BOTTOM - 10, bold_first=True)


MARK_COL = {"OK": UP, "Watch": GOLD, "Flag": DOWN, "Info": MUTED}


def _check_page(p: Page, d: dict) -> None:
    """Before you invest: every fact an investor should check, marked OK / Watch / Flag by a plain rule of thumb."""
    from .deepdive import checklist
    full = W - 2 * M
    y = _page_title(p, d, "Before you invest: checklist")
    rows = checklist(d)
    y = p.section(M, y, full, "Checklist before investing")
    y = p.para(M, y, "The facts an investor should know before buying this share, from the company's filings, its "
                     "annual report and market data. Each is marked by a common analyst rule of thumb (listed below): "
                     "OK, Watch (look closer) or Flag (a known warning sign). The marks are not a rating or a "
                     "recommendation, and only the price trend rule has been tested on PSX data.",
               full, size=8.6, color=MUTED) + 4
    tally = {k: sum(1 for r in rows if r[2] == k) for k in ("OK", "Watch", "Flag")}
    x = M
    for k in ("OK", "Watch", "Flag"):
        p.rect(x, y, 150, 44, LIGHT)
        p.rect(x, y, 5, 44, MARK_COL[k], z=2)
        p.text(x + 18, y + 30, f"{tally[k]}  {k}", 13, MARK_COL[k], bold=True)
        x += 170
    y += 62
    cols = [[None, None, MARK_COL.get(r[2])] for r in rows]
    y = p.table(M, y, [300, full - 300 - 110, 110], [[t, clean(f), m] for t, f, m in rows], header=["Check", "Finding", "Mark"],
                size=8.6, align=["left", "left", "right"], colors=cols, bold_first=True,
                max_y=BOTTOM - 300)
    y = p.section(M, y + 14, full, "Rules of thumb behind the marks")
    rules = ["Profit record: OK with no loss year; Watch with one; Flag with two or more, or a loss in the latest year.",
             "Return on equity: OK at or above the required return (10-year PIB yield + 5%); Watch up to 5 points "
             "below; Flag lower. Cash backing: cash from operations OK at 80%+ of profit over 3 years, Watch 50-80%.",
             "Debt (not banks or insurers): OK below 0.5x equity, Watch to 1.5x, Flag above. Interest cover: OK 4x+, "
             "Watch 1.5-4x. Current ratio: OK 1.2x+, Watch 1.0-1.2x, Flag below 1.",
             "Dividends: OK if paid in all or all but one of the last years. Free float: OK 20%+, Watch 10-20%. "
             "Trading: OK at Rs 10 m+ a day, Watch Rs 2-10 m, Flag below (hard to sell in size).",
             "Price trend (tested on PSX 2012-2026): stage 4 downtrends were followed by about -1.1% against similar "
             "stocks over 3 months; good results with a stage 2 uptrend did +8.1%."]
    p.bullets(M, y, rules, full, size=7.9, gap=4, max_y=BOTTOM - 4)


def _pc(x, dec=1) -> str:
    return "-" if x is None else f"{x * 100:.{dec}f}%"


def _analysis_page(p: Page, d: dict, rp: dict, divs: list[dict], end: float) -> None:
    """Multi-year statements from the annual report (checked against PSX), ratios, cash, dividends, segments."""
    from .deepdive import ITEMS, cagr, jump_note, ratios
    full = W - 2 * M
    half = (full - GAP) / 2
    SP = 18
    y = _page_title(p, d, "Financial analysis")
    fin = d.get("fin")
    if fin:
        ys = fin["years"][-6:]
        k0 = len(fin["years"]) - len(ys)
        khi_src = fin.get("src") == "khi"
        y = p.section(M, y, full, f"Statements over {len(ys)} years ({'Karachi Stocks' if khi_src else 'annual report'}, "
                                  f"Rs bn, {fin['basis']})")
        rows = [[it] + [f"{v / 1e9:,.1f}" if v is not None else "-" for v in fin["rows"][it][k0:]]
                for it in ITEMS if it in fin["rows"]]
        cw = min(150, (full - 280) / len(ys))
        y = p.table(M, y, [full - cw * len(ys)] + [cw] * len(ys), rows, header=["Rs bn"] + [_fy(x) for x in ys],
                    size=8.3, max_y=end - 500)
        note = (f"Profit and sales agree with the company's filings with PSX for {fin['checked']} figure(s)."
                if fin.get("checked") else "")
        if fin.get("group"):
            note = "Group (consolidated) figures from the annual report; PSX's own table shows the standalone company."
        per = (rp.get("report") or {}).get("period", "")
        src = ("Source: Karachi Stocks (Business Recorder) yearly statements" if khi_src else
               "Source: annual report" + (f" {per}" if per else "") + (f", page {fin['p']}" if fin.get("p") else ""))
        p.text(M, y + 6, clean(f"{src}. {note}"), 7.2, MUTED)
        y += 24
        rat = ratios(fin)
        if rat:
            def fmt(k, v):
                if v is None:
                    return "-"
                if k.startswith("Free cash"):
                    return f"{v:,.1f}"
                if k in ("Debt to equity", "Current ratio", "Interest cover"):
                    return f"{v:,.2f}x" if k != "Interest cover" else f"{v:,.1f}x"
                return f"{v * 100:.0f}%" if abs(v) >= 0.095 or k.startswith("Cash") or k.startswith("Payout") else f"{v * 100:.1f}%"
            rrows = [[k] + [fmt(k, x) for x in v[k0:]] for k, v in rat.items()]
            y = p.section(M, y + 6, full, "Ratios by year")
            y = p.table(M, y, [full - cw * len(ys)] + [cw] * len(ys), rrows, header=["Ratio"] + [_fy(x) for x in ys],
                        size=8.3, max_y=end - 330)
        g = [(lab, cagr(fin["rows"].get(k) or [], fin["years"])) for lab, k in
             (("sales", "Revenue"), ("profit", "Profit after tax"), ("equity", "Total equity"))]
        g = [f"{lab} {x * 100:+.1f}% a year" for lab, x in g if x is not None]
        if g:
            y = p.para(M, y, f"Growth {_fy(fin['years'][0])} to {_fy(fin['years'][-1])}: " + ", ".join(g) + ".",
                       full, size=8.6, bold=True, color=GREEN) + 4
        if jn := jump_note(fin):
            y = p.para(M, y, jn, full, size=8.2, color=DOWN) + 4
    ly = ry = y + 6
    # cash from operations against profit (the quality of earnings) | dividend record
    if fin and fin["rows"].get("Cash from operations"):
        ys = fin["years"][-6:]
        k0 = len(fin["years"]) - len(ys)
        pat = fin["rows"]["Profit after tax"][k0:]
        ocf = fin["rows"]["Cash from operations"][k0:]
        ly = p.section(M, ly, half, "Profit vs cash from operations, Rs bn")
        ax = p.fig.add_axes([(M + 30) / W, 1 - (ly + 190) / H, (half - 40) / W, 190 / H])
        xs = np.arange(len(ys))
        ax.bar(xs - 0.2, [v / 1e9 if v is not None else 0 for v in pat], width=0.38, color=GREEN)
        ax.bar(xs + 0.2, [v / 1e9 if v is not None else 0 for v in ocf], width=0.38, color=GOLD)
        ax.set_xticks(xs)
        ax.set_xticklabels([_fy(x) for x in ys], fontsize=7.5, color=MUTED, family=FONT)
        ax.tick_params(axis="y", labelsize=7, colors=MUTED, length=2)
        ax.axhline(0, color=RULE, lw=0.8)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(RULE)
        ly += 190 + 46
        for lab, col, xx in (("profit after tax", GREEN, M + 30), ("cash from operations", GOLD, M + 200)):
            p.rect(xx, ly - 6, 16, 3, col)
            p.text(xx + 22, ly, lab, 7.3, MUTED)
        ly += 16
    elif fin and (rat := ratios(fin)) and any(k in rat for k in ("Gross margin", "Operating margin", "Net margin")):
        ys = fin["years"][-6:]
        k0 = len(fin["years"]) - len(ys)
        ly = p.section(M, ly, half, "Margins by year, % of sales")
        ax = p.fig.add_axes([(M + 30) / W, 1 - (ly + 190) / H, (half - 40) / W, 190 / H])
        xs = np.arange(len(ys))
        leg = []
        for k, col in (("Gross margin", GOLD), ("Operating margin", GREEN), ("Net margin", INK)):
            vals = (rat.get(k) or [])[k0:]
            if vals and any(v is not None for v in vals):
                ax.plot(xs, [v * 100 if v is not None else np.nan for v in vals], color=col, lw=1.8, marker="o", ms=3)
                leg.append((k.split()[0].lower() + " margin", col))
        ax.set_xticks(xs)
        ax.set_xticklabels([_fy(x) for x in ys], fontsize=7.5, color=MUTED, family=FONT)
        ax.tick_params(axis="y", labelsize=7, colors=MUTED, length=2)
        ax.set_ylim(bottom=min(0, ax.get_ylim()[0]))
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(RULE)
        ly += 190 + 46
        for i, (lab, col) in enumerate(leg):
            xx = M + 30 + i * 170
            p.rect(xx, ly - 6, 16, 3, col)
            p.text(xx + 22, ly, lab, 7.3, MUTED)
        p.text(M, ly + 18, "Cash flow figures were not in the pages read.", 7.2, MUTED)
        ly += 34
    if divs:
        rx = M + half + GAP if ly > y + 6 else M
        wd = half if rx != M else full
        ry = p.section(rx, ry, wd, "Dividend record (as filed with PSX)")
        rows = [[str(x["year"]) + (" so far" if x.get("partial") else ""), f"{x['pct']:.0f}%", f"{x['dps']:,.2f}" if x.get("dps") is not None else "-",
                 f"{x['eps']:,.2f}" if x.get("eps") is not None else "-", _pc(x.get("payout"), 0)] for x in divs]
        ry = p.table(rx, ry, [wd * 0.24] + [wd * 0.19] * 4, rows,
                     header=["Year", "% of FV", "Rs/share", "EPS", "Payout"], size=8.2)
        fv_ = (d.get("profile") or {}).get("face_value")
        p.text(rx, ry + 4, f"Rs a share = dividend % x face value (Rs {fv_:,.0f})." if fv_ else
               "Face value not available: rupee amounts not shown.", 7.2, MUTED)
        ry += 20
    y = max(ly, ry) + 4
    from . import divrecord
    dr = divrecord.lines(d.get("divrec") or {})
    if dr and end - y > 120:
        y = p.section(M, y + 6, full, "Dividend record: skips, cuts, raises and growth")
        y, _ = p.bullets(M, y, [clean(x) for x in dr], full, size=8.2, gap=4, max_y=end - 60)
    seg = [] if (d.get("deals") or {}).get("mix", {}).get("segments") else (rp.get("segment_results") or [])
    if seg and end - y > 120:
        y = p.section(M, y + 6, full, "Segment results (annual report, Rs bn)")
        y = p.table(M, y, [full - 2 * 220, 220, 220],
                    [[clean(s_["segment"]), _rs(s_.get("revenue")) if s_.get("revenue") else "-",
                      _rs(s_.get("profit")) if s_.get("profit") else "-"] for s_ in seg],
                    header=["Segment", "Revenue", "Profit / result"], size=8.3, max_y=end)
    kl = [x for x in ((d.get("khi") or {}).get("lines") or [])
          if not x.startswith(("PSX announcements", "Business Recorder company brief", "Book value per share"))]
    if kl and end - y > 160:
        y = p.section(M, y + 6, full, "Long record and positioning (Karachi Stocks, company figures)")
        y, _ = p.bullets(M, y, [clean(x) for x in kl], full, size=8.2, gap=4, max_y=end - 60)
        br = ((d.get("khi") or {}).get("briefs") or [])[:1]
        if br:
            y = p.para(M, y + 2, clean(f"Business Recorder company brief ({br[0]['quarter']} {br[0]['year']}): {br[0]['url']}"),
                       full, size=7.4, color=MUTED, max_y=end - 30) + 2
    if not fin:
        p.para(M, min(end - 40, y + 10), "The multi-year table from the annual report is not shown: it was not found "
               "in the pages read, or its figures did not agree with the company's filings with PSX.",
               full, size=7.6, color=MUTED, max_y=end)


def _value_page(p: Page, d: dict, end: float) -> None:
    """Sector peers, P/E against its own history and the sector, and the company's ratios (scstrade snapshot)."""
    from .sources.scs_deep import FIELDS
    full = W - 2 * M
    half = (full - GAP) / 2
    y = _page_title(p, d, "Valuation and peers")
    peers = d.get("peers") or []
    if len(peers) >= 2:
        y = p.section(M, y, full, f"{d['sector']}: the company and its largest listed peers")

        def f(x, kind):
            if x is None:
                return "-"
            if kind == "r":
                return "0%" if round(x) == 0 else f"{round(x):+.0f}%"
            return {"bn": f"{x / 1e9:,.0f}", "x": f"{x:,.1f}", "%": f"{x:,.1f}%"}[kind]
        rows, cols = [], []
        for r in peers:
            nm = re.sub(r"\s*[\(\[]?\b(Consolidated|Consol|Cons)\b\.?[\)\]]?", "", clean(r["name"]), flags=re.I).strip(" -")
            rows.append([f"{nm[:34]} ({r['sym']})", f(r.get("mcap"), "bn"), f(r.get("pe"), "x"),
                         f(r.get("pb"), "x"), f(r.get("roe"), "%"), f(r.get("dy"), "%"), f(r.get("r12"), "r")])
            cols.append([GREEN] * 7 if r["self"] else [None] * 7)
        others = [r for r in peers if not r["self"]]

        def med(k):
            xs = sorted(r[k] for r in others if r.get(k) is not None)
            return xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2 if xs else None
        if len(others) >= 2:
            rows.append(["Peer median", "-", f(med("pe"), "x"), f(med("pb"), "x"), f(med("roe"), "%"),
                         f(med("dy"), "%"), f(med("r12"), "r")])
            cols.append([MUTED] * 7)
        cw = 118
        y = p.table(M, y, [full - 6 * cw] + [cw] * 6, rows,
                    header=["Company", "Mkt cap Rs bn", "P/E", "P/B", "ROE", "Div. yield", "12M return"],
                    size=8.2, colors=cols, max_y=end - 600)
        y = p.para(M, y + 4, "Peers = the largest listed companies in the same PSX sector. Figures from scstrade "
                             "company snapshots (P/E on the last full year; group figures where a company has "
                             "subsidiaries).", full, size=7.2, color=MUTED) + 4
    vh = d.get("val_hist") or {}
    ly = ry = y + 8
    vrows = []
    if vh.get("now"):
        vrows.append(["Trailing P/E now", f"{vh['now']:.1f}"])
    if vh.get("usual"):
        vrows.append(["Its own usual (5-year median)", f"{vh['usual']:.1f}"])
    if vh.get("sector"):
        vrows.append([f"Sector median now ({vh.get('sector_n', 0)} stocks)", f"{vh['sector']:.1f}"])
    if vh.get("sector_usual"):
        vrows.append(["Sector usual (median since 2018)", f"{vh['sector_usual']:.1f}"])
    if vrows:
        ly = p.section(M, ly, half, "P/E against its history and sector")
        ly = p.table(M, ly, [half * 0.7, half * 0.3], vrows, size=8.4)
        if vh.get("now") and vh.get("usual"):
            ch = vh["now"] / vh["usual"] - 1
            why = ("A P/E below its usual can mean cheap shares or profits expected to fall; check the results trend."
                   if ch < -0.1 else
                   "A P/E above its usual means the market pays more for each rupee of profit: it expects growth, or "
                   "profits fell while the price held up; check which." if ch > 0.1 else
                   "The P/E is close to its usual level.")
            ly = p.para(M, ly, f"The P/E is {abs(ch) * 100:.0f}% {'below' if ch < 0 else 'above'} its own usual level. "
                        + why, half, size=8, color=MUTED)
    snapv = next((r_["values"] for r_ in peers if r_.get("self")), None) or {}
    keys = ["eve", "ps", "beta", "gpm", "npm", "ebitdam", "roa", "roce", "cr", "qr", "dc", "pr", "cps", "cfps", "etr"]
    srows = []
    for k in keys:
        if snapv.get(k) is None:
            continue
        lab, unit = FIELDS[k]
        v = snapv[k]
        srows.append([lab, f"{v:,.2f}x" if unit == "x" else f"{v:,.1f}%" if unit == "%" else
                      f"Rs {v:,.2f}" if unit == "Rs" else f"{v:,.2f}"])
    if srows:
        rx = M + half + GAP if vrows else M
        wd = half if vrows else full
        ry = p.section(rx, ry, wd, "Company ratios (scstrade snapshot)")
        ry = p.table(rx, ry, [wd * 0.65, wd * 0.35], srows[:14], size=8.2, max_y=end - 60)
    y = max(ly, ry) + 10
    fv = (d.get("ta") or {}).get("fv") or {}
    if fv.get("right") and end - y > 120:
        from . import rightprice
        y = p.section(M, y, full, "Fair value and the right price to buy")
        p.para(M, y, ". ".join(rightprice.lines(fv["right"])[:2]) + ".", full, size=8.6, max_y=end)
    elif fv.get("fair") and end - y > 120:
        y = p.section(M, y, full, "Fair value in one line (details on the technical analysis page)")
        txt = (f"Model value Rs {fv['fair']:,.2f} if today's returns on equity last ({fv['upside']:+.0f}% vs the price)"
               + (f"; Rs {fv['fade']:,.2f} if they fade to the required return over {fv.get('fade_years', 10)} years "
                  f"({fv['fade_upside']:+.0f}%)" if fv.get("fade") is not None else "")
               + f". Required return {fv['coe'] * 100:.2f}% (10-year PIB yield + 5%). A model estimate, not a target.")
        p.para(M, y, txt, full, size=8.6, max_y=end)


def _owner_page(p: Page, d: dict, rp: dict, end: float) -> None:
    """Who owns the company, who runs it, related-party dealings, and the latest PSX announcements."""
    from .reader import is_filler
    full = W - 2 * M
    half = (full - GAP) / 2
    SP = 18
    y = _page_title(p, d, "Ownership and governance")
    sh = rp.get("shareholding") or {}
    rows = sh.get("rows") or []
    ly = ry = y
    if rows:
        ly = p.section(M, ly, half, "Shareholding pattern" + (f" ({clean(sh['date'])})" if sh.get("date") else ""))
        vals = []
        for r in rows:
            try:
                vals.append(float(re.sub(r"[^\d.]", "", r["percent"])))
            except ValueError:
                vals.append(0.0)
        trs = [[clean(r["category"]), f"{v:,.2f}%"] for r, v in zip(rows, vals)]
        ly = p.table(M, ly, [half - 110, 110], trs, size=8, align=["left", "right"], max_y=end - 500)
        # bars on the right, largest first (drawn as plain rectangles: label line, bar, value)
        order_ = sorted(zip(vals, [clean(r["category"]) for r in rows]), reverse=True)[:8]
        if order_:
            bx = M + half + GAP
            ry = p.section(bx, ry, half, "Largest holders, % of shares")
            top_v = max(v for v, _ in order_) or 1
            for v, lab in order_:
                p.text(bx, ry + 13, lab[:52] + ("..." if len(lab) > 52 else ""), 7.6, INK)
                p.rect(bx, ry + 20, max(2, (half - 80) * v / top_v), 12, GREEN)
                p.text(bx + max(2, (half - 80) * v / top_v) + 8, ry + 31, f"{v:.1f}%", 7.6, MUTED)
                ry += 44
            ry += 6
    y = max(ly, ry)
    gv = rp.get("governance") or {}
    prof = d.get("profile") or {}
    grows = []
    for k, lab in (("chairman", "Chairman"), ("ceo", "Chief executive"), ("cfo", "Chief financial officer"),
                   ("board", "Board"), ("ceo_pay", "Chief executive's pay (year)")):
        if (gv.get(k) or {}).get("text") and not is_filler(gv[k]["text"]):
            grows.append([lab, clean(gv[k]["text"])])
    if not grows:
        grows = [[r_, n_] for n_, r_ in prof.get("people", [])[:4]]
    if prof.get("auditor"):
        grows.append(["Auditor", re.sub(r"M/s\.?|Chartered Accountants.*", "", prof["auditor"]).strip(" ,")])
    if prof.get("registrar"):
        reg = clean(prof["registrar"]).split(",")[0]
        grows.append(["Share registrar", re.sub(r"\b(Limited|Ltd\.?)\s.*$", r"\1",
                                                reg).strip()])
    if grows:
        y = p.section(M, y + SP, full, "Board and management")
        y = p.table(M, y, [280, full - 280], grows, size=8.3, align=["left", "left"], bold_first=True, max_y=end - 300)
    rel = [clean(r_["text"]) for r_ in gv.get("related") or []]
    if rel and end - y > 200:
        y = p.section(M, y + SP, full, "Related-party dealings (annual report)")
        y, _ = p.bullets(M, y, rel, full, size=8.3, gap=5, max_y=end - 260)
    fil = d.get("filings") or []
    if fil and end - y > 120:
        y = p.section(M, y + SP, full, "Latest announcements on PSX")
        kinds = {"results": "Results", "board": "Board meeting", "other": "Other"}
        fil = sorted(fil, key=lambda f_: f_["date"], reverse=True)
        frows = [[datetime.strptime(f_["date"], "%Y-%m-%d").strftime("%d %b %Y"), kinds.get(f_.get("kind"), ""),
                  clean(f_["title"])[:140]] for f_ in fil]
        p.table(M, y, [130, 140, full - 270], frows, size=8, align=["left", "left", "left"], max_y=end)


def _tech_page(p: Page, d: dict, t: dict, reserve: bool = False) -> None:
    """Technical analysis and valuation: chart, setup and levels, fair value, chart read, patterns, evidence."""
    full = W - 2 * M
    half = (full - GAP) / 2
    end = BOTTOM - 190 if reserve else BOTTOM   # room for the disclosures when this is the last page
    y = _page_title(p, d, "Technical analysis and valuation")
    px_ = t.get("px") or []
    su, fv, ch, pt = t.get("setup") or {}, t.get("fv") or {}, t.get("chart") or {}, t.get("patterns") or {}
    if len(px_) > 60:
        y = p.section(M, y, full, "Price, 12 months (Rs): averages, support and resistance, volume at price")
        prof = pt.get("profile") or {}
        cw, chh, vw = full - 190, 380, 150
        ax = p.fig.add_axes([(M + 40) / W, 1 - (y + chh) / H, (cw - 40) / W, chh / H])
        c = np.array([r[2] for r in px_][-250:], dtype=float)
        xs = np.arange(len(c))
        ax.plot(xs, c, color=GREEN, lw=1.6)
        for n_, col, lw in ((50, GOLD, 1.1), (150, "#7a8a80", 0.9), (200, "#3d5a80", 1.0)):
            full_c = np.array([r[2] for r in px_], dtype=float)
            if len(full_c) >= n_:
                ma = np.convolve(full_c, np.ones(n_) / n_, mode="valid")[-len(c):]
                ax.plot(xs[len(c) - len(ma):], ma, color=col, lw=lw)
        lo, hi = c.min(), c.max()
        marks = []
        for key, lab, col in (("s1", "support", UP), ("r1", "resistance", DOWN), ("risk", "fails below", DOWN)):
            v = su.get(key)
            if v and lo * 0.85 < v < hi * 1.15:
                ax.axhline(v, color=col, lw=0.9, ls=(0, (3, 3)))
                marks.append((v, f"{lab} {v:,.2f}", col))
        for f_ in (pt.get("forming") or [])[:1]:
            v = f_["line"]
            if lo * 0.85 < v < hi * 1.15:
                ax.axhline(v, color=GOLD, lw=1.0, ls=(0, (6, 3)))
                marks.append((v, f"pattern line {v:,.2f}", GOLD))
        fb = (pt.get("fib") or {}).get("levels") or {}
        for k_ in ("50%", "61.8%"):
            v = fb.get(k_)
            if v and lo * 0.85 < v < hi * 1.15:
                ax.axhline(v, color="#9aa59e", lw=0.6, ls=":")
        ymin = min([lo] + [m_[0] for m_ in marks]) * 0.97
        ymax = max([hi] + [m_[0] for m_ in marks]) * 1.03
        ax.set_ylim(ymin, ymax)
        ax.set_xlim(0, len(c) - 1)
        ax.tick_params(labelsize=7, colors=MUTED, length=2)
        ax.set_xticks([0, len(c) - 1])
        ax.set_xticklabels([px_[-len(c)][0][:7], px_[-1][0][:7]], fontsize=7, color=MUTED)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(RULE)
        # volume at price, same price axis
        if prof.get("bins"):
            ax2 = p.fig.add_axes([(M + cw + 10) / W, 1 - (y + chh) / H, (vw - 10) / W, chh / H])
            bins, val = np.array(prof["bins"]), np.array(prof["val"])
            hgt = (bins[1] - bins[0]) * 0.9 if len(bins) > 1 else 1
            ax2.barh(bins, val, height=hgt, color=[GOLD if abs(b - prof["poc"]) < hgt else "#c9d3cb" for b in bins])
            ax2.set_ylim(ymin, ymax)
            ax2.axis("off")
            p.text(M + cw + 10, y + chh + 40, f"most traded {prof['poc']:,.2f}", 7, MUTED)
        # legend under the chart (below the date labels)
        lx = M + 40
        for lab, col in (("price", GREEN), ("50-day", GOLD), ("150-day", "#7a8a80"), ("200-day", "#3d5a80"),
                         ("Fibonacci 50 / 61.8%", "#9aa59e")):
            p.rect(lx, y + chh + 34, 16, 3, col)
            p.text(lx + 22, y + chh + 40, lab, 7, MUTED)
            lx += 40 + text_w(lab, 7)
        y += chh + 50
        mk = "   ".join(m_[1] for m_ in sorted(marks, key=lambda m_: -m_[0]))
        if mk:
            p.text(M + 40, y + 12, mk, 7.5, INK)
            y += 22
    # two columns: setup and levels | fair value
    ly = p.section(M, y + 12, half, "Setup and levels")
    if su:
        sell = su.get("side") == "sell"
        rows = [["Setup (tested signals)", su.get("label", "-").title()]]
        if sell:
            z = su.get("sell_zone")
            rows += [["Sell zone (resistance)", f"{z[0]:,.2f} to {z[1]:,.2f}" if z else "at a high"],
                     ["Support breaks below", f"{su['exit']:,.2f}" if su.get("exit") else "-"]]
        else:
            z = su.get("zone")
            rows += [["Buy zone (near support)", f"{z[0]:,.2f} to {z[1]:,.2f}" if z else "-"],
                     ["Setup fails below", f"{su['risk']:,.2f}" if su.get("risk") else "-"],
                     ["Target 1 / 2", " / ".join(f"{x:,.2f}" for x in (su.get("r1"), su.get("r2")) if x) or "at a high"],
                     ["Reward to risk", f"{su['rr']:.1f} to 1" if su.get("rr") and su["rr"] > 0 else "-"]]
        cols = [[None, GOLD if su.get("label", "").startswith("MIXED") else UP if su.get("score", 0) >= 1
                 else DOWN if su.get("score", 0) <= -1 else GOLD]] + [[None, None]] * (len(rows) - 1)
        ly = p.table(M, ly, [half * 0.55, half * 0.45], rows, size=8.4, colors=cols)
        from .levels import lines as su_lines
        ly, _ = p.bullets(M, ly, [clean(x) for x in su_lines(su)][:3], half, size=7.8, gap=4, max_y=ly + 200)
    ry = p.section(M + half + GAP, y + 12, half, "Fair value (per share)")
    if fv:
        # the methods behind the first view, listed only when there are several (one method = the same number twice)
        rows = [[k_, f"{x:,.2f}"] for k_, x in (fv.get("methods") or {}).items()] if len(fv.get("methods") or {}) > 1 else []
        rp = fv.get("right")
        if rp and rp.get("fair"):
            rows += [["Fair value", f"{rp['fair']:,.2f} ({fv['upside']:+.0f}%)" if fv.get("upside") is not None else f"{rp['fair']:,.2f}"],
                     ["Right price to buy", f"{rp['buy']:,.2f} or less"], ["Range", f"{rp['low']:,.2f} to {rp['high']:,.2f}"],
                     ["Method", rp["method"].capitalize()]]
        elif rp:
            rows.append(["Fair value", "not shown"])
        elif fv.get("fair"):
            many = len(fv.get("methods") or {}) > 1 or fv.get("fair_reported")
            rows.append(["Returns stay" + (" (median)" if len(fv.get("methods") or {}) > 1 else ""),
                         f"{fv['fair']:,.2f} ({fv['upside']:+.0f}%)"])
            if fv.get("fade") is not None:
                rows.append([f"Returns fade ({fv.get('fade_years', 10)} years)",
                             f"{fv['fade']:,.2f} ({fv['fade_upside']:+.0f}%)"])
            if many and fv["high"] > fv["low"] + 0.005:
                rows.append(["Range", f"{fv['low']:,.2f} to {fv['high']:,.2f}"])
        if fv.get("epv") and not (fv.get("fair") and abs(fv["epv"] - fv["fair"]) < 0.005):
            rows.append(["No-growth value", f"{fv['epv']:,.2f}"])
        if not rp:
            rows.append(["Required return", f"{fv['coe'] * 100:.2f}%" + (f", growth {fv['g1'] * 100:.0f}% fading to {fv['g'] * 100:.0f}%"
                                                                     if fv.get("g1") else (f", growth {fv['g'] * 100:.1f}%" if fv.get("g") is not None else ""))])
        if fv.get("nav"):
            rows.append(["Book value", f"{fv['nav']:,.2f} (price {fv.get('pb', 0):.2f}x)"])
        if fv.get("assets") and not fv.get("financial"):
            rows.append([f"Assets / liabilities, FY{str(fv.get('bs_year', ''))[2:]}", f"{fv['assets']:,.2f} / {fv['liabilities']:,.2f}"])
        ry = p.table(M + half + GAP, ry, [half * 0.5, half * 0.5], rows, size=8.2)
        from .fairvalue import lines as fv_lines
        notes = [clean(x) for x in fv_lines(fv) if "% required return over" in x][:1]
        if rp:
            from .rightprice import record as rp_record
            notes = [clean(rp_record(rp) if rp.get("fair") else f"No fair value: {rp['why']}")]
        notes += [clean(x) for x in fv_lines(fv) if "no-growth figures" in x or "one-off" in x or "latest quarter" in x][:1]
        notes += [clean(f_) for f_ in (fv.get("flags") or [])][:2]
        if not fv.get("agree", True):
            notes.append("The methods disagree: treat the range, not the point.")
        if notes:
            ry, _ = p.bullets(M + half + GAP, ry, notes, half, size=7.8, gap=4, max_y=ry + 220)
    y = max(ly, ry) + 6
    from .analogs import lines as an_lines
    an = [clean(x) for x in an_lines(t.get("analog") or {}, t.get("breadth"))]
    from .ta import TESTED as TT, lines as ch_lines
    from .patterns import lines as pt_lines
    rd = [clean(x) for x in ch_lines(ch)]
    pl = [clean(x) for x in pt_lines(pt)]

    def block(y, title, items, max_y):
        """A section heading only when at least its first line fits under it (EFERT 20 Nov 2026: a long
        setup column left the 'Similar past cases' heading drawn with nothing below it)."""
        if not items or y + 36 + len(wrap(items[0], full - 20, 8.2)) * px(8.2) * 1.42 > max_y:
            return y
        y = p.section(M, y, full, title)
        return p.bullets(M, y, items, full, size=8.2, gap=4, max_y=max_y)[0] + 4

    # the similar-cases line is the decision support: it gets room before the descriptive chart lines
    y = block(y, "Similar past cases, market and position size", an,
              end - 135 - (90 if rd else 0) - (60 if pl else 0))
    y = block(y, "Chart read", rd, end - 135 - (60 if pl else 0))
    y = block(y, "Patterns and price mathematics", pl, end - 135)
    ev = ("What PSX data 2012-2026 says (against similar stocks, after costs): chart patterns alone had no reliable edge; "
          "good results with a strong chart (stage 2 or top-30% relative strength) beat similar stocks by 6.5-8.1% over "
          "3 months, with a weak chart by about 0%; stage 4 downtrends, Wyckoff springs, head and shoulders tops and "
          "bullish RSI divergences were followed by underperformance. No price level acts as a magnet: moving averages, "
          "round numbers and the volume peak were reached no more often than a level as far the other way. "
          "Zones and targets are chart levels (not tested); "
          "the fair value is a model estimate. Information only, not investment advice.")
    p.para(M, max(y + 8, end - 135), ev, full, size=7.2, color=MUTED, lead=1.35, max_y=end)


def _disclosures(p: Page, rp: dict, y: float, khi: bool = False) -> None:
    src = ("Sources: company filings with PSX" + (f"; annual report {rp['report']['period']}" if rp.get("report") else "")
           + "; prices from the Pakistan Stock Exchange; peer figures and company ratios from scstrade.com"
           + ("; long-run statements, dividend history and positioning from Karachi Stocks (Business Recorder)." if khi else "."))
    text = DISCLOSURE if rp else (DISCLOSURE.replace(", its latest annual report and exchange price data", " and exchange price data")
                                  .replace("; statements about the business, plans and risks are the company's own, taken "
                                           "from its annual report", ""))
    body = text + " " + src
    need = 34 + len(wrap(body, W - 2 * M, 7.2)) * px(7.2) * 1.4 + 10
    y = max(y, BOTTOM - need)
    p.rule(M, y, W - M, color=GREEN, lw=1)
    p.text(M, y + 24, "DISCLOSURES", 8, GREEN, bold=True)
    p.para(M, y + 34, body, W - 2 * M, size=7.2, color=MUTED, lead=1.4)


def _finish(pages: list[Page], title: str) -> tuple[list[bytes], bytes]:
    pngs = [pg.png() for pg in pages]
    buf = io.BytesIO()
    meta = {"Title": title, "Author": "PAKISTAN INVESTORS", "Creator": "PAKISTAN INVESTORS", "Producer": "PAKISTAN INVESTORS"}
    with PdfPages(buf, metadata=meta) as pdf:
        for pg in pages:
            pdf.savefig(pg.fig, facecolor="white")
    for pg in pages:
        plt.close(pg.fig)
    return pngs, buf.getvalue()
