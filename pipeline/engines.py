"""Two-engine portfolio: daily calls, tracked until they close (private, bot chat).

The KSE-100 design that tested best when every model ran on one yardstick (research/dividend_swing/study11-13,
docs/two-engine.md, 14 Dec 2026). Half the money in each engine, back to 50/50 at every month end. Decisions are
made on the LAST session of a month, after the close, and traded at the NEXT session's open, exactly as tested.
Between month ends the calls are re-stated every evening with how each has done since it was made, what would
sell it and when that is checked.

INCOME engine (the teacher's dividend rules, study17, 15 Dec 2026):
  buy   KSE-100 member, cash dividend paid in each of the last two years, trailing 12-month dividend yield 10%+
        on today's price = 10x the dividend (power plants / chemicals only when the dividend was raised)
  sell  at a month-end close: at last year's peak (within 2% of the 250-session high) when the dividend was NOT
        raised, or yield 8% or less (price at or above 12.5x the dividend = the 'anchor'), or the dividend stopped
        (nothing in one of the two years), or it left the KSE-100
        Tested 2012-26 with yield weights: 32.2%/yr vs 30.6% for the old 200-day rule (2012-18 +0.6, 2019-26 +2.7),
        worst fall -28% vs -21%. The teacher's ex-date swing is NOT used (it lost money, study16).
  size  by dividend yield (higher yield, bigger share; study14), at most 20% of the engine per stock; the rest earns
        T-bill interest
GROWTH engine (the live prediction model, its 8 inputs ranked among KSE-100 members):
  buy   the 10 highest scores
  sell  at a month end when it is no longer in the top 20
  size  equal; 10% of the engine each (5% when more than 10 are kept)

SAFETY RULES (26 Dec 2026, research/why_calls_fail/three_rules.py; first used at the 31 Dec 2026 decision):
  1 at most 10% of the whole money in one stock, both engines together (what is cut waits in T-bills)
  2 new buys only in stocks trading Rs 5m+ a day (median of the last 45 days)
  3 new income buys only when the last quarter's profit is not below a year ago (result at most 150 days old)
  2 and 3 are checks at the purchase: a stock already held is not sold because of them. Together 26.3% a year vs 25.2%
  without them, worst fall -26.4% vs -28.6% (2015-26; the gain is not statistically certain, t 0.6: they are for safety).

Dividends: a cash ex-date is seen in PSX's reference price (close - change) and matched to a cash dividend announced
in the 75 days before (no bonus in that announcement) and to a face value; bonus / split ex-dates snap to the
announced bonus or a split ratio and scale earlier dividends to today's share count (same code idea as the study).

State: state/engines.json (swing cache + encrypted swing-data backup). The open calls go out with the encrypted
calls file (callwatch.build), so the news loop can remind the owner of buys and sells and of positions he holds.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .common import ROOT, esc, log

PATH = ROOT / "state" / "engines.json"
COST = 0.0025            # a side, as tested
CAP = 0.20
STOCK_CAP = 0.10       # of the whole money in one stock, both engines together (config two_engine.stock_cap)
MIN_ADTV = 5e6         # Rs a day, new buys only (config two_engine.min_adtv)
RULES = "2026-12-15"   # date of the current income rules; change it when they change -> income re-decides once
TRIM_BAND = 0.05   # top-ups / trims only when a holding is 5% of the whole portfolio off its target (config two_engine.trim_band)
Y_BUY, Y_SELL = 0.10, 0.08
TRAP = {"POWER GENERATION & DISTRIBUTION", "CHEMICAL"}
FACES = (1, 2, 2.5, 3, 5, 10, 25, 50, 100)
BONUS_PCT = (5, 7.5, 10, 12.5, 15, 17.5, 20, 25, 30, 33.33, 35, 40, 50, 60, 75, 100, 150, 200)
SPLITS = (2, 2.5, 3, 4, 5, 10)
TOP_N, KEEP_N = 10, 20
ENG = {"inc": "Income", "gro": "Growth"}
LAST: dict = {}
TESTED = ("Tested Feb 2015 - Nov 2026 inside the KSE-100, bought at the next open, 0.5% cost a side: 26.3% a year, worst fall "
          "-26% (KSE-100 stocks by size 16.3%, worst -46%). 2015-20 gave 13.3% a year, 2021-26 40.8%: expect less than the average.")
CALLS_TESTED = {"inc": "income calls 2012-26: 71% made money, median hold 4 months (1 in 4 held over 13)",
                "gro": "growth calls 2015-26: 54% made money, median hold 2 months; the gain comes from the winners"}
LIMITS = ("Back-test on stocks listed today (flatters it); 2015, 2017, 2021 and 2022 were weak. A paper record, "
          "judge it over years, not weeks.")


# ---------------------------------------------------------------- state
def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
    except (OSError, ValueError):
        return {}


def save(st: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")


# ---------------------------------------------------------------- data
def members(st: dict) -> list[str]:
    """KSE-100 members from PSX's index page; the last good list is kept (45 days) when PSX does not answer."""
    try:
        from .sources import psx
        rows = psx.index_table("KSE100")
    except Exception:  # noqa: BLE001
        rows = []
    syms = sorted({r["sym"] for r in rows if r.get("sym")})
    if len(syms) >= 90:
        st["members"] = {"d": f"{pd.Timestamp.now():%Y-%m-%d}", "list": syms}
        return syms
    old = st.get("members") or {}
    if old.get("list") and (pd.Timestamp.now() - pd.Timestamp(old["d"])).days <= 45:
        log.warning("engines: PSX index page did not answer, using the list of %s", old["d"])
        return old["list"]
    return []


def kse_series(days: int = 1200) -> tuple[pd.Series, pd.Series]:
    """KSE-100 (close, open) by date from scstrade's index history."""
    from .sources import scs
    rows = scs.index_history(days)
    c = pd.Series({pd.Timestamp(r["date"].strftime("%Y-%m-%d")): r["kse_index_close"] for r in rows}).sort_index()
    o = pd.Series({pd.Timestamp(r["date"].strftime("%Y-%m-%d")): r.get("kse_index_open") or r["kse_index_close"]
                   for r in rows}).sort_index()
    return c[~c.index.duplicated(keep="last")], o[~o.index.duplicated(keep="last")]


def _share_factor(s: str, ex: pd.Timestamp, gap: float, bon_by: dict) -> float | None:
    b = bon_by.get(s)
    if b is not None:
        for bp in b[(b["date"] >= ex - pd.Timedelta(days=120)) & (b["date"] <= ex)]["bonus"]:
            f = 100 / (100 + bp)
            if abs(gap / f - 1) < 0.03:
                return f
    for sp in SPLITS:
        if abs(gap * sp - 1) < 0.03:
            return 1 / sp
    if gap <= 0.92:
        for bp in BONUS_PCT:
            f = 100 / (100 + bp)
            if abs(gap / f - 1) < 0.015:
                return f
    return None


def _bonus_near(b: pd.DataFrame | None, ex: pd.Timestamp) -> bool:
    """A bonus issue announced before this share event: more shares, but the same face value."""
    return b is not None and bool(((b["date"] >= ex - pd.Timedelta(days=120)) & (b["date"] <= ex)).any())


