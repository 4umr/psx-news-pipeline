"""Dividend Watch (PUBLIC, main channel, once a week after Wednesday's close; Umer, 28 Dec 2026: "build dividend watch for community").

What members get: (1) the highest cash dividends among well traded shares, split into those that pass all four safety checks and
those that do not, with the reason; (2) dividends announced since the last post against the same quarter a year ago (raised,
cut, skipped); (3) ex-dates of the next two weeks. It replaced the Sunday payouts card.

THE FOUR CHECKS (yes / no, all from published figures):
  every   paid a cash dividend in each of the last five financial years (a miss needs two sources, divrecord.fill)
  cover   pays out 80% of its last four quarters' profit or less
  profit  last quarter's profit a share not below the same quarter a year ago (result at most 150 days old)
  kept    the last 12 months' dividend is not lower than the 12 months before

TESTED (research/dividend_watch/live_way.py, worked out the same way; shares trading Rs 5m+ a day that paid in both of the last
two years, every quarter end since 2013, next 12 months' dividend a share against the last 12): all four passed -> at least 80%
as much was paid again in 82% of 323 cases (72 shares; 70% before 2020, 86% since), nothing at all in 5%; two or fewer -> 56% of
420, nothing in 17%; yield of 15% or more -> 55% of 173. Only companies still listed today. The checks say how likely the
dividend is to come again, not where the price goes. Never quote a share price result from this test.

Dividends = PSX reference-price adjustments matched to an announced dividend and a face value (engines.div_table), so every
rupee figure has two sources. Wording is fixed text: no buy or sell words. State: state/dividend_watch.json (swing cache)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd

from .common import ROOT, log
from .valuewatch import NOTE

PATH = ROOT / "state" / "dividend_watch.json"
MIN_VALUE, MIN_YIELD, COVER = 5e6, 0.07, 0.80
TAX, TAX_POWER = 0.15, 0.075       # tax filers; dividends of independent power producers (FBR rate card 2027)
T = {"pass": 82, "n": 323, "weak": 56, "top": 55}
CHECKS = ("every", "cover", "profit", "kept")
# Large known risks the four checks cannot see, read in the company's own annual report. (text, shown until)
KNOWN = {"INDU": ("its 2026 annual report lists possible customs claims of about Rs 73 billion, with nothing set aside for them", "2027-09-30")}


def payout(sym: str, dps12: float, res: pd.DataFrame, shares: list, sess) -> float | None:
    """Dividend of 12 months / profit of the last four announced quarters, on today's share count. None = not known."""
    s = pd.Timestamp(sess)
    q = res[(res["sym"] == sym) & res["eps_q"].notna()].assign(_d=lambda x: pd.to_datetime(x["date"]))
    q = q[q["_d"] <= s].sort_values("_d").tail(4)
    if len(q) < 4 or (s - q["_d"].iloc[0]).days >= 480:
        return None
    ttm = 0.0
    for e, d in zip(q["eps_q"], q["_d"]):
        f = 1.0
        for day, v in shares or []:
            if pd.Timestamp(day) > d:
                f *= v
        ttm += float(e) * f
    return dps12 / ttm if ttm > 0 else 9.0


def checks(sym: str, x, res: pd.DataFrame, prof: dict, sess) -> dict:
    """{check: True / False / None (not known)} + payout and profit change."""
    from . import divrecord
    rows = res[(res["sym"] == sym) & (pd.to_datetime(res["date"]) <= pd.Timestamp(sess))]
    ys = [y for y in divrecord.years(rows) if y["final"]][-5:]
    ys, sure = divrecord.fill(ys, sym)      # "skipped" only when both sources show no cash that year
    whole = sure and len(ys) == 5 and ys[-1]["yy"] - ys[0]["yy"] == 4
    p = payout(sym, float(x["dps12"]), res, x.get("shares") or [], sess)
    yoy = (prof.get(sym) or {}).get("yoy")
    return {"every": all(y["cash"] > 0 for y in ys) if whole else None, "cover": None if p is None else p <= COVER,
            "profit": None if yoy is None else yoy >= 0, "kept": float(x["dps12"]) >= 0.98 * float(x["prev"]), "_pay": p, "_yoy": yoy}


