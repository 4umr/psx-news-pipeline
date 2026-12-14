"""The exact two-engine design that goes live, tested on the KSE-100 proxy (study13, 15 Dec 2026).

Income engine: dividend model v2 (consistent payer, yield >= 10%, power plants / chemicals only after a raise) AND the
  stock closed above its 200-day average; decided at the month-end close, bought at the next open; sold at a month-end
  when the yield is 8% or less (price at 12.5x the dividend) or the stock stops being a consistent payer. Max 20% a
  stock, the rest of the half in T-bills.
Growth engine: the PREDICTION model (the live 8 inputs, walk-forward, from 2015) top 10 KSE-100 members, a holding
  kept while it stays in the top 20; decided at the month end.
Money: half in each engine, re-balanced to half / half every month. Costs 0.25% a side. Yardstick: KSE-100 proxy by
market value (total return) and T-bills.
Also every CALL as a trade (entry month to exit month): how many a year, how long held, how many made money, average
and worst, vs the KSE-100 over the same months. And Rs 1,000,000 through the test.
Run after study11.py: python research/dividend_swing/study13.py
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


def spells(log: list, mr: pd.DataFrame, bench: pd.Series) -> pd.DataFrame:
    """Each holding spell = one call: bought after month m's close, held through the months it stayed."""
    months = [m for m, _ in log]
    nxt = {m: n for m, n in zip(sorted(mr.columns)[:-1], sorted(mr.columns)[1:])}
    held_prev: set = set()
    open_: dict = {}
    rows = []
    for m, w in log:
        now = set(w)
        for s in held_prev - now:
            st = open_.pop(s)
            rows.append(st)
        for s in now - held_prev:
            open_[s] = {"sym": s, "call": m, "months": [], "w": w[s]}
        for s in now:
            n = nxt.get(m)
            if n is not None:
                open_[s]["months"].append(n)
        held_prev = now
    for s, st in open_.items():
        st["open"] = True
        rows.append(st)
    out = []
    for st in rows:
        ms = [x for x in st["months"] if x in mr.columns]
        if not ms:
            continue
        r = float(np.prod([1 + np.nan_to_num(mr.at[st["sym"], x]) if st["sym"] in mr.index else 1 for x in ms]) - 1)
        r = (1 + r) * (1 - 0.0025) ** 2 - 1
        b = float(np.prod([1 + bench.get(x, 0.0) for x in ms]) - 1)
        out.append({"sym": st["sym"], "call": st["call"], "exit": ms[-1], "n": len(ms), "ret": r, "bench": b, "ex": (1 + r) / (1 + b) - 1,
                    "open": st.get("open", False)})
    del months
    return pd.DataFrame(out)


def call_stats(t: pd.DataFrame, lab: str) -> None:
    c = t[~t["open"]]
    yrs = c["call"].str[:4].astype(int)
    print(f"   {lab}: {len(c)} closed calls ({len(c) / max(1, yrs.nunique()):.1f} a year), held median {c['n'].median():.0f} months "
          f"(1 in 4 over {c['n'].quantile(.75):.0f}); made money {(c['ret'] > 0).mean()*100:.0f}%, beat the KSE-100 "
          f"{(c['ex'] > 0).mean()*100:.0f}%; average {c['ret'].mean()*100:+.1f}% (median {c['ret'].median()*100:+.1f}%), vs KSE-100 "
          f"{c['ex'].mean()*100:+.1f}% (median {c['ex'].median()*100:+.1f}%); best {c['ret'].max()*100:+.0f}%, worst {c['ret'].min()*100:+.0f}%; "
          f"lost 20%+: {(c['ret'] <= -0.20).mean()*100:.0f}%")
    for a, b in (("2011", "2018"), ("2019", "2026")):
        z = c[(c["call"] >= a) & (c["call"] <= b + "-12")]
        if len(z):
            print(f"      calls {a}-{b}: {len(z)}, made money {(z['ret'] > 0).mean()*100:.0f}%, avg {z['ret'].mean()*100:+.1f}%, "
                  f"vs KSE-100 {z['ex'].mean()*100:+.1f}%")


def drawdown_info(r: pd.Series) -> str:
    v = (1 + r).cumprod()
    dd = v / v.cummax() - 1
    trough = dd.idxmin()
    peak = v.loc[:trough].idxmax()
    after = v.loc[trough:]
    rec = after[after >= v.loc[peak]]
    return (f"worst fall {dd.min()*100:.1f}% from {peak} to {trough}, back to the old high "
            f"{'in ' + rec.index[0] if len(rec) else 'not yet'}; worst 12 months {((1 + r).rolling(12).apply(np.prod) - 1).min()*100:+.1f}%")


