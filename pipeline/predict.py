"""Prediction card: odds from history for any stock, from one tested model (11 Dec 2026).

Model (research/edge/combined.py, combined_lite.py, predict_build.py; walk-forward 2016-2026, 150 most traded stocks):
8 inputs the system always has, each ranked 0-1 against the 150 most traded stocks today (missing = 0.5):
  sue   latest result's EPS change vs the same quarter a year earlier, divided by the price (result within 120 days)
  ear   the price reaction on that result's day
  good  the result was strong (profit up 50%+ or back to profit)
  mom   12-month price trend, leaving out the last month
  rev   last month's move (counts AGAINST: short-term gains give a little back)
  vol   60-day daily volatility (counts AGAINST)
  hi    price vs its 52-week high (near the high counts FOR)
  seas  the stock's own average excess return in the coming calendar month over the past 5-10 years
Score = ranks x fixed weights fitted on 2011-2026 (pipeline/predict_model.json). Out of sample (each year predicted by
a model that never saw it): top 20 stocks +12.6% a year over the universe after costs (t 3.08, 11 of 11 years), bottom
20 -10.6% a year. The card shows the score's tenth (decile) and what that tenth did in the test: share that beat
the market over 1 and 3 months, average, median, and the usual range. Odds, not promises.

Warnings can only LOWER the outlook (never raise it): serious company / sector news in the last 7 days, a stock 25%+
below its high while the market is near its own (tested -7.1% a year vs other stocks), lower circuit today. Less
traded stocks (outside the 150) are scored against the same 150 and flagged "less reliable".

The AI (Gemini, research quota) reads everything (the numbers, the sector lens, news, results) and writes what it
means in plain words, plus anything the numbers cannot see. It cannot change the outlook or the odds; every number it
writes must be in the facts given (analysis._checked).

Live record: on-request predictions logged in state/lab/predict_log.json; the monthly Top 20 / Avoid 20 list (first
evening swing scan of a month) in state/predict.json, both scored after 21 and 63 sessions vs the liquid universe.
Guard: 6+ monthly lists scored at 63 sessions with Top minus Avoid <= 0 -> the list is paused (still logged).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .common import esc, now_pkt

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
MODEL_FILE = Path(__file__).with_name("predict_model.json")
LOG_FILE = ROOT / "state" / "lab" / "predict_log.json"
LIST_FILE = ROOT / "state" / "predict.json"
FEATS = ["sue", "ear", "good", "mom", "rev", "vol", "hi", "seas"]
# labels follow the tested odds (predict_model.json calibration, 3 months): only tenths 9-10 beat the market more
# often than not with a positive median (52-55%); 7-8 beat it 47-49% with a negative median -> Neutral, not Positive
OUTLOOK = {10: "Strong", 9: "Positive", 8: "Neutral", 7: "Neutral", 6: "Neutral", 5: "Neutral", 4: "Neutral",
           3: "Neutral", 2: "Weak", 1: "Avoid"}
STEPS = ["Avoid", "Weak", "Neutral", "Positive", "Strong"]
SIGN = {"Strong": 1, "Positive": 1, "Neutral": None, "Weak": -1, "Avoid": -1}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
_MODEL: dict | None = None


def model() -> dict:
    global _MODEL
    if _MODEL is None:
        _MODEL = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
    return _MODEL


# ---------------------------------------------------------------- features (point in time, as in the research)
def _results_now(res: pd.DataFrame, df: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    """Latest result per stock within 120 days of asof: sue, ear, good, label, date, eps."""
    if res is None or res.empty:
        return pd.DataFrame(columns=["sue", "ear", "good"])
    r = res[(pd.to_datetime(res["date"]) <= asof) & (pd.to_datetime(res["date"]) > asof - pd.Timedelta(days=120))]
    if "basis" in r:      # not confirmed by the second source: left out, never replaced by the quarter before it
        new = r.sort_values("date").groupby("sym").tail(1)
        r = r[~r["sym"].isin(new.loc[new["basis"] == "unclear", "sym"])]
    r = r[r["eps_q"].notna() & r["eps_q_ly"].notna()].sort_values("date").groupby("sym").tail(1)
    out = {}
    g = {s: x.sort_values("date") for s, x in df[df["sym"].isin(set(r["sym"]))].groupby("sym")}
    for row in r.itertuples():
        x = g.get(row.sym)
        if x is None or x.empty:
            continue
        d = pd.Timestamp(row.date).normalize()
        after = bool(getattr(row, "after_hours", False))
        pos = x["date"].searchsorted(d, side="right" if after else "left")
        if pos <= 0 or pos >= len(x):
            continue
        pre = float(x["c"].iloc[pos - 1])
        if not pre:
            continue
        out[row.sym] = {"sue": float(np.clip((row.eps_q - row.eps_q_ly) / pre, -0.5, 0.5)), "ear": float(x["chg"].iloc[pos]),
                        "good": 1.0 if row.cls in ("big_up", "turnaround") else 0.0, "r_label": getattr(row, "label", ""),
                        "r_date": f"{pd.Timestamp(row.date):%d %b %Y}", "eps": float(row.eps_q), "eps_ly": float(row.eps_q_ly),
                        "cls": row.cls}
    return pd.DataFrame.from_dict(out, orient="index")


def table(df: pd.DataFrame, res: pd.DataFrame, asof: pd.Timestamp | None = None, n: int = 150,
          min_value: float = 2e6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(universe table with ranks, score, decile; raw features of EVERY stock) as of the last session."""
    asof = pd.Timestamp(asof or df["date"].max())
    d = df[df["date"] <= asof]
    AC = d.pivot(index="date", columns="sym", values="ac").sort_index()
    VAL = d.pivot(index="date", columns="sym", values="val").sort_index()
    if len(AC) < 260:
        raise RuntimeError("need about a year of prices for the prediction model")
    liq = VAL.tail(60).median()
    i = len(AC) - 1
    raw = pd.DataFrame(index=AC.columns)
    raw["mom"] = AC.iloc[i - 21] / AC.iloc[max(i - 252, 0)] - 1
    raw["rev"] = AC.iloc[i] / AC.iloc[i - 21] - 1
    raw["vol"] = AC.ffill().pct_change(fill_method=None).tail(60).std()
    raw["hi"] = AC.iloc[i] / AC.tail(250).max()
    raw["liq"] = liq
    month = asof.month if asof.day <= 15 else asof.month % 12 + 1  # the month the next ~21 sessions mostly cover
    raw["season_month"] = month
    seas = model()["seasonality"]
    raw["seas"] = [(seas.get(s) or {}).get(str(month), [np.nan])[0] for s in raw.index]
    raw["seas_n"] = [(seas.get(s) or {}).get(str(month), [0, 0, 0])[1] for s in raw.index]
    raw["seas_pos"] = [(seas.get(s) or {}).get(str(month), [0, 0, 0])[2] for s in raw.index]
    rn = _results_now(res, d, asof)
    for c in rn.columns:
        raw[c] = rn[c]
    for c in ("sue", "ear", "good"):
        if c not in raw:
            raw[c] = np.nan
    u = liq[liq >= min_value].sort_values(ascending=False).head(n).index
    uni = raw.loc[raw.index.intersection(u)].copy()
    rk = uni[FEATS].rank(pct=True).fillna(0.5)
    w = np.array(model()["weights"])
    uni["score"] = (rk[FEATS].values - 0.5) @ w
    uni["decile"] = (pd.qcut(uni["score"].rank(method="first"), 10, labels=False) + 1).astype(int)
    for c in FEATS:
        uni["rk_" + c] = rk[c]
    raw.attrs["asof"] = asof
    uni.attrs["asof"] = asof
    return uni, raw