def weak_points(c: dict, dps12: float, prev: float) -> list[str]:
    """Why a check fails, in plain words."""
    out = []
    if c["cover"] is False:
        out.append("made a loss over four quarters" if c["_pay"] >= 9 else f"pays out {c['_pay'] * 100:.0f}% of its profit")
    if c["profit"] is False:
        out.append("last quarter was a loss" if c["_yoy"] <= -1 else f"last quarter's profit down {-c['_yoy'] * 100:.0f}%")
    if c["kept"] is False:
        out.append(f"dividend down {(1 - dps12 / prev) * 100:.0f}% in a year")
    if c["every"] is False:
        out.append("skipped a dividend in the last 5 years")
    names = {"every": "5-year record", "cover": "profit cover", "profit": "latest quarter"}
    miss = [names[k] for k in names if c[k] is None]
    return out + ([f"{' and '.join(miss)} could not be checked"] if miss else [])


def scan(inc: pd.DataFrame, res: pd.DataFrame, liq: dict, sess) -> list[dict]:
    """Every well traded share that paid in both years and yields 7%+, highest yield first."""
    from .swingcall import profit
    prof, out = profit(res, sess), []
    for s in inc.index:
        x = inc.loc[s]
        if not bool(x["cons"]) or float(x["y"]) < MIN_YIELD or (liq.get(s) or 0) < MIN_VALUE:
            continue
        c = checks(s, x, res, prof, sess)
        out.append({"sym": s, "price": float(x["close"]), "dps": float(x["dps12"]), "prev": float(x["prev"]), "y": float(x["y"]), "net": float(x["y"]) * (1 - (TAX_POWER if "POWER" in str(x.get("sector") or "").upper() else TAX)),
                    "c": c, "score": sum(c[k] is True for k in CHECKS), "why": weak_points(c, float(x["dps12"]), float(x["prev"]))})
    return sorted(out, key=lambda r: -r["y"])


def announced(res: pd.DataFrame, since: str, sess, faces: dict, liq: dict) -> list[dict]:
    """Results after `since`: the cash dividend against the same quarter a year ago. Same % of face value = same payout."""
    r = res.assign(_d=pd.to_datetime(res["date"]).dt.strftime("%Y-%m-%d"), div=pd.to_numeric(res["div"], errors="coerce").fillna(0.0))
    out = []
    for x in r[(r["_d"] > since) & (r["_d"] <= str(pd.Timestamp(sess).date()))].sort_values("_d").itertuples():
        if (liq.get(x.sym) or 0) < MIN_VALUE or pd.isna(x.yy) or not x.kind:
            continue
        ly = r[(r["sym"] == x.sym) & (r["kind"] == x.kind) & (r["yy"] == x.yy - 1)]
        if not len(ly):
            continue
        a, b = float(x.div), float(ly["div"].iloc[-1])
        if a == 0 and b == 0:
            continue
        what = "resumed" if b == 0 else "skipped" if a == 0 else "raised" if a > b * 1.02 else "cut" if a < b * 0.98 else "same"
        out.append({"sym": x.sym, "label": str(x.label), "what": what, "now": a, "ly": b, "face": faces.get(x.sym)})
    order = {"raised": 0, "resumed": 1, "cut": 2, "skipped": 3, "same": 4}
    return sorted(out, key=lambda o: order[o["what"]])


def _amount(pct: float, face) -> str:
    return f"Rs {pct * face / 100:,.2f} a share" if face else f"{pct:g}% of face value"


def said(o: dict) -> str:
    a, b = _amount(o["now"], o["face"]), _amount(o["ly"], o["face"])
    return {"raised": f"{o['sym']} raised its dividend: {a} against {b} a year ago", "cut": f"{o['sym']} cut its dividend: {a} against {b} a year ago",
            "resumed": f"{o['sym']} pays again: {a}, nothing a year ago", "skipped": f"{o['sym']} paid nothing this quarter, {b} a year ago",
            "same": f"{o['sym']} kept its dividend at {a}"}[o["what"]]


def exdates(closures: list[dict], sess, faces: dict, px: dict, liq: dict, days: int = 14) -> list[dict]:
    """Cash dividends going ex in the next two weeks (well traded shares), with the last session to own the share."""
    from .earnings import _pct
    from .marketcal import holiday
    a, out = pd.Timestamp(sess), []
    for b in closures:
        s, d, pct = (b.get("company_code") or "").strip(), b.get("date"), _pct((b.get("bm_dividend") or "").strip())
        if not d or not pct or not (a < pd.Timestamp(d) <= a + pd.Timedelta(days=days)) or (liq.get(s) or 0) < MIN_VALUE:
            continue
        last = pd.Timestamp(d).date() - timedelta(days=1)
        while last.weekday() > 4 or holiday(last):
            last -= timedelta(days=1)
        face = faces.get(s)
        rs = pct * face / 100 if face else None
        out.append({"sym": s, "ex": pd.Timestamp(d).date(), "last": last, "amount": _amount(pct, face), "y": rs / px[s] if rs and px.get(s) else None})
    return sorted(out, key=lambda o: (o["ex"], o["sym"]))


