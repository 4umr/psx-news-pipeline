"""Dividend model v2 + sector momentum on the KSE-100 proxy (2011-2026): is the improvement real?

study9 showed v2 picks in sectors that beat the market over the past 6 months did much better than picks in lagging
sectors. Here, with the sector score taken at the last COMPLETED month (no look-ahead):
1. Trades (study7 fresh entries): split by sector excess over the past 3 / 6 / 12 months, both halves, years.
2. Monthly portfolios inside the KSE-100 proxy: v2 as before; v2 only in sectors with positive 6-month excess (buy
   filter; holdings follow the normal sell rules); the same with the 3-month score; v2 + sell when the sector turns
   negative; sector momentum alone (members of the top 3 sectors by 3-month excess, monthly).
   Benchmarks: proxy equal weight and market-value weight (total return), T-bills. Bootstrap of the excess.
Run after kse.py, study7.py: python research/dividend_swing/study10.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import kse  # noqa: E402
import study5  # noqa: E402
import study9  # noqa: E402


def summ(s: pd.Series) -> str:
    s = s.dropna()
    if len(s) < 8:
        return f"n {len(s):4d}"
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    return f"n {len(s):4d}  avg {s.mean()*100:+6.2f}%  median {s.median()*100:+6.2f}%  beat {(s > 0).mean()*100:3.0f}%  t {t:+5.2f}"


def main() -> None:
    d = kse.load()
    h = d["h"]
    ex, mkt, mo = study9.build(h)
    lg = np.log1p(ex.fillna(0))
    score = {k: np.expm1(lg.rolling(k, min_periods=k).sum()).where(ex.notna()).shift(1) for k in (3, 6, 12)}

    print("=== 1. v2 fresh entries (study7) by their sector's past excess (last completed month) ===")
    t = pd.read_csv(HERE / "kse_trades.csv.gz")
    t["m"] = t["date"].str[:7]
    t["grp"] = t["sector"].map(study9.GROUP)
    for k in (3, 6, 12):
        t[f"s{k}"] = [score[k].at[m, g] if (m in score[k].index and g in score[k].columns) else np.nan for m, g in zip(t["m"], t["grp"])]
        print(f"  sector score over {k} months:")
        for lab, mm in (("sector ahead of the market", t[f"s{k}"] > 0), ("sector behind", t[f"s{k}"] <= 0), ("no sector score", t[f"s{k}"].isna())):
            z = t[mm]
            line = f"   {lab:28s} 63d {summ(z['h63'])} | 126d {summ(z['h126'])} | 252d {summ(z['h252'])}"
            print(line)
        for a, b in (("2011", "2018"), ("2019", "2026")):
            z = t[(t["date"] >= a) & (t["date"] <= b + "-12-31")]
            up, dn = z[z[f"s{k}"] > 0], z[z[f"s{k}"] <= 0]
            print(f"     {a}-{b}: ahead 252d {up['h252'].mean()*100:+5.1f}% (n {len(up)}) | behind {dn['h252'].mean()*100:+5.1f}% (n {len(dn)})")
        yy = t.dropna(subset=[f"s{k}", "h252"]).groupby(t["date"].str[:4]).apply(
            lambda g: g[g[f"s{k}"] > 0]["h252"].mean() - g[g[f"s{k}"] <= 0]["h252"].mean())
        print(f"     years where 'ahead' beat 'behind' at 252d: {(yy > 0).sum()}/{yy.notna().sum()}")

    print("\n=== 2. Monthly portfolios inside the KSE-100 proxy ===")
    me = h.groupby(["sym", "m"]).tail(1)
    months = sorted(h["m"].unique())
    nm = {m: months[i + 1] for i, m in enumerate(months[:-1])}
    mem_next = set(zip(h.loc[h["member"], "sym"], h.loc[h["member"], "m"]))
    me = me[[(s, nm.get(m)) in mem_next for s, m in zip(me["sym"], me["m"])]].copy()
    hi250 = h.groupby("sym")["adj_c"].transform(lambda x: x.rolling(250, min_periods=200).max())
    me["at_high"] = me["adj_c"] >= 0.98 * hi250.loc[me.index]
    me["bank"] = me["sector"] == "COMMERCIAL BANKS"
    me["grp"] = me["sector"].map(study9.GROUP)
    # sector score known at this month-end = rolling excess through THIS month (the decision is made after the close)
    sc_now = {k: np.expm1(lg.rolling(k, min_periods=k).sum()).where(ex.notna()) for k in (3, 6)}
    for k in (3, 6):
        me[f"sec{k}"] = [sc_now[k].at[m, g] if (m in sc_now[k].index and g in sc_now[k].columns) else np.nan for m, g in zip(me["m"], me["grp"])]
    me["sell"] = (me["at_high"] & ~me["raised"]) | (me["y"] <= 0.08) | ~me["cons"]
    me["buy"] = me["v2"].astype(bool)
    me["buy_s6"] = me["buy"] & (me["sec6"] > 0)
    me["buy_s3"] = me["buy"] & (me["sec3"] > 0)
    me["sell_s6"] = me["sell"] | (me["sec6"] <= 0)
    # sector momentum alone: members of the top 3 sectors by 3-month excess
    top3 = {m: set(sc_now[3].loc[m].dropna().nlargest(3).index) if m in sc_now[3].index else set() for m in me["m"].unique()}
    me["mom_top3"] = [g in top3.get(m, set()) for m, g in zip(me["m"], me["grp"])]
    me["not_top3"] = ~me["mom_top3"]
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    u = h.drop_duplicates("date")[["m", "uni_ew", "uni_cw"]]
    cut = lambda s: s[(s.index >= study5.START) & (s.index <= study5.END)]  # noqa: E731
    bew = cut(u.groupby("m")["uni_ew"].apply(lambda s: np.prod(1 + s) - 1))
    bcw = cut(u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1))
    print(study5.header().replace("yrs>big", "yrs>cw "))
    print(study5.stats(bew, "KSE-100 proxy, equal weight, total return", bcw))
    print(study5.stats(bcw, "KSE-100 proxy, market-value weight, total return", bcw))
    res = {}
    for lab, kw in (("A v2 (as in study7)", dict(buy="buy", sell="sell")),
                    ("B v2, buy only if the sector beat the market over 6 months", dict(buy="buy_s6", sell="sell")),
                    ("C v2, buy only if the sector beat it over 3 months", dict(buy="buy_s3", sell="sell")),
                    ("D v2 + sector 6m filter, also sell when the sector turns", dict(buy="buy_s6", sell="sell_s6")),
                    ("E sector momentum alone: top 3 sectors by 3 months", dict(buy="mom_top3", sell="not_top3", cap=0.10))):
        r = study5.run(me, mr, **kw)
        res[lab] = r
        print(study5.stats(r, lab, bcw))
    print("   bootstrap of the yearly excess over the market-value proxy (12-month blocks):")
    for lab, r in res.items():
        e = r - bcw.reindex(r.index)
        m_, lo, hi, pp = study5.bootstrap(e)
        a, b = e[e.index <= "2018-12"].mean() * 12, e[e.index >= "2019-01"].mean() * 12
        print(f"   {lab[:58]:58s} {m_*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%  2012-18 {a*100:+5.1f} 2019-26 {b*100:+5.1f}")
    e = res["B v2, buy only if the sector beat the market over 6 months"] - res["A v2 (as in study7)"]
    m_, lo, hi, pp = study5.bootstrap(e)
    print(f"   B minus A: {m_*100:+.1f}%/yr, 90% {lo*100:+.1f}..{hi*100:+.1f}, P(>0) {pp*100:.0f}%")
    print("\n=== 3. Is D's smaller worst fall robust? (neighbouring settings; chosen after seeing D, so judge the pattern) ===")
    for k in (3, 6):
        for thr in (0.0, -0.05, 0.05):
            me["_sell"] = me["sell"] | (me[f"sec{k}"] <= thr)
            me["_buy"] = me["buy"] & (me[f"sec{k}"] > thr)
            r = study5.run(me, mr, buy="_buy", sell="_sell")
            print(study5.stats(r, f"buy + sell on the sector {k}m score, line {thr*100:+.0f}%", bcw))
            me["_buy"] = me["buy"]
            r = study5.run(me, mr, buy="_buy", sell="_sell")
            print(study5.stats(r, f"   sell only (buy as v2), {k}m, line {thr*100:+.0f}%", bcw))
    print("\n=== 4. Cash and size: how much of the money is in stocks, and how many names ===")
    for lab, b_, s_ in (("A v2", "buy", "sell"), ("buy + sell on the sector 3m score", "buy_s3", None), ("buy + sell on the sector 6m score", "buy_s6", "sell_s6")):
        if s_ is None:
            me["_s"] = me["sell"] | (me["sec3"] <= 0)
            s_ = "_s"
        lg: list = []
        r = study5.run(me, mr, buy=b_, sell=s_, log=lg)
        inv = pd.Series({m: sum(w.values()) for m, w in lg})
        n = pd.Series({m: len(w) for m, w in lg})
        print(f"   {lab:36s} in stocks avg {inv.mean()*100:3.0f}% (median {inv.median()*100:3.0f}%, under half {(inv < 0.5).mean()*100:3.0f}% of months), names avg {n.mean():4.1f}")
        for y0, y1, nm in (("2017-01", "2017-12", "2017 fall"), ("2021-06", "2022-12", "2021-22 slide"), ("2026-01", "2026-11", "2026")):
            z = inv[(inv.index >= y0) & (inv.index <= y1)]
            print(f"      {nm:14s} in stocks {z.mean()*100:3.0f}%  return {((1 + r[(r.index >= y0) & (r.index <= y1)]).prod() - 1)*100:+6.1f}%")
    print("   calendar years (A | B | E | proxy market-value):")
    for y in range(2012, 2027):
        f_ = lambda s: (1 + s[s.index.str.startswith(str(y))]).prod() - 1  # noqa: E731
        print(f"     {y}: {f_(res['A v2 (as in study7)'])*100:6.1f}% | {f_(res['B v2, buy only if the sector beat the market over 6 months'])*100:6.1f}% | "
              f"{f_(res['E sector momentum alone: top 3 sectors by 3 months'])*100:6.1f}% | {f_(bcw)*100:6.1f}%")


if __name__ == "__main__":
    main()