def score_one(sym: str, uni: pd.DataFrame, raw: pd.DataFrame) -> dict | None:
    """The stock's ranks, score and decile vs today's universe (works for stocks outside it too)."""
    if sym not in raw.index:
        return None
    x = raw.loc[sym]
    inside = sym in uni.index
    rk = {}
    for c in FEATS:
        v = x.get(c)
        if v is None or pd.isna(v):
            rk[c] = 0.5
        elif inside:
            rk[c] = float(uni.loc[sym, "rk_" + c])
        else:
            col = uni[c].dropna()
            rk[c] = float((col < v).mean() + 0.5 * (col == v).mean()) if len(col) else 0.5
    w = np.array(model()["weights"])
    score = float(np.array([rk[c] - 0.5 for c in FEATS]) @ w)
    if inside:
        dec = int(uni.loc[sym, "decile"])
    else:
        dec = int(min(10, max(1, 1 + int((uni["score"] < score).mean() * 10))))
    contrib = {c: float(w[i] * (rk[c] - 0.5)) for i, c in enumerate(FEATS)}
    return {"sym": sym, "inside": inside, "rk": rk, "score": score, "decile": dec, "outlook": OUTLOOK[dec],
            "contrib": contrib, "raw": {k: (None if pd.isna(v) else v) for k, v in x.items()},
            "cal": model()["calibration"][str(dec)], "asof": raw.attrs.get("asof")}


# ---------------------------------------------------------------- plain-words reasons
def _pct_better(r: float) -> str:
    return f"better than {r * 100:.0f}% of the 150 most traded stocks"