def _d(x: date) -> str:
    return f"{x:%a} {x.day} {x:%b}"


def _p(x: float) -> str:
    return f"{x * 100:.1f}%"


def ex_line(o: dict) -> str:
    return f"{o['sym']}: {o['amount']}" + (f" ({_p(o['y'])} of the price)" if o["y"] else "") + f". Own it by the close of {_d(o['last'])}; ex-date {_d(o['ex'])}"


def build(items: list[dict], news: list[dict], ex: list[dict], sess, tbill: float | None = None) -> dict:
    """Everything the card and the text say."""
    ok = [x for x in items if x["score"] == 4]
    weak = [x for x in items if x["score"] < 4]
    n = len(ok)
    t = f"{n} of {len(items)} high-dividend shares {'passes' if n == 1 else 'pass'} all our safety checks" if n else f"None of {len(items)} high-dividend shares passes all our safety checks"
    known = [f"{x['sym']}: {KNOWN[x['sym']][0]}." for x in ok[:8] if x["sym"] in KNOWN and str(pd.Timestamp(sess).date()) <= KNOWN[x["sym"]][1]]
    main = [n for n in news if n["what"] != "same"]
    same = [n["sym"] for n in news if n["what"] == "same"]
    said_ = [said(n) for n in main[:6]] + ([f"Same as a year ago: {', '.join(same[:8])}"] if same else [])
    return {"title": t, "day": str(pd.Timestamp(sess).date()), "ok": ok[:8], "weak": weak[:4], "known": known, "news": said_, "ex": [ex_line(o) for o in ex[:8]], "tbill": tbill,
            "checks": ("The checks: paid in each of the last 5 years, pays out 80% of profit or less, last quarter's profit not below a year ago, "
                       "dividend not lower than the year before."),
            "how": (f"Since 2013, shares that passed all four paid at least 80% as much again over the next year in {T['pass']}% of cases ({T['n']}). With two checks "
                    f"or fewer it was {T['weak']}%, and for yields of 15% or more {T['top']}%. This is about the dividend, not the share price.")}


def card(cfg: dict, b: dict) -> bytes:
    from .notecard import Note
    n = Note(cfg, "Dividend Watch", _d(date.fromisoformat(b["day"])) + b["day"][:4].rjust(5))
    n.h1(b["title"])
    n.para("High-dividend = paid 7% or more of today's price over the last 12 months. " + b["checks"], 24)
    if b["ok"]:
        n.exhibit("Passes all four checks, highest dividend first")
        n.table(["Stock", "Price (Rs)", "Paid in 12 months", "Yield", "After tax"],
                [(x["sym"], f"{x['price']:,.2f}", f"Rs {x['dps']:,.2f}", _p(x["y"]), (_p(x["net"]), 1)) for x in b["ok"]], [22, 20, 26, 15, 17], "lrrrr")
        for x in b["known"]:
            n.para(x, 23)
    if b["weak"]:
        n.exhibit("Pays a lot, but fails a check")
        n.table(["Stock", "Yield", "Checks", "Why to be careful"],
                [(x["sym"], _p(x["y"]), f"{x['score']} of 4", "; ".join(x["why"][:2])) for x in b["weak"]], [14, 11, 13, 62], "lrll", two_line=3)
    n.points("What the checks are worth", [b["how"]] + ([f"A 12-month T-bill pays about {_p(b['tbill'] * (1 - TAX))} after tax, with no price risk."] if b["tbill"] else []))
    # a long section is shortened on the card (the page has a fixed length); the text carries everything
    if b["ex"]:
        n.points("Ex-dates in the next two weeks", b["ex"][:4])
    if b["news"]:
        n.points("Announced since the last post", b["news"][:3])
    n.source(f"PSX prices, company announcements, Karachi Stocks. After tax is for tax filers (15%, power producers 7.5%). {NOTE}")
    return n.png("", True)