def div_table(df: pd.DataFrame, res: pd.DataFrame, asof=None, sectors: dict | None = None) -> pd.DataFrame:
    """Per stock as of `asof`: dps12 (cash dividends of the last 365 days, today's share count), prev (the 365 days
    before), y, cons, raised, v2, close, 200-day average (bonus-adjusted closes), above200, anchor (dps12 / 8%),
    last dividend date and amount."""
    asof = pd.Timestamp(asof or df["date"].max())
    d = df[df["date"] <= asof].sort_values(["sym", "date"])
    r = res.copy()
    r["date"] = pd.to_datetime(r["date"])
    div_by = {s: g.sort_values("date") for s, g in r[r["div"].fillna(0) > 0].groupby("sym")}
    bon_by = {s: g for s, g in r[r["bonus"].fillna(0) > 0].groupby("sym")}
    sectors = sectors or {}
    out = []
    for s, g in d.groupby("sym", sort=False):
        if len(g) < 150 or g["date"].iloc[-1] != asof:
            continue
        c = g["c"].to_numpy(float)
        dates = pd.to_datetime(g["date"]).to_numpy()
        exf = g["exf"].to_numpy(float) if "exf" in g else np.ones(len(g))
        fe = np.ones(len(g))
        divs: list[tuple[pd.Timestamp, float, int]] = []
        last_face: tuple[int, float] | None = None
        for i in np.where((exf < 0.997) & (exf > 0.02))[0]:
            if i == 0:
                continue
            ex, gap, p0 = pd.Timestamp(dates[i]), float(exf[i]), float(c[i - 1])
            dps = p0 * (1 - gap)
            dv = div_by.get(s)
            matched = False
            if dv is not None:
                w = dv[(dv["date"] < ex) & (dv["date"] >= ex - pd.Timedelta(days=75))]
                if len(w):
                    last = w.iloc[-1]
                    if not (last["bonus"] or 0) > 0 and last["div"] > 0:
                        face = dps / (last["div"] / 100)
                        if dps > 0 and min(abs(face / f - 1) for f in FACES) < 0.04:
                            # first dividend after a share split: the source can still take off the old, larger amount
                            # (BAFL 5 May 2026: 3.00 shown, 1.50 paid); the face value must have shrunk with the split
                            k = next((k for k in range(i - 1, -1, -1) if fe[k] != 1), None)
                            if (k is not None and fe[k] <= 0.51 and last_face and last_face[0] < k
                                    and not _bonus_near(bon_by.get(s), pd.Timestamp(dates[k]))
                                    and abs(face / last_face[1] - 1) < 0.04):
                                dps, face = dps * fe[k], face * fe[k]
                            last_face = (i, face)
                            divs.append((ex, dps, i))
                            matched = True
            if matched or not (0.05 < gap < 0.97):
                continue
            f = _share_factor(s, ex, gap, bon_by)
            if f is not None:
                fe[i] = f
        F = np.cumprod(fe[::-1])[::-1] / fe          # bonus / split factors strictly after each row
        adj = c * F
        d12 = sum(v * F[i] for t, v, i in divs if asof - pd.Timedelta(days=365) < t <= asof)
        d24 = sum(v * F[i] for t, v, i in divs if asof - pd.Timedelta(days=730) < t <= asof - pd.Timedelta(days=365))
        m200 = float(np.mean(adj[-200:])) if len(adj) >= 150 else float("nan")
        r20 = float(adj[-1] / adj[-21] - 1) if len(adj) > 21 and adj[-21] > 0 else float("nan")
        hi250 = float(np.max(adj[-250:])) if len(adj) >= 200 else float("nan")
        covered = (asof - pd.Timestamp(dates[0])).days >= 700
        sec = sectors.get(s, "")
        y = d12 / c[-1] if c[-1] > 0 else 0.0
        cons = bool(d12 > 0 and d24 > 0 and covered)
        raised = bool(d12 > 1.02 * d24)
        out.append({"sym": s, "close": float(c[-1]), "dps12": round(d12, 4), "prev": round(d24, 4), "y": y,
                    "cyc": _cycle_stats(g, c, F, divs, asof),
                    "shares": [(f"{pd.Timestamp(dates[i]):%Y-%m-%d}", float(fe[i])) for i in np.where(fe != 1)[0]],
                    "cons": cons, "raised": raised, "covered": covered, "sector": sec,
                    "v2": bool(cons and y >= Y_BUY and (sec not in TRAP or raised)),
                    "m200": m200, "r20": r20, "above200": bool(m200 == m200 and adj[-1] > m200),
                    "hi250": hi250, "at_peak": bool(hi250 == hi250 and adj[-1] >= 0.98 * hi250),
                    "anchor": d12 / Y_SELL if d12 > 0 else float("nan"),
                    "last_div": (f"{divs[-1][0]:%Y-%m-%d}", round(divs[-1][1] * F[divs[-1][2]], 2)) if divs else None})
    return pd.DataFrame(out).set_index("sym") if out else pd.DataFrame()


def _cycle_stats(g: pd.DataFrame, c: np.ndarray, F: np.ndarray, divs: list, asof) -> dict | None:
    """The teacher's dividend cycle for one stock (study18): after each cash ex-date, did the price (split / bonus
    adjusted, NOT dividend adjusted) climb back to the close before the ex-date, and how many sessions it took."""
    if not divs:
        return None
    hh = g["h"].to_numpy(float) if "h" in g else c
    hh = np.where(np.isfinite(hh) & (hh > 0), hh, c) * F
    n_ = len(c)
    ev = []
    for t, v, i in divs:
        if i < 1 or asof - t > pd.Timedelta(days=1830):
            continue
        pre, dps = float(c[i - 1] * F[i - 1]), float(v * F[i])
        days = next((int(k - i) for k in range(i + 1, min(n_, i + 250)) if hh[k] >= pre), None)
        ev.append({"d": f"{t:%Y-%m-%d}", "dps": round(dps, 4), "pre": round(pre, 4), "i": int(i), "days": days})
    if not ev:
        return None
    done = [e for e in ev if e["days"] is not None or n_ - 1 - e["i"] >= 249]
    back = [e for e in done if e["days"] is not None]
    gaps = [b["i"] - a["i"] for a, b in zip(ev, ev[1:])]
    last = ev[-1]
    return {"n": len(done), "back": (len(back) / len(done)) if done else None,
            "med": float(np.median([e["days"] for e in back])) if back else None,
            "gap": float(np.median(gaps)) if gaps else None, "last": {k: last[k] for k in ("d", "dps", "pre", "days")},
            "since": int(n_ - 1 - last["i"]), "hi_since": float(np.max(hh[last["i"]:])) if last["i"] < n_ else None}


def growth_table(df: pd.DataFrame, res: pd.DataFrame, sess, mem: list[str]) -> pd.DataFrame:
    """The live prediction model's 8 inputs ranked among KSE-100 members (as in the study), weights from
    predict_model.json; rank 1 = highest score; decile 1 = lowest tenth."""
    from . import predict
    uni, raw = predict.table(df, res, sess)
    LAST["uni"] = uni   # the 150 most traded stocks, for the agreement score of stocks outside the KSE-100
    m = raw.loc[raw.index.intersection(mem)].copy()
    m = m[m["liq"] >= 1e6]
    if len(m) < 30:
        return pd.DataFrame()
    rk = m[predict.FEATS].rank(pct=True).fillna(0.5)
    m["score"] = (rk[predict.FEATS].to_numpy() - 0.5) @ np.array(predict.model()["weights"])
    m["rank"] = m["score"].rank(ascending=False, method="first").astype(int)
    m["decile"] = (pd.qcut(m["score"].rank(method="first"), 10, labels=False) + 1).astype(int)
    m.attrs["n"] = len(m)
    return m.sort_values("rank")


# ---------------------------------------------------------------- decisions
def weights(names: list[str], ys: dict | None = None) -> dict[str, float]:
    """Equal weights, max 20% a stock. With `ys` (Income engine, study14): by dividend yield instead, investing the
    same total as equal weights would (n x 20% below 5 names, else all) and still max 20% a stock; a yield missing or
    under 8% counts as 8%. Tested 2012-2026: +0.4%/yr over equal weights, better in both halves, worst fall -21% vs -25%."""
    if not names:
        return {}
    if not ys:
        return {s: min(CAP, 1 / len(names)) for s in names}
    y = {s: max(float(ys.get(s) or 0.0), Y_SELL) for s in names}
    base = min(1.0, len(names) * CAP)
    tot = sum(y.values())
    return {s: min(CAP, base * v / tot) for s, v in y.items()}


def buy_block(s: str, prof: dict | None, liq: dict | None, min_adtv: float = MIN_ADTV) -> str:
    """Why a stock may not be BOUGHT now (safety rules 2 and 3), '' when it may. None = that check is not available."""
    if liq is not None and (liq.get(s) or 0) < min_adtv:
        return f"trades under Rs {min_adtv / 1e6:.0f}m a day"
    if prof is not None:
        q = prof.get(s)
        if not q:
            return "no result in the last 150 days to compare with a year ago"
        if not q["yoy"] >= 0:
            return "last quarter's profit is lower than a year ago"
    return ""


