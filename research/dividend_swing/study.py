"""Teacher's dividend swing strategy, tested on PSX 2011-2026 (data/history_2010.csv.gz + data/results.csv.gz).

Claims from the lecture (Dec 2026, Roman Urdu transcript):
  1. Value anchor: a dividend stock should trade at 10x its annual dividend (MCB Rs 36 -> 360, UBL Rs 32 -> 320).
     Buy at or below it (in tranches, more on bad news); sell when the price reaches last year's peak with no
     dividend increase and no fundamental change (MCB 425-430).
  2. Before the dividend meeting / book closure the stock peaks (people buy for the dividend): sell there.
  3. After the ex-date the stock falls MORE than the dividend (Rs 4 dividend -> Rs 6-7 fall; BAFL Rs 1.5 -> Rs 6),
     so selling before and buying back after beats collecting the dividend.
  4. Swing the range several times a quarter instead of waiting for one quarterly dividend.

Everything point in time. Prices: raw closes; PSX's reference price ('ref' = previous close minus the cash dividend,
or divided by the bonus factor on an ex-date) gives the total return of a day: c / ref - 1.
Yardstick: equal-weight average daily total return of liquid stocks (20-day median value traded >= Rs 10m).
Costs: 0.25% a side (Large-cap round trip 0.5%, as in backtest.DEFAULT_COST). Dividend withholding tax 15%.
Run: python research/dividend_swing/study.py  (about 2-4 minutes)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.pf.data import POLICY  # noqa: E402

LIQ = 10e6          # Rs 10m a day, 20-day median
SIDE = 0.0025       # cost a side
WHT = 0.15          # tax on cash dividends (filer)
FACES = (1, 2, 2.5, 3, 5, 10, 25, 50, 100)
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)


def band(d: pd.Series) -> np.ndarray:
    return np.where(d < "2020-01-20", 0.05, np.where(d < "2024-06-10", 0.075, 0.10))


def load() -> pd.DataFrame:
    h = pd.read_csv(ROOT / "data/history_2010.csv.gz")
    h = h.sort_values(["sym", "date"]).reset_index(drop=True)
    same = h["sym"].values[1:] == h["sym"].values[:-1]
    h["pc"] = np.r_[np.nan, np.where(same, h["c"].values[:-1], np.nan)]
    h["pdate"] = np.r_[None, np.where(same, h["date"].values[:-1], None)]
    lim = np.maximum(band(h["date"]), 1.0 / h["ref"].clip(lower=0.01)) + 0.006
    r_ref = h["c"] / h["ref"] - 1
    r_pc = h["c"] / h["pc"] - 1
    ok_ref = (h["ref"] > 0) & (r_ref.abs() <= lim)
    ok_pc = r_pc.abs() <= lim
    h["tr"] = np.where(ok_ref, r_ref, np.where(ok_pc, r_pc, np.nan))
    h["gap"] = h["ref"] / h["pc"]
    h["val"] = h["c"] * h["v"]
    h["adtv"] = h.groupby("sym")["val"].transform(lambda s: s.rolling(20, min_periods=10).median().shift(1))
    h["liq"] = h["adtv"] >= LIQ
    mk = h[h["liq"] & h["tr"].notna()].groupby("date")["tr"].mean().rename("mkt")
    h = h.merge(mk, left_on="date", right_index=True, how="left")
    h["mkt"] = h["mkt"].fillna(0.0)
    h["ex"] = h["tr"].fillna(0) - h["mkt"]
    return h


def dividends(h: pd.DataFrame) -> pd.DataFrame:
    """Cash-dividend ex-dates: the reference price fell by a rupee amount matching an announced cash dividend."""
    res = pd.read_csv(ROOT / "data/results.csv.gz")
    res = res[res["div"] > 0][["sym", "date", "div", "bonus"]].rename(columns={"date": "ann"})
    res["ann"] = pd.to_datetime(res["ann"])
    g = h[(h["gap"] < 0.997) & (h["gap"] > 0.5) & h["pc"].notna()].copy()
    g["row"] = g.index.values
    g["dt"] = pd.to_datetime(g["date"])
    g = g.sort_values("dt")
    m = pd.merge_asof(g, res.sort_values("ann"), left_on="dt", right_on="ann", by="sym", direction="backward",
                      tolerance=pd.Timedelta(days=75), allow_exact_matches=False)
    m = m[m["div"].notna() & ~(m["bonus"] > 0)].copy()
    m["dps"] = m["pc"] - m["ref"]
    face = m["dps"] / (m["div"] / 100)
    near = np.min([np.abs(face / f - 1) for f in FACES], axis=0)
    m = m[(near < 0.04) & (m["dps"] > 0)].copy()
    m["dy"] = m["dps"] / m["pc"]
    # announcement row: first trading row of the same stock on or after the announcement date
    first = h.reset_index().groupby("sym")
    pos = {s: (g_["date"].values, g_["index"].values) for s, g_ in first}
    ann_rows = []
    for s, a in zip(m["sym"], m["ann"]):
        d, ix = pos[s]
        k = np.searchsorted(d, a.strftime("%Y-%m-%d"))
        ann_rows.append(ix[k] if k < len(ix) else -1)
    m["ann_row"] = ann_rows
    return m.reset_index(drop=True)


def path(h: pd.DataFrame, row: int, lo: int, hi: int) -> pd.DataFrame | None:
    a, b = row + lo, row + hi
    if a < 0 or b >= len(h):
        return None
    w = h.iloc[a:b + 1]
    if (w["sym"].values != h["sym"].values[row]).any():
        return None
    return w


def cum(x: np.ndarray) -> float:
    return float(np.prod(1 + np.nan_to_num(x)) - 1)


def event_table(h: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    out = []
    c, o, lo_, ex_, mk, tr = (h[k].values for k in ("c", "o", "l", "ex", "mkt", "tr"))
    for e in ev.itertuples():
        r, ar = e.row, e.ann_row
        if ar < 0 or not (0 < r - ar <= 40) or h["sym"].values[ar] != e.sym:
            continue
        if path(h, r, -60, 40) is None:
            continue
        w = path(h, r, 1, 40)
        if (w["gap"] < 0.997).any():   # another adjustment inside the window: skip (bonus, next dividend)
            continue
        pc, dps = e.pc, e.dps
        rec = dict(sym=e.sym, date=e.date, ann=str(e.ann.date()), dps=dps, dy=e.dy, pc=pc, liq=bool(h["liq"].values[r - 1]),
                   gap_days=r - ar, yr=int(e.date[:4]))
        # ex-day: how many dividends the price fell (close and open); excess return of the ex-day itself
        rec["fall_close"] = (pc - c[r]) / dps
        rec["fall_open"] = (pc - o[r]) / dps
        rec["fall_low"] = (pc - lo_[r]) / dps
        rec["exday_ex"] = ex_[r]
        # windows of excess return (total return minus the liquid market)
        rec["pre20_ann"] = cum(ex_[ar - 20:ar])          # 20 sessions before the announcement
        rec["ann_to_cum"] = cum(ex_[ar:r])               # announcement day to the last day with the dividend
        rec["pre10_ex"] = cum(ex_[r - 10:r])
        rec["post5"] = cum(ex_[r:r + 5])                 # ex-day + 4
        rec["post20"] = cum(ex_[r + 1:r + 21])
        rec["post40"] = cum(ex_[r + 1:r + 41])
        # the teacher's picture: highest close in the 10 sessions before the ex-date vs lowest close in 20 after
        pk = c[r - 10:r].max()
        tg = c[r:r + 20].min()
        rec["peak_trough"] = (pk - tg) / dps
        # placebo: the same windows 60 sessions earlier (no dividend inside), measured in the same rupees
        pk0 = c[r - 70:r - 60].max()
        tg0 = c[r - 60:r - 40].min()
        rec["peak_trough_placebo"] = (pk0 - tg0) / dps
        # strategies, Rs 1 at the close of the last cum-dividend day (pc); end values at ex+20 and ex+40
        for end in (20, 40):
            ce = c[r + end]
            hold = (ce + dps * (1 - WHT)) / pc
            rec[f"hold{end}"] = hold - 1
            # V1 sell cum close, buy back at the ex-day close
            rec[f"v1_{end}"] = (1 - SIDE) ** 2 * ce / c[r] - hold
            # V3 sell cum close, buy back at ex+5 close
            rec[f"v3_{end}"] = (1 - SIDE) ** 2 * ce / c[r + 5] - hold
            # V2 sell cum close, limit buy at pc - 1.5 x dividend within 20 sessions, else back in at ex+20 close
            lim = pc - 1.5 * dps
            hit = np.where(lo_[r:r + 20] <= lim)[0]
            if len(hit):
                k = r + hit[0]
                px = min(o[k], lim) if o[k] <= lim else lim
                rec[f"v2_fill_{end}"] = 1
            else:
                px = c[r + 20]
                rec[f"v2_fill_{end}"] = 0
            rec[f"v2_{end}"] = (1 - SIDE) ** 2 * ce / px - hold
            # V4 sell at the announcement-day close (the 'peak before the meeting'), buy back at the ex-day close
            hold_a = (ce + dps * (1 - WHT)) / c[ar]
            rec[f"v4_{end}"] = (1 - SIDE) ** 2 * ce / c[r] - hold_a
        out.append(rec)
    return pd.DataFrame(out)


def summ(s: pd.Series) -> str:
    s = s.dropna()
    if len(s) < 5:
        return f"n {len(s)}"
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    return f"n {len(s):5d}  avg {s.mean()*100:+6.2f}%  median {s.median()*100:+6.2f}%  pos {(s > 0).mean()*100:4.0f}%  t {t:+5.2f}"


def ratio(s: pd.Series) -> str:
    s = s.dropna()
    return f"n {len(s):5d}  avg {s.mean():5.2f}x  median {s.median():5.2f}x  >1x {(s > 1).mean()*100:4.0f}%  >1.5x {(s > 1.5).mean()*100:4.0f}%"


def policy_rate(dates: pd.Series) -> np.ndarray:
    p = pd.DataFrame(POLICY, columns=["d", "r"])
    return p["r"].values[np.searchsorted(p["d"].values, dates.values, side="right") - 1]


def yield_panel(h: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """Month-end rows: trailing 12-month dividend (sum of ex-date amounts), yield, own 3-year median yield, forward
    excess total returns 63 / 126 / 252 sessions, 52-week high, dividend raised vs a year ago."""
    h = h.copy()
    h["dt"] = pd.to_datetime(h["date"])
    h["me"] = h["dt"].dt.to_period("M")
    last = h.groupby(["sym", "me"]).tail(1).index.values
    rows = []
    evs = {s: g.sort_values("date") for s, g in ev.groupby("sym")}
    # bonus issues and splits (an ex-date adjustment that is not a cash dividend): older dividends are divided by
    # the same factor so the trailing dividend is per share of today (BAFL 1:1 bonus in April 2026)
    divrows = set(ev["row"].values)
    bz = h[(h["gap"] < 0.97) & (h["gap"] > 0.05) & ~h.index.isin(divrows)]
    bonus = {s: (g["date"].values, g["gap"].values) for s, g in bz.groupby("sym")}
    c, ex_ = h["c"].values, h["ex"].values
    hi250 = h.groupby("sym")["c"].transform(lambda s: s.rolling(250, min_periods=200).max()).values
    for r in last:
        s = h["sym"].values[r]
        if s not in evs or not h["liq"].values[r]:
            continue
        d = h["date"].values[r]
        g = evs[s]
        prev = g[g["date"] <= d]
        if prev.empty:
            continue
        d0 = (pd.Timestamp(d) - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
        d1 = (pd.Timestamp(d) - pd.Timedelta(days=730)).strftime("%Y-%m-%d")
        bd, bf = bonus.get(s, (np.array([]), np.array([])))
        adj = np.array([np.prod(bf[(bd > x) & (bd <= d)]) if len(bd) else 1.0 for x in prev["date"].values])
        amt = prev["dps"].values * adj
        dps12 = amt[prev["date"].values > d0].sum()
        dps_prev = amt[(prev["date"].values > d1) & (prev["date"].values <= d0)].sum()
        if dps12 <= 0 or dps_prev <= 0:     # consistent payer: paid in each of the last two years
            continue
        f = {}
        for n in (63, 126, 252):
            if r + n < len(h) and h["sym"].values[r + n] == s:
                f[f"f{n}"] = cum(ex_[r + 1:r + n + 1])
        rows.append(dict(sym=s, date=d, c=c[r], dps12=dps12, dps_prev=dps_prev, y=dps12 / c[r],
                         at_high=c[r] >= 0.98 * hi250[r] if not np.isnan(hi250[r]) else False, **f))
    p = pd.DataFrame(rows)
    p["dt"] = pd.to_datetime(p["date"])
    p["policy"] = policy_rate(p["date"])
    p["gapy"] = p["y"] * 100 - p["policy"]
    # own 3-year median yield (36 month-ends before, at least 12)
    p = p.sort_values(["sym", "dt"])
    p["y_med"] = p.groupby("sym")["y"].transform(lambda s: s.shift(1).rolling(36, min_periods=12).median())
    p["y_rel"] = p["y"] / p["y_med"]
    p["raised"] = p["dps12"] > p["dps_prev"] * 1.02
    return p


def bucket_table(p: pd.DataFrame, col: str, edges: list[float], labels: list[str]) -> pd.DataFrame:
    q = p.copy()
    q["b"] = pd.cut(q[col], edges, labels=labels)
    rows = []
    for b, g in q.groupby("b", observed=True):
        r = {"bucket": b, "months": len(g), "stocks": g["sym"].nunique()}
        for n in (63, 126, 252):
            s = g[f"f{n}"].dropna()
            r[f"{n}d avg"] = round(s.mean() * 100, 2)
            r[f"{n}d beat"] = round((s > 0).mean() * 100)
        s = g["f252"].dropna()
        early, late = g[g["dt"] < "2019-01-01"]["f252"].dropna(), g[g["dt"] >= "2019-01-01"]["f252"].dropna()
        r["252d 2011-18"] = round(early.mean() * 100, 2) if len(early) > 20 else None
        r["252d 2019-26"] = round(late.mean() * 100, 2) if len(late) > 20 else None
        yrs = g.dropna(subset=["f252"]).groupby(g["dt"].dt.year)["f252"].mean()
        r["years +"] = f"{(yrs > 0).sum()}/{len(yrs)}"
        rows.append(r)
    return pd.DataFrame(rows)


def range_trades(h: pd.DataFrame, p: pd.DataFrame, buy_y: float, how: str) -> pd.DataFrame:
    """The teacher's full rule on consistent payers, monthly decisions (decided at a month-end close, traded the next
    session's open is approximated by the month-end close + 0.25% cost a side):
      buy when the trailing yield >= buy_y ('abs': 10% = price <= 10x the dividend) or, 'rel', the yield is 20%+ above the
      stock's own 3-year median yield; sell when the price is within 2% of its 52-week high and the dividend was not
      raised, or when the yield drops to the sell level (abs 8% / rel own median); time limit 24 months.
    Return per trade = stock total return minus the liquid market over the holding months, after costs."""
    trades = []
    for s, g in p.sort_values("dt").groupby("sym"):
        g = g.reset_index(drop=True)
        hold = None
        for i, r in g.iterrows():
            if hold is None:
                cond = r["y"] >= buy_y if how == "abs" else (r["y_rel"] >= 1.2 if pd.notna(r["y_rel"]) else False)
                if cond:
                    hold = i
            else:
                months = i - hold
                sell = (r["at_high"] and not r["raised"]) or months >= 24
                sell = sell or (r["y"] <= 0.08 if how == "abs" else (pd.notna(r["y_rel"]) and r["y_rel"] <= 1.0))
                if sell:
                    trades.append((s, g.loc[hold, "date"], r["date"], months))
                    hold = None
    out = []
    idx = {(s, d): i for i, (s, d) in enumerate(zip(h["sym"].values, h["date"].values))}
    ex_ = h["ex"].values
    for s, d0, d1, m in trades:
        a, b = idx[(s, d0)], idx[(s, d1)]
        out.append(dict(sym=s, d0=d0, d1=d1, months=m, ret=cum(ex_[a + 1:b + 1]) - 2 * SIDE))
    return pd.DataFrame(out)


def main() -> None:
    h = load()
    ev = dividends(h)
    print(f"cash-dividend ex-dates found: {len(ev)}  stocks {ev['sym'].nunique()}  {ev['date'].min()} .. {ev['date'].max()}")
    t = event_table(h, ev)
    t = t[t["liq"] & (t["dy"] >= 0.01)]
    print(f"liquid events with a dividend of 1%+ of the price and clean windows: {len(t)}  stocks {t['sym'].nunique()}")
    print("\n=== 1. Ex-date: how far the price falls, in dividends (1.0x = exactly the dividend) ===")
    for k in ("fall_open", "fall_close", "fall_low"):
        print(f"{k:11s}", ratio(t[k]))
    print("ex-day excess return vs the market (positive = fell LESS than the dividend):", summ(t["exday_ex"]))
    for lo, hi in ((0.01, 0.03), (0.03, 0.05), (0.05, 1)):
        g = t[(t["dy"] >= lo) & (t["dy"] < hi)]
        print(f"  dividend {lo*100:.0f}-{hi*100:.0f}% of price: fall_close", ratio(g["fall_close"]), "| ex-day excess", summ(g["exday_ex"]))
    print("\n=== 2. Around the dividend: excess return vs liquid market ===")
    for k, lab in (("pre20_ann", "20 sessions before the announcement"), ("ann_to_cum", "announcement day to last cum day"),
                   ("pre10_ex", "10 sessions before the ex-date"), ("post5", "ex-day + next 4"),
                   ("post20", "21 sessions after (ex+1..ex+20)"), ("post40", "ex+1..ex+40")):
        print(f"{lab:40s}", summ(t[k]))
    print("\n=== 3. The teacher's picture: peak before vs trough after, in dividends ===")
    print("dividend window (peak 10 before, trough 20 after):", ratio(t["peak_trough"]))
    print("placebo, same windows 60 sessions earlier      :", ratio(t["peak_trough_placebo"]))
    print("\n=== 4. Sell before the ex-date and buy back vs hold and collect the dividend (after costs, dividend taxed 15%) ===")
    for v, lab in (("v1", "sell cum close, buy back ex-day close"), ("v3", "sell cum close, buy back ex+5 close"),
                   ("v2", "sell cum close, limit buy at 1.5x dividend lower, else ex+20"),
                   ("v4", "sell announcement close, buy back ex-day close")):
        for end in (20, 40):
            print(f"{lab:62s} end ex+{end}:", summ(t[f"{v}_{end}"]))
    print("limit at 1.5x dividend below filled in 20 sessions:", f"{t['v2_fill_20'].mean()*100:.0f}%")
    print("\n  by period (v1 and v2, end ex+20):")
    for lo, hi in (("2011", "2017"), ("2018", "2022"), ("2023", "2026")):
        g = t[(t["date"] >= lo) & (t["date"] <= hi + "-12-31")]
        print(f"  {lo}-{hi}: v1 {summ(g['v1_20'])} | v2 {summ(g['v2_20'])}")
    sec = json.load(open(ROOT / "data/history_2010.sectors.json"))
    t["sector"] = t["sym"].map(sec)
    banks = t[t["sector"] == "COMMERCIAL BANKS"]
    print("\n  commercial banks only (his stocks):")
    for k in ("fall_close",):
        print("  ", k, ratio(banks[k]))
    for k in ("ann_to_cum", "post20", "v1_20", "v2_20", "v4_20"):
        print(f"   {k:10s}", summ(banks[k]))
    runup = t[t["pre10_ex"] >= 0.05]
    print("\n  only when the stock ran up 5%+ vs the market in the 10 sessions before the ex-date (his 'peak'):")
    for k in ("post20", "v1_20", "v2_20"):
        print(f"   {k:10s}", summ(runup[k]))
    t.to_csv(Path(__file__).with_name("events.csv.gz"), index=False)

    print("\n=== 5. 10x dividend rule: yield buckets of consistent payers (paid in each of the last 2 years), forward excess total return ===")
    p = yield_panel(h, ev)
    p.to_csv(Path(__file__).with_name("panel.csv.gz"), index=False)
    print(f"month-end rows {len(p)}  stocks {p['sym'].nunique()}")
    print(bucket_table(p, "y", [0, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 1], ["<4%", "4-6%", "6-8%", "8-10%", "10-12%", "12-15%", "15%+"]).to_string(index=False))
    print("\n  yield minus the SBP policy rate (points):")
    print(bucket_table(p, "gapy", [-30, -8, -5, -3, -1, 1, 3, 30], ["< -8", "-8..-5", "-5..-3", "-3..-1", "-1..+1", "+1..+3", "> +3"]).to_string(index=False))
    print("\n  yield vs the stock's own 3-year median yield:")
    print(bucket_table(p.dropna(subset=["y_rel"]), "y_rel", [0, 0.7, 0.85, 1.0, 1.2, 1.5, 10], ["<0.7", "0.7-0.85", "0.85-1.0", "1.0-1.2", "1.2-1.5", "1.5+"]).to_string(index=False))
    print("\n  'sell at last year's peak with no dividend increase' (within 2% of the 52-week high):")
    for lab, g in (("at high, dividend NOT raised", p[p["at_high"] & ~p["raised"]]), ("at high, dividend raised", p[p["at_high"] & p["raised"]]),
                   ("not at high", p[~p["at_high"]])):
        print(f"   {lab:32s} 126d", summ(g["f126"]), "| 252d", summ(g["f252"]))
    print("\n=== 6. Full rule as trades (monthly decisions, costs included, vs liquid market over the hold) ===")
    for how, by in (("abs", 0.10), ("abs", 0.12), ("rel", None)):
        tr = range_trades(h, p, by or 0, how)
        if tr.empty:
            continue
        lab = f"buy at yield >= {by*100:.0f}%" if how == "abs" else "buy at yield 20%+ above own 3-yr median"
        print(f"{lab:42s}", summ(tr["ret"]), f" avg hold {tr['months'].mean():.1f} months, {tr['sym'].nunique()} stocks")
        for lo, hi in (("2011", "2018"), ("2019", "2026")):
            g = tr[(tr["d0"] >= lo) & (tr["d0"] <= hi + "-12-31")]
            print(f"   entries {lo}-{hi}:", summ(g["ret"]))
        tr.to_csv(Path(__file__).with_name(f"trades_{how}_{by}.csv"), index=False)


if __name__ == "__main__":
    main()
