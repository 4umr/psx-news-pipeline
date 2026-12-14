"""Sector rotation on the KSE-100 (point-in-time proxy, 2011-2026) and investor flows by sector (NCCPL, 2019-2026).

Sectors = equal-weight total return of the month's KSE-100 proxy members in the sector (sectors with 3+ members that
month); excess = sector minus the equal-weight proxy. Every rule is judged month by month, in both halves
(2011-18 / 2019-26) and against the number of ideas tried (about 60 here: a lone t of 2 is expected by chance).
1. Momentum / reversal: top 3 vs bottom 3 sectors by the past 1, 3, 6, 12 months (and 12 skipping the last month),
   held 1 and 3 months.
2. Persistence: does last year's best sector repeat; how long a sector stays in the top 3.
3. Lead-lag: does one sector's month predict another's next month (both halves, same sign).
4. Rate cycle: sector excess by SBP cycle (cutting / hiking / hold at the start of the month); 12 months after the first
   cut and the first hike of a cycle, cycle by cycle.
5. Market phase: sector excess when the KSE-100 is above / below its 10-month average; the 6 months after the market
   turns back up (recovery leaders), episode by episode.
6. Sector cheapness: median dividend yield of the sector's steady payers, top 3 vs bottom 3 sectors, next 12 months.
7. Flows: net buying by investor type per sector over 4 weeks (NCCPL weekly, scaled by the sector's value traded),
   top 3 vs bottom 3 sectors, next 4 and 13 weeks.
8. Sector seasonality: sector x calendar month cells with t >= 2 in both halves, vs what chance gives.
9. Does sector momentum help the dividend model: v2 picks in sectors with positive vs negative 6-month excess.
Run after kse.py: python research/dividend_swing/study9.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402
from pipeline.pf.data import POLICY, index_series  # noqa: E402

GROUP = {
    "COMMERCIAL BANKS": "Banks", "CEMENT": "Cement", "OIL & GAS EXPLORATION COMPANIES": "E&P",
    "OIL & GAS MARKETING COMPANIES": "OMC", "REFINERY": "Refinery", "POWER GENERATION & DISTRIBUTION": "Power",
    "FERTILIZER": "Fertilizer", "TECHNOLOGY & COMMUNICATION": "Tech", "AUTOMOBILE ASSEMBLER": "Autos",
    "AUTOMOBILE PARTS & ACCESSORIES": "Autos", "TEXTILE COMPOSITE": "Textile", "TEXTILE SPINNING": "Textile",
    "TEXTILE WEAVING": "Textile", "PHARMACEUTICALS": "Pharma", "FOOD & PERSONAL CARE PRODUCTS": "Food",
    "CHEMICAL": "Chemicals", "ENGINEERING": "Steel/Eng", "GLASS & CERAMICS": "Glass", "CABLE & ELECTRICAL GOODS": "Cables",
    "INV. BANKS / INV. COS. / SECURITIES COS.": "Inv cos", "INSURANCE": "Insurance", "PAPER, BOARD & PACKAGING": "Paper",
    "SUGAR & ALLIED INDUSTRIES": "Sugar", "TRANSPORT": "Transport", "REAL ESTATE INVESTMENT TRUST": "REIT/Property",
    "PROPERTY": "REIT/Property", "TOBACCO": "Food",
}
FLOW_SECTOR = {"CEMENT": "Cement", "COMMERCIAL BANKS": "Banks", "FERTILIZER": "Fertilizer", "FOOD & PERSONAL CARE PRODUCTS": "Food",
               "OIL & GAS EXPLORATION COMPANIES": "E&P", "OIL & GAS MARKETING COMPANIES": "OMC",
               "POWER GENERATION & DISTRIBUTION": "Power", "TECHNOLOGY & COMMUNICATION": "Tech", "TEXTILE COMPOSITE": "Textile"}


def tstat(x: np.ndarray, overlap: float = 1) -> float:
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x) / overlap)) if len(x) > 5 else np.nan


def line(x: pd.Series, overlap: float = 1) -> str:
    """Spread over the holding period (1 month, 3 months ...), one value per month-end."""
    x = x.dropna()
    a, b = x[x.index < "2019"], x[x.index >= "2019"]
    yrs = x.groupby(x.index.str[:4]).mean()
    return (f"{x.mean()*100:+5.2f} pts over the period, t {tstat(x.values, overlap):+5.2f}, positive {(x > 0).mean()*100:3.0f}%, "
            f"2011-18 {a.mean()*100:+5.2f} / 2019-26 {b.mean()*100:+5.2f}, years+ {(yrs > 0).sum()}/{len(yrs)}")


def build(h: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    x = h[h["member"] & (h["date"] >= "2011-06-01")].copy()
    x["grp"] = x["sector"].map(GROUP).fillna("Other")
    mo = x.assign(g=1 + x["tr"].fillna(0)).groupby(["sym", "m", "grp"])["g"].prod().sub(1).reset_index(name="r")
    mkt = mo.groupby("m")["r"].mean()
    cnt = mo.groupby(["m", "grp"]).size().unstack()
    sec = mo.groupby(["m", "grp"])["r"].mean().unstack()
    sec = sec.where(cnt >= 3)
    ex = sec.sub(mkt, axis=0)
    ex = ex.drop(columns=["Other"], errors="ignore")
    return ex, mkt, mo


def spread(score: pd.DataFrame, fwd: pd.DataFrame, k: int = 3) -> pd.Series:
    out = {}
    for m in score.index:
        s = score.loc[m].dropna()
        f = fwd.loc[m] if m in fwd.index else None
        if f is None or len(s) < 2 * k + 1:
            continue
        s = s[f.reindex(s.index).notna()]
        if len(s) < 2 * k + 1:
            continue
        top, bot = s.nlargest(k).index, s.nsmallest(k).index
        out[m] = f[top].mean() - f[bot].mean()
    return pd.Series(out)


def main() -> None:
    d = kse.load()
    h = d["h"]
    ex, mkt, mo = build(h)
    months = list(ex.index)
    print(f"sector months {len(months)} ({months[0]} .. {months[-1]}); sectors with 3+ members on average: "
          f"{ex.notna().sum(axis=1).mean():.1f}; sectors: {', '.join(ex.columns)}")
    lg = np.log1p(ex.fillna(0))
    fwd1 = ex.shift(-1)
    fwd3 = np.expm1(lg.shift(-1) + lg.shift(-2) + lg.shift(-3)).where(ex.shift(-3).notna())

    print("\n=== 1. Sector momentum and reversal: top 3 minus bottom 3 sectors ===")
    for k_, lab in ((1, "past 1 month"), (3, "past 3 months"), (6, "past 6 months"), (12, "past 12 months")):
        sc = np.expm1(lg.rolling(k_, min_periods=k_).sum()).where(ex.notna())
        print(f"   ranked by {lab:16s} next month: {line(spread(sc, fwd1))}")
        print(f"   {'':26s}  next 3 months: {line(spread(sc, fwd3), 3)}")
    sc = np.expm1(lg.shift(1).rolling(11, min_periods=11).sum()).where(ex.notna())
    print(f"   ranked by 12 months skipping the last, next month: {line(spread(sc, fwd1))}")

    print("\n=== 2. Persistence ===")
    yr = np.expm1(lg.groupby(lg.index.str[:4]).sum()).where(ex.groupby(ex.index.str[:4]).count() >= 9)
    rep, rank_c = 0, []
    years = list(yr.index)
    for a, b in zip(years[:-1], years[1:]):
        ra, rb = yr.loc[a].dropna(), yr.loc[b].dropna()
        both = ra.index.intersection(rb.index)
        if len(both) < 6:
            continue
        best = ra[both].idxmax()
        rep += int(rb[both].rank(ascending=False)[best] <= 3)
        rank_c.append(ra[both].rank().corr(rb[both].rank()))
        print(f"   {a} best {best:12s} ({ra[best]*100:+5.1f}% vs market) -> {b}: {rb[best]*100:+5.1f}%, rank {int(rb[both].rank(ascending=False)[best])} of {len(both)}")
    print(f"   last year's best sector was top 3 the next year in {rep} of {len(rank_c)} years; rank correlation year to year "
          f"{np.nanmean(rank_c):+.2f}")
    s6 = np.expm1(lg.rolling(6).sum()).where(ex.notna())
    runs = []
    for c in s6.columns:
        top3 = s6.rank(axis=1, ascending=False)[c] <= 3
        n = 0
        for v in top3.values:
            if v:
                n += 1
            elif n:
                runs.append(n)
                n = 0
    print(f"   a sector stays in the top 3 by 6-month return for a median {np.median(runs):.0f} months (1 in 4 over {np.percentile(runs, 75):.0f})")

    print("\n=== 3. Lead-lag: sector A this month -> sector B next month (excess), both halves same sign ===")
    found = []
    cols = list(ex.columns)
    for a in cols:
        for b in cols:
            if a == b:
                continue
            z = pd.concat([ex[a], ex[b].shift(-1)], axis=1).dropna()
            if len(z) < 60:
                continue
            z1, z2 = z[z.index < "2019"], z[z.index >= "2019"]
            c1, c2 = z1.iloc[:, 0].corr(z1.iloc[:, 1]), z2.iloc[:, 0].corr(z2.iloc[:, 1])
            c = z.iloc[:, 0].corr(z.iloc[:, 1])
            t = c * np.sqrt((len(z) - 2) / (1 - c * c))
            found.append((abs(t), a, b, c, c1, c2, t, len(z)))
    found.sort(reverse=True)
    n_pairs = len(found)
    from statistics import NormalDist
    bar = NormalDist().inv_cdf(1 - (1 - (0.95) ** (1 / n_pairs)) / 2)
    print(f"   pairs tested {n_pairs}; t needed after counting the tries ~{bar:.2f}")
    for _, a, b, c, c1, c2, t, n in found[:8]:
        same = "same sign" if np.sign(c1) == np.sign(c2) else "FLIPS"
        print(f"   {a:12s} -> {b:12s} corr {c:+.2f} (t {t:+.2f}, n {n})  2011-18 {c1:+.2f} / 2019-26 {c2:+.2f}  {same}")
    print("   market this month -> sector next month (corr): " + ", ".join(
        f"{c} {mkt.corr(ex[c].shift(-1)):+.2f}" for c in cols if ex[c].notna().sum() > 60))

    print("\n=== 4. SBP rate cycle ===")
    pol = pd.DataFrame(POLICY, columns=["d", "r"])
    pol["chg"] = pol["r"].diff()
    ch = pol[pol["chg"].fillna(0) != 0].reset_index(drop=True)

    def cycle(m: str) -> str:
        dd = m + "-01"
        x = ch[ch["d"] < dd]
        if x.empty:
            return "hold"
        lm = x.iloc[-1]
        mths = (pd.Timestamp(dd) - pd.Timestamp(lm["d"])).days / 30.4
        return ("cutting" if lm["chg"] < 0 else "hiking") if mths <= 12 else "hold"
    cyc = pd.Series({m: cycle(m) for m in ex.index})
    print(f"   months: {cyc.value_counts().to_dict()}")
    print(f"   {'sector':12s} {'cutting':>16s} {'hiking':>16s} {'hold':>16s}   (avg excess a month, t)")
    for c in cols:
        row = f"   {c:12s}"
        for st in ("cutting", "hiking", "hold"):
            v = ex.loc[cyc[cyc == st].index, c].dropna()
            row += f" {v.mean()*100:+6.2f}% t{tstat(v.values):+5.1f}" if len(v) >= 12 else f" {'':>16s}"
        print(row)
    # first cut / first hike of each cycle, 12 months after, cycle by cycle
    first_cut, first_hike, prev = [], [], 0
    for _, r_ in ch.iterrows():
        sgn = np.sign(r_["chg"])
        if sgn != prev:
            (first_cut if sgn < 0 else first_hike).append(r_["d"])
        prev = sgn
    first_cut = [x for x in first_cut if "2011-06" <= x <= "2025-12"]
    first_hike = [x for x in first_hike if "2011-06" <= x <= "2025-12"]
    for lab, starts in (("first cut", first_cut), ("first hike", first_hike)):
        print(f"   12 months after the {lab} of a cycle ({', '.join(s[:7] for s in starts)}): sector excess, cycle by cycle")
        res = {}
        for s0 in starts:
            m0 = s0[:7]
            i0 = months.index(m0) + 1 if m0 in months else None
            if i0 is None:
                continue
            w = ex.iloc[i0:i0 + 12]
            res[m0] = np.expm1(np.log1p(w.fillna(0)).sum()).where(w.notna().sum() >= 9)
        res = pd.DataFrame(res).T
        summary = []
        for c in cols:
            v = res[c].dropna()
            if len(v) >= 3:
                summary.append((v.mean(), c, (v > 0).sum(), len(v)))
        summary.sort(reverse=True)
        print("     " + ", ".join(f"{c} {m*100:+.1f}% ({p}/{n})" for m, c, p, n in summary))

    print("\n=== 5. Market phase (KSE-100 vs its 10-month average at the start of the month) ===")
    k = index_series(datetime(2026, 12, 14))
    k.index = pd.to_datetime(k.index)
    km = k.resample("ME").last()
    up = (km > km.rolling(10).mean())
    up.index = up.index.strftime("%Y-%m")
    up_prev = up.shift(1).reindex(ex.index)
    for c in cols:
        a = ex.loc[up_prev[up_prev == True].index, c].dropna()  # noqa: E712
        b = ex.loc[up_prev[up_prev == False].index, c].dropna()  # noqa: E712
        if len(a) >= 12 and len(b) >= 12:
            print(f"   {c:12s} up-trend {a.mean()*100:+5.2f}% (t {tstat(a.values):+4.1f})   down-trend {b.mean()*100:+5.2f}% (t {tstat(b.values):+4.1f})")
    # recovery episodes: KSE-100 back above its 10-month average after 3+ months below
    eps, below = [], 0
    for m, v in up.items():
        if v is False or v == False:  # noqa: E712
            below += 1
        else:
            if below >= 3 and m >= "2011-06":
                eps.append(m)
            below = 0
    print(f"   recovery episodes (back above after 3+ months below): {eps}")
    rec = {}
    for m0 in eps:
        if m0 not in months:
            continue
        i0 = months.index(m0) + 1
        w = ex.iloc[i0:i0 + 6]
        rec[m0] = np.expm1(np.log1p(w.fillna(0)).sum()).where(w.notna().sum() >= 4)
    rec = pd.DataFrame(rec).T
    summary = []
    for c in cols:
        v = rec[c].dropna()
        if len(v) >= 3:
            summary.append((v.mean(), c, (v > 0).sum(), len(v)))
    summary.sort(reverse=True)
    print("   6 months after a recovery starts, sector excess (episodes positive): " + ", ".join(f"{c} {m*100:+.1f}% ({p}/{n})" for m, c, p, n in summary))

    print("\n=== 6. Sector cheapness: median dividend yield of steady payers ===")
    me_ = h[h["member"]].groupby(["sym", "m"]).tail(1)
    me_ = me_[me_["cons"].astype(bool)].assign(grp=lambda z: z["sector"].map(GROUP))
    sy = me_.groupby(["m", "grp"])["y"].median().unstack().reindex(ex.index)
    sy = sy.where(me_.groupby(["m", "grp"]).size().unstack().reindex(ex.index) >= 2)
    fwd12 = np.expm1(sum(lg.shift(-i) for i in range(1, 13))).where(ex.shift(-12).notna())
    print(f"   top 3 vs bottom 3 sectors by yield, next 12 months: {line(spread(sy, fwd12), 12)}")
    print(f"   same, next 3 months: {line(spread(sy, fwd3), 3)}")
    sy_rel = sy / sy.rolling(36, min_periods=18).median()
    print(f"   yield vs the sector's own 3-year median, next 12 months: {line(spread(sy_rel, fwd12), 12)}")

    print("\n=== 7. Investor flows by sector (NCCPL weekly 2019-2026), 4 weeks of net buying / the sector's value traded ===")
    fl = pd.read_csv(ROOT / "data/flows_by_type.csv.gz")
    fl["grp"] = fl["sector"].map(FLOW_SECTOR)
    fl = fl.dropna(subset=["grp"])
    x = h[h["member"] & (h["date"] >= "2018-12-01")].copy()
    x["grp"] = x["sector"].map(GROUP)
    x = x[x["grp"].isin(FLOW_SECTOR.values())]
    x["wk"] = pd.to_datetime(x["date"]).dt.to_period("W-FRI").dt.end_time.dt.strftime("%Y-%m-%d")
    wr = x.assign(g=1 + x["tr"].fillna(0)).groupby(["sym", "wk", "grp"])["g"].prod().sub(1).reset_index(name="r")
    wm = h[h["member"] & (h["date"] >= "2018-12-01")].assign(wk=lambda z: pd.to_datetime(z["date"]).dt.to_period("W-FRI").dt.end_time.dt.strftime("%Y-%m-%d"))
    wm = wm.assign(g=1 + wm["tr"].fillna(0)).groupby(["sym", "wk"])["g"].prod().sub(1).groupby("wk").mean()
    wex = wr.groupby(["wk", "grp"])["r"].mean().unstack().sub(wm, axis=0)
    val = x.assign(val=x["c"] * x["v"] / 1e9).groupby(["wk", "grp"])["val"].sum().unstack()   # Rs bn; flows are in $ m
    lw = np.log1p(wex.fillna(0))
    f4 = np.expm1(sum(lw.shift(-i) for i in range(1, 5))).where(wex.shift(-4).notna())
    f13 = np.expm1(sum(lw.shift(-i) for i in range(1, 14))).where(wex.shift(-13).notna())
    for who in ("FIPI", "MUTUAL FUNDS", "INDIVIDUALS", "BANKS / DFI", "INSURANCE COMPANIES", "COMPANIES", "BROKER PROPRIETARY TRADING"):
        z = fl[fl["who"] == who].pivot_table(index="week", columns="grp", values="net", aggfunc="sum")
        z = z.reindex(wex.index).rolling(4, min_periods=4).sum()
        sc = z / val.rolling(4, min_periods=4).sum()
        a, b = spread(sc, f4), spread(sc, f13)
        a1, a2 = a[a.index < "2023"], a[a.index >= "2023"]
        print(f"   {who:27s} next 4 weeks {a.mean()*100:+5.2f} pts (t {tstat(a.values, 4):+5.2f}; 2019-22 {a1.mean()*100:+5.2f} / 2023-26 {a2.mean()*100:+5.2f})"
              f" | next 13 weeks {b.mean()*100:+5.2f} (t {tstat(b.values, 13):+5.2f})")

    print("\n=== 8. Sector x calendar month (excess, t >= 2 in BOTH halves) ===")
    cells, hits = 0, []
    for c in cols:
        for mm in range(1, 13):
            v = ex[c][ex.index.str[5:7] == f"{mm:02d}"].dropna()
            if len(v) < 10:
                continue
            cells += 1
            a, b = v[v.index < "2019"], v[v.index >= "2019"]
            if len(a) >= 4 and len(b) >= 4 and abs(tstat(a.values)) >= 1.5 and abs(tstat(b.values)) >= 1.5 and np.sign(a.mean()) == np.sign(b.mean()) \
                    and abs(tstat(v.values)) >= 2:
                hits.append(f"{c} in {datetime(2000, mm, 1):%b} {v.mean()*100:+.1f}% (t {tstat(v.values):+.1f}, {(v > 0).sum()}/{len(v)} years)")
    print(f"   cells tested {cells}; chance alone gives ~{cells*0.05*0.25:.0f}-{cells*0.05:.0f} at this bar")
    for x_ in hits:
        print("   " + x_)

    print("\n=== 9. Does sector momentum help the dividend model? (v2 picks, next 6 / 12 months vs the proxy) ===")
    s6m = np.expm1(lg.rolling(6, min_periods=6).sum()).shift(1)   # last COMPLETED month: no look-ahead
    t = pd.read_csv(HERE / "kse_trades.csv.gz")
    t["m"] = t["date"].str[:7]
    t["grp"] = t["sector"].map(GROUP)
    t["sec6"] = [s6m.at[m, g] if (m in s6m.index and g in s6m.columns) else np.nan for m, g in zip(t["m"], t["grp"])]
    for lab, mm in (("sector beat the market over 6 months", t["sec6"] > 0), ("sector lagged", t["sec6"] <= 0)):
        z = t[mm]
        print(f"   {lab:38s} n {len(z):4d}  126d {z['h126'].mean()*100:+6.2f}% (median {z['h126'].median()*100:+5.1f}%)  "
              f"252d {z['h252'].mean()*100:+6.2f}% (median {z['h252'].median()*100:+5.1f}%)")


if __name__ == "__main__":
    main()