def safety(df: pd.DataFrame, res: pd.DataFrame, sess, mem: list[str], profit_check: bool = True) -> tuple[dict | None, dict | None]:
    """(median Rs traded a day over 45 days, latest quarter against a year ago) for the purchase checks. A table that covers
    too few KSE-100 members is a data problem, not a reason to stop buying: that check is skipped and logged."""
    from .swingcall import profit
    d = pd.to_datetime(df["date"])
    t = df[(d > pd.Timestamp(sess) - pd.Timedelta(days=45)) & (d <= pd.Timestamp(sess))]
    liq = (t["c"] * t["v"]).groupby(t["sym"]).median().to_dict() if "v" in t else {}
    try:
        prof = profit(res, sess) if profit_check else None
    except Exception:  # noqa: BLE001
        log.exception("engines: profit check table failed")
        prof = {}
    out = []
    for name, x in (("trading value", liq), ("last quarter's profit", prof)):
        n = len(set(x or {}) & set(mem))
        if x is not None and n < 0.5 * len(mem):
            log.warning("engines: %s known for only %d of %d members, that safety check is skipped today", name, n, len(mem))
            x = None
        out.append(x)
    return out[0], out[1]


def targets(p: dict, cap: float | None = None) -> dict[str, dict[str, float]]:
    """Weights of each half for a decision, with at most `cap` of the WHOLE money in one stock over both halves; what is
    cut stays in that half's T-bills."""
    cap = STOCK_CAP if cap is None else cap
    w = {"inc": weights(p.get("inc") or [], p.get("inc_y")), "gro": weights(p.get("gro") or [])}
    if cap:
        for s in set(w["inc"]) & set(w["gro"]) | {s for x in w.values() for s, v in x.items() if v / 2 > cap}:
            tot = sum(x.get(s, 0.0) for x in w.values()) / 2
            if tot > cap:
                for x in w.values():
                    if s in x:
                        x[s] *= cap / tot
    return w


def over_cap(books: dict, px: dict, cap: float | None = None) -> dict[str, float]:
    """{stock: share of the whole money} for paper holdings above the cap at these prices."""
    cap = STOCK_CAP if cap is None else cap
    tot = sum(_nav(b, px) for b in books.values())
    v: dict[str, float] = {}
    for b in books.values():
        for s, u in (b.get("units") or {}).items():
            v[s] = v.get(s, 0.0) + u * (px.get(s) or b["last_px"].get(s, 0.0))
    return {s: x / tot for s, x in v.items() if tot and cap and x / tot > cap + 0.0005}


def decide_income(inc: pd.DataFrame, mem: list[str], held: list[str], prof: dict | None = None,
                  liq: dict | None = None, min_adtv: float = MIN_ADTV) -> tuple[list[str], dict, dict]:
    """(target list, {sym: why sold}, {sym: why bought}) as in study5.run without a score. `prof` (swingcall.profit) and
    `liq` (Rs traded a day) switch on the safety checks at the purchase."""
    memset = set(mem)
    sells, buys = {}, {}
    for s in held:
        if s not in memset:
            sells[s] = "left the KSE-100"
        elif s not in inc.index:
            continue  # no price today (suspended): kept, as the study's monthly data would
        elif not inc.at[s, "cons"]:
            sells[s] = "the dividend stopped (no cash dividend in one of the last two years)"
        elif inc.at[s, "y"] <= Y_SELL:
            sells[s] = (f"yield {inc.at[s, 'y'] * 100:.1f}%: the price reached 12.5x the dividend "
                        f"(anchor Rs {inc.at[s, 'anchor']:,.0f})")
        elif bool(inc.at[s, "at_peak"]) and not bool(inc.at[s, "raised"]):
            sells[s] = "at last year's peak and the dividend was not raised"
    ok = inc[inc.index.isin(memset) & inc["v2"]]
    ok = ok[[not buy_block(s, prof, liq, min_adtv) for s in ok.index]]
    for s in list(sells):          # as tested: a stock still qualifying the same month is bought back = kept
        if s in ok.index and s in inc.index and inc.at[s, "cons"] and inc.at[s, "y"] > Y_SELL:
            sells.pop(s)
    keep = [s for s in held if s not in sells]
    for s in ok.index:
        if s not in keep:
            x = ok.loc[s]
            buys[s] = (f"yield {x['y'] * 100:.1f}% (Rs {x['dps12']:,.2f} a share in 12 months) = "
                       f"{1 / x['y']:.1f}x the dividend, paid both years" + (", raised" if x["raised"] else "")
                       + (f", {prof[s]['label']} profit not below a year ago" if prof is not None else ""))
    return sorted(set(keep) | set(buys)), sells, buys


def decide_growth(gro: pd.DataFrame, held: list[str], liq: dict | None = None, min_adtv: float = MIN_ADTV) -> tuple[list[str], dict, dict]:
    if gro.empty:
        return list(held), {}, {}
    top = list(gro.index[gro["rank"] <= TOP_N])
    if liq is not None:      # the best 10 inside the top 20 that trade enough to be sold again
        top = [s for s in gro.sort_values("rank").index if gro.at[s, "rank"] <= KEEP_N and not buy_block(s, None, liq, min_adtv)][:TOP_N]
    keep = set(gro.index[gro["rank"] <= KEEP_N])
    new = {s for s in held if s in keep} | set(top)
    if len(new) > KEEP_N:
        new = set(sorted(new, key=lambda s: gro.at[s, "rank"])[:KEEP_N])
    n = gro.attrs.get("n", len(gro))
    sells = {s: (f"out of the top {KEEP_N} (rank now #{gro.at[s, 'rank']} of {n})" if s in gro.index
                 else "no longer scored (left the KSE-100 or too little trading)") for s in held if s not in new}
    buys = {s: f"rank #{gro.at[s, 'rank']} of {n} KSE-100 stocks"
               + (f", {int(gro.at[s, 'k'])} of 6 checks agree" if "k" in gro else "") for s in new if s not in held}
    return sorted(new), sells, buys


# ---------------------------------------------------------------- paper book
def _nav(book: dict, px: dict) -> float:
    last = book.setdefault("last_px", {})
    v = 0.0
    for s, u in (book.get("units") or {}).items():
        p = px.get(s)
        if p is None or p != p or not p:
            p = last.get(s, 0.0)
        else:
            last[s] = p
        v += u * p
    return v + book.get("cash", 0.0)


def _trade(book: dict, px: dict, w: dict[str, float], band: float | None = None, force=()) -> float:
    """Trade one half (engine) to its target weights. `band` (share of the WHOLE portfolio, default TRIM_BAND): a stock
    already held is only trimmed / topped up when it is that far off its target (study15: 1,124 -> 408 trades in 3 years
    for about -1%/yr); new buys, full sells and `force` (stocks above the 10% limit) always trade. Each half is half the portfolio, so the band is doubled."""
    band = TRIM_BAND if band is None else band
    nav = _nav(book, px)
    old = {s: u * (px.get(s) or book["last_px"].get(s, 0)) / nav for s, u in (book.get("units") or {}).items()} if nav else {}
    w = {s: v for s, v in w.items() if px.get(s) and px[s] == px[s]}
    if band:
        w = {s: (old[s] if old.get(s, 0) > 0 and s not in force and abs(v - old[s]) < 2 * band else v) for s, v in w.items()}
    traded = sum(abs(w.get(s, 0) - old.get(s, 0)) for s in set(w) | set(old))
    nav2 = nav * (1 - COST * traded)
    book["units"] = {s: nav2 * v / px[s] for s, v in w.items()}
    book["cash"] = nav2 - nav2 * sum(w.values())
    for s in w:
        book["last_px"][s] = px[s]
    return traded


def _px(df: pd.DataFrame, col: str, d: pd.Timestamp) -> dict:
    x = df[df["date"] == d]
    return dict(zip(x["sym"], x[col].astype(float)))