def main() -> None:
    h = kse.load()["h"]
    p = pd.read_csv(HERE / "kse_panel11.csv.gz")
    for c in ("v2", "cons"):
        p[c] = p[c].astype(bool)
    p["all_"] = True
    p["sell"] = (p["y"] <= 0.08) | ~p["cons"]
    p["inc_buy"] = p["v2"] & (p["above200"] == 1)
    mr = h.assign(g=1 + h["tr"].fillna(0)).groupby(["sym", "m"])["g"].prod().sub(1).unstack()
    mr = mr.loc[:, [c for c in mr.columns if "2011-12" <= c <= "2026-11"]]
    u = h.drop_duplicates("date")[["m", "uni_ew", "uni_cw"]]
    full = u.groupby("m")["uni_cw"].apply(lambda s: np.prod(1 + s) - 1)
    bcw = full[(full.index >= "2012-02") & (full.index <= "2026-11")]
    tb = pd.Series({m: study5.rf_month(m) for m in bcw.index})

    li, lg = [], []
    inc = study5.run(p, mr, buy="inc_buy", sell="sell", log=li)
    q = p[p["pred"].notna()]
    gro = study5.run(q, mr, buy="all_", sell="all_", score="pred", log=lg)
    gro = gro[gro.index >= "2015-02"]
    both = (0.5 * inc + 0.5 * gro).dropna()
    win = bcw[bcw.index >= "2015-02"]
    print("=== The exact live design, 2015-02 to 2026-11 (KSE-100 proxy) ===")
    print(study5.header().replace("yrs>big", "yrs>cw "))
    print(study5.stats(win, "KSE-100 proxy (market value, total return)", win))
    print(study5.stats(tb[tb.index >= "2015-02"], "T-bills", win))
    print(study5.stats(inc[inc.index >= "2015-02"], "income engine (dividend v2 above 200-day)", win))
    print(study5.stats(gro, "growth engine (prediction top 10, keep 20)", win))
    print(study5.stats(both, "TWO ENGINES, half and half", win))
    print(study5.stats(inc, "income engine 2012-02 on", bcw))
    for lab, r in (("income engine", inc[inc.index >= "2015-02"]), ("growth engine", gro), ("two engines", both)):
        e = r - win.reindex(r.index)
        m_, lo, hi, pp = study5.bootstrap(e)
        print(f"   {lab:16s} excess over the KSE-100 {m_*100:+5.1f}%/yr  90% {lo*100:+5.1f}..{hi*100:+5.1f}  P(>0) {pp*100:3.0f}%")
    print("   " + drawdown_info(both))
    print("   KSE-100 proxy: " + drawdown_info(win))
    v = 1_000_000 * (1 + both).prod()
    k = 1_000_000 * (1 + win).prod()
    t_ = 1_000_000 * (1 + tb[tb.index >= "2015-02"]).prod()
    print(f"   Rs 1,000,000 from Feb 2015 to Nov 2026 (before tax): two engines Rs {v:,.0f}; KSE-100 Rs {k:,.0f}; T-bills Rs {t_:,.0f}")
    print("   calendar years (two engines | income | growth | KSE-100 | T-bills):")
    for y in range(2015, 2027):
        f_ = lambda s: (1 + s[s.index.str.startswith(str(y))]).prod() - 1  # noqa: E731
        print(f"     {y}: {f_(both)*100:+6.1f}% | {f_(inc)*100:+6.1f}% | {f_(gro)*100:+6.1f}% | {f_(win)*100:+6.1f}% | {f_(tb)*100:+5.1f}%")
    inv = pd.Series({m: sum(w.values()) for m, w in li})
    print(f"   income engine money in stocks: average {inv.mean()*100:.0f}% (median {inv.median()*100:.0f}%), names avg "
          f"{np.mean([len(w) for _, w in li]):.1f}; months with no income stock {(inv == 0).mean()*100:.0f}%")

    print("\n=== Every call as a trade (bought the open after the call, sold the open after the exit decision) ===")
    call_stats(spells(li, mr, full), "income engine 2012-2026")
    call_stats(spells(lg, mr, full)[lambda x: x["call"] >= "2015-01"], "growth engine 2015-2026")
    s_inc = spells(li, mr, full)
    print("   income calls by how they ended: still open", int(s_inc["open"].sum()),
          "| held 12+ months", int((s_inc["n"] >= 12).sum()), "| of", len(s_inc))


if __name__ == "__main__":
    main()