def reasons(p: dict) -> tuple[list[str], list[str]]:
    """(for, against): the biggest contributions first, with the actual numbers."""
    raw, rk = p["raw"], p["rk"]
    txt = {}
    if raw.get("sue") is not None:
        eps, ly = raw.get("eps"), raw.get("eps_ly")
        lab = (raw.get("r_label") or "latest result").strip()
        txt["sue"] = (f"Latest result ({lab}, {raw.get('r_date')}): EPS {eps:,.2f} vs {ly:,.2f} a year earlier"
                      + (f", a surprise {_pct_better(rk['sue'])}" if rk["sue"] >= 0.5 else ", weaker than most stocks' latest results"))
    else:
        txt["sue"] = "No result in the last 120 days: the model has no fresh profit news to go on."
    if raw.get("ear") is not None:
        txt["ear"] = f"Price reaction on the results day: {raw['ear'] * 100:+.1f}%."
    if raw.get("good") is not None:
        txt["good"] = ("The latest result was a strong one (profit up 50%+ or back to profit)." if raw["good"] >= 1 else
                       "The latest result was not a strong one.")
    if raw.get("mom") is not None:
        txt["mom"] = f"12-month trend (leaving out the last month): {raw['mom'] * 100:+.0f}%, " + (
            _pct_better(rk["mom"]) if rk["mom"] >= 0.5 else f"weaker than {(1 - rk['mom']) * 100:.0f}% of them") + "."
    if raw.get("rev") is not None and abs(raw["rev"]) > 0.05:
        txt["rev"] = (f"Last month {raw['rev'] * 100:+.1f}%: " + ("after a sharp rise, stocks tend to give a little back."
                      if raw["rev"] > 0 else "after a sharp fall, stocks tend to bounce a little."))
    if raw.get("vol") is not None:
        txt["vol"] = (f"Daily swings about {raw['vol'] * 100:.1f}%: "
                      + ("calmer than most; calm stocks did better." if rk["vol"] <= 0.5 else
                         "jumpier than most; jumpy stocks did worse."))
    if raw.get("hi") is not None:
        gap = (1 - raw["hi"]) * 100
        where = "at its 52-week high" if gap < 1 else f"{gap:.0f}% below its 52-week high"
        txt["hi"] = (f"Price {where}, closer to the high than {rk['hi'] * 100:.0f}% of the 150 most traded stocks: "
                     "stocks near their highs kept doing better." if rk["hi"] >= 0.5 else
                     f"Price {where}, further down than most: stocks far below their highs kept lagging "
                     "(on PSX a fall is not a discount).")
    if raw.get("seas") is not None and raw.get("seas_n"):
        mo = MONTHS[int(raw["season_month"]) - 1]
        txt["seas"] = (f"{mo} in the past {int(raw['seas_n'])} years: beat the market {int(raw['seas_pos'])} times, "
                       f"{raw['seas'] * 1:+.1f}% on average.")
    pos = sorted([c for c in FEATS if p["contrib"][c] > 0.0004 and c in txt], key=lambda c: -p["contrib"][c])
    neg = sorted([c for c in FEATS if p["contrib"][c] < -0.0004 and c in txt], key=lambda c: p["contrib"][c])
    if raw.get("sue") is None and "sue" not in neg:
        neg.append("sue")
    for side in (pos, neg):  # the latest result always shows, first on its side
        if "sue" in side:
            side.remove("sue")
            side.insert(0, "sue")
    return [txt[c] for c in pos[:4]], [txt[c] for c in neg[:4]]


def warnings(p: dict, kse_gap: float | None = None, news: dict | None = None, lock_dn: bool = False,
             vol_day: float | None = None) -> tuple[list[str], str | None]:
    """(warning lines, cap) where cap is the highest outlook allowed."""
    from . import newsrisk
    w, cap = [], None
    negs = (news or {}).get("negative") or []
    comp = [it for it in negs if it.get("scope") == "company"]
    if comp:  # only the company's own negative news caps the outlook
        w.append(f"Company news risk: {newsrisk.line(comp[0], 110)}. The model cannot see this; outlook held at "
                 "Neutral at best.")
        cap = "Neutral"
    elif negs:
        w.append(f"Sector news to check: {newsrisk.line(negs[0], 110)}.")
    hi = p["raw"].get("hi")
    if hi is not None and hi <= 0.75 and (kse_gap is None or kse_gap > -0.15):
        w.append(f"Down {(1 - hi) * 100:.0f}% from its high while the market is not in a sell-off: stocks falling on their "
                 "own lagged other stocks by 7.1% a year (tested 2011-2026). Not a dip to buy on that alone.")
        cap = cap or "Neutral"
    if lock_dn:
        w.append("Closed at the lower price limit: a tested warning (72% did worse over 2 weeks in our live record).")
        cap = "Neutral" if cap is None else cap
    seas, n, pos = p["raw"].get("seas"), p["raw"].get("seas_n") or 0, p["raw"].get("seas_pos") or 0
    if seas is not None and n >= 6 and seas <= -2 and pos <= n * 0.3:
        w.append(f"{MONTHS[int(p['raw']['season_month']) - 1]} has been a bad month for it: beat the market only "
                 f"{int(pos)} of {int(n)} years ({seas:+.1f}% on average).")
    if vol_day and vol_day >= 6:
        w.append(f"Moves about {vol_day:.0f}% a day: the odds are averages and single outcomes swing widely.")
    if not p["inside"]:
        w.append("Less traded than the 150 stocks the model was tested on: treat the odds as less reliable.")
    return w, cap


def apply_cap(outlook: str, cap: str | None) -> str:
    if not cap:
        return outlook
    return STEPS[min(STEPS.index(outlook), STEPS.index(cap))]