# ---------------------------------------------------------------- calls
def _cid(eng: str, sym: str, d: str) -> str:
    return f"{eng}:{sym}:{d}"


def open_calls(st: dict, eng: str | None = None) -> list[dict]:
    return [c for c in st.get("calls") or [] if c["status"] in ("buy", "open", "sell") and (eng is None or c["eng"] == eng)]


def held(st: dict, eng: str) -> list[str]:
    """Stocks the engine owns or is about to buy (a pending sell is still held until the open)."""
    return sorted({c["sym"] for c in open_calls(st, eng) if c["status"] in ("open", "sell", "buy")})


def history_of(st: dict, sym: str) -> list[dict]:
    return [c for c in st.get("calls") or [] if c["sym"] == sym and c["status"] == "closed"]


def _apply_decision(st: dict, d: pd.Timestamp, close: dict, inc_t, inc_s, inc_b, gro_t, gro_s, gro_b, why: dict,
                    inc_y: dict | None = None) -> None:
    ds = f"{d:%Y-%m-%d}"
    calls = st.setdefault("calls", [])
    for eng, sells, buys in (("inc", inc_s, inc_b), ("gro", gro_s, gro_b)):
        for c in open_calls(st, eng):
            if c["sym"] in sells and c["status"] in ("open", "buy"):
                if c["status"] == "buy":  # bought and sold before it was ever filled: drop it
                    c.update(status="closed", exit_call_d=ds, why_out=sells[c["sym"]], cancelled=True)
                else:
                    c.update(status="sell", exit_call_d=ds, exit_call_c=close.get(c["sym"]), why_out=sells[c["sym"]])
        for s, w in buys.items():
            calls.append({"id": _cid(eng, s, ds), "eng": eng, "sym": s, "call_d": ds, "call_c": close.get(s),
                          "status": "buy", "why_in": w, **(why.get((eng, s)) or {})})
    st["pending"] = {"date": ds, "inc": inc_t, "gro": gro_t, "inc_y": dict(inc_y or {})}
    st["last_dec"] = ds


def _execute(st: dict, d: pd.Timestamp, ao: dict, o: dict, kse_open: float | None) -> list[str]:
    """Pending decision traded at this session's open: paper books + call entries / exits."""
    p = st.pop("pending", None)
    if not p:
        return []
    ds = f"{d:%Y-%m-%d}"
    books = st["books"]
    navs = {k: _nav(books[k], ao) for k in books}
    tot = sum(navs.values())
    for k in books:                      # back to 50 / 50 (moving cash between the halves costs nothing)
        books[k]["cash"] = books[k].get("cash", 0.0) + tot / 2 - navs[k]
    w, big = targets(p), over_cap(books, ao)
    for s in set(w["inc"]) & set(w["gro"]):      # one half buys, the other holds: the pair must not pass the limit either
        if sum(max(w[k][s], books[k]["units"].get(s, 0) * (ao.get(s) or 0) / (_nav(books[k], ao) or 1)) for k in w) / 2 > STOCK_CAP:
            big[s] = STOCK_CAP
    turn = sum(_trade(books[k], ao, w[k], force=big) for k in ("inc", "gro"))
    for c in st.get("calls") or []:
        if c["status"] == "buy":
            if ao.get(c["sym"]):
                c.update(status="open", entry_d=ds, entry_o=o.get(c["sym"]), kse_in=kse_open)
            else:
                c.update(status="closed", why_out="no price at the open (suspended)", cancelled=True)
        elif c["status"] == "sell":
            c.update(status="closed", exit_d=ds, exit_o=o.get(c["sym"]), kse_out=kse_open)
    return [f"traded at the open of {d:%d %b} (turnover {turn / 2 * 100:.0f}%)"]


def call_return(c: dict, df_px: dict, kse_c: pd.Series, kse_o: pd.Series, today: pd.Timestamp) -> tuple:
    """(stock return, KSE-100 return) since the entry open: closed calls at their exit open, open calls at today's
    close. Uses the current adjusted prices (dividends and bonus counted) when the entry is in the database."""
    s = c["sym"]
    acs, aos = df_px.get("ac", {}).get(s), df_px.get("ao", {}).get(s)
    ent, ext = c.get("entry_d"), c.get("exit_d")
    if not ent:
        return None, None
    r = None
    if aos is not None and pd.Timestamp(ent) in aos.index:
        a0 = aos.loc[pd.Timestamp(ent)]
        a1 = aos.get(pd.Timestamp(ext)) if ext else acs.get(today) if acs is not None else None
        if a0 and a1 is not None and a1 == a1:
            r = a1 / a0 - 1
    if r is None and c.get("entry_o"):
        p1 = c.get("exit_o") if ext else c.get("now")
        r = (p1 / c["entry_o"] - 1) if p1 else None
    k0 = c.get("kse_in") or kse_o.get(pd.Timestamp(ent))
    k1 = (c.get("kse_out") or kse_o.get(pd.Timestamp(ext))) if ext else kse_c.get(today)
    k = (k1 / k0 - 1) if k0 and k1 else None
    return r, k


def _sessions(df: pd.DataFrame) -> list[pd.Timestamp]:
    return sorted(pd.Timestamp(x) for x in df["date"].unique())


def _hol(holiday):
    if holiday is None:
        from .marketcal import holiday as h
        return h
    return holiday


def next_month_end(d: pd.Timestamp, holiday=None) -> pd.Timestamp:
    """The first session on or after d that is the last session of its month."""
    from .moneysys import month_end_session
    hol = _hol(holiday)
    x = pd.Timestamp(d)
    for _ in range(70):
        if x.weekday() < 5 and not hol(x.date()) and month_end_session(x.date(), hol):
            return x
        x += pd.Timedelta(days=1)
    return x


def next_session(d: pd.Timestamp, holiday=None) -> pd.Timestamp:
    hol = _hol(holiday)
    x = pd.Timestamp(d) + pd.Timedelta(days=1)
    while x.weekday() > 4 or hol(x.date()):
        x += pd.Timedelta(days=1)
    return x


# ---------------------------------------------------------------- record
def record(st: dict) -> dict:
    """Paper record since the start and the closed calls by engine."""
    h = st.get("hist") or []
    out = {"n": len(h)}
    if len(h) >= 2:
        a, b = h[0], h[-1]
        out.update(nav=b[1] / a[1] - 1, kse=(b[2] / a[2] - 1) if a[2] and b[2] else None, tb=b[3] / a[3] - 1,
                   inc=b[4] / a[4] - 1 if len(b) > 4 and a[4] else None, gro=b[5] / a[5] - 1 if len(b) > 5 and a[5] else None)
    for eng in ENG:
        cl = [c for c in st.get("calls") or [] if c["eng"] == eng and c["status"] == "closed" and c.get("ret") is not None]
        if cl:
            r = [c["ret"] for c in cl]
            ex = [c["ret"] - c["kret"] for c in cl if c.get("kret") is not None]
            out[eng + "_closed"] = {"n": len(cl), "won": sum(x > 0 for x in r) / len(r), "avg": float(np.mean(r)),
                                    "med": float(np.median(r)), "beat": (sum(x > 0 for x in ex) / len(ex)) if ex else None}
    return out


def _pct(x, d=1) -> str:
    return "n/a" if x is None or x != x else f"{x * 100:+.{d}f}%"


def record_line(st: dict) -> str:
    r = record(st)
    if r.get("n", 0) < 2:
        return "Live record: starts with the first trade at the next open."
    s = (f"Paper record since {pd.Timestamp(st['start']):%d %b %Y}: {_pct(r['nav'])} after costs vs KSE-100 "
         f"{_pct(r['kse'])} and T-bills {_pct(r['tb'])} (income {_pct(r.get('inc'))}, growth {_pct(r.get('gro'))}).")
    for eng in ENG:
        c = r.get(eng + "_closed")
        if c:
            s += (f" {ENG[eng]} calls closed {c['n']}: {c['won'] * 100:.0f}% made money, average {_pct(c['avg'])}"
                  + (f", beat the KSE-100 {c['beat'] * 100:.0f}%" if c.get("beat") is not None else "") + ".")
    return s