def text(b: dict) -> str:
    """WhatsApp-ready."""
    from .common import esc
    L = [f"<b>Dividend Watch: {b['title']}</b>", ""]
    if b["ok"]:
        L.append("<b>Passes all four checks</b>")
        L += [f"<b>{x['sym']}</b> at Rs {x['price']:,.2f}: paid Rs {x['dps']:,.2f} in 12 months, {_p(x['y'])} ({_p(x['net'])} after tax)" for x in b["ok"]]
    L += b["known"]
    if b["weak"]:
        L += ["", "<b>Pays a lot, but be careful</b>"] + [f"<b>{x['sym']}</b> {_p(x['y'])}: {'; '.join(x['why'][:2])}" for x in b["weak"]]
    if b["news"]:
        L += ["", "<b>Announced since the last post</b>"] + b["news"]
    L += ["", "<b>Ex-dates in the next two weeks</b>"] + (b["ex"] or ["None among well traded shares."])
    if b["ex"]:
        L.append("On the ex-date the price usually falls by about the dividend.")
    if b["tbill"]:
        L += ["", f"For comparison, a 12-month T-bill pays about {_p(b['tbill'] * (1 - TAX))} after tax, with no price risk."]
    L += ["", b["checks"] + " " + b["how"], "", "After tax is for tax filers. " + NOTE]
    return "\n".join(x if x.startswith("<b>") else esc(x) for x in L)


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def due(st: dict, sess) -> bool:
    """Wednesday's session; the next one when Wednesday was a holiday."""
    d = pd.Timestamp(sess).date()
    if not st.get("last"):
        return d.weekday() in (2, 3, 4)
    gap = (d - date.fromisoformat(st["last"])).days
    return gap >= 8 or (gap >= 1 and d.weekday() == 2)


def _tbill() -> float | None:
    """12-month T-bill cut-off yield from the State Bank page; None when it cannot be read or looks wrong."""
    try:
        from .sources import sbp
        v = ((sbp.fetch()[0].get("mtb") or {}).get("yields") or {}).get("12-M")
        v = float(v) / 100 if v else None
        return v if v and 0.03 < v < 0.35 else None
    except Exception:  # noqa: BLE001
        log.warning("dividend watch: T-bill yield not read")
        return None


def run(cfg: dict, df: pd.DataFrame, sess, sender, force: bool = False, preview: bool = False) -> bool:
    """End of swing.scan (every trading day; posts once a week). preview = to the owner's bot chat, nothing saved."""
    if not (cfg.get("dividend_watch") or {}).get("enabled", True):
        return False
    st = load()
    if not preview and not force and not due(st, sess):
        return False
    from . import engines, prices
    from .sources import scs
    from .style import to_whatsapp
    L = engines.LAST
    if L.get("sess") is not None and pd.Timestamp(L["sess"]) == pd.Timestamp(sess) and L.get("res") is not None:
        inc, res = L["inc"], L["res"]
    else:
        from . import earnings
        from .core20 import _sectors
        res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
        inc = engines.div_table(df, res, sess, _sectors())
    if inc is None or len(inc) < 150 or res is None or len(res) < 5000:
        log.warning("dividend watch: dividend table or results incomplete, no post")
        return False
    t = df[pd.to_datetime(df["date"]) > pd.Timestamp(sess) - pd.Timedelta(days=45)]
    liq = (t["c"] * t["v"]).groupby(t["sym"]).median().to_dict()
    try:
        faces = {k: v.get("face_value") for k, v in json.loads(prices.META_PATH.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        faces = {}
    items = scan(inc, res, liq, sess)
    if len(items) < 5:      # there are always more in a normal market: missing data, not a finding
        log.warning("dividend watch: only %d payers found, no post", len(items))
        return False
    since = st.get("last") or str((pd.Timestamp(sess) - pd.Timedelta(days=7)).date())
    b = build(items, announced(res, since, sess, faces, liq), exdates(scs.book_closures(), sess, faces, inc["close"].to_dict(), liq), sess, _tbill())
    log.info("dividend watch: %d payers of 7%%+, %d pass all checks, %d announcements, %d ex-dates", len(items), sum(x["score"] == 4 for x in items), len(b["news"]), len(b["ex"]))
    png, txt = card(cfg, b), text(b)
    fits = len(txt) <= 1000
    head = f"<b>Dividend Watch: {b['title']}</b>"
    if preview:
        sender.send_admin_photo(png, "[Preview, not posted] " + head, name="dividend_watch")
        sender.send_admin(txt)
        return True
    sent = bool(sender.send_photo(png, txt if fits else head, name="dividend_watch"))
    if not sent:
        return False        # nothing saved: tried again after the next session
    if not fits:
        sender.send(txt)
    if sender.admin and (cfg.get("brand") or {}).get("whatsapp_copy", "important") != "off":
        sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(txt, cfg))
    log.info("dividend watch: posted to the channel")
    if not getattr(sender, "dry", False):
        # every list is kept, so that in a year the live record can be compared with the test
        st.setdefault("lists", []).append({"d": b["day"], "rows": [[x["sym"], x["score"], round(x["dps"], 2), round(x["price"], 2)] for x in items]})
        st["last"], st["lists"] = b["day"], st["lists"][-120:]
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(st), encoding="utf-8")
    return True