# ---------------------------------------------------------------- the AI explanation (cannot change the odds)
PROMPT = """You are a senior equity analyst at a Karachi brokerage writing for retail investors on WhatsApp.
Below are the facts about {name} ({sym}), sector {sector}: first what a tested statistical model found (outlook
"{outlook}" with its odds), then the full research file (fundamentals, valuation and fair values, balance sheet,
results, chart read and patterns, positioning and flows, broker notes, filings, insider trades, news, market).
You may NOT change the outlook or the odds and must not give buy/sell advice.

Write in plain, natural English (short sentences, no hype, no jargon, never say "the model" more than once):
1. "meaning": 2-3 sentences on what all of it adds up to for this company right now, linking the sector's current
   drivers, the latest results and the valuation.
2. "blind_spot": one sentence on anything in the facts (news, an event date, the balance sheet, a sector change) that
   the numbers cannot see and that could make the odds wrong; empty string if nothing.
3. "watch": one sentence naming the next thing to watch (a date, a result, a price or a sector reading from the facts).
4. Your OWN independent view of the stock against the KSE-100 over the next 3 months, from the whole file:
   "own_view": "outperform" | "neutral" | "underperform", "own_conf": 1-5, "own_why": one sentence.
   This is logged and scored separately to test whether your reading adds to the model; be honest, neutral is fine.
Use ONLY numbers that appear in the facts. Return JSON with the keys meaning, blind_spot, watch, own_view, own_conf, own_why.

FACTS
{facts}
"""
VIEWS = ("outperform", "neutral", "underperform")


def explain(cfg: dict, sym: str, name: str, sector: str, outlook: str, facts: str, call=None) -> dict:
    from . import analysis
    try:
        res = (call or (lambda q: analysis._call(cfg, q, timeout=120, research=True)))(
            PROMPT.format(sym=sym, name=name, sector=sector or "-", outlook=outlook, facts=facts[:22000]))
    except Exception as e:  # noqa: BLE001
        log.warning("prediction explanation for %s failed: %s", sym, e)
        return {}
    if not isinstance(res, dict):
        return {}
    out = {k: analysis._checked(res.get(k), facts) for k in ("meaning", "blind_spot", "watch", "own_why")}
    bad = ("buy now", "sell now", "guaranteed", "will surely", "must buy", "strong buy")
    out = {k: v for k, v in out.items() if v and not any(b in v.lower() for b in bad)}
    view = str(res.get("own_view") or "").strip().lower()
    try:
        conf = int(res.get("own_conf"))
    except (TypeError, ValueError):
        conf = None
    if view in VIEWS and conf and 1 <= conf <= 5:
        out.update(own_view=view, own_conf=conf)
    else:
        out.pop("own_why", None)
    return out


# ---------------------------------------------------------------- the card
def _odds(cal: dict) -> list[tuple]:
    return [("Beat market, 1 month", f"{cal['beat1']:.0f}%", 1 if cal["beat1"] >= 50 else -1 if cal["beat1"] < 42 else None,
             f"avg {cal['avg1']:+.1f}% vs others"),
            ("Beat market, 3 months", f"{cal['beat3']:.0f}%", 1 if cal["beat3"] >= 50 else -1 if cal["beat3"] < 42 else None,
             f"avg {cal['avg3']:+.1f}%, median {cal['med3']:+.1f}%"),
            ("Usual range, 3 months", f"{cal['p10_3']:+.0f}% to {cal['p90_3']:+.0f}%", None, "8 in 10 outcomes")]


def card_spec(sym: str, name: str, sector: str, price: float | None, p: dict, outlook: str, rs: tuple, warns: list,
              sv: dict, ai: dict, lt: list, record: str = "", extra_rows: list | None = None) -> dict:
    from . import sectorview
    cal = p["cal"]
    rows = [("Outlook", f"{outlook}: score in the {_ord(p['decile'])} tenth of the 150 most traded stocks"
             + (" (held down by the warnings below)" if outlook != p["outlook"] else ""), "", SIGN[outlook])]
    for x in rs[0][:3]:
        rows.append(("For", x, "", 1))
    for x in rs[1][:3]:
        rows.append(("Against", x, "", -1))
    for x in warns[:3]:
        rows.append(("Warning", x, "", -1))
    for i, x in enumerate(sectorview.lines(sv, 4)[:4]):
        rows.append(((sv.get("name") or "Sector").split(" ")[0] if i == 0 else "", x, "", None))
    for x in lt[:2]:
        rows.append(("Long term", x, "", None))
    for lab_, x in (extra_rows or [])[:4]:
        rows.append((lab_, x, "", None))
    if ai.get("own_view"):
        rows.append(("AI read", f"{ai['own_view'].capitalize()} vs the KSE-100 over 3 months, confidence {ai['own_conf']}/5"
                     + (f": {ai['own_why']}" if ai.get("own_why") else "") + " (on trial, not counted in the outlook)", "", None))
    why = " ".join(x for x in (ai.get("meaning"), ai.get("blind_spot"), ai.get("watch")) if x) or (
        "How to use it: Strong and Positive stocks beat the market more often than not in the test; Weak and Avoid "
        "lagged in most years. It is a ranking for the next 1-3 months, refreshed with every result and price move.")
    extra = ["Model: results surprise and reaction, 12-month trend, calmness, distance to the 52-week high and the "
             "stock's own calendar, tested on 2016-2026 years it never saw (top 20 +12.6% a year over other stocks, "
             "11 of 11 years; bottom 20 -10.6%). Odds are what this tenth did in that test, not a promise."]
    if record:
        extra.append(record)
    return {"theme": "psx", "kicker": "Prediction · odds from history",
            "title": f"{name} ({sym}): {outlook.lower()}" + (f" at Rs {price:,.2f}" if price else ""),
            "stats": _odds(cal), "rows_title": "Why", "rows": rows,
            "why_title": "What it means" if ai else "How to read it", "why": why,
            "extra_title": "How the odds were found", "extra": extra,
            "source": "PSX prices and results (scstrade), SBP, PBS, Karachi Stocks; own model"}