# ---------------------------------------------------------------- run (evening, end of swing.scan)
def run(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, force: bool = False, holiday=None,
        res: pd.DataFrame | None = None, mem: list[str] | None = None, kse: tuple | None = None,
        sectors: dict | None = None, positions: dict | None = None) -> dict:
    ec = (cfg or {}).get("two_engine") or {}
    if not ec.get("enabled", True):
        return {}
    global TRIM_BAND, STOCK_CAP
    TRIM_BAND = float(ec.get("trim_band", TRIM_BAND))
    STOCK_CAP = float(ec.get("stock_cap", STOCK_CAP))
    min_adtv = float(ec.get("min_adtv", MIN_ADTV))
    from . import earnings
    from .moneysys import month_end_session
    st = load()
    sess = pd.Timestamp(sess)
    mem = mem if mem is not None else members(st)
    if len(mem) < 80:
        log.warning("engines: KSE-100 member list missing (%d), nothing decided", len(mem))
        return st
    if res is None:
        res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
    if sectors is None:
        from .core20 import _sectors
        sectors = _sectors()
    kc, ko = kse if kse is not None else kse_series()
    inc_tab = div_table(df, res, sess, sectors)
    LAST.update(inc=inc_tab, mem=mem, sess=sess, res=res)   # reused by cycle.py (teacher's dividend cycle cards)
    try:
        gro_tab = growth_table(df, res, sess, mem)
    except Exception:  # noqa: BLE001
        log.exception("engines: prediction scores failed")
        gro_tab = pd.DataFrame()
    if inc_tab.empty or gro_tab.empty:
        log.warning("engines: tables missing (income %d, growth %d): nothing decided", len(inc_tab), len(gro_tab))
        return st
    ag: dict = {}
    try:  # agreement score (agree.py): how many of six proven checks each stock passes
        from . import agree
        ag = agree.build(df, sess, inc_tab, gro_tab, LAST.get("uni"), sectors)
        agree.save(ag, sess, df, month_end_session(sess.date(), holiday))
        if ec.get("agreement_rank", True):
            gro_tab = agree.rerank(gro_tab, ag)
    except Exception:  # noqa: BLE001
        log.exception("engines: agreement score failed, the model's own order is used")
    LAST["agree"] = ag
    liq, prof = safety(df, res, sess, mem, bool(ec.get("profit_check", True)))
    LAST["block"] = {s: b for s in inc_tab.index[inc_tab["v2"]] if s in set(mem) and (b := buy_block(s, prof, liq, min_adtv))}
    close = _px(df, "c", sess)
    days = _sessions(df)
    rf = (1 + _policy(cfg)) ** (1 / 250) - 1

    def decide_now(d: pd.Timestamp, income_only: bool = False) -> None:
        inc_t, inc_s, inc_b = decide_income(inc_tab, mem, held(st, "inc"), prof, liq, min_adtv)
        gro_t, gro_s, gro_b = (held(st, "gro"), {}, {}) if income_only else decide_growth(gro_tab, held(st, "gro"), liq, min_adtv)
        if not income_only and "mrank" in gro_tab:   # the old order, logged to compare both live
            st.setdefault("shadow", []).append({"d": f"{d:%Y-%m-%d}", "model_only": list(gro_tab.index[gro_tab["mrank"] <= TOP_N]),
                                                "used": list(gro_tab.index[gro_tab["rank"] <= TOP_N])})
            st["shadow"] = st["shadow"][-60:]
        why = {("inc", s): {"y": round(float(inc_tab.at[s, "y"]), 4), "anchor": round(float(inc_tab.at[s, "anchor"]), 2),
                            "dps12": float(inc_tab.at[s, "dps12"])} for s in inc_b}
        why |= {("gro", s): {"rank": int(gro_tab.at[s, "rank"]), "of": int(gro_tab.attrs.get("n", len(gro_tab)))} for s in gro_b}
        inc_y = {s: round(float(inc_tab.at[s, "y"]), 4) for s in inc_t if s in inc_tab.index and pd.notna(inc_tab.at[s, "y"])}
        _apply_decision(st, d, close, inc_t, inc_s, inc_b, gro_t, gro_s, gro_b, why, inc_y)
        st["rules"] = RULES

    started = False
    if not st or not st.get("books"):
        st = {"start": f"{sess:%Y-%m-%d}", "done": f"{sess:%Y-%m-%d}", "members": st.get("members") if st else None,
              "books": {"inc": {"units": {}, "cash": 0.5, "last_px": {}}, "gro": {"units": {}, "cash": 0.5, "last_px": {}}},
              "calls": [], "hist": [[f"{sess:%Y-%m-%d}", 1.0, float(kc.get(sess, np.nan)), 1.0, 0.5, 0.5]]}
        decide_now(sess)
        started = True
    else:
        done = pd.Timestamp(st["done"])
        me_days = [x for x in days if x <= sess and month_end_session(x.date(), holiday)]
        AO, AC, O = (df.pivot_table(index="date", columns="sym", values=v) for v in ("ao", "ac", "o"))
        for d in [x for x in days if done < x <= sess]:
            if st.get("pending") and pd.Timestamp(st["pending"]["date"]) < d:
                k_open = ko.get(d)
                _execute(st, d, AO.loc[d].dropna().to_dict(), O.loc[d].dropna().to_dict(),
                         float(k_open) if k_open is not None and k_open == k_open else None)
            for b in st["books"].values():
                b["cash"] = b.get("cash", 0.0) * (1 + rf)
            acd = AC.loc[d].dropna().to_dict()
            ni, ng = _nav(st["books"]["inc"], acd), _nav(st["books"]["gro"], acd)
            prev = st["hist"][-1]
            kv = kc.get(d)
            st["hist"].append([f"{d:%Y-%m-%d}", round(ni + ng, 6), float(kv) if kv is not None and kv == kv else None,
                               round(prev[3] * (1 + rf), 6), round(ni, 6), round(ng, 6)])
            st["hist"] = st["hist"][-2500:]
            st["done"] = f"{d:%Y-%m-%d}"
        missed = bool(me_days) and pd.Timestamp(st.get("last_dec") or st["start"]) < me_days[-1] and not st.get("pending")
        if (month_end_session(sess.date(), holiday) and st.get("last_dec") != f"{sess:%Y-%m-%d}") or missed:
            decide_now(sess)
        elif st.get("rules") != RULES and not st.get("pending"):
            # the income rules changed after the last decision (15 Dec: the teacher's rules; the book still held the old
            # rule's 2 stocks): bring the income half in line now, growth waits for the month end. last_dec is kept.
            keep_dec = st.get("last_dec")
            decide_now(sess, income_only=True)
            st["last_dec"] = keep_dec
            log.info("engines: income half brought in line with rules %s", RULES)
    # returns of every call (stored on closed calls once)
    dpx = {"ac": {s: g.set_index("date")["ac"] for s, g in df[df["sym"].isin({c["sym"] for c in st["calls"]})].groupby("sym")},
           "ao": {s: g.set_index("date")["ao"] for s, g in df[df["sym"].isin({c["sym"] for c in st["calls"]})].groupby("sym")}}
    for c in st["calls"]:
        c["now"] = close.get(c["sym"])
        if c["status"] == "closed" and c.get("exit_d") and c.get("ret") is None:
            c["ret"], c["kret"] = call_return(c, dpx, kc, ko, sess)
        elif c["status"] in ("open", "sell"):
            c["ret_now"], c["kret_now"] = call_return(c, dpx, kc, ko, sess)
    save(st)
    sent = st.get("sent") == f"{sess:%Y-%m-%d}"
    if not sent or force or started:
        try:
            _send(cfg, st, sess, inc_tab, gro_tab, mem, sender, holiday, started, positions, market_line(kc, sess, holiday))
            st["sent"] = f"{sess:%Y-%m-%d}"
            save(st)
        except Exception:  # noqa: BLE001
            log.exception("engines: card failed")
    log.info("engines: nav %.4f, income %d, growth %d, pending %s", (st["hist"][-1][1] if st.get("hist") else 1.0),
             len(held(st, "inc")), len(held(st, "gro")), bool(st.get("pending")))
    return st


def market_line(kc: pd.Series, sess, holiday=None) -> str:
    """Where the KSE-100 stands against its 10-month average, and that this plan does not act on it (the public trend
    card on the same evening may say 'below': one instruction for the owner, not two)."""
    try:
        from .moneysys import month_closes, month_end_session, trend
        mc = month_closes(kc.dropna(), pd.Timestamp(sess))
        t = trend(mc)
        if not t or t["in"]:
            return ""
        when = "month-end close" if month_end_session(pd.Timestamp(sess).date(), holiday) else "now"
        return (f"KSE-100 {when} {t['close']:,.0f} is below its 10-month average {t['avg']:,.0f}. This plan stays invested: "
                "moving to T-bills on that signal lowered the return of KSE-100 stock plans in our tests.")
    except Exception:  # noqa: BLE001
        log.exception("engines: market line failed")
        return ""


def _policy(cfg) -> float:
    try:
        from .pf.data import POLICY
        return POLICY[-1][1] / 100
    except Exception:  # noqa: BLE001
        return 0.12


# ---------------------------------------------------------------- what to say
def _d(s: str | None) -> str:
    return pd.Timestamp(s).strftime("%d %b") if s else "-"


def _rs(x) -> str:
    return "-" if x is None or x != x else (f"{x:,.2f}" if x < 1000 else f"{x:,.0f}")


def view(st: dict, sess: pd.Timestamp, inc_tab: pd.DataFrame, gro_tab: pd.DataFrame, mem: list[str], holiday=None,
         positions: dict | None = None) -> dict:
    """Everything the card and the text show, in plain values."""
    pos = positions or {}
    nxt = next_session(sess, holiday)
    me = next_month_end(nxt if st.get("last_dec") == f"{sess:%Y-%m-%d}" else sess, holiday)
    # share of the whole portfolio after the next open (half per engine, max 20% of an engine per stock)
    p = st.get("pending") or {}
    size: dict[str, float] = {}
    for tw in targets(p).values():
        for sym, w in tw.items():
            size[sym] = size.get(sym, 0.0) + 0.5 * w
    acts, by = [], {}
    for c in st.get("calls") or []:
        if c["status"] not in ("buy", "sell"):
            continue
        act = "BUY" if c["status"] == "buy" else "SELL"
        k = (act, c["sym"])
        if k in by:                      # the same stock in both engines: one line
            by[k]["engs"].append(c["eng"])
            continue
        before = history_of(st, c["sym"]) if act == "BUY" else []
        a = {"act": act, "c": c, "engs": [c["eng"]], "before": before[-1] if before else None,
             "size": size.get(c["sym"], 0.0), "mine": c["sym"] in pos}
        by[k] = a
        acts.append(a)
    acts.sort(key=lambda a: (a["act"] != "SELL", -a["size"], a["c"]["sym"]))
    inc_rows, gro_rows = [], []
    for c in open_calls(st):
        if c["status"] not in ("open", "sell"):
            continue
        s = c["sym"]
        row = {"c": c, "mine": s in pos}
        if c["eng"] == "inc":
            x = inc_tab.loc[s] if s in inc_tab.index else None
            if x is not None:
                row["rule"] = (f"Rs {_rs(x['anchor'])} ({x['anchor'] / x['close'] - 1:+.0%})" if x["cons"] else "dividend stopped")
                row["y"] = x["y"]
                row["near"] = bool(x["cons"] and x["close"] >= 0.95 * x["anchor"])
                row["peak"] = bool(x.get("at_peak") and not x.get("raised"))
            inc_rows.append(row)
        else:
            x = gro_tab.loc[s] if s in gro_tab.index else None
            row["rank"] = int(x["rank"]) if x is not None else None
            row["k"] = int(x["k"]) if x is not None and "k" in gro_tab else None
            row["out"] = row["rank"] is None or row["rank"] > KEEP_N
            gro_rows.append(row)
    held_now = {c["sym"] for c in open_calls(st)}
    trims = {s: x for s, x in over_cap(st.get("books") or {}, {}).items() if s in size} if p else {}
    cand_inc = [s for s in inc_tab.index if s in set(mem) and inc_tab.at[s, "v2"] and s not in held_now
                and s not in (LAST.get("block") or {})]
    v2_below = []                  # the 200-day check is no longer part of the income rule (study17)
    cand_gro = [s for s in gro_tab.index[gro_tab["rank"] <= TOP_N] if s not in held_now] if not gro_tab.empty else []
    strong: list[str] = []
    if gro_tab.empty:
        avoid = []
    elif "k" in gro_tab:   # 0 of 6 checks: the group that lagged most reliably (agree.py)
        avoid = list(gro_tab[gro_tab["k"] == 0].sort_values("score").index[:10])
        strong = [f"{s} {int(k)}/6" for s, k in gro_tab[gro_tab["k"] >= 4]["k"].items()][:10]
    else:
        avoid = list(gro_tab[gro_tab["decile"] <= 2].sort_values("score").index[:10])
    if p:
        invested = sum(size.values())
    else:
        invested = None
    return {"next": nxt, "me": me, "acts": acts, "invested": invested, "inc": inc_rows, "gro": gro_rows, "cand_inc": cand_inc,
            "v2_below": v2_below, "cand_gro": cand_gro, "trims": trims, "blocked": {s: b for s, b in (LAST.get("block") or {}).items() if s not in held_now}, "avoid": avoid, "strong": strong, "agree": "k" in gro_tab, "n": gro_tab.attrs.get("n", len(gro_tab)),
            "decision_today": st.get("last_dec") == f"{sess:%Y-%m-%d}"}


def _engs(a: dict) -> str:
    return " + ".join(ENG[e] for e in sorted(set(a.get("engs") or [a["c"]["eng"]]), key=["inc", "gro"].index))


def _act_line(a: dict) -> str:
    c = a["c"]
    if a["act"] == "BUY":
        s = (f"BUY {c['sym']} ({_engs(a)}) at the next open, {a.get('size', 0) * 100:.0f}% of the money"
             + (" (you already hold it)" if a.get("mine") else "") + f": {c.get('why_in', '')}.")
        b = a.get("before")
        if b:
            s += (f" Called before: bought {_d(b.get('entry_d'))} at Rs {_rs(b.get('entry_o'))}, sold "
                  f"{_d(b.get('exit_d'))} at Rs {_rs(b.get('exit_o'))} ({_pct(b.get('ret'))}).")
        return s
    r = c.get("ret_now")
    left = a.get("size", 0)
    return (f"SELL {c['sym']} ({_engs(a)}) at the next open" + (" (you hold it)" if a.get("mine") else "")
            + (f", down to {left * 100:.0f}% of the money (still held by the other engine)" if left else "")
            + f": {c.get('why_out', '')}. Bought "
            f"{_d(c.get('entry_d'))} at Rs {_rs(c.get('entry_o'))}, now Rs {_rs(c.get('now'))} ({_pct(r)}).")


def trim_line(s: str, x: float) -> str:
    return f"TRIM {s} at the next open: it is {x * 100:.1f}% of the money, the limit is {STOCK_CAP * 100:.0f}% in one stock."