def _ord(n: int) -> str:
    return {1: "lowest", 10: "highest"}.get(n, {2: "2nd", 3: "3rd"}.get(n, f"{n}th"))


def long_term(sym: str, p: dict, kse_gap: float | None, fv: dict | None = None) -> list[str]:
    """What a long-term buyer should know (tested facts only)."""
    out = []
    hi = p["raw"].get("hi")
    if hi is not None and hi <= 0.75:
        if kse_gap is not None and kse_gap <= -0.15:
            out.append(f"It is {(1 - hi) * 100:.0f}% below its high in a market-wide sell-off: such stocks did about as well as "
                       "the market over the next year (tested); a market fall of 25%+ was followed by +30% on average, but it is rare.")
        else:
            out.append("For dip buyers: a stock falling on its own lagged the market by 7.1% a year (tested); quality "
                       "and value, not the size of the fall, is what paid over years.")
    if fv and fv.get("pb") is not None:
        out.append(f"Price to book {fv['pb']:.2f}x: the cheapest fifth by P/B beat the dearest by 8.7% a year (tested 2012-2025).")
    return out


# ---------------------------------------------------------------- data + run
def load(now: datetime | None = None):
    """(df, res, sectors, kse_gap) the same way deepreport.build_data does."""
    from . import earnings, prices
    from .signals import features
    now = now or now_pkt()
    raw = prices.update_live(now)
    if raw.empty:
        raise RuntimeError("no price data")
    meta = prices.meta(sorted(raw["sym"].unique()))
    df = features(prices.adjust(raw), meta)
    res = earnings.current(sorted(df["sym"].unique()))
    sectors = raw.attrs.get("sectors") or prices.universe()[1]
    kse_gap = None
    try:
        k = prices.index_history(now.replace(tzinfo=None) - pd.Timedelta(days=400))
        kse_gap = float(k.iloc[-1] / k.tail(250).max() - 1)
    except Exception:  # noqa: BLE001
        log.warning("prediction: KSE-100 history unavailable")
    return df, res, sectors, kse_gap


def facts_text(sym, name, sector, price, p, outlook, rs, warns, sv, news, lt) -> str:
    from . import sectorview
    cal = p["cal"]
    L = [f"{name} ({sym}), sector {sector}, price Rs {price:,.2f}" if price else f"{name} ({sym}), sector {sector}",
         f"Outlook {outlook}; score tenth {p['decile']} of 10; beat the market over 1 month {cal['beat1']}%, over 3 months "
         f"{cal['beat3']}% (average {cal['avg3']}%, median {cal['med3']}%)"]
    L += ["For: " + x for x in rs[0]] + ["Against: " + x for x in rs[1]] + ["Warning: " + x for x in warns]
    L += ["Sector driver: " + x for x in sv.get("drivers") or []]
    L += ["Sector now: " + x for x in sectorview.lines(sv, 8)]
    L += ["Long term: " + x for x in lt]
    for it in (news or {}).get("items", [])[:8]:
        L.append(f"News {it.get('date')}: {it.get('title')} ({it.get('source')}; {it.get('scope')}, tone {it.get('tone')})")
    return "\n".join(L)