def text(st: dict, v: dict, sess: pd.Timestamp, started: bool = False) -> str:
    L = [f"<b>Two-engine portfolio</b> · {'start · ' if started else ''}{sess:%a %d %b %Y}"]
    if v["acts"] or v.get("trims"):
        L += ["", f"<b>Act at the open on {v['next']:%a %d %b}</b>"] + [esc(_act_line(a)) for a in v["acts"]]
        L += [esc(trim_line(s, x)) for s, x in v.get("trims", {}).items()]
        if v.get("invested") is not None:
            L.append(esc(f"After the open: {v['invested'] * 100:.0f}% of the money in shares, the rest "
                         f"({100 - v['invested'] * 100:.0f}%) in T-bills or a money-market fund."))
    else:
        L += ["", esc(f"No trades for the next open. Next decision: the close of {v['me']:%a %d %b} (month end); "
                      "trades at the open after it.")]
    for eng, rows in (("inc", v["inc"]), ("gro", v["gro"])):
        if not rows:
            continue
        L += ["", f"<b>{ENG[eng]} engine: holding {len(rows)}</b>"]
        for r in rows:
            c = r["c"]
            tag = " (YOU HOLD)" if r.get("mine") else ""
            base = (f"{c['sym']}{tag}: called {_d(c['call_d'])}, in at Rs {_rs(c.get('entry_o'))} ({_d(c.get('entry_d'))}), "
                    f"now Rs {_rs(c.get('now'))}, {_pct(c.get('ret_now'))} vs KSE-100 {_pct(c.get('kret_now'))}")
            if c["status"] == "sell":
                base += ". SELL at the next open"
            elif eng == "inc":
                base += (f". Yield now {r['y'] * 100:.1f}%; sells at a month-end close at or above {r.get('rule', '')}"
                         " or if the dividend stops" if r.get("y") is not None else ". No price today")
            else:
                base += (f". Rank now #{r['rank']} of {v['n']}" + (f" ({r['k']} of 6 checks)" if r.get("k") is not None else "")
                         if r.get("rank") else ". Not scored today") + \
                        f"; kept while in the top {KEEP_N}"
            L.append(esc(base + "."))
    watch = []
    near = [r["c"]["sym"] for r in v["inc"] if r.get("near") and r["c"]["status"] == "open"]
    if near:
        watch.append(f"Close to their sell price (within 5%): {', '.join(near)}; the rule decides at the month-end close.")
    peak = [r["c"]["sym"] for r in v["inc"] if r.get("peak") and r["c"]["status"] == "open"]
    if peak:
        watch.append(f"At last year's peak without a dividend raise: {', '.join(peak)}; sold at the month end if still there.")
    out = [r["c"]["sym"] for r in v["gro"] if r.get("out") and r["c"]["status"] == "open"]
    if out:
        watch.append(f"Out of the growth top {KEEP_N} today: {', '.join(out)}; sold at the month end if still out.")
    if v["cand_inc"]:
        watch.append(f"Would join the income engine at the month end if still qualifying: {', '.join(v['cand_inc'][:8])}.")
    if v.get("blocked"):
        watch.append("Cheap against the dividend but not bought (safety checks): "
                     + "; ".join(f"{s} {b}" for s, b in list(v["blocked"].items())[:6]) + ".")
    if v["v2_below"]:
        watch.append(f"High-yield payers waiting for a close above their 200-day average: {', '.join(v['v2_below'][:8])}.")
    if v["cand_gro"]:
        watch.append(f"New in the growth top {TOP_N} today: {', '.join(v['cand_gro'][:8])} (decided at the month end).")
    if v["avoid"]:
        watch.append(("Avoid (0 of 6 checks; such stocks beat the middle one only 42% of the time over 3 months): " if v.get("agree")
                      else "Avoid (model's bottom fifth of the KSE-100): ") + f"{', '.join(v['avoid'])}.")
    if v.get("strong"):
        watch.insert(0, f"Most checks agree: {', '.join(v['strong'])}. In the test 4 of 6 beat the middle stock 61% of the "
                        "time over 3 months, 5 or 6 of 6 70%.")
    if v.get("market"):
        watch.append(v["market"])
    if watch:
        L += ["", "<b>Watch</b>"] + [esc(w) for w in watch]
    L += ["", esc(f"Next decision: the close of {v['me']:%a %d %b %Y}. Income sells at a month-end close when the yield is "
                  "8% or less or the dividend stops; growth sells when out of the top 20. Gains are from the entry open "
                  "with dividends; the KSE-100 from the same open. Tested calls: "
                  + CALLS_TESTED["inc"] + "; " + CALLS_TESTED["gro"] + "."),
          esc(record_line(st)), esc(TESTED), esc(LIMITS),
          esc("Tap 'Bought' / 'Sold' under the card, or send /bought SYM 100 @ 250, so the bot reminds you when to sell. "
              "Private research, paper record. For information only, not investment advice.")]
    return "\n".join(L)


def card(cfg: dict, st: dict, v: dict, sess: pd.Timestamp, started: bool = False) -> bytes:
    from .cards import CREAM, DOWN, FLAT, UP, Card, _wrap, clean

    def col(x):
        return FLAT if x is None or x != x or abs(x) < 0.0005 else (UP if x > 0 else DOWN)
    r = record(st)
    acts = v["acts"][:12]
    inc, gro = v["inc"][:12], v["gro"][:20]
    watch = []
    near = [x["c"]["sym"] for x in v["inc"] if x.get("near") and x["c"]["status"] == "open"]
    if near:
        watch.append(f"Near the sell price: {', '.join(near)} (decided at the month-end close).")
    peak = [r["c"]["sym"] for r in v["inc"] if r.get("peak") and r["c"]["status"] == "open"]
    if peak:
        watch.append(f"At last year's peak without a dividend raise: {', '.join(peak)}; sold at the month end if still there.")
    out = [x["c"]["sym"] for x in v["gro"] if x.get("out") and x["c"]["status"] == "open"]
    if out:
        watch.append(f"Out of the growth top {KEEP_N}: {', '.join(out)} (sold at the month end if still out).")
    if v["cand_inc"]:
        watch.append(f"Qualify for income now: {', '.join(v['cand_inc'][:6])}.")
    if v.get("trims"):
        watch.insert(0, " ".join(trim_line(s, x) for s, x in v["trims"].items()))
    if v["v2_below"]:
        watch.append(f"High yield, below the 200-day average: {', '.join(v['v2_below'][:6])}.")
    if v["avoid"]:
        watch.append(f"Avoid ({'0 of 6 checks' if v.get('agree') else 'bottom fifth'}): {', '.join(v['avoid'][:8])}.")
    if v.get("strong"):
        watch.insert(0, f"Most checks agree: {', '.join(v['strong'][:8])}.")
    if v.get("market"):
        watch.append(v["market"])
    rules = ([f"After the open: {v['invested'] * 100:.0f}% in shares, {100 - v['invested'] * 100:.0f}% in T-bills "
              "(or a money-market fund)."] if v.get("invested") is not None else []) + [
             f"Next decision: close of {v['me']:%a %d %b}; trades at the next open.",
             "Income (teacher's rules): buy at 10x the dividend (yield 10%+, paid 2 years), higher yield = bigger share; sell at last year's peak if the dividend was not raised, at yield 8% (the anchor) or a dividend stop.",
             f"Growth: top {TOP_N} of the KSE-100 by checks that agree (0-6), then model score; sell when out of the top {KEEP_N}.",
             f"Safety: max {STOCK_CAP * 100:.0f}% of your money in one stock; new buys only at Rs 5m+ traded a day; income buys only if the last quarter's profit is not below a year ago.",
             f"Already hold it? At a month end, top up or trim only if it is {TRIM_BAND * 100:.0f}% of your money away from its size.",
             TESTED]
    H = 175 + 260 + 206 + (110 + 44 * len(acts) if acts else 120) + (110 + 42 * len(inc) if inc else 0) \
        + (110 + 42 * len(gro) if gro else 0) + 100 + 40 * (len(watch) + len(rules)) * 2 + 260
    c = Card(cfg, "psx", height=int(max(1400, H)))
    y = 190
    c.chip(c.L, y, "Two-engine portfolio · private", c.t["chip"])
    y += 54
    title = (f"{len(acts)} trade{'s' if len(acts) != 1 else ''} at the open, {v['next']:%a %d %b}" if acts
             else f"No trades: holding until the {v['me']:%d %b} close")
    if started:
        title = "Started: " + title
    for ln in _wrap(title, 1000, 34, serif=True)[:2]:
        y += 26
        c.text(c.L, y, ln, 34, CREAM, bold=True, serif=True)
        y += 26
    c.text(c.L + 2, y + 24, f"Calls as of the close of {sess:%a %d %b %Y}", 12.5, CREAM, alpha=0.8)
    y += 60
    p = st.get("pending") or {}
    n_inc = len(p["inc"]) if p else len([c for c in open_calls(st, "inc") if c["status"] == "open"])
    n_gro = len(p["gro"]) if p else len([c for c in open_calls(st, "gro") if c["status"] == "open"])
    sh = (sum(targets(p)["inc"].values()) if p else sum(weights(["x"] * n_inc).values())) if n_inc else 0.0
    tiles = [("Since start", _pct(r.get("nav")) if r.get("n", 0) >= 2 else "new", r.get("nav"),
              f"KSE-100 {_pct(r.get('kse'))}" if r.get("n", 0) >= 2 else f"from {pd.Timestamp(st['start']):%d %b}"),
             ("Income engine", f"{n_inc} stock{'s' if n_inc != 1 else ''}", None,
              f"{sh * 100:.0f}% in shares, {100 - sh * 100:.0f}% T-bills"),
             ("Growth engine", f"{n_gro} stock{'s' if n_gro != 1 else ''}", None, f"top {TOP_N}, kept in top {KEEP_N}")]
    pw = (1000 - 32) / 3
    for i, (lab, val, sign, sub) in enumerate(tiles):
        x = c.L + i * (pw + 16)
        c.panel(x, y, pw, 170, edge=c.t["accent"] if i == 0 else None)
        c.text(x + 24, y + 38, lab.upper(), 11.5, c.t["muted"], bold=True)
        c.text(x + 22, y + 96, val, 30, CREAM if sign is None else col(sign), bold=True)
        c.text(x + 24, y + 140, clean(sub), 12, c.t["muted"], bold=True)
    y += 186
    if acts:
        rows = []
        for a in acts:
            cc = a["c"]
            if a["act"] == "BUY":
                w = (cc.get("why_in") or "")
                w = (f"yield {cc['y'] * 100:.1f}% ({1 / cc['y']:.1f}x div)" if cc["eng"] == "inc" and cc.get("y") else
                     f"rank #{cc.get('rank')} of {cc.get('of')}" if cc.get("rank") else w[:40])
                if a.get("before"):
                    w += f"; before {_pct(a['before'].get('ret'), 0)}"
            else:
                wo = cc.get("why_out") or ""
                w = ("yield 8% reached" if "12.5x" in wo else "dividend stopped" if "dividend" in wo else
                     wo.split(" (")[0] if wo.startswith("out of the top") else wo[:34])
                w += f"; {_pct(cc.get('ret_now'), 0)} since {_d(cc.get('entry_d'))}"
            rows.append([(a["act"], UP if a["act"] == "BUY" else DOWN), cc["sym"] + (" *" if a.get("mine") else ""),
                         _engs(a), f"{a.get('size', 0) * 100:.0f}%" if a["act"] == "BUY" else ("hold rest" if a.get("size") else "all"),
                         w])
        y = c.grid(y, f"Act at the open on {v['next']:%a %d %b}", ["Action", "Stock", "Engine", "Size", "Why"], rows,
                   [30, 150, 290, 520, 560], ["left", "left", "left", "right", "left"],
                   right_title="size = share of the whole portfolio", row_h=44, max_rows=12)

    def holding_rows(rows, eng):
        out = []
        for x in rows:
            cc = x["c"]
            sym = cc["sym"] + (" *" if x.get("mine") else "")
            last = ("SELL next open" if cc["status"] == "sell" else
                    (x.get("rule") or "-") if eng == "inc" else
                    (f"#{x['rank']}" + (f" ({x['k']}/6)" if x.get("k") is not None else "") + (" out" if x.get("out") else "") if x.get("rank") else "not scored"))
            out.append([sym, _d(cc.get("entry_d")), _rs(cc.get("entry_o")), _rs(cc.get("now")),
                        (_pct(cc.get("ret_now")), col(cc.get("ret_now"))), (_pct(cc.get("kret_now")), col(cc.get("kret_now"))),
                        (last, DOWN if cc["status"] == "sell" or x.get("out") else (UP if x.get("near") else None))])
        return out
    xs = [30, 170, 380, 500, 610, 720, 970]
    al = ["left", "left", "right", "right", "right", "right", "right"]
    if inc:
        y = c.grid(y, "Income engine: dividend payers", ["Stock", "In on", "In at", "Now", "Gain", "KSE-100", "Sells at"],
                   holding_rows(inc, "inc"), xs, al, right_title="checked at month-end closes", row_h=42, max_rows=12)
    if gro:
        y = c.grid(y, "Growth engine: top 10 of the KSE-100", ["Stock", "In on", "In at", "Now", "Gain", "KSE-100", "Rank now"],
                   holding_rows(gro, "gro"), xs, al, right_title=f"kept while in the top {KEEP_N}", row_h=42, max_rows=20)
    if not inc and not gro and not acts:
        y = c.highlights(y, ["No holdings yet."], title="Holdings")
    if watch:
        y = c.highlights(y, watch, title="Watch", max_lines=7)
    y = c.highlights(y, rules, title="How it works", max_lines=18)
    c.text(c.L, y + 20, "Gain: from the entry open, dividends included; KSE-100 from the same open. * = you hold it.",
           12, c.t["muted"], italic=True)
    c.text(c.L, y + 44, "Sources: PSX, scstrade; our own back-test (study13). Paper record. Not investment advice.",
           12, c.t["muted"], italic=True)
    y += 24
    c._mark(y + 40)
    c.footer()
    return c.png()


def buttons(v: dict, sess: pd.Timestamp) -> list[list[tuple[str, str]]]:
    d = f"{sess:%Y%m%d}"
    rows, cur = [], []
    for a in v["acts"][:12]:
        sym = a["c"]["sym"]
        cur.append((("Bought " if a["act"] == "BUY" else "Sold ") + sym, f"ep|{'b' if a['act'] == 'BUY' else 's'}|{sym}|{d}"))
        if len(cur) == 2:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    return rows


def _send(cfg, st, sess, inc_tab, gro_tab, mem, sender, holiday, started, positions, market: str = "") -> None:
    from . import lab
    v = view(st, sess, inc_tab, gro_tab, mem, holiday, positions)
    v["market"] = market
    png = card(cfg, st, v, sess, started)
    cap = (f"<b>Two-engine portfolio</b> · {sess:%d %b}: "
           + (f"{len(v['acts'])} trade(s) at the open on {v['next']:%a %d %b}." if v["acts"] else
              f"no trades; next decision at the {v['me']:%d %b} close.") + " Details below. Not investment advice.")
    ch = ((cfg.get("two_engine") or {}).get("chat") or "admin")
    if ch == "channel":
        sender.send_photo(png, cap, name="engines")
    else:
        sender.send_admin_photo(png, cap, name="engines", buttons=buttons(v, sess) or None)
    for part in lab.chunks(text(st, v, sess, started)):
        sender.send_admin(part)


# ---------------------------------------------------------------- export for the news loop (callwatch)
def export_calls(st: dict | None = None) -> list[dict]:
    """Open and pending calls for the encrypted calls file: the news loop's 09:05 plan and sell reminders."""
    st = st if st is not None else load()
    out = []
    for c in st.get("calls") or []:
        if c["status"] in ("buy", "open", "sell") or (c["status"] == "closed" and c.get("exit_d")
                                                      and (pd.Timestamp.now() - pd.Timestamp(c["exit_d"])).days <= 30):
            out.append({k: c.get(k) for k in ("eng", "sym", "status", "call_d", "call_c", "entry_d", "entry_o", "exit_call_d",
                                              "exit_call_c", "exit_d", "exit_o", "why_in", "why_out", "anchor", "rank", "cancelled")})
    return [{"kind": "engine", "date": c.get("exit_call_d") or c.get("call_d"), **c} for c in out]


def next_decision(st: dict | None = None, holiday=None) -> str | None:
    st = st if st is not None else load()
    if not st.get("done"):
        return None
    return f"{next_month_end(next_session(pd.Timestamp(st['done']), holiday), holiday):%Y-%m-%d}"