def predict(cfg: dict, sym: str, data=None, news_fn=None, ai_call=None, today: datetime | None = None,
            ai: bool = True, dossier_fn=None) -> dict:
    """Everything for one stock's prediction card (no sending)."""
    from . import newsrisk, sectorview
    df, res, sectors, kse_gap = data or load()
    uni, raw = table(df, res)
    p = score_one(sym, uni, raw)
    if p is None:
        raise RuntimeError(f"{sym}: no price history")
    last = df[df["sym"] == sym].sort_values("date").iloc[-1]
    price = float(last["c"])
    sector = (sectors.get(sym) or "").strip()
    name = sym
    try:
        from .tradecard import _name
        name = _name(sym) or sym
    except Exception:  # noqa: BLE001
        pass
    news = None
    try:
        sec, peers = newsrisk.sector_of(sym)
        news = (news_fn or newsrisk.check)(sym, name, sec or sector, peers)
    except Exception:  # noqa: BLE001
        log.warning("prediction: news check for %s failed", sym)
    warns, cap = warnings(p, kse_gap, news, bool(last.get("lock_dn")), (p["raw"].get("vol") or 0) * 100 * 1.25)
    outlook = apply_cap(p["outlook"], cap)
    rs = reasons(p)
    sv = sectorview.view(sym, sector, df, res, sectors, today=today)
    lt = long_term(sym, p, kse_gap)
    facts = facts_text(sym, name, sector, price, p, outlook, rs, warns, sv, news, lt)
    use_ai = ai and (cfg.get("predict") or {}).get("ai", True)
    extra_rows: list = []
    try:  # how many of the six proven checks agree (agree.py): tested step by step, more agreement = better odds
        from . import agree
        aw = agree.words(agree.lookup(sym))
        if aw:
            extra_rows.append(("Checks", aw))
            facts += "\n\nAGREEMENT SCORE\n" + aw
    except Exception:  # noqa: BLE001
        log.exception("prediction: agreement score for %s failed", sym)
    try:  # Buffett quality rules (longterm.py, tested 2010-2021 cohorts held 5 years): a long-term view, no vote
        from . import longterm
        bx = longterm.for_stock(sym, price, sector)
        if bx:
            mv = longterm.median_val()
            extra_rows.append(("Quality", f"{bx['checks']}/5 Buffett rules ({longterm.verdict(bx, mv).lower()}); "
                               + (f"{'earnings' if bx['fin'] else 'owner-earnings'} yield {bx['val'] * 100:.1f}%"
                                  if bx.get("val") is not None else "")
                               + " (5-year view, not part of the 3-month odds)"))
            facts += "\n\nLONG-TERM QUALITY\n" + "\n".join(longterm.lines(bx, mv))
    except Exception:  # noqa: BLE001
        log.exception("prediction: quality rules for %s failed", sym)
    if use_ai:
        try:  # the Research Lab's full file on the stock (fundamentals, fair value, chart, flows, brokers, news ...)
            from . import lab, ta as ta_mod
            full = (dossier_fn or lab.note_analysis)(sym, cfg) or {}
            fv, ch = full.get("fv") or {}, full.get("chart") or {}
            if fv.get("right"):
                from . import rightprice
                extra_rows.append(("Value", rightprice.headline(fv["right"]) + " (12-month view, not part of the 3-month odds)"))
            cl = ta_mod.lines(ch) if ch else []
            if cl:
                extra_rows.append(("Chart", cl[0]))
            if full.get("text"):
                facts += "\n\nFULL RESEARCH FILE\n" + full["text"]
        except Exception:  # noqa: BLE001
            log.exception("prediction: research file for %s failed", sym)
    expl = explain(cfg, sym, name, sector, outlook, facts, call=ai_call) if use_ai else {}
    if use_ai:  # visible in the run log, so a silent AI failure is noticed
        log.info("prediction %s: AI read %s (facts %d chars)", sym,
                 ", ".join(sorted(expl)) if expl else "EMPTY (AI unavailable, or nothing passed the number check)",
                 len(facts))
    return {"sym": sym, "name": name, "sector": sector, "price": price, "p": p, "outlook": outlook, "reasons": rs,
            "warnings": warns, "sector_view": sv, "ai": expl, "long_term": lt, "news": news, "facts": facts,
            "extra_rows": extra_rows,
            "asof": f"{pd.Timestamp(p['asof']):%Y-%m-%d}"}


def caption(r: dict) -> str:
    cal = r["p"]["cal"]
    L = [f"<b>{esc(r['name'])} ({esc(r['sym'])}): {r['outlook'].lower()}</b>",
         esc(f"Odds from history: beat the market {cal['beat1']:.0f}% of the time over 1 month and {cal['beat3']:.0f}% over "
             f"3 months (average {cal['avg3']:+.1f}% vs other stocks; 8 in 10 outcomes between {cal['p10_3']:+.0f}% and "
             f"{cal['p90_3']:+.0f}%)."), ""]
    if r["ai"].get("meaning"):
        L += [esc(r["ai"]["meaning"]), ""]
    if r["reasons"][0]:
        L += ["<b>For</b>"] + [esc("- " + x) for x in r["reasons"][0][:3]] + [""]
    if r["reasons"][1] or r["warnings"]:
        L += ["<b>Against</b>"] + [esc("- " + x) for x in (r["reasons"][1][:3] + r["warnings"][:2])] + [""]
    if r["ai"].get("watch"):
        L += [esc("Watch: " + r["ai"]["watch"]), ""]
    if r["ai"].get("own_view"):
        L += [esc(f"AI's own read (on trial, not counted): {r['ai']['own_view']} over 3 months, confidence "
                  f"{r['ai']['own_conf']}/5."), ""]
    if r.get("house"):
        L += [f"<b>{esc(r['house'])}</b>", ""]
    L.append(esc(f"Prices to {r['asof']}. Odds, not promises. For information only, not investment advice."))
    return "\n".join(L)


# ---------------------------------------------------------------- logging + scoring
def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(path: Path, d: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, default=str), encoding="utf-8")


def excess(df: pd.DataFrame, sym: str, start: str, n: int, min_value: float = 2e6) -> float | None:
    """Return from the close of `start` over n sessions minus the average of liquid stocks over the same days."""
    AC = df.pivot(index="date", columns="sym", values="ac").sort_index()
    t0 = pd.Timestamp(start)
    if t0 not in AC.index or sym not in AC:
        return None
    i = AC.index.get_loc(t0)
    if i + n >= len(AC):
        return None
    VAL = df.pivot(index="date", columns="sym", values="val").sort_index()
    liq = VAL.iloc[max(0, i - 59):i + 1].median()
    u = liq[liq >= min_value].index
    r = (AC.iloc[i + n] / AC.iloc[i] - 1).clip(-0.9, 3)
    if pd.isna(r.get(sym)):
        return None
    return float(r[sym] - r[u].mean())


def log_prediction(r: dict) -> None:
    d = _read(LOG_FILE)
    rows = d.setdefault("rows", [])
    rows.append({"date": r["asof"], "sym": r["sym"], "decile": r["p"]["decile"], "outlook": r["outlook"],
                 "score": round(r["p"]["score"], 5), "ai_view": r["ai"].get("own_view"), "ai_conf": r["ai"].get("own_conf")})
    d["rows"] = rows[-2000:]
    _write(LOG_FILE, d)


def score_rows(df: pd.DataFrame, rows: list[dict]) -> None:
    for row in rows:
        for n in (21, 63):
            k = f"x{n}"
            if row.get(k) is None:
                v = excess(df, row["sym"], row["date"], n)
                if v is not None:
                    row[k] = round(v, 5)


def record_line(rows: list[dict]) -> str:
    sc = [r for r in rows if r.get("x21") is not None]
    if len(sc) < 10:
        return f"Live record: {len(rows)} predictions logged, too young to score (21 sessions needed)."
    up = [r["x21"] for r in sc if SIGN.get(r["outlook"]) == 1]
    dn = [r["x21"] for r in sc if SIGN.get(r["outlook"]) == -1]
    s = f"Live record ({len(sc)} scored at 1 month): "
    if up:
        s += f"Strong/Positive {np.mean(up) * 100:+.1f}% vs other stocks ({sum(x > 0 for x in up)}/{len(up)} beat)"
    if dn:
        s += f"; Weak/Avoid {np.mean(dn) * 100:+.1f}% ({sum(x < 0 for x in dn)}/{len(dn)} lagged)"
    ai_up = [r["x21"] for r in sc if r.get("ai_view") == "outperform"]
    ai_dn = [r["x21"] for r in sc if r.get("ai_view") == "underperform"]
    if len(ai_up) >= 5 and len(ai_dn) >= 5:
        s += (f". AI's own read: Outperform {np.mean(ai_up) * 100:+.1f}% vs Underperform {np.mean(ai_dn) * 100:+.1f}% "
              "(on trial)")
    return s + ". Small samples swing a lot; judge after months, not weeks."


def run(cfg: dict, syms: list[str], dry: bool = False) -> None:
    """/predict SYM[,SYM]: card + caption to the bot chat."""
    from .cards import alert_card
    from .telegram import Sender
    s = Sender(dry)
    try:
        data = load()
    except Exception as e:  # noqa: BLE001
        log.exception("prediction data failed")
        s.send_admin(f"<b>Prediction</b>\nCould not load the data: {esc(str(e))[:200]}")
        return
    lg = _read(LOG_FILE)
    try:
        score_rows(data[0], lg.get("rows", []))
        _write(LOG_FILE, lg)
    except Exception:  # noqa: BLE001
        log.exception("prediction scoring failed")
    rec = record_line(lg.get("rows", []))
    for sym in syms[:3]:
        sym = sym.strip().upper()
        try:
            r = predict(cfg, sym, data)
            from . import houseview
            r["house"] = houseview.line_for(sym)
        except Exception as e:  # noqa: BLE001
            log.exception("prediction for %s failed", sym)
            s.send_admin(f"<b>Prediction {esc(sym)}</b>\nCould not be made: {esc(str(e))[:200]}")
            continue
        spec = card_spec(sym, r["name"], r["sector"], r["price"], r["p"], r["outlook"], r["reasons"], r["warnings"],
                         r["sector_view"], r["ai"], r["long_term"], rec, r.get("extra_rows"))
        png = alert_card(cfg, spec, now_pkt())
        if dry:
            out = ROOT / "out"
            out.mkdir(exist_ok=True)
            (out / f"predict_{sym}.png").write_bytes(png)
            (out / f"predict_{sym}.txt").write_text(caption(r) + "\n\n" + r["facts"], encoding="utf-8")
        from .levelwatch import now_line
        live = now_line(sym, r["price"], r["asof"])
        full = caption(r) + (f"\n\n<b>{esc(live)}</b>" if live else "")
        cal = r["p"]["cal"]
        short = (f"<b>{esc(r['name'])} ({esc(sym)}): {r['outlook'].lower()}</b>\n"
                 + esc(f"Beat the market {cal['beat1']:.0f}% of the time over 1 month, {cal['beat3']:.0f}% over 3 months "
                       "(odds from history). Details below.")
                 + (f"\n{esc(live)}" if live else ""))
        s.send_admin_photo(png, short if len(full) > 1000 else full, name=f"predict_{sym}")
        if len(full) > 1000:
            s.send_admin(full)
        if not dry:
            log_prediction(r)
        log.info("prediction %s: %s (decile %d)", sym, r["outlook"], r["p"]["decile"])


# ---------------------------------------------------------------- monthly Top 20 / Avoid 20 (swing.scan, evening)
def monthly(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, s, force: bool = False) -> None:
    """First evening scan of a month: Top 20 and Avoid 20 to the bot chat, logged and scored."""
    if not (cfg.get("predict") or {}).get("monthly", True):
        return
    st = _read(LIST_FILE)
    month = f"{sess:%Y-%m}"
    lists = st.setdefault("lists", [])
    try:  # score earlier lists first
        for L in lists:
            for side in ("top", "avoid"):
                for n in (21, 63):
                    k = f"{side}_x{n}"
                    if L.get(k) is None:
                        vals = [excess(df, x, L["date"], n) for x in L[side]]
                        vals = [v for v in vals if v is not None]
                        if len(vals) >= len(L[side]) * 0.7 and vals:
                            L[k] = round(float(np.mean(vals)), 5)
    except Exception:  # noqa: BLE001
        log.exception("monthly list scoring failed")
    if st.get("month") == month and not force:
        _write(LIST_FILE, st)
        return
    from . import earnings
    try:
        res = earnings.current(sorted(df["sym"].unique()))
        uni, raw = table(df, res, sess)
    except Exception:  # noqa: BLE001
        log.exception("monthly prediction list failed")
        return
    top = uni.sort_values("score", ascending=False).head(20).index.tolist()
    avoid = uni.sort_values("score").head(20).index.tolist()
    scored = [L for L in lists if L.get("top_x63") is not None and L.get("avoid_x63") is not None]
    paused = len(scored) >= 6 and np.mean([L["top_x63"] - L["avoid_x63"] for L in scored]) <= 0
    lists.append({"date": f"{sess:%Y-%m-%d}", "top": top, "avoid": avoid, "paused": bool(paused)})
    st.update(month=month, lists=lists[-60:])
    _write(LIST_FILE, st)
    done = [L for L in lists if L.get("top_x21") is not None]
    rec = (f"Record so far ({len(done)} lists, 1 month later): Top {np.mean([L['top_x21'] for L in done]) * 100:+.1f}% vs "
           f"Avoid {np.mean([L['avoid_x21'] for L in done]) * 100:+.1f}% against other stocks." if done else
           "First lists: the live record starts next month.")
    head = "PAUSED (the live record went the wrong way; still logged)\n" if paused else ""
    txt = (f"<b>Model list for {sess:%B %Y}</b>\n{head}"
           f"Top 20 (highest odds over the next 1-3 months):\n{esc(', '.join(top))}\n\n"
           f"Avoid 20 (lowest odds):\n{esc(', '.join(avoid))}\n\n"
           + esc("Tested 2016-2026 on years it never saw: the top 20 beat other liquid stocks by 12.6% a year after costs "
                 "(11 of 11 years); the bottom 20 lagged by 10.6%. Each name is a 1-in-20 slice: hold the group, not one "
                 "stock. Refreshed on the first evening of each month. ") + esc(rec)
           + "\n" + esc("For information only, not investment advice."))
    if not (cfg.get("predict") or {}).get("send_top", True):   # 28 Dec 2026 (houseview.py): the Top 20 is logged and scored only
        from . import houseview
        careful, ours = houseview.split(avoid, houseview.load())
        s.send_admin("\n".join([f"<b>Avoid list for {sess:%B %Y}</b>", *([esc(head.strip())] if head else []), esc(", ".join(careful)), "",
                                esc("The lowest odds among the 150 most traded shares over the next 1 to 3 months. Tested 2016-2026 on years the "
                                    "model never saw: such a list lagged other liquid shares by 10.6% a year."),
                                *([esc(houseview.ours_line(ours))] if ours else []), "",
                                esc("A warning, not a sell call. For information only, not investment advice.")]))
        log.info("monthly avoid list %s sent (%d names, top list logged only)", month, len(avoid))
        return
    s.send_admin(txt)
    log.info("monthly prediction list %s sent (%d top, %d avoid)", month, len(top), len(avoid))
    try:
        st_txt = season_text(uni, raw, sess)
        if st_txt:
            s.send_admin(st_txt)
    except Exception:  # noqa: BLE001
        log.exception("monthly seasonal list failed")


SEASON_TESTED = ("Tested 2016-2026 on the most traded stocks (each stock's own past 5-10 years of this month, past "
                 "only): the best fifth beat the worst fifth by 1.3% a month (t 3.4, 59% of months, both halves); "
                 "stocks that lagged in this month almost every year lagged again (-1.2% a month vs other stocks).")


def season_text(uni: pd.DataFrame, raw: pd.DataFrame, sess: pd.Timestamp, n: int = 15) -> str | None:
    """The month's same-month list: the most traded stocks with the best and the worst record in this calendar
    month (seasonality table in predict_model.json; >= 5 years of history). Info for timing, one input of the model."""
    r = raw.reindex(uni.index)
    r = r[(r["seas_n"] >= 5) & r["seas"].notna()]
    if len(r) < 40:
        return None
    mo = MONTHS[int(r["season_month"].iloc[0]) - 1]
    best = r[r["seas"] >= r["seas"].quantile(0.8)]  # the tested top fifth, kept to the steady ones (6 in 10 years+)
    best = best[best["seas_pos"] >= best["seas_n"] * 0.6].sort_values("seas", ascending=False).head(n)
    worst = r[r["seas_pos"] <= r["seas_n"] * 0.2].sort_values("seas").head(n)
    fmt = lambda t: ", ".join(f"{x} ({t.loc[x, 'seas']:+.1f}%, {int(t.loc[x, 'seas_pos'])}/{int(t.loc[x, 'seas_n'])})"  # noqa: E731
                              for x in t.index)
    out = [f"<b>Same-month record for {mo}</b> (the 150 most traded stocks)",
           esc(f"Best in {mo}, steady ones of the top fifth (average vs the market, years beaten / years): {fmt(best)}")]
    if len(worst):
        out.append(esc(f"Lagged in {mo} in at least 4 of every 5 years: {fmt(worst)}"))
    out += [esc(SEASON_TESTED), esc("A timing input, not a reason on its own: the prediction model already counts it. "
                                    "For information only, not investment advice.")]
    return "\n".join(out)
